"""Walls end below the floors above them (part 16).

The game tests a wall for feet from REACH over the upper edge of its box to BELOW under its lower edge
(0x8008A1FC), whatever lies between: what stands under a bridge is a wall on top of it as well. So the box of a wall
under a floor gets another z min, the limit + REACH: it holds feet up to GAP under the floor, and always up to its
real upper edge, so on a floor that it passes through it stays a wall. That may make z min larger than z max; the game
does not mind (driven, part 16). The whole box has one limit: beside the floor as well the wall holds nothing higher.
Smaller z is higher; whole numbers and fractions only. Messages are German.
"""
import math
import struct

from . import blocks as blockmod, bridge, drive, gt, headroom, objects, spatial
from .ground import Ground
from .sections import EDGE, STEP_WARN, _all, _edge, _normal, _outline, _plane
from .sprache import T

REACH, BELOW = objects.Z_BELOW, objects.Z_ABOVE
GAP = 100
# Types of the original boxes that get a limit; () leaves every original wall as it is. Of the original boxes with a
# wall chain and no cap all 399 are of type 1: on the 41 tracks 6 and 7 always have a cap when they have a chain.
ORIGINAL = (1,)
JUMP = 610                  # a figure jumps 600 to 608 high (driven, part 16) and gets over a limit lower than this
THROUGH = T("Hindernis %d ragt durch %s und sperrt auch oben.")
BESIDE = T("Hindernis %d ragt unter %s hervor: Daneben kann man es überspringen. In zwei Hindernisse teilen, eines "
           "darunter und eines daneben.")
WALL_BESIDE = T("Originalwand bei (%d, %d) ragt unter %s hervor: Daneben kann man sie überspringen. %s mindestens %d "
                "über %s legen, wenn das nicht sein soll.")
NEW_WALL_BESIDE = T("Straßenwand bei (%d, %d) ragt unter %s hervor: Daneben kann man sie überspringen. %s mindestens "
                    "%d über %s legen, wenn das nicht sein soll.")
# under it, over it: of the game, and of a new track, which has nothing of an original
ROADS = (T("der Originalstraße"), T("die Originalstraße")), (T("der Straße"), T("die Straße"))
FLOOR = T("den Boden der Wand")
LOWER = T("die Fläche darunter")                    # another storey of the same entry


def _seen(surface):
    """The outline (x, y) of a surface that is not upright, counter-clockwise."""
    ring = blockmod.clean([p[:2] for p in surface])
    return ring if blockmod._area2(ring) > 0 else ring[::-1]


def _enters(pieces, surface):
    """True when a piece reaches more than EDGE into the surface: rounded corners do not, as in drive.clearance."""
    ring = _seen(surface)
    inner = [(_edge(p, q, EDGE), False) for p, q in zip(ring, ring[1:] + ring[:1])]
    return any(_all(p, inner) for p in pieces)


def _shared(pieces, base, surfaces):
    """[(number, z of the lowest point, z of the highest)] of the surfaces that a piece _enters, in the part they
    share, but for those of the floor that a wall at base stands on."""
    points, out = [v for p, _ in pieces for v in p], []
    lo, hi = ([f(p[k] for p in points) for k in (0, 1)] for f in (min, max))
    for i, surface in enumerate(surfaces):
        if any(max(p[k] for p in surface) <= lo[k] or min(p[k] for p in surface) >= hi[k] for k in (0, 1)):
            continue
        n = _normal(surface[0], surface[1], surface[-1])            # the game's plane, as in drive.clearance
        if not n[2]:
            continue
        a, b, c = _plane(surface[0], n)
        inside = [(f, False) for f in _outline(surface)]            # strict: what is left has an area
        heights = [a * x + b * y + c for p in pieces for part in [_all(p, inside)] if part for x, y in part[0]]
        if heights and base - min(heights) > STEP_WARN and _enters(pieces, surface):
            out.append((i, math.floor(max(heights)), min(heights)))         # rounded as in drive.clearance
    return out


def over(ring, top, base, surfaces):
    """(limit, through) for a wall over the outline ring with the upper edge top on a floor at base. limit: z of the
    highest feet that it still holds below the surfaces over it, None without any that it reaches; never below top, so
    a wall that passes through one surface still ends below the next. through: number of the first surface that it
    passes through, or None. surfaces: rings (x, y, z) of floors.
    Each counts when the outline _enters it, with the part that they share: a wall split along a slanting edge of a
    bridge would else have a limit beside it too. At most STEP_WARN higher than base it belongs to the floor the wall
    stands on, also over the top of a low wall. Else it is over the wall when all of it lies higher than top; of those
    the lowest gives the limit. Else the wall passes through it."""
    pieces = [(p, []) for p in blockmod.decompose(ring)]
    lowest = through = None
    for i, low, _ in _shared(pieces, base, surfaces):
        if low < top:
            lowest = low if lowest is None else max(lowest, low)
        elif through is None:
            through = i
    if lowest is None or lowest < top - REACH:
        return None, through
    return min(lowest + GAP, top), through


def highest(top, limit):
    """z of the highest feet that a wall with this limit (over) holds. z min of its box has to be a s16."""
    return top - REACH if limit is None else min(limit, 32767 - REACH)


def beside(rings, top, base, reach, surfaces, own, ceilings=None):
    """(number of the surface that gives a wall its limit, number of the surface from which figures jump over the wall
    next to it or None for the floor of the wall); None when they cannot.
    rings: the outlines of the wall; reach: z of the highest feet it holds; own: the drive.Faces that come first in
    surfaces; ceilings: only so many of the surfaces give limits (all); the rest as for over.
    Figures jump from the highest place at the wall: its floor, or the highest point of a surface it passes through.
    Not from one of the bridge (bridge.groups) that gives the limit: its ramp would always be near its slab.
    Under a surface the head stops at it before the feet are higher than reach. That needs a surface over the wall at
    most HEAD higher than reach: an own one with its lowest point, where its level underside begins; a solid own one
    leaves no room at all. What they leave open of the outline (but for EDGE) is where the figure gets over."""
    from . import stand                             # see apply
    if reach == top - REACH:                        # no limit
        return None
    pieces = [p[::-1] for ring in rings for p in blockmod.decompose(ring)]
    shared = _shared([(p, []) for p in pieces], base, surfaces)
    above = [v for v in shared if v[1] < top and (ceilings is None or v[0] < ceilings)]
    if not above:
        return None
    lowest = max(above, key=lambda v: (v[1], -v[0]))[0]
    same = next((g for g in bridge.groups(own) if lowest in g), ())             # () for a road of the track
    start, floor = min(((high, i) for i, low, high in shared if low >= top and i not in same), default=(base, None))
    if start - reach >= JUMP:
        return None
    roofs = []
    for i, _, high in above:
        if i < len(own):
            high = max(p[2] for p in surfaces[i]) if own[i].open else reach
        if high >= reach - headroom.HEAD:
            roofs.append(_seen(surfaces[i]))
    return None if stand._lies_on(pieces, roofs) else (lowest, floor)


def _original(o, base, polys, surfaces):
    """The limit of a wall of the track, or None. Its outline are the polygons at the leaves of its chain, which may
    cover less than its box; the lowest limit over any of them is that of the whole box."""
    limits = [over([p[:2] for p in ring], o.bbox[2], o.bbox[5], surfaces)[0]
              for ring, _, _ in headroom._leaves(o, 0x40, base, polys)]
    return max((v for v in limits if v is not None), default=None)


def apply(payload, blocks, drive_entries, count):
    """(payload, hints) with the limits of the obstacles ("blocks" of track.json, all of them built) and of the
    original walls under own floors ("befahrbar"). Only z min of such boxes changes, no byte moves. Comes after
    everything else that looks at the boxes. count: objects of each original section without the project's own."""
    from . import stand                             # here: it needs this module
    own = drive.faces(drive_entries)
    surfaces = [f.ring for f in own]
    aside, ground = [], None
    stands = stand.on_track(payload, blocks, drive_entries, aside)
    new = stand.new_track(payload)
    under_road, over_road = ROADS[new]
    hints = [THROUGH % (s.number, drive._name(own[i].where)) for s, i in stands if i is not None]
    hints += [BESIDE % (n, under_road if i is None else drive._name(own[i].where)) for n, i in aside]
    if not stands and not own:
        return payload, []
    todo = {}                                       # {box of an obstacle: z of the highest feet it holds}
    for s, _ in stands:
        if s.low is not None:
            for piece in [p for _, p in s.on.boxes] if isinstance(s.on, stand.OnRoad) else blockmod.decompose(s.ring):
                todo.setdefault((frozenset(piece), s.top, s.low), []).append(s.reach)
    secs, polys, out = spatial.sections(payload), objects._poly_at(gt.Geometry(payload)), bytearray(payload)
    for o in objects.read(payload):
        if list(o.trees) != [0x40]:
            continue
        if o.section < len(count) and o.index < count[o.section]:
            if o.type not in ORIGINAL:
                continue
            reach = highest(o.bbox[2], _original(o, objects._base(secs[o.section]), polys, surfaces))
            if reach != o.bbox[2] - REACH:          # it has a limit
                leaves = headroom._leaves(o, 0x40, objects._base(secs[o.section]), polys)
                rings = [[p[:2] for p in ring] for ring, _, _ in leaves]
                ground = ground or Ground(payload)
                found = beside(rings, o.bbox[2], o.bbox[5], reach,
                               surfaces + stand.roads(ground, o.bbox[:2], o.bbox[3:5], surfaces), own, len(own))
                if found:
                    x, y = ((o.bbox[k] + o.bbox[k + 3]) // 2 for k in (0, 1))
                    name, i = drive._name(own[found[0]].where), found[1]
                    floor = FLOOR if i is None else drive._name(own[i].where) if i < len(own) else over_road
                    hints.append((NEW_WALL_BESIDE if new else WALL_BESIDE) % (
                        x, y, name, name, JUMP + GAP, LOWER if floor == name else floor))
        else:                                       # the carriers of a piece have just its corners
            corners = frozenset(v[:2] for r in o.refs for v in polys[r].vertices)
            reach = todo[corners, o.bbox[2], o.bbox[5]].pop(0)
        struct.pack_into("<h", out, o.offset + 4, reach + REACH)
    return bytes(out), hints
