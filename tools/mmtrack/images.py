"""Own images for a circuit (track.json "images"): shrink to 256 x 256 and 16 colours, place them
in VRAM tiles other stock circuits use and this one leaves free, retarget a polygon template.

Tile id t: x = (t & 0xFF) * 32, y = (t >> 8) * 32 halfwords (see vram.py)."""
import os
import re
from dataclasses import dataclass

from . import png, vram

NAME_RE = re.compile(r"[a-z0-9_]{1,32}\Z")
STYLE = "bild:"
MAX_SIDE = 256
COLOURS = 15                 # plus colour 0 = transparent
STP = 0x8000                 # black with the STP bit: drawn, not transparent

# Union of the tile positions of all 41 stock circuits (both MUNG entries of every circuit carry
# the same tiles). `check` compares it with the disc.
ORIGINAL_TILES = frozenset((
    0x0410, 0x0411, 0x0412, 0x0413, 0x0414, 0x0415, 0x0416, 0x0417,
    0x0418, 0x0419, 0x041a, 0x041b, 0x041c, 0x041d, 0x0510, 0x0511,
    0x0512, 0x0513, 0x0514, 0x0515, 0x0516, 0x0517, 0x0518, 0x0519,
    0x051a, 0x051b, 0x051c, 0x051d, 0x0610, 0x0611, 0x0612, 0x0613,
    0x0614, 0x0615, 0x0616, 0x0617, 0x0618, 0x0619, 0x061a, 0x061b,
    0x061c, 0x061d, 0x0710, 0x0711, 0x0712, 0x0713, 0x0714, 0x0715,
    0x0716, 0x0717, 0x0718, 0x0719, 0x071a, 0x071b, 0x071c, 0x071d,
    0x0810, 0x0811, 0x0812, 0x0813, 0x0814, 0x0815, 0x0816, 0x0817,
    0x0818, 0x0819, 0x081a, 0x081b, 0x081c, 0x081d, 0x081e, 0x081f,
    0x0910, 0x0911, 0x0912, 0x0913, 0x0914, 0x0915, 0x0916, 0x0917,
    0x0918, 0x0919, 0x091a, 0x091b, 0x091c, 0x091d, 0x091e, 0x091f,
    0x0a10, 0x0a11, 0x0a12, 0x0a13, 0x0a14, 0x0a15, 0x0a16, 0x0a17,
    0x0a18, 0x0a19, 0x0a1a, 0x0a1b, 0x0a1c, 0x0a1d, 0x0a1e, 0x0a1f,
    0x0b10, 0x0b11, 0x0b12, 0x0b13, 0x0b14, 0x0b15, 0x0b16, 0x0b17,
    0x0b18, 0x0b19, 0x0b1a, 0x0b1b, 0x0b1c, 0x0b1d, 0x0b1e, 0x0b1f,
    0x0c10, 0x0c11, 0x0c12, 0x0c13, 0x0c14, 0x0c15, 0x0c16, 0x0c17,
    0x0c18, 0x0c19, 0x0c1a, 0x0c1b, 0x0c1c, 0x0c1d, 0x0c1e, 0x0c1f,
    0x0d10, 0x0d11, 0x0d12, 0x0d13, 0x0d14, 0x0d15, 0x0d16, 0x0d17,
    0x0d18, 0x0d19, 0x0d1a, 0x0d1b, 0x0d1c, 0x0d1d, 0x0d1e, 0x0d1f,
    0x0e10, 0x0e11, 0x0e12, 0x0e13, 0x0e14, 0x0e15, 0x0e16, 0x0e17,
    0x0e18, 0x0e19, 0x0e1a, 0x0e1b, 0x0e1c, 0x0e1d, 0x0e1e, 0x0e1f,
    0x0f10, 0x0f11, 0x0f12, 0x0f13, 0x0f14, 0x0f15, 0x0f16, 0x0f17,
    0x0f18, 0x0f19, 0x0f1a, 0x0f1b, 0x0f1c, 0x0f1d, 0x0f1e, 0x0f1f,
))


def _order(t):
    """Placement order: texture page (y, then x), then y, then x."""
    x, y = vram._tile_xy(t)
    return (y // 256, x // 64, y, x)


def tile_union(containers):
    out = set()
    for c in containers:
        out.update(c["tiles"])
    return out


def free_tiles(container):
    """Tiles a stock circuit uses and this one (entry 0) does not, in placement order."""
    own = set(vram._entry_tiles(container)[0])
    return sorted(ORIGINAL_TILES - own, key=_order)


def target_size(w, h):
    """Size after shrinking: the longer side becomes MAX_SIDE when it is larger, never enlarged."""
    if max(w, h) <= MAX_SIDE:
        return w, h
    if w >= h:
        return MAX_SIDE, max(1, (h * MAX_SIDE + w // 2) // w)
    return max(1, (w * MAX_SIDE + h // 2) // h), MAX_SIDE


def shrink(w, h, rows):
    """(w2, h2, rows2): box filter over whole numbers; only pixels with alpha >= 128 give colour,
    a pixel is opaque when at least half of its source pixels are."""
    w2, h2 = target_size(w, h)
    if (w2, h2) == (w, h):
        return w, h, rows
    out = []
    for y in range(h2):
        ya, yb = y * h // h2, max(y * h // h2 + 1, (y + 1) * h // h2)
        row = []
        for x in range(w2):
            xa, xb = x * w // w2, max(x * w // w2 + 1, (x + 1) * w // w2)
            n = (yb - ya) * (xb - xa)
            solid = [rows[sy][sx] for sy in range(ya, yb) for sx in range(xa, xb) if rows[sy][sx][3] >= 128]
            if len(solid) * 2 >= n:
                k = len(solid)
                row.append(tuple(sum(p[c] for p in solid) // k for c in range(3)) + (255,))
            else:
                row.append((0, 0, 0, 0))
        out.append(row)
    return w2, h2, out


def _c15(px):
    return (px[0] >> 3) | ((px[1] >> 3) << 5) | ((px[2] >> 3) << 10)


def _ch(c):
    return (c & 31, (c >> 5) & 31, (c >> 10) & 31)


def _median_cut(counts):
    """Up to COLOURS representative 15-bit colours of {colour: count} (deterministic)."""
    boxes = [sorted(counts.items())]
    while len(boxes) < COLOURS:
        best = None
        for i, b in enumerate(boxes):
            if len(b) < 2:
                continue
            spans = [max(_ch(c)[k] for c, _ in b) - min(_ch(c)[k] for c, _ in b) for k in range(3)]
            key = (max(spans), sum(n for _, n in b), -i)
            if best is None or key > best[0]:
                best = (key, i, spans.index(max(spans)))
        if best is None:
            break
        _, i, k = best
        b = sorted(boxes[i], key=lambda cn: (_ch(cn[0])[k], cn[0]))
        total = sum(n for _, n in b)
        cum, cut = 0, len(b) - 1
        for j, (_, n) in enumerate(b):
            cum += n
            if cum * 2 >= total:
                cut = min(j + 1, len(b) - 1)
                break
        boxes[i:i + 1] = [b[:cut], b[cut:]]
    out = []
    for b in boxes:
        total = sum(n for _, n in b)
        m = [sum(_ch(c)[k] * n for c, n in b) // total for k in range(3)]
        out.append(m[0] | (m[1] << 5) | (m[2] << 10))
    return out


def quantize(rows):
    """(palette of 16 halfwords, rows of indices): alpha < 128 -> index 0 (palette[0] = 0), the
    rest at most COLOURS colours (median cut, nearest colour, lowest index on a tie)."""
    counts = {}
    for row in rows:
        for px in row:
            if px[3] >= 128:
                c = _c15(px)
                counts[c] = counts.get(c, 0) + 1
    cols = sorted(counts) if len(counts) <= COLOURS else _median_cut(counts)
    pal = [0] + [c or STP for c in cols]
    pal += [STP] * (16 - len(pal))
    chans = [_ch(c) for c in cols]
    near = {}
    for c in counts:
        if c not in near:
            q = _ch(c)
            near[c] = 1 + min(range(len(cols)),
                              key=lambda i: (sum((a - b) ** 2 for a, b in zip(q, chans[i])), i))
    return pal, [[near[_c15(px)] if px[3] >= 128 else 0 for px in row] for row in rows]


@dataclass
class Prepared:
    name: str
    w: int
    h: int
    palette: list
    index: list


def _size_ok(s):
    return (isinstance(s, list) and len(s) == 2
            and all(not isinstance(v, bool) and isinstance(v, int) and 1 <= v <= MAX_SIDE for v in s))


def prepare(track_dir, images_json, errors):
    """Prepared images of track.json "images", sorted by name; problems go to errors."""
    if not images_json:
        return []
    if not isinstance(images_json, dict):
        errors.append("images muss eine Zuordnung Name → {file, size} sein.")
        return []
    out = []
    for name, im in sorted(images_json.items()):
        where = "Bild %s: " % name
        if not NAME_RE.match(name):
            errors.append(where + "Name nur aus a-z, 0-9 und _ (1 bis 32 Zeichen).")
            continue
        if not isinstance(im, dict) or not isinstance(im.get("file"), str) or not _size_ok(im.get("size")):
            errors.append(where + "braucht file (Pfad zum PNG) und size [Breite, Höhe] bis %d." % MAX_SIDE)
            continue
        try:
            w, h, rows = png.read(os.path.join(track_dir, im["file"]))
        except (OSError, png.PngError) as e:
            errors.append(where + "%s nicht lesbar (%s)." % (im["file"], e))
            continue
        tw, th = target_size(w, h)
        if [tw, th] != im["size"]:
            errors.append(where + "hat jetzt %d × %d, exportiert war %d × %d; neu exportieren."
                          % (tw, th, im["size"][0], im["size"][1]))
            continue
        w, h, rows = shrink(w, h, rows)
        pal, idx = quantize(rows)
        out.append(Prepared(name, w, h, pal, idx))
    return out
