"""Minimal PNG reader/writer (8-bit RGB/RGBA, not interlaced). Standard library only."""
import struct
import zlib

SIG = b"\x89PNG\r\n\x1a\n"


class PngError(Exception):
    pass


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def read(path):
    """(width, height, rows of (r, g, b, a)); PngError for a broken file."""
    with open(path, "rb") as fh:
        data = fh.read()
    try:
        return _decode(path, data)
    except (zlib.error, struct.error) as e:
        raise PngError("%s: broken PNG data (%s)" % (path, e))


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
    rows, prev = [], bytearray(stride)
    for y in range(h):
        ft = raw[y * (stride + 1)]
        cur = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = cur[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if ft == 1:
                cur[i] = (cur[i] + a) & 255
            elif ft == 2:
                cur[i] = (cur[i] + b) & 255
            elif ft == 3:
                cur[i] = (cur[i] + (a + b) // 2) & 255
            elif ft == 4:
                cur[i] = (cur[i] + _paeth(a, b, c)) & 255
            elif ft != 0:
                raise PngError("%s: unknown filter %d in row %d" % (path, ft, y))
        rows.append([tuple(cur[x * bpp:x * bpp + bpp]) + ((255,) if bpp == 3 else ())
                     for x in range(w)])
        prev = cur
    return w, h, rows


def write(path, w, h, rows):
    """RGBA, filter 0, fixed compression: same pixels -> same bytes."""
    raw = b"".join(b"\x00" + bytes(c for px in row for c in px) for row in rows)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(path, "wb") as fh:
        fh.write(SIG + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                 + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
