"""The own pictures of a track in their full size, as files for the HD textures of the game (psxrecomp, hd_textures).

The game knows a picture by what it uploads: a tile of 32 x 32 halfwords and the palette it is drawn with. Both are known
when a track is built, so nobody has to collect them in the game first. Only pictures that the user put into the folder
get in here, never one of the disc."""
import hashlib
import os
import tempfile
import zlib

from . import images, png, xxh3

FACTORS = 8, 4, 2                       # how much larger than in the game
KEPT = 64                               # pictures in the folder of large()


def factor(w, h, side=images.MAX_SIDE):
    """The largest that the picture has enough pixels for; 0 for one that is hardly larger than in the game."""
    w2, h2 = images.target_size(w, h, side)
    return next((f for f in FACTORS if max(w, h) >= f * max(w2, h2)), 0)            # the shorter one is rounded


def _name(kind, tile, palette, x, y, w, h):
    return "texupload-P%d-%016X-%016X-32x32-%d-%d-%dx%d-P0-%d.png" % (kind, tile, palette, x, y, w, h, 2 ** kind - 1)


def names(tiles, slot):
    """[(file name, (x, y, w, h) in the picture as the game has it)]: one for every tile and palette of it. w may reach
    beyond the picture, up to a whole halfword."""
    bits = 8 if slot.mode else 4
    per, wide = 16 // bits, 32 * 16 // bits                                 # pixels in a halfword, in a tile
    left, top = slot.page % 16 * 64 + slot.u0 // per, (slot.page >> 4) * 256 + slot.v0

    def palette(clut):
        x, y, out = clut % 64 * 16, clut >> 6, b""
        for i in range(x, x + 2 ** bits, 16):
            at = (y % 32 * 32 + i % 32) * 2
            out += tiles[y // 32 << 8 | i // 32][at:at + 32]
        return xxh3.hash64(out)

    block = slot.block or 256
    across = (slot.w + block - 1) // block
    palettes = [palette(c) for c in slot.cluts or (slot.clut,)]
    out = []
    for ty in range(0, slot.h, 32):
        for tx in range(0, slot.w, wide):
            tile = xxh3.hash64(tiles[(top + ty) // 32 << 8 | (left + tx // per) // 32])
            for x in range(tx, min(tx + wide, slot.w), block):              # a block is as high as two tiles
                w = min(block, tx + wide - x, -(-(slot.w - x) // per) * per)
                h = min(32, slot.h - ty)
                out.append((_name(bits, tile, palettes[ty // block * across + x // block], x - tx, 0, w, h), (x, ty, w, h)))
    return out


def _weights(n, m):
    """For m pixels out of n: lists of the first, second ... one that each is made of, and how much each counts."""
    taps = []
    for i in range(m):
        a, b = i * n / m, (i + 1) * n / m
        taps.append([(k, min(b, k + 1) - max(a, k)) for k in range(int(a), min(n, int(b) + 1)) if min(b, k + 1) - max(a, k) > 1e-9])
    most = max(map(len, taps))
    taps = [t + [(t[0][0], 0.0)] * (most - len(t)) for t in taps]
    return [([t[i][0] for t in taps], [t[i][1] * m / n for t in taps]) for i in range(most)]


def _smaller(planes, w, h, w2, h2):
    """Rows of numbers, made smaller by area."""
    across, down = _weights(w, w2), _weights(h, h2)
    flat = []
    for row in planes:
        total = None
        for places, shares in across:
            part = [row[k] * s for k, s in zip(places, shares)]
            total = part if total is None else [a + b for a, b in zip(total, part)]
        flat.append(total)
    out = []
    for i in range(h2):
        total = None
        for places, shares in down:
            s = shares[i]
            if s:
                row = flat[places[i]]
                total = [v * s for v in row] if total is None else [a + v * s for a, v in zip(total, row)]
        out.append(total)
    return out


def _scaled(path, w2, h2):
    w, h, bpp, rows = png.raw(path)
    seen = [bytes(255 if a >= 128 else 0 for a in row[3::4]) if bpp == 4 else b"\xff" * w for row in rows]
    out = bytearray(w2 * h2 * 4)
    if (w, h) == (w2, h2):
        for c in range(3):
            out[c::4] = b"".join(row[c::bpp] for row in rows)
        out[3::4] = b"".join(seen)
        return bytes(out)
    whole = all(row.count(255) == w for row in seen)
    share = None if whole else _smaller([[a // 255 for a in row] for row in seen], w, h, w2, h2)
    for c in range(3):
        plane = [row[c::bpp] for row in rows]
        if whole:
            got = _smaller(plane, w, h, w2, h2)
            out[c::4] = b"".join(bytes(int(v + .5) for v in row) for row in got)
        else:                                               # what cannot be seen gives no colour
            got = _smaller([[v if a else 0 for v, a in zip(*r)] for r in zip(plane, seen)], w, h, w2, h2)
            out[c::4] = b"".join(bytes(min(255, int(v / s + .5)) if s > 1e-6 else 0 for v, s in zip(*r)) for r in zip(got, share))
    out[3::4] = b"\xff" * (w2 * h2) if whole else b"".join(bytes(255 if s > .5 - 1e-6 else 0 for s in row) for row in share)
    return bytes(out)


def large(path, w2, h2):
    """The picture as w2 x h2 RGBA bytes. It takes seconds, so it is kept beside the settings of the editor."""
    from . import store                                     # it needs project, which needs trackdir
    with open(path, "rb") as fh:
        name = "%s-%dx%d" % (hashlib.sha256(fh.read()).hexdigest(), w2, h2)
    folder = os.path.join(store.config_dir(), "hd")
    kept = os.path.join(folder, name)
    try:
        with open(kept, "rb") as fh:
            got = zlib.decompress(fh.read())
        if len(got) == w2 * h2 * 4:
            os.utime(kept)
            return got
    except (OSError, zlib.error):
        pass
    got = _scaled(path, w2, h2)
    try:
        os.makedirs(folder, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=folder, prefix=".neu-", delete=False) as fh:
            fh.write(zlib.compress(got, 1))
        os.replace(fh.name, kept)
        there = sorted((e for e in os.scandir(folder) if not e.name.startswith(".")), key=lambda e: e.stat().st_mtime)
        for e in there[:-KEPT]:
            os.unlink(e.path)
    except OSError:
        pass                                                # it is only slower without
    return got


def write(folder, j, tiles, slots, out):
    """The pictures of the track in folder that are large enough, as files in out; how many files."""
    done = set()
    for name, slot in sorted(slots.items()):
        entry = j["images"][name]
        path = os.path.join(folder, entry["file"])
        f = factor(*png.size(path), entry.get("seite", images.MAX_SIDE))
        if not f:
            continue
        w, h = slot.w * f, slot.h * f
        pixels = large(path, w, h)
        for file, (x, y, bw, bh) in names(tiles, slot):
            if file in done:
                continue
            os.makedirs(out, exist_ok=True)
            done.add(file)
            here = min(bw, slot.w - x) * f * 4
            rows = [pixels[(row * w + x * f) * 4:][:here].ljust(bw * f * 4, b"\0") for row in range(y * f, (y + bh) * f)]
            png.write_raw(os.path.join(out, file), bw * f, bh * f, rows)
    return len(done)
