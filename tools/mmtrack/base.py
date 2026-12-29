"""An empty track to drive on, from a stock track (the template) and a road (part 17). The parts before work on it as on
a stock track.

- Chunk 0: section 0 is a net that eliminates whoever leaves the road, without it a figure falls for ever. Behind it
  the road in sections that meet edge to edge, with the same corners (driven, 20 of 20 passes).
- What the template has at places of its own goes: chunks 12 and 15, of chunk 1 all but the camera flight, of chunk 10
  all but one face. A chunk with nothing in it is left out, the game stops at one with the count 0. Everything else
  stays, and so do the pictures in VRAM.
- Both entries get the same.
- One polygon for every texture and wall style of the template is kept in a list that no cell names, so it is not
  drawn: obstacles, decor and pictures take their templates from the track they are built on.
- Same bytes on every computer: whole numbers, fractions, and floats only with + - * / and sqrt.
"""
import functools
import math
import struct
from fractions import Fraction
from typing import NamedTuple

from . import blockcut, blocks, cells, course, decor, drive, gt, images as imgs, insert, objects, \
    ownsection, road as roads, spatial, stand, visual, vram
from . import halfpipe, room
from .limit import GAP, JUMP, REACH
from .line import NO_NODE, _int
from .road import RoadError
from .sections import _normal, _plane
from .sprache import T


class Template(NamedTuple):
    """A stock track that new ones can be built on."""
    source: str         # name of the level in the build stamp (chunk 13): it tells which track the file is
    material: int       # of the road, entry of chunk 14
    cell: int           # material pattern of the grid cells, entry of chunk 21
    background: int     # the level face of chunk 10 that stays as the ground of the room
    flies: bool = False # the figures sit on bees: the game flies there by the number of the circuit (NOTES.md)
    bow: object = None  # course.Bow, where the line leads round obstacles in wide bows


TEMPLATES = {
    "RATMAZE1": Template("ratmaze1", 0, 1, 0),
    "SLICDICE": Template("Slice&Dice", 0, 0, 0),
    "TOYSWEEP": Template("toyshop", 0, 2, 0),
    "DIY": Template("Diy", 0, 0, 0),
    "SK8BOARD": Template("carpentry-sk8board", 0, 0, 0),
    "FLYONBEE": Template("bee2", 3, 0, 0, True, course.IN_AIR),            # with the material 0 nothing carries a bee
    "JETSKI": Template("jetski4", 0, 1, 0, bow=course.ON_WATER),                 # only the material 0 makes foam and splashes
}
CAMERA = struct.pack("<2H2h", 0x999, 0xE66, 0x200, 0)   # preset of chunk 5, as on RATMAZE1
FLIGHT = 13                 # object type in chunk 1

LENGTH = 16000              # of the road in a section, at most
CROWD = 400                 # objects in a section, at most: leaves room for obstacles, and the build stays fast
CELLS = ownsection.CELL, 256, 128   # of the grids of the road: small ones only where a wide road bends so sharply that
                            # the others are too coarse for its nodes. The stock tracks have all sizes from 5 on
DEADLY = 44                 # surface type that eliminates in the air too
DEPTH = 1500                # of the net under the lowest point of the road
AROUND = 4000               # so far the grid of the net goes on around the road
CELL = 2048                 # of that grid
UNDER = 2100                # the background under the lowest point: under the net
TILE = 256                  # visible faces of the road, at most: on larger ones the road hides legs (2026-12-28)
COARSE = 512                # where TILE would need 8 MB and this does not (trackdir.build)
NEAR = 120                  # so large at most around an obstacle, or a face before it would be painted over it
LIP = 5                     # so far these reach over each other, or slits show
TUCK = 3                    # and so far under the obstacle
WALL_TILE = 1024            # and of the walls
# The game paints by the middle depth of a face. The side of a wall that stands behind the figures for the camera would
# hide them: it is cut into short pieces, and in one colour it goes on below the road, which is painted over it.
BACK_TILE = 400             # its pieces along the road
BACK_FINE = 90              # and up, with a picture, which cannot go on
STRIP, LAP = 110, 8         # in colour the road before it is a strip of its own so wide, for the feet; the rest goes on over it
FEET = 270                  # its pieces along the road; those of the strip before the other wall may be long
BACK_HIGH, BELOW = 500, 320 # so high it is one piece; its middle is half of BELOW under the road
RISE = 150                  # of a part of the upper way at a crossing, at most
STEPS = 80                  # so much rise both ways together at most along a part of a wall under a bridge
CLOSEST = 20                # its limit comes at most so close to the way above, where GAP would let figures jump over it
STRIPE = 120                # length of the start line
LEASH = 700                 # so far beside the road a bee may fly. It goes on for about a second before it is put back

NO_TEMPLATE = T("Auf dieser Strecke lässt sich keine neue Straße bauen; als Vorlage gehen %s.")
NO_MATERIAL = T("strasse: material muss eine ganze Zahl von 0 bis %d sein (%r).")
NO_BOOL = T("strasse: hintergrund muss true oder false sein (%r).")
NO_LOOK = T("strasse: aussehen: %s muss eine Liste mit mindestens einem Stil sein (%r).")
NO_STYLE = T("strasse: %s: %s: Stil %s gibt es auf dieser Vorlage nicht (vorhanden: %s).")
NO_IMAGE = T("strasse: %s: %s: Bild %s gibt es nicht (vorhanden: %s).")
NO_IMAGES = T("strasse: %s: %s: Die Vorlage hat keine deckende texturierte Fläche für Bilder; Farben nehmen.")
LIP_LAYER = 8                       # of the rim of a half pipe: under the wall beside it
LAYER = 15                          # bits 0-4 of byte visual.ORDER of a polygon: how much earlier (under 16) or later than its
                                    # depth says the game paints it. A copied face brought that of its place along, and
                                    # the meadow covered the road. Figures have 16. At 20 the road hid their shadow and
                                    # the ring round them, at 16 parts of the disc; 15 hides nothing (2026-12-28)
NEUTRAL = 128, 128, 128             # colours of a face that shows its texture as it is
TOO_MANY = T("Die Straße hat zu viele Punkte (%d) für %d Abschnitte; Punkte löschen.")
NO_BRIDGE = T("Beim Fliegen darf die Straße nicht über sich selbst führen (bei %d, %d): Die Bienen fliegen so hoch, dass sie "
              "an die Brücke stoßen. Einen der beiden Wege verlegen.")
NO_FORM = T("Beim Fliegen gibt es keine Halfpipe: Die Bienen berühren die Straße nicht. Die Form wieder auf flach stellen.")
NO_PATTERN = T("Die Vorlage hat keinen Platz für das Untergrundmuster, das neben der Straße gebraucht wird.")


def build(stock, strasse, images=None, rings=(), tile=TILE, past=()):
    """The .GT of the empty track. stock: that of the template, strasse: the field of track.json, images: {name:
    images.Slot} for the styles bild:<name>, rings: [(outline, whether below: blocks.below)] of the
    obstacles that will stand on it. tile: visible faces of the road, at most. past: outlines of the obstacles the line leads round where the
    template has a bow, nowhere else. RoadError with everything that is wrong."""
    t = gt.read(stock)
    template = _template(t)
    first = {c.type: c for c in t.entries[0]}
    try:
        road, errors = roads.read(strasse), []
    except RoadError as e:
        road, errors = None, list(e.messages)
    strasse = strasse if isinstance(strasse, dict) else {}
    top = min(63, len(first[14].payload) // 16 - 1)
    material = strasse.get("material", template.material)
    if not _int(material, 0, top):
        errors.append(NO_MATERIAL % (top, material))
    background = strasse.get("hintergrund", True)
    if not isinstance(background, bool):
        errors.append(NO_BOOL % (background,))
    geo = t.geometry(0)
    for p in geo.polys():                           # all that is drawn is a copy of one of them
        p.raw[visual.ORDER] = p.raw[visual.ORDER] & ~31 | LAYER
        if p.textured:                              # and the light of its place, on most circuits half dark
            p.colors = [NEUTRAL] * len(p.colors)
    looks = _looks(geo, strasse, images or {}, errors, road is not None)
    if "raum" in strasse:
        errors += room.check(strasse["raum"], road and road.points, {n: (s.w, s.h, bool(s.block)) for n, s in (images or {}).items()})
    if template.flies and road is not None:
        errors += [NO_BRIDGE % tuple(map(round, c.place)) for c in road.crossings] + [NO_FORM] * bool(road.banks)
    if errors:
        raise RoadError(errors)

    past = past if template.bow else ()
    nodes = course.line(road, past, template.bow)
    camera, presets = _camera(first[5])
    patterns = first[20].payload
    plain, deadly = _pattern(patterns, 0), _pattern(patterns, DEADLY)
    if deadly is None:
        patterns, deadly = patterns + bytes([DEADLY]) * 64, len(patterns) // 64
    if plain is None or deadly > 255:
        raise RoadError([NO_PATTERN])
    aprons = {}                                     # what carries a bee beside the road: without it it falls to the net
    for i, ring in road.aprons(LEASH) if template.flies else []:
        aprons.setdefault(i, []).append(ring)
    parts = _parts(road, aprons)
    rings = [(r, stand.pieces(road, list(r), below)) for r, below in rings]
    net, cell = (bytes([0, 0x10, NO_NODE, k, camera, 0, 1, template.cell]) for k in (deadly, plain))
    sections = [_section(road, pieces, looks, material, [] if k else _spares(geo), rings, tile, aprons)
                for k, pieces in enumerate(parts)]
    for size in CELLS:
        payload = b"".join([_net(road, net)] + [_gridded(s, size, cell) for s in sections])
        payload, fits = cells.label(payload, road, parts, nodes)
        if fits:
            break
    if template.flies:
        payload = cells.leash(payload, road, deadly, LEASH)

    def stocked(kind):
        return first[kind].payload if kind in first else b""
    new = {0: (payload, 1 + len(sections)), 1: _flight_object(first[1]), 5: presets,
           6: course.items(road, strasse, stocked(6)),
           10: room.build(road.points, strasse["raum"], images) if "raum" in strasse
           else _background(road.points, first.get(10), template.background) if background else None,
           11: course.respawns(road, stocked(11), past, template.bow), 12: None, 15: None, 19: (course.flight(road), 1),
           20: (patterns, len(patterns) // 64)}
    for e, entry in enumerate(t.entries):
        t.entries[e] = [gt.Chunk(c.type, new[c.type][1], new[c.type][0]) if c.type in new else c
                        for c in entry if new.get(c.type, c) is not None]
    t.set_racing_line(nodes)
    return gt.write(t)


@functools.lru_cache(4)
def flies(stock):
    """Whether the figures fly on tracks built on the template stock; False for a track that is none."""
    try:
        return _template(gt.read(stock)).flies
    except RoadError:
        return False


@functools.lru_cache(4)
def bow(stock):
    """The course.Bow of the template stock, None on foot and for a track that is none."""
    try:
        return _template(gt.read(stock)).bow
    except RoadError:
        return None


def _template(t):
    """The Template that the file is; RoadError for any other track."""
    stamp = next((c.payload for c in t.entries[0] if c.type == 13), b"").split(b"..wed")[0].decode("latin-1")
    for template in TEMPLATES.values():
        if stamp == ".\\" + template.source:
            return template
    raise RoadError([NO_TEMPLATE % ", ".join(TEMPLATES)])


def _camera(chunk):
    """(number of CAMERA in chunk 5, (payload, count)). The race starts with the last preset (0x800A32FC): there it
    goes unless it already is."""
    old = [chunk.payload[k:k + 8] for k in range(0, len(chunk.payload), 8)]
    if old[-1:] != [CAMERA]:
        old.append(CAMERA)
    return old.index(CAMERA), (b"".join(old), len(old))


def _pattern(patterns, kind):
    """Number of the first pattern of chunk 20 that is all of this surface type, None without one a cell can name."""
    return next((k for k in range(min(256, len(patterns) // 64)) if patterns[64 * k:64 * k + 64] == bytes([kind]) * 64),
                None)


# ---- what stays of the template ----

def _flight_object(chunk):
    """Chunk 1 with the camera flight alone."""
    out, n, at = b"", 0, 0
    for _ in range(chunk.count):
        kind, size = struct.unpack_from("<2H", chunk.payload, at)
        if kind == FLIGHT:
            out, n = out + chunk.payload[at:at + size], n + 1
        at += size
    return (out, n) if n else None


def ground(track, points):
    """(payload, count) of chunk 10 of a new track on this template (gt.Track) without a room of its own, None: it has none."""
    try:
        number = _template(track).background
    except RoadError:                               # no template of ours: the build says so
        return None
    return _background(points, next((c for c in track.entries[0] if c.type == 10), None), number)


def _background(points, chunk, number):
    """Chunk 10 with the face of this number alone, its middle under that of the road."""
    if chunk is None:
        return None
    at = 0
    for _ in range(number):
        at += struct.unpack_from("<I", chunk.payload, at)[0]
    out = bytearray(chunk.payload[at:at + struct.unpack_from("<I", chunk.payload, at)[0]])
    corners = [struct.unpack_from("<3h", out, 12 + 8 * k) for k in range(4)]
    middle = [(min(p[k] for p in points) + max(p[k] for p in points)) // 2 for k in (0, 1)]
    middle.append(max(p[2] for p in points) + UNDER)
    move = [min(to - (min(v) + max(v)) // 2, 32767 - max(v)) for to, v in zip(middle, zip(*corners))]
    for k, corner in enumerate(corners):
        struct.pack_into("<3h", out, 12 + 8 * k, *(a + b for a, b in zip(corner, move)))
    for field, sign in (44, 1), (80, -1):                   # its place in the world, and the way back
        old = struct.unpack_from("<3i", out, field)
        struct.pack_into("<3i", out, field, *(a + sign * b for a, b in zip(old, move)))
    return bytes(out), 1


# One coloured face as visual.color_template finds it on a circuit. JETSKI has none, but the game draws them everywhere.
PLAIN = b"".join(struct.pack("<4h", x, y, 0, k) for x, y, k in ((0, 0, 0), (0, 64, 0), (64, 0, 128 | LAYER), (64, 64, -0x4000))
                 ) + struct.pack("<4h", 0, 0, -4096, 0) + bytes((128, 128, 128, visual.COLOR_OPAQUE, 128, 128, 128, 0, 128, 128, 128, 0))


def _colour(geo):
    return visual.color_template(geo) or visual.Template(visual.COLOR, visual.COLOR_KIND, PLAIN, visual.COLOR_TILE, None)


def _spares(geo):
    """The polygons to keep as templates (see above). Those with a texture show all of it, for its size in
    track.json."""
    found = {}
    for name, p in sorted(decor.texture_templates(geo).items()):
        q = gt.Poly(p.kind, p.raw)
        ring = decor._rect_uv(_rect(geo, name), 4)
        q.uv = ring[:3] if q.nv == 3 else [ring[0], ring[1], ring[3], ring[2]]
        found[q.kind, bytes(q.raw)] = q
    rest = [*visual.wall_styles(geo).values(), _colour(geo), imgs.poly_template(geo, quad_only=True)]
    for p in filter(None, rest):
        found.setdefault((p.kind, bytes(p.raw)), gt.Poly(p.kind, p.raw))
    return list(found.values())


def _rect(geo, name):
    return vram.rect_for([p.uv for p in geo.polys() if p.textured and decor._key_name(vram.texture_key(p)) == name])


# ---- sections ----

def _parts(road, aprons={}):
    """The pieces of the road in runs, one for every section: as few as LENGTH and CROWD allow, of about the same
    length. One that lies over itself is parted: the game tells two storeys by their sections."""
    n, sums = len(road.points), road._sums
    objects_of = [0] * n
    for i, *_ in _floors(road) + _walls(road) + (road.banks.faces() if road.banks else []):
        objects_of[i] += 1
    for i, rings in aprons.items():
        objects_of[i] += len(rings)
    for count in range(math.ceil(road.length / LENGTH), ownsection.MOST):
        out = {}
        for i in range(n):
            out.setdefault((sums[i] + sums[i + 1]) * count // (2 * sums[-1]), []).append(i)
        if all(sums[p[-1] + 1] - sums[p[0]] <= LENGTH * roads.UNIT and sum(objects_of[i] for i in p) <= CROWD
               for p in out.values()):
            parts = [part for p in out.values() for part in _storeys(road, p)]
            if len(parts) < ownsection.MOST:
                return parts
            break
    raise RoadError([TOO_MANY % (n, ownsection.MOST - 1)])


def _storeys(road, part):
    """The run of pieces parted so often that none lies over another one of the same part."""
    lo, hi = part[0], part[-1]
    near = min((sorted(p) for c in road.crossings for p in c.pairs if lo <= min(p) and max(p) <= hi),
               key=lambda p: (p[1] - p[0], p), default=None)
    if near is None:
        return [part]
    cut = (near[0] + near[1] + 1) // 2 - lo
    return _storeys(road, part[:cut]) + _storeys(road, part[cut:])


def _cut(ring, lo, hi):
    """The part from lo to hi (fractions of its length) of a quad [begin, end, end, begin]."""
    a, b, c, d = ring
    return [_between(a, b, lo), _between(a, b, hi), _between(d, c, hi), _between(d, c, lo)]


def _floors(road):
    """[(piece, ring, open below)]. The upper way at a crossing comes in parts that rise at most RISE: its underside is
    level, and what is in the box of a floor that is open below counts as in the slab."""
    upper = {i for c in road.crossings for i in c.upper}
    if not upper:
        return [(i, ring, False) for i, ring in road.floors()]
    out, n = [], len(road.points)
    for i in range(n):
        k = (i + 1) % n
        ring = [road.left[i], road.left[k], road.right[k], road.right[i]]
        count = -(-abs(road.points[k][2] - road.points[i][2]) // RISE) or 1 if i in upper else 1
        out += [(i, r, i in upper) for m in range(count)
                for r in drive._pieces(_cut(ring, Fraction(m, count), Fraction(m + 1, count)))[0]]
    return out


def _walls(road):
    """[(piece, ring, low, high, limit)] of the walls as road.walls gives them. Under a bridge they come in parts, and
    limit is the z of the highest feet that such a part holds (limit.py), None elsewhere."""
    over = {}
    for c in road.crossings:
        for up, low in c.pairs:
            over.setdefault(low, set()).add(up)
    out, n = [], len(road.points)
    for i, side, ring, low, high in road.walls():
        roofs = [r for up in sorted(over.get(i, ())) for r in _roofs(road, up)]
        z = road.points[i][2], road.points[(i + 1) % n][2]
        wall = [(*p, z[k in (1, 2)]) for k, p in enumerate(ring)]
        span = _span(wall, roofs)
        if span is None:
            out.append((i, ring, low, high, None))
            continue
        lo, hi = span
        for count in (1, 2, 4, 8, 16, 32, 64):
            ends = [lo + (hi - lo) * Fraction(m, count) for m in range(count + 1)]
            parts = [(_cut(wall, a, b), _under(_cut(wall, a, b), roofs)) for a, b in zip(ends, ends[1:])]
            if all(got is None or max(p[2] for p in part) - min(p[2] for p in part) + got[1] - got[0] <= STEPS
                   for part, got in parts):
                break
        for part, got in [(_cut(wall, a, b), None) for a, b in ((Fraction(0), lo), (hi, Fraction(1))) if a < b] + parts:
            top = min(p[2] for p in part)
            limit = None if got is None else max(got[1] + CLOSEST, min(got[1] + GAP, top - JUMP))
            out.append((i, [p[:2] for p in part], max(p[2] for p in part), top - (min(z) - high), limit))
    return out


def _roofs(road, i):
    k = (i + 1) % len(road.points)
    return drive._pieces([road.left[i], road.left[k], road.right[k], road.right[i]])[0]


def _under(ring, roofs):
    """(highest z, lowest z) of the floors in what they share with a clockwise ring, None where they do not."""
    z = [a * x + b * y + c for r in roofs for a, b, c in [_plane(r[0], _normal(*r[:3]))]
         for x, y in roads._shared([p[:2] for p in ring[::-1]], [p[:2] for p in r])]
    return (math.floor(min(z)), math.ceil(max(z))) if z else None


def _span(wall, roofs):
    """(from, to), fractions of the length of the wall, outside of which it is not under the floors; None: nowhere."""
    if not roofs or _under(wall, roofs) is None:
        return None
    ends = [0, 64]
    for side, way in (0, 1), (1, -1):               # from both ends as far as it stays free
        while ends[0] < ends[1]:
            at = ends[side] + way
            part = _cut(wall, *sorted((Fraction(64 * side, 64), Fraction(at, 64))))
            if _under(part, roofs) is not None:
                break
            ends[side] = at
    return tuple(Fraction(e, 64) for e in ends)


def _net(road, cell):
    """Section 0: an endless level plane under the whole road, and a grid around it with the given cell."""
    rims = [p for side in (road.left, road.right) for p in side]
    lo = [min(p[k] for p in rims) - AROUND for k in (0, 1)] + [
        min(p[2] for p in rims) - max(road.wall_height, *map(road.bank, range(len(road.points))))]
    end = [max(p[k] for p in rims) + AROUND for k in (0, 1)]
    z = max(p[2] for p in rims) + DEPTH
    nx, ny = (-(-(end[k] - lo[k]) // CELL) for k in (0, 1))
    # the corners have 16 bits. Beyond them the plane ends, but the grid does not and eliminates in the air
    corner = [min(32700, end[0]), min(32700, end[1]), z]
    out = bytearray(ownsection._empty([[tuple(lo), tuple(corner)]])[:spatial.HEADER])
    plane = struct.pack("<3h2Bi", 0, 0, -4096, 0x82, 0x10, -z) + bytes(40)
    grid = len(out) + 4 + len(plane)
    struct.pack_into("<I", out, 0, grid + 8 * nx * ny)
    struct.pack_into("<5I", out, 8, 0, 0, 0, 0, 0)                          # nothing to draw
    struct.pack_into("<H", out, 0x9E, 1)
    struct.pack_into("<I", out, 0xAC, len(out))
    struct.pack_into("<4HI3hH", out, 0xB0, CELL, CELL, nx, ny, grid, 0, 0, lo[2] - z, 1)
    return bytes(out) + struct.pack("<I", 4) + plane + cell * (nx * ny)


def _gridded(section, size, cell):
    """The section, whose second grid comes last, with that in cells of this size, all alike."""
    old, _, nx, ny, grid = struct.unpack_from("<4HI", section, 0xB0)
    nx, ny = nx * old // size, ny * old // size
    out = bytearray(section[:grid]) + cell * (nx * ny)
    struct.pack_into("<I", out, 0, len(out))
    struct.pack_into("<4H", out, 0xB0, size, size, nx, ny)
    return bytes(out)


def _section(road, pieces, looks, material, spares, rings=(), tile=TILE, aprons=None):
    """The pieces of the road as a payload of one section, the cells of its second grid still blank. spares: polygons
    to keep in it. rings: see _drawn. aprons: {piece: rings of the ground beside it, not drawn} where the figures fly."""
    inside = set(pieces)
    floors = [(ring, hollow) for i, ring, hollow in _floors(road) if i in inside]
    slabs, floors = [hollow for _, hollow in floors], [ring for ring, _ in floors]
    walls = [w[1:] for w in _walls(road) if w[0] in inside]
    for i in pieces if aprons else ():
        floors += aprons.get(i, [])
    slabs += [False] * (len(floors) - len(slabs))
    level, feet = max(p[2] for r in floors for p in r), [None] * len(floors)
    for i, _, ring in road.banks.faces() if road.banks else []:
        if i in inside:                             # a side of a half pipe is solid down to the floor
            floors.append(ring)
            slabs.append(False)
            feet.append(max(road.points[k % len(road.points)][2] for k in (i, i + 1)))
    hull = floors + [[(*p, z) for p in ring for z in (low, high)] for ring, low, high, _ in walls]
    if aprons:                                      # beside its outer edge as much room as beside the others
        hull = hull + [[(*(max(0, min(32700, c + d)) for c, d in zip(p, way)), p[2]) for p in ring]
                       for ring in floors for way in ((-LEASH, -LEASH), (LEASH, LEASH))]
    out = bytearray(ownsection.alone(hull, bytes(32)))
    # level of the second grid: the game finds the section for a figure in the air anywhere over its road, else it
    # would take the net below and eliminate
    struct.pack_into("<h", out, 0xC0, min(p[2] for r in hull for p in r) - level)

    word = drive.surface_word(drive.SPEZIAL["normal"], material)
    out, offsets = insert.add_polys(bytes(out), 0, [drive._carrier(r, bytes(8 * len(r) + 8), word) for r in floors] +
                                    [blocks._carrier_poly(ring, low) for ring, low, *_ in walls] +
                                    [drive._carrier(drive._underside(r, max(p[2] for p in r) + roads.THICK),
                                                    bytes(8 * len(r) + 8), word) for r, slab in zip(floors, slabs) if slab])
    below = iter(offsets[len(floors) + len(walls):])
    base = objects._base(spatial.sections(out)[0])
    for ring, at, slab, foot in zip(floors, offsets, slabs, feet):
        lo, hi = ([f(p[k] for p in ring) for k in range(3)] for f in (min, max))
        if foot is not None:
            hi[2] = max(hi[2], foot)
        head = bytearray(objects.BOX_HEAD)
        struct.pack_into("<3h", head, 0, *lo)
        struct.pack_into("<3h", head, 8, *hi[:2], max(hi[2], lo[2] + 1))
        struct.pack_into("<I", head, 0x3C, len(head))
        chain = drive.cap_chain((at - base) // 4, len(ring))
        if slab:                                    # as drive.apply builds a floor open below
            struct.pack_into("<h", head, 12, hi[2] + roads.THICK)
            struct.pack_into("<I", head, 0x40, len(head) + 8 * len(chain))
            under = next(below)
            chain += objects._chain_tree([(under, 4 if len(ring) == 4 else 0, k) for k in range(len(ring))], base)
        out = objects.add_object(out, 0, head, chain)
    for (ring, low, high, limit), at in zip(walls, offsets[len(floors):]):
        if limit is not None:
            high = limit + REACH
        xs, ys = zip(*ring)
        out = objects.add_box(out, 0, [(at, 4, k) for k in range(4)], (min(xs), min(ys), high, max(xs), max(ys), low))

    s, groups = spatial.sections(out)[0], {}
    for p in _drawn(road, pieces, looks, rings, tile, bool(aprons)):
        groups.setdefault(s.cell_of([sum(v[k] for v in p.vertices) / p.nv for k in range(3)]), []).append(p)
    for k in sorted(groups):
        out = insert.add_to_cell(out, 0, groups[k])[0]
    return insert.add_polys(out, 0, spares)[0] if spares else out


# ---- looks ----

class _Look(NamedTuple):
    """tmpl, rgb, rect: as decor.faces takes them; slot: the images.Slot of an own picture. That one lies once over
    a piece of the road, a texture once on every tile."""
    tmpl: object
    rgb: tuple = None
    rect: tuple = None
    slot: object = None


def _looks(geo, strasse, images, errors, whole):
    """{"boden": [_Look], "wand": [_Look], "start": [_Look]}, the pieces take them in turn. whole: the points are right."""
    tex, colour, picture = decor.texture_templates(geo), _colour(geo), imgs.poly_template(geo)
    have, out = sorted(tex) + ["farbe:RRGGBB"] * bool(colour), {}
    default, wanted, surfaces = roads.oval()["aussehen"], strasse.get("aussehen", {}), roads.belag(strasse)
    errors += surfaces
    surfaces = [] if surfaces else strasse.get("belag", [])
    if not isinstance(wanted, dict):
        errors.append(T("strasse: aussehen muss ein Objekt mit boden und wand sein (%r).") % (wanted,))
        return out
    for part in ("boden", "wand"):
        styles, out[part] = wanted.get(part, default[part]), []
        if not isinstance(styles, list) or not styles or not all(isinstance(v, str) for v in styles):
            errors.append(NO_LOOK % (part, styles))
            continue
        more = [e[part] for e in surfaces if e.get(part, roads.WHOLE) != roads.WHOLE]
        for where, style in dict.fromkeys([("aussehen", s) for s in styles] + [("belag", s) for s in more]):
            try:
                rgb = visual.parse_color(style)
            except ValueError as e:
                errors.append(T("strasse: %s: %s: %s") % (where, part, e))
                continue
            if style.startswith(imgs.STYLE):
                name = style[len(imgs.STYLE):]
                if name not in images:
                    errors.append(NO_IMAGE % (where, part, name, ", ".join(sorted(images)) or T("keine")))
                elif picture is None:
                    errors.append(NO_IMAGES % (where, part))
            elif not (colour if rgb else style in tex):
                errors.append(NO_STYLE % (where, part, style, ", ".join(have) or T("keine")))
        if errors or not whole:
            continue
        for style in roads.styles(strasse)[part] if surfaces else styles:
            slot = images[style[len(imgs.STYLE):]] if style.startswith(imgs.STYLE) else None
            if slot:
                look = _Look(imgs.retarget(picture, slot), None, (slot.u0, slot.v0, slot.w, slot.h), slot)
            elif visual.parse_color(style):
                look = _Look(colour, visual.parse_color(style))
            else:
                look = _Look(tex[style], None, _rect(geo, style))
            out[part].append(look)
    out["start"] = [_Look(colour, (255, 255, 255))] if colour else []
    return out


def _drawn(road, pieces, looks, rings=(), tile=TILE, lines=False):
    """The visible polygons of the pieces: road, both sides and top of the walls, start line. rings: [(outline of an
    obstacle, the pieces of its storey)]. lines: a line on the ground, in the look of the walls, where there is none."""
    out, points, inside, floors = [], road.points, set(pieces), {}
    for i, ring in road.floors():
        floors.setdefault(i, []).append(ring)
    # both strips on every piece, so that the corners of neighbours meet
    holes = [(r, there, _hole(r)) for r, there in rings]
    strips = {side: [road._edge(side, -STRIP + lap) for lap in (0, LAP)] for side in road.sides}
    shaped = road.banks.pieces if road.banks else ()
    for i in shaped:
        if i in inside:
            out += _side_on(road, i, looks, tile)
    for i in pieces:
        if i in shaped:
            continue
        k, left, right = (i + 1) % len(points), road.floor_left, road.floor_right
        for look, lo, hi in _lengthwise(road, i, looks):
            bands, inner = [], [left, right]
            if not look.rect:                           # a picture stays in one piece
                for side, (far, near) in strips.items():
                    edges, way = ((left, far), (k, i)) if side == "links" else ((far, right), (i, k))
                    back = _faces_camera([edges[side == "rechts"][p] for p in way])
                    bands.append((*edges, FEET if back else WALL_TILE))
                    inner[side == "rechts"] = near
            bands.append((*inner, tile))
            for a, b, size in bands:
                ring = [_between(edge[i], edge[k], t) for edge, t in ((a, lo), (a, hi), (b, hi), (b, lo))]
                out += [q for p in _patch(look, ring, (size, tile), True, floors[i], (lo, hi)) for q in _around(
                    p, [cut for r, there, cut in holes if i in there and p.nv == 4 and _beside(p, r)])]
    for i, side, ring, _, _ in road.seen_walls():
        if i in inside:
            look = looks["wand"][i % len(looks["wand"])]
            near, far = points[i][2], points[(i + 1) % len(points)][2]
            a, b, c, d = foot = [(*p, z) for p, z in zip(ring, (near, far, far, near))]
            high = [road.seen_heights()[side][n] for n in (i, (i + 1) % len(points))]
            e, f, g, h = [(x, y, z - up) for (x, y, z), up in zip(foot, (*high, *high[::-1]))]
            inner, outer = ([b, a, e, f], [d, c, g, h])[::1 if side == "links" else -1]
            if i in shaped:                             # behind the side of a half pipe it begins on top
                up = [road.banks.heights[n] for n in ((i + 1) % len(points), i)][::1 if side == "links" else -1]
                inner = [(x, y, z - round(max(0, h - roads.BEHIND))) for (x, y, z), h in zip(inner[:2], up)] + inner[2:]
            back = _faces_camera(inner)
            if back:                                    # its outer side is never seen, and would hide the figures
                out += _back(look, inner)
            else:
                out += _patch(look, inner, (WALL_TILE,) * 2, False) + _patch(look, outer, (WALL_TILE,) * 2, False)
            out += _patch(look, [h, g, f, e], (BACK_TILE if back else WALL_TILE, WALL_TILE), True)
    for i, _, ring in road.lines() if lines else []:
        if i in inside:
            out += _patch(looks["wand"][i % len(looks["wand"])], ring, (WALL_TILE,) * 2, False)
    return out + _rims(road, inside, looks)


def _side_on(road, i, looks, tile):
    """The faces of a piece of a half pipe, from line to line across the road, and the outside where it has no wall."""
    banks, k, out = road.banks, (i + 1) % len(road.points), []
    rings = [banks.ring(i, n) for n in range(len(banks.lines) - 1)]
    wide = [math.sqrt((r[0][0] - r[3][0]) ** 2 + (r[0][1] - r[3][1]) ** 2) for r in rings]
    for look, lo, hi in _lengthwise(road, i, looks):
        for n, ring in enumerate(rings):
            if wide[n] < 1:                         # no lip where there is no wall
                continue
            parts, lip = drive._pieces(ring)[0], n in (0, len(rings) - 1)
            for part in _patch(look, [_between(ring[a], ring[b], t) for a, b, t in ((0, 1, lo), (0, 1, hi), (3, 2, hi), (3, 2, lo))],
                               (tile, tile), True, parts, (lo, hi), (sum(wide[:n]) / sum(wide), sum(wide[:n + 1]) / sum(wide)),
                               (banks.along(i, tile), 1 if lip else banks.across(n, tile))):
                if lip:                             # else pieces of it cover the top of the wall
                    part.raw[visual.ORDER] = part.raw[visual.ORDER] & ~31 | LIP_LAYER
                out.append(_lit(part, halfpipe.light(ring)))
    for side, line in ("links", 1), ("rechts", len(banks.lines) - 2):
        if side not in road.sides:
            a, b = (banks.lines[line][p] for p in ((i, k) if side == "rechts" else (k, i)))
            foot = [(*p[:2], road.points[q][2]) for p, q in zip((a, b), (i, k) if side == "rechts" else (k, i))]
            face = [*foot, b, a]
            look = looks["boden"][i % len(looks["boden"])]
            if _faces_camera(face):
                out += [_lit(p, .7) for p in _patch(look, face, (tile, tile), False)]
    return out


def _lit(p, bright):
    """A texture in the light of its slope; colours have it already (decor.shade)."""
    if p.textured and bright != 1:
        p.colors = [tuple(min(255, round(c * bright)) for c in rgb) for rgb in p.colors]
        if p.nc > len(p.colors):                    # the last corner has its own elsewhere
            r, g, b = p.colors[0]
            p.raw[6:8], p.raw[14] = bytes((r, g)), b
    return p


def _rims(road, inside, looks):
    """The faces of the slab of a bridge that the camera sees, below the edge of the road or of its wall."""
    out, n = [], len(road.points)
    walls = {(i, side): ring for i, side, ring, _, _ in road.seen_walls()}
    for i in sorted({i for c in road.crossings for i in c.upper} & inside):
        for side, edge in zip(roads.SIDES, (road.left, road.right)):
            ends = [edge[i][:2], edge[(i + 1) % n][:2]]
            if (i, side) in walls:
                ring = walls[i, side]
                ends = [ring[3], ring[2]] if side == "links" else ring[:2]
            a, b = ((*p, road.points[k % n][2]) for p, k in zip(ends, (i, i + 1)))
            if side == "rechts":
                a, b = b, a
            face = [(*a[:2], a[2] + roads.THICK), (*b[:2], b[2] + roads.THICK), b, a]
            look = looks["wand" if (i, side) in walls else "boden"]
            if _faces_camera(face):
                out += _patch(look[i % len(look)], face, (WALL_TILE,) * 2, False)
    return out


def _beside(p, ring):
    """Whether the polygon comes near the outline."""
    lo, hi = ([f(v[k] for v in p.vertices) for k in (0, 1)] for f in (min, max))
    return all(lo[k] < max(q[k] for q in ring) + NEAR and hi[k] > min(q[k] for q in ring) - NEAR for k in (0, 1))


def _hole(outline):
    """[[(a, b, c)]] of the convex parts of an outline, a * x + b * y + c > 0 inside. The road reaches TUCK under the
    outline, but not in between where two parts meet."""
    outline = blocks.clean(outline)
    edges = {frozenset(e) for e in zip(outline, outline[1:] + outline[:1])}
    out = []
    for part in blocks.decompose(outline):
        way, sides = 1 if blocks._area2(part) > 0 else -1, []
        for (x, y), (u, v) in zip(part, part[1:] + part[:1]):
            far = math.sqrt((u - x) ** 2 + (v - y) ** 2)
            a, b = way * (y - v) / far, way * (u - x) / far
            sides.append((a, b, (-TUCK if frozenset(((x, y), (u, v))) in edges else 1) - a * x - b * y))
        out.append(sides)
    return out


def _around(p, holes):
    """The face of the road without the holes under the obstacles (each a _hole), in small pieces."""
    if not holes:
        return [p]
    out = []
    for q in visual.pieces(p, NEAR, NEAR):
        points = [(*v, *(q.uv[i] if q.uv else ())) for i, v in enumerate(q.vertices)]
        parts = [[points[k] for k in (0, 1, 3, 2)]]
        middle = [sum(v[k] for v in points) / 4 for k in (0, 1)]
        # a little larger, but not its texture
        parts[0] = [(*(c + (LIP if c > m else -LIP if c < m else 0) for c, m in zip(v, middle)), *v[2:]) for v in parts[0]]
        for sides in (s for hole in holes for s in hole):
            parts = [part for ring in parts for part in _outside(ring, sides)]
        out += [f for ring in parts for f in _fan(q, ring)]
    return out


def _outside(ring, sides):
    """What a convex ring [(x, y, ...)] has outside of a convex part (_hole), as convex rings that lie LIP over each
    other."""
    out, rest = [], ring
    for side in sides:
        if max(side[0] * v[0] + side[1] * v[1] + side[2] for v in rest) <= 0:       # wholly outside: it stays whole
            return [ring]
        beyond = _half(rest, [-c for c in side])
        out += [beyond] if len(beyond) > 2 else []
        rest = _half(rest, (*side[:2], side[2] + LIP))
    return out


def _half(ring, side):
    """The part of a convex ring where a * x + b * y + c >= 0."""
    a, b, c = side
    at, out = [a * v[0] + b * v[1] + c for v in ring], []
    for (v, f), (w, g) in zip(zip(ring, at), zip(ring[1:] + ring[:1], at[1:] + at[:1])):
        if f >= 0:
            out.append(v)
        if f * g < 0:
            out.append(tuple(m + (n - m) * f / (f - g) for m, n in zip(v, w)))
    return out


def _fan(like, ring):
    """A convex ring as faces with four corners that look like another one."""
    ring = [tuple(map(round, v)) for v in ring]
    ring = [v for v, w in zip(ring, ring[1:] + ring[:1]) if v[:2] != w[:2]]
    out = []
    for i in range(1, len(ring) - 1, 2):
        a, b, c, d = ring[0], ring[i], ring[i + 1], ring[min(i + 2, len(ring) - 1)]
        if blocks._area2([a, b, c, d]) == 0:
            continue
        p = gt.Poly(like.kind, bytes(like.raw))
        p.vertices = [v[:3] for v in (a, b, d, c)]
        if like.uv:
            p.uv = [v[3:] for v in (a, b, d, c)]
        out.append(p)
    return out


def _back(look, face):
    """The faces of a side of a wall that stands behind the figures."""
    if look.rect:
        return _patch(look, face, (BACK_TILE, BACK_FINE), False)
    a, b, c, d = face
    high = [min(p[2] - top[2], BACK_HIGH) for p, top in ((a, d), (b, c))]
    (e, f), (g, h) = ([(*p[:2], p[2] + sign * up + down) for p, up in zip((a, b), high)]
                      for sign, down in ((-1, 0), (1, BELOW)))
    out = _patch(look, [g, h, f, e], (BACK_TILE, 2 * BACK_HIGH + BELOW), False)
    return out + (_patch(look, [e, f, c, d], (BACK_TILE, BACK_HIGH), False) if (e, f) != (d, c) else [])


def _faces_camera(face):
    """Whether the camera sees this side of a wall. It always looks the same way (CAMERA): towards +x and -y."""
    (ax, ay, _), (bx, by, _) = face[:2]
    return bx - ax + by - ay < 0


def _lengthwise(road, i, looks):
    """[(look, begin, end)] of a piece of the road, as parts of its length. The start line is cut into the road: the
    game paints by depth, and on top of the road it vanished under it when the road ran towards -x."""
    look, size, total = looks["boden"][i % len(looks["boden"])], road._sums[i + 1] - road._sums[i], road._sums[-1]
    parts = [(look, 0, size)]
    for begin in (road._start - road._sums[i] + lap for lap in (-total, 0, total)):
        lo, hi = max(0, begin), min(size, begin + STRIPE * roads.UNIT)
        if looks["start"] and lo < hi:
            parts = [(look, 0, lo), (looks["start"][0], lo, hi), (look, hi, size)]
    return [(l, Fraction(lo, size), Fraction(hi, size)) for l, lo, hi in parts if lo < hi]


def _between(p, q, t):
    return tuple(_round(a * t.denominator + (b - a) * t.numerator, t.denominator) for a, b in zip(p, q))


def _patch(look, ring, tile, level, floors=None, part=(0, 1), over=None, count=None):
    """gt.Poly faces of a quad with the look, on the side its ring shows (decor.normal), in tiles of at most this
    size (a-b, a-d). ring: of a level one near left, far left, far right, near right as seen in driving direction; of a wall
    right, left, top left, top right as seen from outside. floors: the rings whose planes give the heights. part: from
    where to where along the road the quad has the own picture, over: the same across the road, count: so many tiles, so that
    neighbours share their corners."""
    a, b, c, d = ring
    n, m = count or (max(1, -(-math.isqrt(max(sum((q - p) ** 2 for p, q in zip(*e)) for e in edges)) // size))
            for size, edges in zip(tile, (((a, b), (d, c)), ((a, d), (b, c)))))

    def corner(i, j):
        """The point i of n along a-b and j of m along a-d."""
        p = [_round(v * (n - i) * (m - j) + w * i * (m - j) + x * i * j + y * (n - i) * j, n * m)
             for v, w, x, y in zip(a, b, c, d)]
        if floors and len(floors) > 1 and not (count and j in (0, m)):
            p[2] = _height(floors, *p[:2])
        return p

    def texel(i, j):
        columns, rows = (n, m) if look.slot else (1, 1)
        lo, hi = part if look.slot else (0, 1)
        along = lo + (hi - lo) * Fraction(i, columns)
        across, up = ((j, rows), (along.numerator, along.denominator)) if level else ((columns - i, columns), (j, rows))
        u, v, w, h = look.rect
        if over and look.slot:
            u, across = u + round((w - 1) * (over[0] + (over[1] - over[0]) * across[0] / across[1])), (0, 1)
        return u + _round((w - 1) * across[0], across[1]), v + _round((h - 1) * (up[1] - up[0]), up[1])

    out = []
    for i in range(n):
        for j in range(m):
            face = {"v": [corner(i + p, j + q) for p, q in ((0, 0), (1, 0), (1, 1), (0, 1))]}
            if look.rect:
                at = (i, j) if look.slot else (0, 0)
                face["uv"] = [texel(at[0] + p, at[1] + q) for p, q in ((0, 0), (1, 0), (1, 1), (0, 1))]
            if decor.normal(face["v"]):                     # none at the tip of a bend
                out += decor.faces(face, look.tmpl, look.rgb, look.rect, both=False)
    return blockcut.split(out, look.slot) if look.slot else out


def _height(triangles, x, y):
    """z of the road at a point of a piece that is cut into two triangles."""
    ring = max(triangles, key=lambda r: min(roads._turn(p, q, (x, y)) for p, q in zip(r, r[1:] + r[:1])))
    a, n = ring[0], roads._normal(*ring)
    return a[2] - _round(n[0] * (x - a[0]) + n[1] * (y - a[1]), n[2])


def _round(v, n):
    return (2 * v + n) // (2 * n)
