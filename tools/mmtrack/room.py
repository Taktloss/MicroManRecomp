"""The room round a new track: a floor and four walls with pictures, as the game has them on its own circuits (chunk 10).

Every face is a grid of nodes. A node has the colour of its corner and the picture of the cell that begins there; the last
ones of a row and of a column begin none. Format: NOTES.md, "Chunk 10"."""
import dataclasses
import struct

from . import images

CELL = 512                  # of floor and walls. The game leaves out cells whose middle is not in the picture: larger ones leave black holes
TILE, WALL = 2, 4           # so many cells each way has a picture on the floor and on a wall
MARGIN = 2600               # from the outermost points of the road to the walls
UNDER = 60                  # the floor under the lowest point of the road
MOST = 40                   # cells of a face one way, more make another face; the game has up to 48
SHOWN, NONE = 0x3C, 0
UNIT, PAD = 4096, 0x96
KIND = 17


def _node(slot):
    if slot is None:
        return struct.pack("<4B2BH2BH", 128, 128, 128, NONE, 0, 0, 0, 0, 0, 0)
    return struct.pack("<4B2BH2BH", 128, 128, 128, SHOWN, slot.u0, slot.v0, slot.clut, slot.w - 1, slot.h - 1, slot.page | slot.mode << 7)


def _part(slot, i, j, parts):
    """The piece of a picture that goes over parts cells each way."""
    i, j = i % parts, j % parts
    w, h = slot.w // parts, slot.h // parts
    return dataclasses.replace(slot, u0=slot.u0 + i * w, v0=slot.v0 + j * h, w=w, h=h)


def face(origin, right, down, n, m, picture):
    """One grid of n by m cells. right, down: the steps from cell to cell, each along one axis. picture(i, j): images.Slot."""
    corner = lambda i, j: [o + i * a + j * b for o, a, b in zip(origin, right, down)]
    unit = lambda v: [(c > 0) - (c < 0) for c in v]
    r, d = unit(right), unit(down)
    out = [r[1] * d[2] - r[2] * d[1], r[2] * d[0] - r[0] * d[2], r[0] * d[1] - r[1] * d[0]]
    step = max(map(abs, right))
    data = struct.pack("<3i", 0, 0, step)
    for i, j in (0, 0), (n, 0), (0, m), (n, m):
        data += struct.pack("<4h", *corner(i, j), 0)
    data += struct.pack("<3iI", *origin, KIND)
    data += struct.pack("<10h", *(UNIT * c for row in (r, d, out) for c in row), PAD)
    data += struct.pack("<3i", *(-sum(a * b for a, b in zip(row, origin)) for row in (r, d, out)))
    data += struct.pack("<3iI3iI4x", *right, n + 1, *down, m + 1)
    for j in range(m + 1):
        for i in range(n + 1):
            data += _node(picture(i, j) if i < n and j < m else None)
    return struct.pack("<I", len(data)) + data[4:]


def build(points, raum, slots):
    """(payload, count) of chunk 10. points: of the road, z grows downwards. raum: {"boden": style, "wand": [[style, ...] of
    a row from the top down, in turn], "rand", "tiefe", "flecken": [[x0, y0, x1, y1, style], ...]}."""
    slot = lambda style: slots[style[len(images.STYLE):]]
    margin, low = raum.get("rand", MARGIN), max(p[2] for p in points) + raum.get("tiefe", UNDER)
    x0, y0 = (min(p[k] for p in points) - margin for k in (0, 1))
    n, m = (-(-(max(p[k] for p in points) + margin - o) // (WALL * CELL)) * WALL for k, o in ((0, x0), (1, y0)))
    x1, y1, patches, rows, out = x0 + n * CELL, y0 + m * CELL, raum.get("flecken", ()), raum.get("wand", []), []

    def ground(i, j):
        x, y = (o + (k // TILE + .5) * TILE * CELL for o, k in ((x0, i), (y0, j)))
        return _part(slot(next((s for a, b, c, d, s in reversed(patches) if a <= x < c and b <= y < d), raum["boden"])), i, j, TILE)

    def grid(origin, right, down, n, m, picture):
        for j in range(0, m, MOST):
            for i in range(0, n, MOST):
                at = [o + i * a + j * b for o, a, b in zip(origin, right, down)]
                out.append(face(at, right, down, min(MOST, n - i), min(MOST, m - j), lambda k, l: picture(i + k, j + l)))
    grid((x0, y0, low), (CELL, 0, 0), (0, CELL, 0), n, m, ground)
    high = len(rows) * WALL
    for x, y, right, count, shift in ((x0, y0, (CELL, 0, 0), n, 0), (x1, y0, (0, CELL, 0), m, 1), (x1, y1, (-CELL, 0, 0), n, 2),
                                      (x0, y1, (0, -CELL, 0), m, 3)):
        if rows:
            wall = lambda i, j: _part(slot(rows[j // WALL][(i // WALL + shift) % len(rows[j // WALL])]), i, j, WALL)
            grid((x, y, low - high * CELL), right, (0, 0, CELL), count, high, wall)
    return b"".join(out), len(out)


def styles(strasse):
    """The styles that the room of a road names."""
    raum = strasse.get("raum") if isinstance(strasse, dict) else None
    return [] if not raum else [raum["boden"], *(s for row in raum.get("wand", []) for s in row), *(f[4] for f in raum.get("flecken", ()))]
