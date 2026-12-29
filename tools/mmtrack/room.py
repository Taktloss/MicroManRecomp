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
WHOLE = 8                   # cells of a side of furniture that one picture goes over, at most
PIECES = 100                # of furniture, at most
SIZE, UP = (40, 20000), (0, 20000)      # what "masse" and "hoehe" of a piece may be
FORMS = {"kasten": ("vorn", "seite", "oben"), "tisch": ("seite", "oben")}     # and the pictures that they have
TOP, LEG = 160, 500         # of a table: how thick the top is and a leg, at most
HEAD = 400                  # so much room a figure needs above the road
BESIDE, BELOW = 1100, 40    # a table under the whole track: further than the middle of the road, and lower than its lowest point
NO_PIECES = T("Raum: moebel muss eine Liste aus höchstens %d Möbelstücken sein.")
NO_PIECE = T("Möbelstück %d: %s stimmt nicht (%r).")
IN_ROAD = T("Möbelstück %d ragt in die Straße.")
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
    for body in _far_first([b for made in bodies(points, raum) for b in made]):
        out += _body(low, *body)
    return out


def places(points, raum):
    """[(x0, y0, x1, y1, under, over)] of every piece of furniture, heights above the floor. The page works them out as well
    (editor/moebel.js)."""
    x0, y0, x1, y1 = bounds(points, raum)
    out = []
    for p in raum.get("moebel", ()):
        if p.get("unter"):
            ends = [(max(o, min(q[k] for q in points) - BESIDE), min(u, max(q[k] for q in points) + BESIDE)) for k, o, u in ((0, x0, x1), (1, y0, y1))]
            out.append((ends[0][0], ends[1][0], ends[0][1], ends[1][1], 0, max(1, raum.get("tiefe", UNDER) - BELOW)))
            continue
        (wide, deep, high), turn = p["masse"], p["drehung"]
        w, d = min(x1 - x0, deep if turn % 2 else wide), min(y1 - y0, wide if turn % 2 else deep)
        x, y = p["ort"][0] - w // 2, p["ort"][1] - d // 2
        if p.get("wand"):
            x, y = {0: (x, y0), 1: (x1 - w, y), 2: (x, y1 - d), 3: (x0, y)}[turn]
        x, y = max(x0, min(x1 - w, x)), max(y0, min(y1 - d, y))
        out.append((x, y, x + w, y + d, p["hoehe"], p["hoehe"] + high))
    return out


def bodies(points, raum):
    """For every piece of furniture its boxes, [(x0, y0, x1, y1, under, over, pictures)] as _body takes them."""
    out = []
    for p, (x0, y0, x1, y1, under, over) in zip(raum.get("moebel", ()), places(points, raum)):
        looks = p["stile"]
        if p["form"] == "kasten":
            sides = [looks["seite"]] * 4
            sides[p["drehung"]] = looks["vorn"]
            out.append([(x0, y0, x1, y1, under, over, [*sides, looks["oben"]])])
            continue
        plate, leg = over - max(1, min(TOP, (over - under) // 4)), max(1, min(LEG, (x1 - x0) // 6, (y1 - y0) // 6))
        out.append([(x0, y0, x1, y1, plate, over, [looks["seite"]] * 4 + [looks["oben"]])] + [
            (x, y, x + leg, y + leg, under, plate, [looks["seite"]] * 4 + [None])
            for x in (x0, x1 - leg) for y in (y0, y1 - leg) if plate > under])
    return out


def in_road(points, raum):
    """[(number, message)] of the furniture that the road runs into. points: of the road, with width."""
    low, out = _size(points, raum)[2], []
    spots, ways = places(points, raum), list(zip(points, [*points[1:], points[0]]))

    def meets(a, b, x0, y0, x1, y1, under, over):
        reach = max(a[3], b[3]) / 2
        if any(max(a[k], b[k]) <= o - reach or min(a[k], b[k]) >= u + reach for k, o, u in ((0, x0, x1), (1, y0, y1))):
            return False
        count = max(1, math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / 100))         # a small piece fits between two points
        for i in range(count):
            x, y, z, wide = (p + (q - p) * i / count for p, q in zip(a, b))
            if x0 - wide / 2 < x < x1 + wide / 2 and y0 - wide / 2 < y < y1 + wide / 2 and under < low - z + HEAD and over > low - z:
                return True
        return False
    for i, spot in enumerate(spots):
        if any(meets(a[:4], b[:4], *spot) for a, b in ways):
            out.append((i, IN_ROAD % (i + 1)))
    return out


def _cells(length):
    """(how many cells go along a side, how many of them a picture goes over): a power of two, and over again on
    what is longer than WHOLE cells."""
    if length > WHOLE * CELL:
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
    the top, None: there is none. The sides that the camera of a race never sees come first, see _far_first. The picture goes
    over the whole side, or again and again over a long one."""
    top, front, left, back, right, lid = low - over, *styles
    out = []
    for style, origin, along, down, wide, high in (
            (back, (x1, y0, top), (-1, 0, 0), (0, 0, 1), x1 - x0, over - under),
            (right, (x1, y1, top), (0, -1, 0), (0, 0, 1), y1 - y0, over - under),
            (front, (x0, y1, top), (1, 0, 0), (0, 0, 1), x1 - x0, over - under),
            (left, (x0, y0, top), (0, 1, 0), (0, 0, 1), y1 - y0, over - under),
            (lid, (x0, y0, top), (1, 0, 0), (0, 1, 0), x1 - x0, y1 - y0)):
        if not style:
            continue
        (n, across), (m, up) = _cells(wide), _cells(high)
        a, b = (tuple(c * max(1, size // count) for c in way) for way, size, count in ((along, wide, n), (down, high, m)))
        for j in range(0, m, MOST):
            for i in range(0, n, MOST):
                out.append(Grid(tuple(o + i * p + j * q for o, p, q in zip(origin, a, b)), a, b, min(MOST, n - i), min(MOST, m - j),
                                lambda k, l, i=i, j=j, style=style, parts=(across, up): (style, i + k, j + l, parts)))
    return out


def light(points, raum):
    """light(x, y, z) of face, as if lamps hung over the middle: dark in the corners, at the foot of walls and round what
    stands on the floor. None: the room has none."""
    if not raum.get("licht"):
        return None
    x0, y0, low, n, m = _size(points, raum)
    x1, y1, boxes = x0 + n * CELL, y0 + m * CELL, [b for made in bodies(points, raum) for b in made]
    near = lambda d, reach: max(0, min(1, d / reach))

    def at(x, y, z):
        above = low - z
        got = .7 + .34 * near(min(x - x0, x1 - x, y - y0, y1 - y) + above * .6, 2600)
        far = math.hypot((x - (x0 + x1) / 2) / (x1 - x0), (y - (y0 + y1) / 2) / (y1 - y0))
        got *= 1.06 - .3 * far
        for a, b, c, d, under, over, _ in boxes:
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


def _wrong(piece):
    """The first field of a piece of furniture that is wrong, None if there is none."""
    whole = lambda v, low, high: isinstance(v, int) and not isinstance(v, bool) and low <= v <= high
    ok = {"form": lambda v: isinstance(v, str) and v in FORMS, "ort": lambda v: isinstance(v, list) and len(v) == 2 and all(whole(c, -32768, 32767) for c in v),
          "hoehe": lambda v: whole(v, *UP), "masse": lambda v: isinstance(v, list) and len(v) == 3 and all(whole(c, *SIZE) for c in v),
          "drehung": lambda v: whole(v, 0, 3), "stile": lambda v: isinstance(v, dict) and set(v) == set(FORMS[piece["form"]]),
          "wand": lambda v: v is None or isinstance(v, bool), "unter": lambda v: v is None or isinstance(v, bool)}
    return next((k for k, good in ok.items() if not good(piece.get(k))), None)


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
    pieces = raum.get("moebel", [])
    if not isinstance(pieces, list) or len(pieces) > PIECES or not all(isinstance(p, dict) for p in pieces):
        errors.append(NO_PIECES % PIECES)
        pieces = []
    for i, p in enumerate(pieces):
        field = _wrong(p)
        if field:
            errors.append(NO_PIECE % (i + 1, field, p.get(field)))
            continue
        for style in p["stile"].values():
            look(style, WHOLE, T("Möbel"))
    if points and not errors:
        x0, y0, low, n, m = _size(points, raum)
        errors += [NO_PIECE % (i + 1, "hoehe", pieces[i]["hoehe"]) for i, p in enumerate(places(points, raum)) if low - p[5] < -32768]
        if min(x0, y0, low - len(rows) * WALL * CELL) < -32768 or max(x0 + n * CELL, y0 + m * CELL, low) > 32767:
            errors.append(TOO_LARGE)
    return list(dict.fromkeys(errors))


def styles(strasse):
    """The styles that the room of a road names, whatever else is wrong with it."""
    raum = strasse.get("raum") if isinstance(strasse, dict) else None
    if not isinstance(raum, dict):
        return []
    rows, patches, pieces = (raum.get(k) if isinstance(raum.get(k), list) else [] for k in ("wand", "flecken", "moebel"))
    found = [raum.get("boden"), *(s for r in rows if isinstance(r, list) for s in r), *(f[-1] for f in patches if isinstance(f, list) and f),
             *(s for p in pieces if isinstance(p, dict) and isinstance(p.get("stile"), dict) for s in p["stile"].values())]
    return [s for s in found if isinstance(s, str)]
