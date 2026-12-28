"""Minimal PNG reader/writer (8-bit RGB/RGBA, not interlaced). Standard library only."""
import struct
import zlib

SIG = b"\x89PNG\r\n\x1a\n"


class PngError(Exception):
    pass


def _open(path, decode):
    with open(path, "rb") as fh:
        data = fh.read()
    try:
        return decode(path, data)
    except (zlib.error, struct.error) as e:
        raise PngError("%s: broken PNG data (%s)" % (path, e))


def read(path):
    """(width, height, rows of (r, g, b, a)); PngError for a broken file."""
    w, h, bpp, rows = raw(path)
    if bpp == 3:
        return w, h, [[(*p, 255) for p in zip(*[iter(row)] * 3)] for row in rows]
    return w, h, [list(zip(*[iter(row)] * 4)) for row in rows]


def raw(path):
    """(width, height, bytes per pixel: 3 or 4, rows of bytes)."""
    return _open(path, _decode)


def size(path):
    """(width, height) by the head of the file alone."""
    with open(path, "rb") as fh:
        head = fh.read(24)
    if head[:8] != SIG or len(head) < 24:
        raise PngError("%s: not a PNG file" % path)
    return struct.unpack_from(">II", head, 16)


def _decode(path, data):
    if data[:8] != SIG:
        raise PngError("%s: not a PNG file" % path)
    q, idat, head = 8, [], None
    while q + 8 <= len(data):
        n, t = struct.unpack_from(">I4s", data, q)
        body = data[q + 8:q + 8 + n]
        if t == b"IHDR":
            head = struct.unpack(">IIBBBBB", body[:13])
        elif t == b"IDAT":
            idat.append(body)
        elif t == b"IEND":
            break
        q += 12 + n
    if not head:
        raise PngError("%s: no IHDR" % path)
    w, h, depth, ctype, _, _, interlace = head
    if depth != 8 or ctype not in (2, 6) or interlace:
        raise PngError("%s: only 8-bit RGB/RGBA, non-interlaced PNGs are supported "
                       "(depth %d, colour type %d, interlace %d)" % (path, depth, ctype, interlace))
    if not (1 <= w <= 0x7FFFFFFF and 1 <= h <= 0x7FFFFFFF):
        raise PngError("%s: image size %d x %d is not allowed" % (path, w, h))
    bpp = 3 if ctype == 2 else 4
    raw = zlib.decompress(b"".join(idat))
    stride = w * bpp
    if len(raw) != h * (stride + 1):
        raise PngError("%s: image data has the wrong size" % path)
    rows, prev = [], bytes(stride)
    for y in range(h):
        at = y * (stride + 1)
        prev = _row(raw[at], raw[at + 1:at + 1 + stride], prev, bpp)
        if prev is None:
            raise PngError("%s: unknown filter %d in row %d" % (path, raw[at], y))
        rows.append(prev)
    return w, h, bpp, rows


def _row(kind, cur, prev, bpp):
    """The bytes of a row without its filter; None for one that does not exist."""
    if kind == 0:
        return cur
    if kind == 2:
        return bytes([(a + b) & 255 for a, b in zip(cur, prev)])
    out = bytearray(len(cur))
    for n in range(bpp):                    # every channel for itself
        a = c = 0
        got = []
        if kind == 1:
            for v in cur[n::bpp]:
                a = (a + v) & 255
                got.append(a)
        elif kind == 3:
            for v, b in zip(cur[n::bpp], prev[n::bpp]):
                a = (v + (a + b >> 1)) & 255
                got.append(a)
        elif kind == 4:
            for v, b in zip(cur[n::bpp], prev[n::bpp]):
                pa, pb = b - c, a - c       # the Paeth filter, spelled out: this is where the time goes
                pc = pa + pb
                if pa < 0:
                    pa = -pa
                if pb < 0:
                    pb = -pb
                if pc < 0:
                    pc = -pc
                a = (v + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
                c = b
                got.append(a)
        else:
            return None
        out[n::bpp] = bytes(got)
    return bytes(out)


def write(path, w, h, rows):
    """RGBA, filter 0, fixed compression: same pixels -> same bytes."""
    write_raw(path, w, h, [bytes(c for px in row for c in px) for row in rows], 9)


def write_raw(path, w, h, rows, level=6):
    """The same with rows of bytes."""
    raw = b"".join(b"\x00" + row for row in rows)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(path, "wb") as fh:
        fh.write(SIG + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                 + chunk(b"IDAT", zlib.compress(raw, level)) + chunk(b"IEND", b""))
