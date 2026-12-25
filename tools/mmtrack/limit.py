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

from . import blocks as blockmod, drive, gt, headroom, objects, spatial
from .sections import EDGE, STEP_WARN, _all, _edge, _normal, _outline, _plane

REACH, BELOW = objects.Z_BELOW, objects.Z_ABOVE
GAP = 100
# Types of the original boxes that get a limit; () leaves every original wall as it is. Of the original boxes with a
# wall chain and no cap all 399 are of type 1: on the 41 tracks 6 and 7 always have a cap when they have a chain.
ORIGINAL = (1,)
THROUGH = "Hindernis %d ragt durch %s und sperrt auch oben."


def _enters(pieces, surface):
    """True when a piece reaches more than EDGE into the surface: rounded corners do not, as in drive.clearance."""
    ring = [p[:2] for p in surface]
    ring = ring if blockmod._area2(ring) > 0 else ring[::-1]
    inner = [(_edge(p, q, EDGE), False) for p, q in zip(ring, ring[1:] + ring[:1]) if p != q]
    return any(_all(p, inner) for p in pieces)


def over(ring, top, base, surfaces):
    """(limit, through) for a wall over the outline ring with the upper edge top on a floor at base. limit: z of the
    highest feet that it still holds below the surfaces over it, None without any that it reaches; never below top, so
    a wall that passes through one surface still ends below the next. through: number of the first surface that it
    passes through, or None. surfaces: rings (x, y, z) of floors.
    Each counts with the part that shares an area with the outline. At most STEP_WARN higher than base it belongs to
    the floor the wall stands on, also over the top of a low wall. Else it is over the wall when all of it lies higher
    than top; of those the lowest gives the limit. Else the wall passes through it when the outline _enters it."""
    pieces = [(p, []) for p in blockmod.decompose(ring)]
    lo, hi = ([f(p[k] for p in ring) for k in (0, 1)] for f in (min, max))
    lowest = through = None
    for i, surface in enumerate(surfaces):
        if any(max(p[k] for p in surface) <= lo[k] or min(p[k] for p in surface) >= hi[k] for k in (0, 1)):
            continue
        n = _normal(surface[0], surface[1], surface[-1])            # the game's plane, as in drive.clearance
        if not n[2]:
            continue
        a, b, c = _plane(surface[0], n)
        inside = [(f, False) for f in _outline(surface)]            # strict: what is left has an area
        heights = [a * x + b * y + c for p in pieces for part in [_all(p, inside)] if part for x, y in part[0]]
        if not heights or base - min(heights) <= STEP_WARN:
            continue
        low = math.floor(max(heights))                              # rounded as in drive.clearance
        if low < top:
            lowest = low if lowest is None else max(lowest, low)
        elif through is None and _enters(pieces, surface):
            through = i
    if lowest is None or lowest < top - REACH:
        return None, through
    return min(lowest + GAP, top), through


def highest(top, limit):
    """z of the highest feet that a wall with this limit (over) holds. z min of its box has to be a s16."""
    return top - REACH if limit is None else min(limit, 32767 - REACH)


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
    stands = stand.on_track(payload, blocks, drive_entries)
    if not stands and not own:
        return payload, []
    todo = {}                                       # {box of an obstacle: z of the highest feet it holds}
    for s, _ in stands:
        if s.low is not None:
            for piece in blockmod.decompose(s.ring):
                todo.setdefault((frozenset(piece), s.top, s.low), []).append(s.reach)
    secs, polys, out = spatial.sections(payload), objects._poly_at(gt.Geometry(payload)), bytearray(payload)
    for o in objects.read(payload):
        if list(o.trees) != [0x40]:
            continue
        if o.section < len(count) and o.index < count[o.section]:
            if o.type not in ORIGINAL:
                continue
            reach = highest(o.bbox[2], _original(o, objects._base(secs[o.section]), polys, surfaces))
        else:                                       # the carriers of a piece have just its corners
            corners = frozenset(v[:2] for r in o.refs for v in polys[r].vertices)
            reach = todo[corners, o.bbox[2], o.bbox[5]].pop(0)
        struct.pack_into("<h", out, o.offset + 4, reach + REACH)
    return bytes(out), [THROUGH % (s.number, drive._name(own[i].where)) for s, i in stands if i is not None]
