"""The room round a new track: a floor and four walls with pictures, as the game has them on its own circuits (chunk 10).

Every face is a grid of nodes. A node has the colour of its corner and the picture of the cell that begins there; the last
ones of a row and of a column begin none. Format: NOTES.md, "Chunk 10"."""
import dataclasses
import math
import struct
from typing import Callable, NamedTuple

from . import images
from .sprache import T

CELL = 512                  # of floor and walls. The game leaves out cells whose middle is not in the picture: larger ones leave black holes
TILE, WALL = 2, 4           # so many cells each way has a picture on the floor and on a wall
MARGIN = 2600               # from the outermost points of the road to the walls
UNDER = 60                  # the floor under the lowest point of the road
MOST = 40                   # cells of a face one way, more make another face; the game has up to 48
SHOWN, NONE = 0x3C, 0
UNIT, PAD = 4096, 0x96
KIND = 17
ROWS, IN_ROW = 2, 12        # of pictures on the walls, at most
NEAR_FAR, DEPTH = (800, 6000), (0, 3000)    # what "rand" and "tiefe" may be

NO_ROOM = T("Raum: Er muss ein Objekt mit boden und wand sein (%r).")
NO_PICTURE = T("Raum: %s: Es muss ein eigenes Bild sein (%r).")
GONE = T("Raum: %s: Bild %s gibt es nicht.")
BLOCKS = T("Raum: %s: Bild %s hat Block-Paletten, das geht hier nicht.")
UNEVEN = T("Raum: %s: Breite und Höhe von Bild %s müssen durch %d teilbar sein.")
NO_WALLS = T("Raum: wand braucht 1 bis %d Reihen mit je 1 bis %d Bildern.")
NO_NUMBER = T("Raum: %s muss eine ganze Zahl von %d bis %d sein (%r).")
NO_PATCHES = T("Raum: flecken muss eine Liste aus x0, y0, x1, y1 und Bild sein.")
TOO_LARGE = T("Der Raum wird zu groß für das Spiel. Die Strecke kleiner machen oder die Wände näher heranholen.")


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


class Grid(NamedTuple):
    """n by m cells from origin on; cell(i, j) -> (style, i, j, parts): that piece of the picture, which is parts by parts."""
    origin: tuple
    right: tuple
    down: tuple
    n: int
    m: int
    cell: Callable


def _size(points, raum):
    """(x0, y0, z of the floor, cells along x, along y)."""
    margin, low = raum.get("rand", MARGIN), max(p[2] for p in points) + raum.get("tiefe", UNDER)
    x0, y0 = (min(p[k] for p in points) - margin for k in (0, 1))
    n, m = (-(-(max(p[k] for p in points) + margin - o) // (WALL * CELL)) * WALL for k, o in ((0, x0), (1, y0)))
    return x0, y0, low, n, m


def bounds(points, raum):
    """(x0, y0, x1, y1) of the walls."""
    x0, y0, _, n, m = _size(points, raum)
    return x0, y0, x0 + n * CELL, y0 + m * CELL


def grids(points, raum):
    """[Grid] of the floor and then of the walls. points: of the road, z grows downwards. raum: the field of "strasse",
    {"boden": style, "wand": [[style, ...] of a row from the top down, in turn], "rand", "tiefe", "flecken": [[x0, y0, x1, y1,
    style], ...]}, one that check finds nothing in."""
    x0, y0, low, n, m = _size(points, raum)
    x1, y1, patches, rows, out = x0 + n * CELL, y0 + m * CELL, raum.get("flecken", ()), raum.get("wand", []), []

    def ground(i, j):
        x, y = (o + (k // TILE + .5) * TILE * CELL for o, k in ((x0, i), (y0, j)))
        return next((s for a, b, c, d, s in reversed(patches) if a <= x < c and b <= y < d), raum["boden"]), i % TILE, j % TILE, TILE

    def grid(origin, right, down, n, m, cell):
        for j in range(0, m, MOST):
            for i in range(0, n, MOST):
                at = tuple(o + i * a + j * b for o, a, b in zip(origin, right, down))
                out.append(Grid(at, right, down, min(MOST, n - i), min(MOST, m - j), lambda k, l, i=i, j=j: cell(i + k, j + l)))
    grid((x0, y0, low), (CELL, 0, 0), (0, CELL, 0), n, m, ground)
    high = len(rows) * WALL
    for x, y, right, count, shift in ((x0, y0, (CELL, 0, 0), n, 0), (x1, y0, (0, CELL, 0), m, 1), (x1, y1, (-CELL, 0, 0), n, 2),
                                      (x0, y1, (0, -CELL, 0), m, 3)):
        if rows:
            def wall(i, j, shift=shift):
                row = rows[j // WALL]
                return row[(i // WALL + shift) % len(row)], i % WALL, j % WALL, WALL
            grid((x, y, low - high * CELL), right, (0, 0, CELL), count, high, wall)
    return out


def build(points, raum, slots):
    """(payload, count) of chunk 10. slots: {name: images.Slot}."""
    def picture(cell):
        def slot(i, j):
            style, *piece = cell(i, j)
            return _part(slots[style[len(images.STYLE):]], *piece)
        return slot
    out = [face(g.origin, g.right, g.down, g.n, g.m, picture(g.cell)) for g in grids(points, raum)]
    return b"".join(out), len(out)


def check(raum, points, sizes):
    """[what is wrong]. points: of the road, None when it has faults of its own; sizes: {name of a picture: (w, h, whether it
    has a palette for every block)}."""
    if not isinstance(raum, dict):
        return [NO_ROOM % (raum,)]
    errors = []

    def look(style, parts, where):
        name = style[len(images.STYLE):] if isinstance(style, str) and style.startswith(images.STYLE) else None
        if name is None:
            errors.append(NO_PICTURE % (where, style))
        elif name not in sizes:
            errors.append(GONE % (where, name))
        elif sizes[name][2]:
            errors.append(BLOCKS % (where, name))
        elif sizes[name][0] % parts or sizes[name][1] % parts:
            errors.append(UNEVEN % (where, name, parts))
    look(raum.get("boden"), TILE, T("Boden"))
    rows = raum.get("wand")
    if not isinstance(rows, list) or not 1 <= len(rows) <= ROWS or not all(isinstance(r, list) and 1 <= len(r) <= IN_ROW for r in rows):
        errors.append(NO_WALLS % (ROWS, IN_ROW))
        rows = []
    for row in rows:
        for style in row:
            look(style, WALL, T("Wand"))
    for key, (low, high), usual in (("rand", NEAR_FAR, MARGIN), ("tiefe", DEPTH, UNDER)):
        v = raum.get(key, usual)
        if isinstance(v, bool) or not isinstance(v, int) or not low <= v <= high:
            errors.append(NO_NUMBER % (key, low, high, v))
    patches = raum.get("flecken", [])
    if not isinstance(patches, list) or not all(isinstance(f, list) and len(f) == 5 and all(
            isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in f[:4]) for f in patches):
        errors.append(NO_PATCHES)
        patches = []
    for f in patches:
        look(f[4], TILE, T("Boden"))
    if points and not errors:
        x0, y0, low, n, m = _size(points, raum)
        if min(x0, y0, low - len(rows) * WALL * CELL) < -32768 or max(x0 + n * CELL, y0 + m * CELL, low) > 32767:
            errors.append(TOO_LARGE)
    return list(dict.fromkeys(errors))


def styles(strasse):
    """The styles that the room of a road names, whatever else is wrong with it."""
    raum = strasse.get("raum") if isinstance(strasse, dict) else None
    if not isinstance(raum, dict):
        return []
    rows, patches = (raum.get(k) if isinstance(raum.get(k), list) else [] for k in ("wand", "flecken"))
    found = [raum.get("boden"), *(s for r in rows if isinstance(r, list) for s in r), *(f[-1] for f in patches if isinstance(f, list) and f)]
    return [s for s in found if isinstance(s, str)]
