"""The small pictures of the track selection: 128 x 64 pixels, packed like one frame of a PS1 video.

A picture is a list of 64 rows of 128 (r, g, b). Packed: {u16 half the number of MDEC codes, rounded up to 32; u16 0x3800;
u16 q; u16 3}, then little-endian u16 with the highest bit first. 32 macroblocks of 16 x 16, column by column, each
with six blocks of 8 x 8: Cr, Cb, then four of brightness. The first number of a block is stored as the difference to
the block before of the same kind, the others as (zeros before it, value) with the codes of MPEG-1. All 41 pictures of
the disc unpack with this without a bit left over (2026-12-27)."""
import math
import struct

SIZE = (128, 64)
MAGIC, VERSION, COARSEST = 0x3800, 3, 63
END = "1" * 10              # of the picture, in the place of a first number
BLOCK_END, ESCAPE = "10", "000001"


class MdecError(Exception):
    pass


def _codes():
    out = {"11": (0, 1), "011": (1, 1)}
    for start, bits, runs in (
            ("010", 1, [(0, 2), (2, 1)]),
            ("001", 2, [None, (0, 3), (4, 1), (3, 1)]),
            ("0001", 2, [(7, 1), (6, 1), (1, 2), (5, 1)]),
            ("00001", 2, [(2, 2), (9, 1), (0, 4), (8, 1)]),
            ("00100", 3, [(13, 1), (0, 6), (12, 1), (11, 1), (3, 2), (1, 3), (0, 5), (10, 1)]),
            ("0000001", 3, [(16, 1), (5, 2), (0, 7), (2, 3), (1, 4), (15, 1), (14, 1), (4, 2)]),
            ("00000001", 4, [(0, 11), (8, 2), (4, 3), (0, 10), (2, 4), (7, 2), (21, 1), (20, 1), (0, 9), (19, 1),
                             (18, 1), (1, 5), (3, 3), (0, 8), (6, 2), (17, 1)]),
            ("000000001", 4, [(10, 2), (9, 2), (5, 3), (3, 4), (2, 5), (1, 7), (1, 6), (0, 15), (0, 14), (0, 13),
                              (0, 12), (26, 1), (25, 1), (24, 1), (23, 1), (22, 1)]),
            ("0000000001", 4, [(0, 31 - i) for i in range(16)]),
            ("00000000001", 4, [(0, 40 - i) for i in range(9)] + [(1, 14 - i) for i in range(7)]),
            ("000000000001", 4, [(1, 18), (1, 17), (1, 16), (1, 15), (6, 3), (16, 2), (15, 2), (14, 2), (13, 2),
                                 (12, 2), (11, 2), (31, 1), (30, 1), (29, 1), (28, 1), (27, 1)])):
        out.update({start + format(i, "0%db" % bits): r for i, r in enumerate(runs) if r})
    return out


_AC = _codes()
_AC_OF = {v: k for k, v in _AC.items()}
_DC = ({"00": 0, "01": 1, "10": 2, "110": 3, "1110": 4, "11110": 5, "111110": 6, "1111110": 7, "11111110": 8},
       {"00": 1, "01": 2, "100": 0, "101": 3, "110": 4, "1110": 5, "11110": 6, "111110": 7, "1111110": 8})
_DC_OF = tuple({v: k for k, v in t.items()} for t in _DC)
_QUANT = (2, 16, 19, 22, 26, 27, 29, 34, 16, 16, 22, 24, 27, 29, 34, 37, 19, 22, 26, 27, 29, 34, 34, 38,
          22, 22, 26, 27, 29, 34, 37, 40, 22, 26, 27, 29, 32, 35, 40, 48, 26, 27, 29, 32, 35, 40, 48, 58,
          26, 27, 29, 34, 38, 46, 56, 69, 27, 29, 35, 38, 46, 56, 69, 83)
_ZIGZAG = sorted(range(64), key=lambda i: (i // 8 + i % 8, i // 8 if (i // 8 + i % 8) % 2 else i % 8))
_COS = [[(math.sqrt(1 / 8) if u == 0 else .5) * math.cos((2 * x + 1) * u * math.pi / 16) for x in range(8)]
        for u in range(8)]
_COS_T = [list(c) for c in zip(*_COS)]


def _times(a, b):
    columns = list(zip(*b))
    return [[sum(map(float.__mul__, row, c)) for c in columns] for row in a]


def _spots():
    """(x, y) of every macroblock in the order of the file."""
    return [(x, y) for x in range(0, SIZE[0], 16) for y in range(0, SIZE[1], 16)]


# ---- unpacking

class _Bits:
    def __init__(self, data):
        self.text = "".join(format(v, "016b") for v in struct.unpack_from("<%dH" % (len(data) // 2), data))
        self.at = 0

    def take(self, n):
        got = self.text[self.at:self.at + n]
        if len(got) < n:
            raise MdecError("the picture ends too early")
        self.at += n
        return got

    def code(self, table):
        for n in range(2, 17):
            got = self.text[self.at:self.at + n]
            if got in table:
                self.at += n
                return table[got]
        raise MdecError("unknown code in the picture")


def _block(bits, kind, before, q):
    n = bits.code(_DC[kind > 1])
    v = int(bits.take(n), 2) if n else 0
    before[kind] += 4 * (v if not n or v >> (n - 1) else v - (1 << n) + 1)
    f, k = [0.0] * 64, 0
    f[0] = before[kind] * 2.0
    while not bits.text.startswith(BLOCK_END, bits.at):
        if bits.text.startswith(ESCAPE, bits.at):
            bits.take(len(ESCAPE))
            run, level = int(bits.take(6), 2), int(bits.take(10), 2)
            level -= 1024 * (level > 511)
        else:
            run, level = bits.code(_AC)
            level = -level if bits.take(1) == "1" else level
        k += run + 1
        if k > 63:
            raise MdecError("a block of the picture is too long")
        z = _ZIGZAG[k]
        f[z] = level * _QUANT[z] * q / 8
    bits.take(len(BLOCK_END))
    return _times(_times(_COS_T, [f[i:i + 8] for i in range(0, 64, 8)]), _COS)


def decode(data):
    if len(data) < 8:
        raise MdecError("not a picture")
    _, magic, q, version = struct.unpack_from("<4H", data)
    if magic != MAGIC or version != VERSION:
        raise MdecError("not a picture")
    bits, before = _Bits(data[8:]), [0, 0, 0]
    rows = [[None] * SIZE[0] for _ in range(SIZE[1])]
    for x0, y0 in _spots():
        cr, cb, *light = [_block(bits, min(i, 2), before, q) for i in range(6)]
        for y in range(16):
            for x in range(16):
                v = light[y // 8 * 2 + x // 8][y % 8][x % 8] + 128
                r, b = cr[y // 2][x // 2], cb[y // 2][x // 2]
                rows[y0 + y][x0 + x] = tuple(min(255, max(0, round(c))) for c in (
                    v + 1.402 * r, v - .3437 * b - .7143 * r, v + 1.772 * b))
    if bits.take(len(END)) != END:
        raise MdecError("the picture does not end where it should")
    return rows


# ---- packing

def _frequencies(rows):
    """The 64 numbers of every block, in the order of the file."""
    out = []
    light = [[.299 * r + .587 * g + .114 * b for r, g, b in row] for row in rows]
    red = [[(p[0] - v) / 1.402 for p, v in zip(row, li)] for row, li in zip(rows, light)]
    blue = [[(p[2] - v) / 1.772 for p, v in zip(row, li)] for row, li in zip(rows, light)]
    for x0, y0 in _spots():
        blocks = [[[(c[y][x] + c[y][x + 1] + c[y + 1][x] + c[y + 1][x + 1]) / 4 for x in range(x0, x0 + 16, 2)]
                   for y in range(y0, y0 + 16, 2)] for c in (red, blue)]
        blocks += [[[light[y][x] - 128.0 for x in range(x0 + dx, x0 + dx + 8)] for y in range(y0 + dy, y0 + dy + 8)]
                   for dy in (0, 8) for dx in (0, 8)]
        out += [sum(_times(_times(_COS, b), _COS_T), []) for b in blocks]
    return out


def _packed(blocks, q):
    out, before, codes = [], [0, 0, 0], 0
    for i, f in enumerate(blocks):
        kind = min(i % 6, 2)
        v = max(-255, min(255, round((f[0] / 2 - before[kind]) / 4)))
        before[kind] += 4 * v
        n = abs(v).bit_length()
        out.append(_DC_OF[kind > 1][n] + (format(v if v > 0 else v + (1 << n) - 1, "0%db" % n) if n else ""))
        run, codes = 0, codes + 2                   # the first number and the end of the block
        for z in _ZIGZAG[1:]:
            level = max(-511, min(511, round(f[z] * 8 / _QUANT[z] / q)))
            if not level:
                run += 1
                continue
            known = _AC_OF.get((run, abs(level)))
            out.append(known + "01"[level < 0] if known else ESCAPE + format(run, "06b") + format(level & 1023, "010b"))
            run, codes = 0, codes + 1
        out.append(BLOCK_END)
    text = "".join(out) + END
    text += "0" * (-len(text) % 16)
    return struct.pack("<4H", ((codes + 1) // 2 + 31) // 32 * 32, MAGIC, q, VERSION) + b"".join(
        struct.pack("<H", int(text[i:i + 16], 2)) for i in range(0, len(text), 16))


def encode(rows, room):
    """The picture in exactly room bytes, as fine as it fits; MdecError where it does not fit at all."""
    blocks = _frequencies(rows)
    for q in range(1, COARSEST + 1):
        data = _packed(blocks, q)
        if len(data) <= room:
            return data + b"\0" * (room - len(data))
    raise MdecError("the picture does not fit into %d bytes" % room)
