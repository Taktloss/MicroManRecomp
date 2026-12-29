"""Own images for a circuit (track.json "images"): shrink to 256 x 256 and 16 colours, place them
in VRAM tiles other stock circuits use and this one leaves free, retarget a polygon template.

Tile id t: x = (t & 0xFF) * 32, y = (t >> 8) * 32 halfwords (see vram.py)."""
import os
import re
from operator import add
import struct
from dataclasses import dataclass

from . import gt, png, visual, vram
from .sprache import T

NAME_RE = re.compile(r"[a-z0-9_]{1,32}\Z")
STYLE = "bild:"
MAX_SIDE = 256
SIDES = 64, 128, MAX_SIDE    # "seite" of an entry: smaller takes less of the memory, and in HD it is as sharp as before
COLOURS = 15                 # plus colour 0 = transparent
BLOCK = 64                   # block palettes: one palette per BLOCK x BLOCK pixels
BLOCK_MARGIN = 8             # a block's palette also counts this many pixels of its neighbours
COLOURS8 = 255               # 8-bit images, plus colour 0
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


def spare_tiles(stock, keep=frozenset()):
    """Tiles of a stock circuit that only faces of its own geometry show, in placement order: on a new track, which has
    none of them, there is room for own pictures. Those with a palette stay, and those of the textures in keep
    (vram.texture_key) as well."""
    own, pictures, kept = set(vram._entry_tiles(stock.container)[0]), set(), set()
    for tiles in vram._entry_tiles(stock.container)[1:]:
        own &= set(tiles)
    for e in range(len(stock.entries)):
        for p in stock.geometry(e).polys():
            if p.textured:
                shown, palette = vram.tiles_of(p)
                kept |= palette
                (kept if vram.texture_key(p) in keep else pictures).update(shown)
    return sorted((pictures & own & ORIGINAL_TILES) - kept, key=_order)


def target_size(w, h, side=MAX_SIDE):
    """Size after shrinking: the longer side becomes side when it is larger, never enlarged."""
    if max(w, h) <= side:
        return w, h
    if w >= h:
        return side, max(1, (h * side + w // 2) // w)
    return max(1, (w * side + h // 2) // h), side


def shrink(w, h, rows, side=MAX_SIDE):
    """(w2, h2, rows2): box filter over whole numbers; only pixels with alpha >= 128 give colour,
    a pixel is opaque when at least half of its source pixels are."""
    w2, h2 = target_size(w, h, side)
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


def _split(box, k):
    """(lower, upper) halves of a box of (colour, count) along channel k at the weighted median;
    the colour the median falls on goes to the side that leaves the halves closer in weight
    (lower on a tie). Both halves keep at least one colour."""
    b = sorted(box, key=lambda cn: (_ch(cn[0])[k], cn[0]))
    total = sum(n for _, n in b)
    cum = 0
    for j, (_, n) in enumerate(b):
        cum += n
        if cum * 2 >= total:
            before = cum - n
            cut = j if j > 0 and total - 2 * before < 2 * cum - total else j + 1
            cut = max(1, min(cut, len(b) - 1))
            return b[:cut], b[cut:]
    return b[:-1], b[-1:]


def _spans(b):
    """Channel spans (r, g, b) of a box of (colour, count)."""
    cs = [c for c, _ in b]
    out = []
    for sh in (0, 5, 10):
        vs = [(c >> sh) & 31 for c in cs]
        out.append(max(vs) - min(vs))
    return out


def _median_cut(counts, n=COLOURS):
    """Up to COLOURS representative 15-bit colours of {colour: count} (deterministic)."""
    boxes = [sorted(counts.items())]
    info = [(_spans(boxes[0]), sum(n for _, n in boxes[0]))]      # (spans, total) per box
    while len(boxes) < n:
        best = None
        for i, b in enumerate(boxes):
            if len(b) < 2:
                continue
            spans, total = info[i]
            key = (max(spans), total)
            if best is None or key > best[0]:          # first box wins a tie (key -i)
                best = (key, i, spans.index(max(spans)))
        if best is None:
            break
        _, i, k = best
        halves = list(_split(boxes[i], k))
        boxes[i:i + 1] = halves
        info[i:i + 1] = [(_spans(h), sum(n for _, n in h)) for h in halves]
    out = []
    for b in boxes:
        total = sum(n for _, n in b)
        m = [sum(_ch(c)[k] * n for c, n in b) // total for k in range(3)]
        out.append(m[0] | (m[1] << 5) | (m[2] << 10))
    return out


class _Pal:
    """One palette: median cut over {colour: count}, nearest-colour cache, 8-bit channels."""

    def __init__(self, counts, colours):
        cols = sorted(counts) if len(counts) <= colours else _median_cut(counts, colours)
        self.pal = [0] + [c or STP for c in cols]
        self.pal += [STP] * (colours + 1 - len(self.pal))
        self.chans = [_ch(c) for c in cols]
        self.pal8 = [tuple(v * 255 // 31 for v in ch) for ch in self.chans]
        self.near = {}
        # squared distance per channel value, one list over the palette per value (see index)
        self._sq = [[[(v - ch[k]) ** 2 for ch in self.chans] for v in range(32)] for k in range(3)]

    def index(self, c):
        """1 + the palette colour nearest to 15-bit c (squared distance in 5 bit, lowest index on a tie)."""
        i = self.near.get(c)
        if i is None:
            r, g, b = self._sq
            d = list(map(add, map(add, r[c & 31], g[(c >> 5) & 31]), b[(c >> 10) & 31]))
            i = self.near[c] = 1 + d.index(min(d))
        return i


def _counts(rows, x0=0, y0=0, x1=None, y1=None):
    counts = {}
    for row in rows[y0:y1]:
        for px in row[x0:x1]:
            if px[3] >= 128:
                c = _c15(px)
                counts[c] = counts.get(c, 0) + 1
    return counts


def _map(rows, which, dither):
    """Index rows: every opaque pixel against the palette which(x, y) gives (see quantize)."""
    if not dither:
        return [[which(x, y).index(_c15(px)) if px[3] >= 128 else 0 for x, px in enumerate(row)]
                for y, row in enumerate(rows)]
    w = max((len(r) for r in rows), default=0)
    out = []
    err = [[0, 0, 0] for _ in range(w + 2)]          # current row, offset 1
    for y, row in enumerate(rows):
        nxt = [[0, 0, 0] for _ in range(w + 2)]
        line = []
        for x, px in enumerate(row):
            if px[3] < 128:
                line.append(0)
                continue
            pal = which(x, y)
            e = err[x + 1]
            t = [min(255, max(0, px[k] + e[k])) for k in range(3)]
            q = tuple((v * 31 + 127) // 255 for v in t)
            i = pal.index(q[0] | (q[1] << 5) | (q[2] << 10))
            line.append(i)
            p = pal.pal8[i - 1]
            for k in range(3):
                d = t[k] - p[k]
                if d:
                    err[x + 2][k] += d * 7 // 16
                    nxt[x][k] += d * 3 // 16
                    nxt[x + 1][k] += d * 5 // 16
                    nxt[x + 2][k] += d // 16
        out.append(line)
        err = nxt
    return out


def quantize(rows, colours=COLOURS, dither=False):
    """(palette of colours + 1 halfwords, rows of indices): alpha < 128 -> index 0 (palette[0] = 0),
    the rest at most `colours` colours (median cut, nearest colour in 5 bit, lowest index on a
    tie). dither: Floyd-Steinberg in 8 bit over the opaque pixels, integer, rows left to right."""
    pal = _Pal(_counts(rows), colours)
    return pal.pal, _map(rows, lambda x, y: pal, dither)


def quantize_blocks(rows, block=BLOCK, margin=BLOCK_MARGIN, dither=False):
    """(palettes, rows of indices) with one 16-entry palette per block x block block, row by row
    from the top left (edge blocks smaller). A block's palette comes from its pixels plus `margin`
    pixels into its neighbours; each pixel takes the palette of its block. dither runs once over
    the whole image, the error crossing block borders."""
    h = len(rows)
    w = max((len(r) for r in rows), default=0)
    cols = -(-w // block)
    pals = []
    for by in range(-(-h // block)):
        for bx in range(cols):
            pals.append(_Pal(_counts(rows, max(0, bx * block - margin), max(0, by * block - margin),
                                     (bx + 1) * block + margin, (by + 1) * block + margin), COLOURS))
    idx = _map(rows, lambda x, y: pals[(y // block) * cols + x // block], dither)
    return [p.pal for p in pals], idx


@dataclass
class Prepared:
    name: str
    w: int
    h: int
    palette: list
    index: list
    bits: int = 4                # 4 (16 colours) or 8 (256 colours)
    palettes: list = None        # block palettes (block > 0), palette == palettes[0]
    block: int = 0               # BLOCK with block palettes, else 0


def _size_ok(s):
    return (isinstance(s, list) and len(s) == 2
            and all(not isinstance(v, bool) and isinstance(v, int) and 1 <= v <= MAX_SIDE for v in s))


def prepare(track_dir, images_json, errors):
    """Prepared images of track.json "images", sorted by name; problems go to errors."""
    if not images_json:
        return []
    if not isinstance(images_json, dict):
        errors.append(T("images muss eine Zuordnung Name → {file, size} sein."))
        return []
    out = []
    for name, im in sorted(images_json.items()):
        where = T("Bild %s") % name
        if not NAME_RE.match(name):
            errors.append(T("%s: %s") % (where, T("Name nur aus a-z, 0-9 und _ (1 bis 32 Zeichen).")))
            continue
        if not isinstance(im, dict) or not isinstance(im.get("file"), str) or not _size_ok(im.get("size")):
            errors.append(T("%s: %s") % (where, T("braucht file (Pfad zum PNG) und size [Breite, Höhe] bis %d.")
                    % MAX_SIDE))
            continue
        try:
            w, h, rows = png.read(os.path.join(track_dir, im["file"]))
        except (OSError, ValueError, png.PngError) as e:
            errors.append(T("%s: %s") % (where, T("%s nicht lesbar (%s).") % (im["file"], e)))
            continue
        side = im.get("seite", MAX_SIDE)
        if isinstance(side, bool) or side not in SIDES:
            errors.append(T("%s: %s") % (where, T("seite muss 64, 128 oder 256 sein.")))
            continue
        tw, th = target_size(w, h, side)
        if [tw, th] != im["size"]:
            errors.append(T("%s: %s") % (where, T("hat jetzt %d × %d, exportiert war %d × %d; neu exportieren.")
                          % (tw, th, im["size"][0], im["size"][1])))
            continue
        farben, raster = im.get("farben", 16), im.get("raster", False)
        if isinstance(farben, bool) or farben not in (16, 256):
            errors.append(T("%s: %s") % (where, T("farben muss 16 oder 256 sein.")))
            continue
        if not isinstance(raster, bool):
            errors.append(T("%s: %s") % (where, T("raster muss true oder false sein.")))
            continue
        bloecke = im.get("bloecke", False)
        if not isinstance(bloecke, bool):
            errors.append(T("%s: %s") % (where, T("bloecke muss true oder false sein.")))
            continue
        if bloecke and farben == 256:
            errors.append(T("%s: %s") % (where, T("bloecke geht nur mit 16 Farben.")))
            continue
        w, h, rows = shrink(w, h, rows, side)
        if bloecke:
            pals, idx = quantize_blocks(rows, dither=raster)
            out.append(Prepared(name, w, h, pals[0], idx, 4, pals, BLOCK))
            continue
        pal, idx = quantize(rows, COLOURS8 if farben == 256 else COLOURS, raster)
        out.append(Prepared(name, w, h, pal, idx, 8 if farben == 256 else 4))
    return out


PALETTES_PER_TILE = 64       # 16 halfwords each: 2 per row, 32 rows


@dataclass
class Slot:
    name: str
    w: int
    h: int
    page: int                # tpage bits 0-4
    clut: int
    u0: int
    v0: int
    mode: int = 0            # tpage bits 7-8: 0 = 4 bit, 1 = 8 bit
    cluts: tuple = ()        # block palettes: CLUT per block, row by row (clut == cluts[0])
    block: int = 0           # block size with block palettes, else 0


def _tid(x, y):
    return ((y // 32) << 8) | (x // 32)


def _cols(w, bits=4):
    """Tile columns of an image w pixels wide at 4 or 8 bit."""
    return ((w * bits + 15) // 16 + 31) // 32


def _tiles_of(x, y, w, h, bits=4):
    return [_tid(x + 32 * i, y + 32 * j) for j in range((h + 31) // 32) for i in range(_cols(w, bits))]


def _put(tiles, x, y, value):
    """Halfword (x, y) of VRAM into its tile block."""
    blk = tiles.setdefault(_tid(x, y), bytearray(vram.TILE))
    struct.pack_into("<H", blk, ((y % 32) * 32 + x % 32) * 2, value)


STRIP = 8                    # tiles side by side for 256-colour palettes, 32 palettes each


def _place(group, free, left):
    """[(p, x, y, span)] at the first free anchors (see layout); the image that found no room or None."""
    placed = []
    for p in group:
        cols = _cols(p.w, p.bits)
        for t in free:
            if t not in left:
                continue
            x, y = vram._tile_xy(t)
            span = _tiles_of(x, y, p.w, p.h, p.bits)
            if (x % 64) + 32 * cols > 16 * p.bits or x + 32 * cols > 1024 or (y % 256) + p.h > 256 \
                    or not all(q in left for q in span):
                continue
            left.difference_update(span)
            placed.append((p, x, y, span))
            break
        else:
            return placed, p
    return placed, None


def _plan(prepared, free, errors):
    """Where layout puts what: ([8-bit (p, x, y, span)], strips for their palettes, [4-bit (p, x, y, span)], tiles for
    theirs); without enough room one error and None."""
    left = set(free)
    key = lambda p: (-len(_tiles_of(0, 0, p.w, p.h, p.bits)), p.name)  # noqa: E731
    order8 = sorted((p for p in prepared if p.bits == 8), key=key)
    order = sorted((p for p in prepared if p.bits != 8), key=key)
    placed8, stuck8 = _place(order8, free, left)
    if stuck8 is not None:
        errors.append(T("Bild %s (256 Farben, %d × %d) findet keinen Platz; auf 16 Farben stellen oder kleiner "
                        "machen.") % (stuck8.name, stuck8.w, stuck8.h))
        return None
    strips = []
    for _ in range(-(-len(order8) // 32)):
        for t in free:
            if (t & 0xFF) + STRIP <= 32 and all(t + i in left for i in range(STRIP)):
                left.difference_update(t + i for i in range(STRIP))
                strips.append(t)
                break
        else:
            errors.append(T("Bilder: keine 8 freien Kacheln nebeneinander für die 256-Farben-Palette; Bilder auf "
                            "16 Farben stellen."))
            return None
    avail = len(left)
    rest = [t for t in free if t in left]
    npal = sum(len(p.palettes) if p.block else 1 for p in order)
    need = sum(len(_tiles_of(0, 0, p.w, p.h)) for p in order) + -(-npal // PALETTES_PER_TILE)
    placed, stuck = _place(order, rest, left)
    pal_tiles = [t for t in rest if t in left][:-(-npal // PALETTES_PER_TILE)]
    if stuck is not None and need <= avail:
        errors.append(T("Bild %s (%d × %d) findet keinen zusammenhängenden Platz: es braucht %d × %d Kacheln "
                        "in einer Texturseite, frei sind %d Kacheln, aber verstreut; kleiner machen (bis 128 "
                        "breit belegt nur eine Kachelspalte).")
                      % (stuck.name, stuck.w, stuck.h, (stuck.w + 127) // 128, (stuck.h + 31) // 32, avail))
        return None
    if len(placed) < len(order) or len(pal_tiles) * PALETTES_PER_TILE < npal:
        errors.append(T("Bilder: %d Kacheln fehlen (frei %d, gebraucht %d); kleinere oder weniger Bilder "
                        "verwenden.") % (max(1, need - avail), avail, need))
        return None
    return placed8, strips, placed, pal_tiles


def layout(prepared, free, errors):
    """({name: Slot}, {tile id: 2048 bytes}): 8-bit images by size (largest first, then name) at
    the first free anchor in `free` order whose tiles are all free and in one texture page, then
    their 256-colour palettes in strips of 8 free tiles in one tile row (32 palettes a strip);
    then the 4-bit images the same way and their palettes in the next free tile(s). Not enough
    room: one error and ({}, {})."""
    if not prepared:
        return {}, {}
    plan = _plan(prepared, free, errors)
    if plan is None:
        return {}, {}
    placed8, strips, placed, pal_tiles = plan
    tiles = {}
    slots = {}
    for k, (p, x, y, span) in enumerate(placed8):
        for q in span:
            tiles.setdefault(q, bytearray(vram.TILE))
        for py, row in enumerate(p.index):
            for hx in range((p.w + 1) // 2):
                v = row[2 * hx] | ((row[2 * hx + 1] << 8) if 2 * hx + 1 < p.w else 0)
                _put(tiles, x + hx, y + py, v)
        cx, cy = vram._tile_xy(strips[k // 32])
        cy += k % 32
        for i, c in enumerate(p.palette):
            _put(tiles, cx + i, cy, c)
        slots[p.name] = Slot(p.name, p.w, p.h, (x // 64) | ((y // 256) << 4), (cx // 16) | (cy << 6),
                             (x % 64) * 2, y % 256, 1)
    k = 0                                            # running palette number
    for p, x, y, span in placed:
        for q in span:
            tiles.setdefault(q, bytearray(vram.TILE))
        for py, row in enumerate(p.index):
            for hx in range((p.w + 3) // 4):
                v = 0
                for n in range(4):
                    if hx * 4 + n < p.w:
                        v |= row[hx * 4 + n] << (4 * n)
                _put(tiles, x + hx, y + py, v)
        cluts = []
        for pal in (p.palettes if p.block else [p.palette]):
            tx, ty = vram._tile_xy(pal_tiles[k // PALETTES_PER_TILE])
            cx, cy = tx + 16 * (k % 2), ty + (k % PALETTES_PER_TILE) // 2
            for i, c in enumerate(pal):
                _put(tiles, cx + i, cy, c)
            cluts.append((cx // 16) | (cy << 6))
            k += 1
        slots[p.name] = Slot(p.name, p.w, p.h, (x // 64) | ((y // 256) << 4), cluts[0],
                             (x % 64) * 4, y % 256, 0, tuple(cluts) if p.block else (), p.block)
    return slots, {t: bytes(b) for t, b in sorted(tiles.items())}


def room(container, entries, used, spare=()):
    """(tiles that are taken, tiles that are still free, [message]) with the images named in used, by the rules of layout
    but without looking at a picture. Entries that prepare refuses do not count here. spare: see
    spare_tiles."""
    free, errors, prepared = free_tiles(container) + list(spare), [], []
    for name in sorted(used):
        im = entries.get(name)
        if not isinstance(im, dict) or not _size_ok(im.get("size")):
            continue
        w, h = im["size"]
        block = BLOCK if im.get("bloecke") is True else 0
        prepared.append(Prepared(name, w, h, None, None, 8 if im.get("farben") == 256 else 4,
                                 [None] * (-(-w // BLOCK) * -(-h // BLOCK)) if block else None, block))
    plan = _plan(prepared, free, errors) if prepared else ([], [], [], [])
    if plan is None:
        return len(free), 0, errors
    placed8, strips, placed, pal_tiles = plan
    taken = sum(len(q[3]) for q in placed8 + placed) + STRIP * len(strips) + len(pal_tiles)
    return taken, len(free) - taken, errors


def poly_template(geo, quad_only=False):
    """First opaque textured kind-12 polygon, else (unless quad_only) the first kind-8 one."""
    tri = None
    for pl in geo.lists():
        for kind, polys in pl.groups:
            if kind not in (8, 12):
                continue
            for p in polys:
                if visual._semi(p):
                    continue
                if kind == 12:
                    return p
                if tri is None:
                    tri = p
    return None if quad_only else tri


def retarget(p, slot):
    """Copy of the template showing the image: page and colour mode in tpage, the image's CLUT,
    colour 128 (texture as drawn)."""
    q = gt.Poly(p.kind, bytes(p.raw))
    o = q._tex()
    struct.pack_into("<H", q.raw, o + 2, slot.clut)
    struct.pack_into("<H", q.raw, o + 6, (q.tpage & ~0x019F & 0xFFFF) | slot.page | (slot.mode << 7))
    c = 8 * q.nv + 8
    q.raw[c:c + 3] = bytes((128, 128, 128))
    return q


def wall_template(geo, slot, height=None):
    """visual.Template for obstacle walls and caps: pieces COLOR_TILE wide and the wall height
    split into equal parts of at most COLOR_TILE (height None: COLOR_TILE), each showing the whole
    image, its lower edge at the bottom. None without an opaque textured quad."""
    p = poly_template(geo, quad_only=True)
    if p is None:
        return None
    q = retarget(p, slot)
    u1, v1 = slot.u0 + slot.w - 1, slot.v0 + slot.h - 1
    uv = {(0, 0): (slot.u0, v1), (1, 0): (u1, v1), (0, 1): (slot.u0, slot.v0), (1, 1): (u1, slot.v0)}
    tw, th = visual.COLOR_TILE
    if height is not None:
        n = -(-height // th)
        th = -(-height // n)
    return visual.Template(STYLE + slot.name, q.kind, bytes(q.raw), (tw, th), uv)


def install(container, tiles):
    """Puts the new tiles into the VRAM part of every entry (same tiles in each): in place of those that are there
    (spare_tiles), else behind them."""
    if not tiles:
        return
    per = vram._entry_tiles(container)
    there = set().union(*per)
    ids = sorted(t for t in tiles if t not in there)
    extra = b"".join(tiles[t] for t in ids)
    blocks = []
    for own, (v, s, d) in zip(per, container["blocks"]):
        parts = [tiles.get(t, v[k * vram.TILE:(k + 1) * vram.TILE]) for k, t in enumerate(own)]
        blocks.append((b"".join(parts) + v[len(own) * vram.TILE:] + extra, s, d))
    container["blocks"] = blocks
    container["tiles"] = [t for own in per for t in list(own) + ids]
