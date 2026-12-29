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
BODIES = 200                # at most, in a room
NO_BODIES = T("Raum: koerper muss eine Liste aus höchstens %d Kästen sein: x0, y0, x1, y1, unten, oben und fünf Bilder oder null.")
NO_PATCHES = T("Raum: flecken muss eine Liste aus x0, y0, x1, y1 und Bild sein.")
TOO_LARGE = T("Der Raum wird zu groß für das Spiel. Die Strecke kleiner machen oder die Wände näher heranholen.")


def _node(slot, light=1):
    grey = [min(255, round(128 * light))] * 3
    if slot is None:
        return struct.pack("<4B2BH2BH", *grey, NONE, 0, 0, 0, 0, 0, 0)
    return struct.pack("<4B2BH2BH", *grey, SHOWN, slot.u0, slot.v0, slot.clut, slot.w - 1, slot.h - 1, slot.page | slot.mode << 7)


def pair(parts):
    """parts of a cell: one number, or across and down."""
    return parts if isinstance(parts, tuple) else (parts, parts)


def _part(slot, i, j, parts):
    """The piece of a picture that goes over parts cells each way."""
    across, down = pair(parts)
    i, j = i % across, j % down
    w, h = slot.w // across, slot.h // down
    return dataclasses.replace(slot, u0=slot.u0 + i * w, v0=slot.v0 + j * h, w=w, h=h)


def face(origin, right, down, n, m, picture, light=lambda x, y, z: 1):
    """One grid of n by m cells. right, down: the steps from cell to cell, each along one axis. picture(i, j): images.Slot;
    light: how bright a corner is, 1 as in the picture."""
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
            data += _node(picture(i, j) if i < n and j < m else None, light(*corner(i, j)))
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
    for body in _far_first(raum.get("koerper", ())):
        out += _body(low, *body)
    return out


def _cells(length):
    """(how many cells go along a side, how many of them a picture goes over): a power of two, and over again after WALL."""
    if length > WALL * CELL:
        return -(-length // (WALL * CELL)) * WALL, WALL
    return (2 ** max(0, math.ceil(math.log2(length / CELL))),) * 2


def _far_first(bodies):
    """The game paints the faces of a room in the order of the file, whatever their distance. So the boxes come as the camera
    of a race sees them, which always looks towards +x, -y and down: the farther one first."""
    def behind(a, b):
        """Whether a must be painted before b."""
        return a[5] <= b[4] or a[0] >= b[2] or a[3] <= b[1]
    rest, out = list(bodies), []
    while rest:
        k = next((k for k, a in enumerate(rest) if all(behind(a, b) or not behind(b, a) for b in rest if b is not a)), 0)
        out.append(rest.pop(k))
    return out


def _body(low, x0, y0, x1, y1, under, over, styles):
    """[Grid] of a box in the room. under, over: heights above the floor; styles: of the sides towards +y, -x, -y, +x and of
    the top, None: there is none. The sides that the camera of a race never sees come first, see _far_first."""
    (n, pn), (m, pm), (k, pk) = _cells(x1 - x0), _cells(y1 - y0), _cells(over - under)
    a, b, c = (x1 - x0) // n, (y1 - y0) // m, (over - under) // k
    top, front, left, back, right, lid = low - over, *styles
    return [Grid(origin, along, down, i, j, lambda p, q, style=style, parts=parts: (style, p, q, parts))
            for style, origin, along, down, i, j, parts in (
                (back, (x1, y0, top), (-a, 0, 0), (0, 0, c), n, k, (pn, pk)),
                (right, (x1, y1, top), (0, -b, 0), (0, 0, c), m, k, (pm, pk)),
                (front, (x0, y1, top), (a, 0, 0), (0, 0, c), n, k, (pn, pk)),
                (left, (x0, y0, top), (0, b, 0), (0, 0, c), m, k, (pm, pk)),
                (lid, (x0, y0, top), (a, 0, 0), (0, b, 0), n, m, (pn, pm))) if style]


def light(points, raum):
    """light(x, y, z) of face, as if lamps hung over the middle: dark in the corners, at the foot of walls and round what
    stands on the floor. None: the room has none."""
    if not raum.get("licht"):
        return None
    x0, y0, low, n, m = _size(points, raum)
    x1, y1, bodies = x0 + n * CELL, y0 + m * CELL, raum.get("koerper", ())
    near = lambda d, reach: max(0, min(1, d / reach))

    def at(x, y, z):
        above = low - z
        got = .7 + .34 * near(min(x - x0, x1 - x, y - y0, y1 - y) + above * .6, 2600)
        far = math.hypot((x - (x0 + x1) / 2) / (x1 - x0), (y - (y0 + y1) / 2) / (y1 - y0))
        got *= 1.06 - .3 * far
        for a, b, c, d, under, over, _ in bodies:
            away = math.hypot(max(a - x, 0, x - c), max(b - y, 0, y - d))
            if above < 1:                                          # on the floor: the shadow, weaker under what has legs
                got *= 1 - (.45 if under < 100 else .3) * (1 - near(away, 900))
            elif away < 1 and above < over:
                got *= .8 + .2 * near(above, 700)
        return got
    return at


def build(points, raum, slots):
    """(payload, count) of chunk 10. slots: {name: images.Slot}."""
    def picture(cell):
        def slot(i, j):
            style, *piece = cell(i, j)
            return _part(slots[style[len(images.STYLE):]], *piece)
        return slot
    lit = light(points, raum) or (lambda x, y, z: 1)
    out = [face(g.origin, g.right, g.down, g.n, g.m, picture(g.cell), lit) for g in grids(points, raum)]
    return b"".join(out), len(out)


def _is_body(k):
    if not isinstance(k, list) or len(k) != 7 or not isinstance(k[6], list) or len(k[6]) != 5:
        return False
    if any(isinstance(v, bool) or not isinstance(v, int) or abs(v) > 32767 for v in k[:6]):
        return False
    return k[0] < k[2] and k[1] < k[3] and 0 <= k[4] < k[5]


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
    bodies = raum.get("koerper", [])
    if not isinstance(bodies, list) or len(bodies) > BODIES or not all(map(_is_body, bodies)):
        errors.append(NO_BODIES % BODIES)
        bodies = []
    for body in bodies:
        for style in body[6]:
            if style is not None:
                look(style, WALL, T("Möbel"))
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
    rows, patches, bodies = (raum.get(k) if isinstance(raum.get(k), list) else [] for k in ("wand", "flecken", "koerper"))
    found = [raum.get("boden"), *(s for r in rows if isinstance(r, list) for s in r), *(f[-1] for f in patches if isinstance(f, list) and f),
             *(s for k in bodies if isinstance(k, list) and k and isinstance(k[-1], list) for s in k[-1])]
    return [s for s in found if isinstance(s, str)]
