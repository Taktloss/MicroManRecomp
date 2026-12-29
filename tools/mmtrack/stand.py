"""What an obstacle of track.json ("blocks") stands on, and the heights at which the game tests it (Stand, read).
"boden" is the name of an entry of "befahrbar"; without it the obstacle stands on a level floor of the track, on a new
track (base.py) on the road.

With "boden" it lies wholly on the faces of that entry that become floor, and those it covers lie in one plane: the
level upper edge and the box know only one floor. It covers a face when it reaches more than EDGE into it, as in
drive.clearance, or an obstacle at the foot of a ramp would lie over a bend. The outline may reach EDGE beyond the
faces, and gaps between them may be as wide: rounded corners lie a fraction beside a slanting edge. Where the faces
it covers do not carry it alone, those it only shares an area with count as well: a ramp may be cut into strips that
are too narrow to reach into.
Where the road of a new track leads over itself, "ebene": "unten" puts it on the lower way, else it stands on the
upper one; where only one carries it, on that.
On the road of a new track it may also lie over bends and seams: nobody there chooses where the pieces end. Its lower
edge is level, at the lowest point of the road under it, its height counts from the highest.
The same holds on every ground of a circuit of the game with "bodenhoehe": z, that of the floor below its middle when
it was put there; it stands on the floor nearest to that height. Without the field only level floors carry it there.
Messages are German, without the obstacle's name.
"""
import math
import struct
from fractions import Fraction
from typing import NamedTuple

from . import blocks, drive, gt, limit, objects, spatial
from .ground import Ground
from .road import THICK
from .sections import CLEAR, EDGE, _all, _edge, _minus, _normal, _plane
from .sprache import T

UNKNOWN = T("Den Boden %s gibt es nicht.")
TWICE = T("Der Name %s kommt mehrmals vor; Boden umbenennen.")
BESIDE = T("liegt nicht ganz auf %s; verschieben oder kleiner machen.")
THE_ROAD = T("der Straße")
NARROW = T("liegt über mehreren Abschnitten der Straße; in zwei Hindernisse teilen.")
ROOF = T("Hindernis %d: Unter der Brücke ist es zu hoch, erlaubt sind hier höchstens %d.")
ASIDE = 300                 # so far around an obstacle pieces tells the storeys of a road that leads over itself
OVERHANG = 256              # an obstacle reaches at most so far beyond its section, half of what the game tests
BEND = T("liegt über einem Knick von %s; dort teilen.")


class On(NamedTuple):
    """The floor under an obstacle. faces: the numbers (drive.faces) of those it covers; plane: (a, b, c),
    z = a * x + b * y + c; low, high: z of the lowest and the highest point of the floor under the outline."""
    name: str
    faces: list
    plane: tuple
    low: int
    high: int

    def at(self, x, y):
        """z of the floor at the point, rounded down as in drive.clearance."""
        return _height(self.plane, x, y)


class OnRoad(NamedTuple):
    """The road of a new track under an obstacle, like On. rings: of the pieces it covers; section: where its visible
    faces go; boxes: [(section, convex piece of the outline)], where the game tests it; most: the greatest height where
    the road leads over it once more, else None."""
    name: str
    rings: list
    low: int
    high: int
    section: int
    boxes: list
    most: int = None

    def at(self, x, y):
        """z of the road at the point, rounded down; beside it that of the nearest piece."""
        def inside(ring):
            return min(Fraction(a * x + b * y + c) / (abs(a) + abs(b)) for a, b, c in _sides(ring))
        over = [r for r in self.rings if inside(r) > 0]     # the side of a half pipe lies above the floor
        return min(_height(_plane(r[0], _normal(r[0], r[1], r[-1])), x, y) for r in over or [max(self.rings, key=inside)])


class Stand(NamedTuple):
    """An obstacle as the game tests it. number: in "blocks", from 1; ring: its outline; section: of the floor of the
    track it stands on, None on an own floor (the build chooses it); on: the own floor (On), the road of a new track
    (OnRoad), or None; low: z of its lower
    edge; top: z of its real upper edge; reach: z of the highest feet it holds, with the limit (limit.py) where a
    floor lies above it (never below top: it stays a wall on a floor that it passes through). All None but number and
    ring when it is not clear what it stands on."""
    number: int
    ring: list
    section: int
    on: On
    low: int
    top: int
    reach: int

    def touches(self, z, other=None):
        """True when the obstacle is a wall for feet at the height z, or anywhere from z to other; always when its
        floor is not clear."""
        high, deep = sorted((z, z if other is None else other))
        return self.low is None or self.reach <= deep and high <= self.low + limit.BELOW


def _height(plane, x, y):
    return math.floor(plane[0] * x + plane[1] * y + plane[2])


def _rings(name, entries):
    """[{number: ring}] of the faces of every entry with the name. One entry after the other: the name in a
    bridge.Face may also be the number of an entry without one."""
    out, end = [], 0
    for d in entries if isinstance(entries, list) else []:
        rings = [f.ring for f in drive.faces([d])]
        if isinstance(d, dict) and isinstance(name, str) and d.get("name") == name:
            out.append(dict(enumerate(rings, end)))
        end += len(rings)
    return out


def _fitted(points):
    """(a, b, c) of the plane z = a * x + b * y + c with the least squares of the distances in z, exact."""
    mx, my, mz = (Fraction(sum(p[k] for p in points), len(points)) for k in range(3))

    def of(i, k):
        return sum((p[i] - (mx, my, mz)[i]) * (p[k] - (mx, my, mz)[k]) for p in points)
    xx, xy, yy, xz, yz = of(0, 0), of(0, 1), of(1, 1), of(0, 2), of(1, 2)
    det = xx * yy - xy * xy                             # > 0: the corners of a floor are not in one line
    a, b = (xz * yy - yz * xy) / det, (yz * xx - xz * xy) / det
    return a, b, mz - a * mx - b * my


def _common_plane(rings):
    """A plane from which no corner of the rings is more than 1 away (rounding, as in drive._pieces), or None.
    That of a face if one will do, as the game takes the height from it (drive._carrier). The rounded corners of a
    small one say little about a long ramp cut into many: then the one that fits all corners best."""
    points = [v for r in rings for v in r]
    planes = [_plane(r[0], _normal(r[0], r[1], r[-1])) for r in rings]
    for a, b, c in planes + [_fitted(points)]:
        if all((a * x + b * y + c - z) ** 2 <= a * a + b * b + 1 for x, y, z in points):
            return a, b, c
    return None


def _grown(ring, margin):
    """The conditions for sections._all of the ring with its edges moved out by the margin (in when negative)."""
    return [(_edge(p, q, -margin), True) for p, q in zip(ring, ring[1:] + ring[:1])]


def _lies_on(pieces, rings):
    """True when the pieces of the outline, counter-clockwise, lie on the rings but for EDGE. The rings moved out by
    EDGE hold them; that alone would close gaps of twice the width, so what is further inside a piece has to lie on
    the rings moved out by half of it."""
    inner = [_all((p, []), _grown(p, -EDGE)) for p in pieces]
    for left, margin in ([(p, []) for p in pieces], EDGE), ([p for p in inner if p], Fraction(EDGE, 2)):
        for ring in rings:
            left = _minus(left, _grown(ring, margin))
        if left:
            return False
    return True


def _covered(pieces, rings, margin):
    """{number: ring} of the rings into which a piece of the outline reaches more than -margin."""
    # strict conditions: what is left has an area
    return {i: r for i, r in rings.items()
            if any(_all((p, []), [(f, False) for f, _ in _grown(r, margin)]) for p in pieces)}


def on_floor(block, drive_entries):
    """(On, None) for an obstacle with "boden" and a valid outline (blocks.problems), or (None, message).
    drive_entries: "befahrbar" of track.json."""
    name = block["boden"]
    found = _rings(name, drive_entries)
    if len(found) != 1:
        return None, (TWICE if found else UNKNOWN) % name
    pieces, rings = [p[::-1] for p in blocks.decompose(block["polygon"])], found[0]
    for margin in (-EDGE, 0):               # 0: when those it reaches so far into do not carry it, or there are none
        covered = _covered(pieces, rings, margin)
        if covered and _lies_on(pieces, covered.values()):
            break
    if not covered or not _lies_on(pieces, rings.values()):
        return None, BESIDE % name
    plane = _common_plane(list(covered.values()))
    if plane is None:
        return None, BEND % name
    heights = [_height(plane, x, y) for x, y in blocks.clean(block["polygon"])]
    return On(name, list(covered), plane, max(heights), min(heights)), None


def reached(block, entry):
    """(lowest, highest) z of the faces of an entry of "befahrbar" where the block with a valid outline
    (blocks.problems) covers them, or None where it is only beside them. Unlike on_floor also for an outline that
    reaches over the edge or a bend: Blender's export finds out with it which floor the obstacle is meant for."""
    return under(block, [f.ring for f in drive.faces([entry])])


def under(block, rings):
    """As reached, with the rings of the faces themselves."""
    pieces, rings = [p[::-1] for p in blocks.decompose(block["polygon"])], dict(enumerate(rings))
    covered = _covered(pieces, rings, -EDGE)
    if not covered and _lies_on(pieces, rings.values()):        # a very small one, as in on_floor
        covered = _covered(pieces, rings, 0)
    heights = []
    for ring in covered.values():
        a, b, c = _plane(ring[0], _normal(ring[0], ring[1], ring[-1]))
        for p in pieces:
            part = _all((p, []), [(f, False) for f, _ in _grown(ring, 0)])
            heights += [a * x + b * y + c for x, y in part[0]] if part else []
    return (max(heights), min(heights)) if heights else None


def problem(block, drive_entries):
    """The message of on_floor, but None where entries with the name are malformed or without any floor themselves:
    drive.apply reports that, and it says nothing about the obstacle."""
    if drive_entries is not None and not isinstance(drive_entries, list):
        return None
    errors = []
    drive._entries([d for d in drive_entries or [] if isinstance(d, dict) and d.get("name") == block["boden"]], errors)
    return None if errors else on_floor(block, drive_entries)[1]


def new_track(payload):
    """True for a track that base.py made: its section 0 is a net that draws nothing. No stock track has that."""
    s = spatial.sections(payload)[0]
    return not s.cells and [o.type for o in objects.read(payload) if o.section == 0] == [2]


def _sides(ring):
    """[(a, b, c)], a * x + b * y + c >= 0 inside, for a ring of either direction."""
    return [f for f, _ in _grown([p[:2] for p in ring] if blocks._area2([p[:2] for p in ring]) > 0
                                 else [p[:2] for p in ring[::-1]], 0)]


def lie(ring, seen, rings, below=False):
    """(lowest z under the outline ring, highest under what is drawn of it, seen, greatest height as OnRoad.most) on the
    rings of the road, as on_road takes them, or None where what is drawn does not lie wholly on the road."""
    pieces, drawn = ([p[::-1] for p in blocks.decompose(r)] for r in (ring, seen))
    every = _turned(rings)
    chosen = storey(seen, every, below)
    if chosen is None:
        return None
    rings = {i: every[i] for i in chosen}
    low, high = (find(_heights(p, _covered(p, rings, 0))) for find, p in ((max, pieces), (min, drawn)))
    return math.floor(low), math.floor(high), _most(pieces, every, chosen, math.floor(high))


def _turned(rings):
    """The rings counter-clockwise."""
    return [r if blocks._area2([p[:2] for p in r]) > 0 else r[::-1] for r in rings]


def _linked(rings, circuit=False):
    """[[number]] of the rings that hang together: two ways of a road that leads over itself share no corner. circuit: of
    one of the game; on a new road the sides of a half pipe also hang on the floor on which their feet stand."""
    out = []                                            # [(numbers, corners)]
    for i, ring in enumerate(rings):
        mine = [s for s in out if not s[1].isdisjoint(ring)]
        out = [s for s in out if s not in mine] + [(
            [k for s in mine for k in s[0]] + [i], set(ring).union(*(s[1] for s in mine)))]
    k = 0
    while not circuit and k < len(out):
        other = next((o for o in out if o is not out[k] and (_stands(out[k][1], o[0], rings) or _stands(o[1], out[k][0], rings))), None)
        if other is None:
            k += 1
            continue
        both = (out[k][0] + other[0], out[k][1] | other[1])
        out, k = [o for o in out if o is not out[k] and o is not other] + [both], 0
    return sorted(sorted(numbers) for numbers, _ in out)


def _stands(corners, numbers, rings):
    """Whether one of the corners lies on one of the rings, but for rounding. Two storeys are always further apart."""
    for i in numbers:
        r = rings[i]
        a, b, c = _plane(r[0], _normal(r[0], r[1], r[-1]))
        if any(abs(a * x + b * y + c - z) <= 2 and all(u * x + v * y + w >= 0 for u, v, w in _sides(r)) for x, y, z in corners):
            return True
    return False


def storeys(seen, rings, circuit=False):
    """[[number of a ring]] of every storey of the road that carries the whole outline, the upper one first. rings: those
    of the road around it, counter-clockwise."""
    drawn, out = [p[::-1] for p in blocks.decompose(seen)], []
    for numbers in _linked(rings, circuit):
        there = {i: rings[i] for i in numbers}
        under_ = _covered(drawn, there, 0)
        if under_ and _lies_on(drawn, there.values()):
            out.append((min(_heights(drawn, under_)), numbers))
    return [numbers for _, numbers in sorted(out)]


def storey(seen, rings, below):
    """The one of storeys on which an obstacle stands, below: with "ebene": "unten". None when none carries it."""
    found = storeys(seen, rings)
    return found[-1 if below else 0] if found else None


def pieces(road, seen, below):
    """The pieces of the road (road.Road) that belong to the storey on which an obstacle with this outline stands: all
    but those that lie nearer, along the road, to another storey around it."""
    n = len(road.points)
    if not road.crossings:
        return frozenset(range(n))
    lo, hi = ([f(p[k] for p in seen) + by for k in (0, 1)] for f, by in ((min, -ASIDE), (max, ASIDE)))
    near = [(i, r) for i, r in road.floors() if blocks._area2([p[:2] for p in r]) and all(
        min(p[k] for p in r) <= hi[k] and max(p[k] for p in r) >= lo[k] for k in (0, 1))]
    rings = _turned([r for _, r in near])
    chosen = storey(seen, rings, below)
    if chosen is None:
        return frozenset(range(n))
    own = {near[k][0] for k in chosen}
    others = {near[k][0] for numbers in _linked(rings) if numbers != chosen for k in numbers}

    def far(i, those):
        return min((min((i - k) % n, (k - i) % n) for k in those), default=n)
    return frozenset(i for i in range(n) if far(i, own) <= far(i, others))


def _most(parts, rings, chosen, high):
    """OnRoad.most for the convex pieces of an outline on the storey chosen, whose highest point is high."""
    above = [z for numbers in _linked(rings) if numbers != chosen
             for z in _heights(parts, _covered(parts, {i: rings[i] for i in numbers}, 0)) if z < high]
    return high - math.ceil(max(above)) - THICK - CLEAR if above else None


def _heights(parts, faces):
    """The z of the faces {number: ring} at the corners of what the parts cover of them."""
    for r in faces.values():
        a, b, c = _plane(r[0], _normal(r[0], r[1], r[-1]))
        yield from (a * x + b * y + c for p in parts for part in [_all((p, []), _grown(r, 0))] if part
                    for x, y in part[0])


def _nearest(seen, rings, near):
    """The one of storeys whose height under the outline is nearest to near."""
    drawn = [p[::-1] for p in blocks.decompose(seen)]

    def far(numbers):
        zs = list(_heights(drawn, _covered(drawn, {i: rings[i] for i in numbers}, 0)))
        return max(min(zs) - near, near - max(zs), 0), abs(min(zs) + max(zs) - 2 * near)
    return min(storeys(seen, rings, True), key=far, default=None)


def ground_at(ground, x, y, near):
    """z of the ground (Ground) at the point that is nearest to the height near, or None."""
    return min((z for z, _, _ in ground.column(x, y)), key=lambda z: (abs(z - near), z), default=None)


def on_road(payload, ground, ring, own=(), seen=None, below=False, near=None):
    """(OnRoad, None) for the outline ring (blocks._read) on the road of a new track, or (None, message). payload,
    ground (Ground): the track, own: the rings of the own floors, which may be built into it already. seen:
    what is drawn of it (blocks.bodies), which has to lie on the road and from which its height counts; the ring may
    reach beyond. below: where the road leads over itself, on its lower way. near: on a circuit of the game, on the
    ground nearest to this height; there level planes count as well, each for itself, and what
    lies above limits nothing: steps and tables of a circuit often reach over a corner of the outline."""
    seen = seen or ring
    lo, hi = ([f(p[k] for p in ring) for k in (0, 1)] for f in (min, max))
    corners = [set(r) for r in own]
    faces = [(r if blocks._area2([p[:2] for p in r]) > 0 else r[::-1], sec) for r, sec in ground.road(lo, hi)
            if not any(c.issuperset(r) for c in corners)]
    if near is not None:
        faces += [([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], sec) for z, sec, x0, y0, x1, y1 in ground.planes
                  if x0 <= lo[0] and y0 <= lo[1] and x1 >= hi[0] and y1 >= hi[1]]
    pieces, drawn = ([p[::-1] for p in blocks.decompose(r)] for r in (ring, seen))
    every = [r for r, _ in faces]
    chosen = storey(seen, every, below) if near is None else _nearest(seen, every, near)
    if chosen is None:
        return None, BESIDE % THE_ROAD
    rings = {i: every[i] for i in chosen}
    covered, under_ = _covered(pieces, rings, 0), _covered(drawn, rings, 0)
    boxes = _boxes(payload, [p[::-1] for p in pieces], {i: faces[i] for i in covered})
    if boxes is None:
        return None, NARROW
    middle = [Fraction(a + b, 2) for a, b in zip(lo, hi)]

    def far(i):
        r = faces[i][0]
        return sum((sum(p[k] for p in r) / Fraction(len(r)) - middle[k]) ** 2 for k in (0, 1)), i
    high = math.floor(min(_heights(drawn, under_)))
    return OnRoad(THE_ROAD, list(covered.values()), math.floor(max(_heights(pieces, covered))), high,
                  faces[min(covered, key=far)][1], boxes,
                  _most(pieces, every, chosen, high) if near is None else None), None


def _boxes(payload, pieces, faces):
    """OnRoad.boxes of the convex pieces: each in a section beyond which it does not reach too far. One that does so
    everywhere is cut where two sections of the road meet. faces: {number: (ring, section)} of those under it. None
    when that does not help."""
    secs, out, todo = spatial.sections(payload), [], [(p, 0) for p in pieces]
    seams = [(p, q) for r, s in faces.values() for p, q in zip(r, r[1:] + r[:1])
             if any(s < t and {p[:2], q[:2]} <= {v[:2] for v in other} for other, t in faces.values())]

    def over(piece, section):
        lo, hi = (struct.unpack_from("<hh", payload, secs[section].offset + at) for at in (0x5C, 0x94))
        return max(max(lo[k] - p[k], p[k] - hi[k]) for p in piece for k in (0, 1))
    while todo:
        piece, depth = todo.pop(0)
        far, section = min((max(over(piece, s), 0), s) for s in {s for _, s in faces.values()})
        if far <= OVERHANG:
            out.append((section, piece))
            continue
        halves = next((h for p, q in seams for h in [_cut(piece, p, q)] if h), None)
        if halves is None or depth > len(seams):
            return None
        todo[:0] = [(h, depth + 1) for h in halves]
    return out


def _cut(piece, p, q):
    """The two parts of a convex ring beside the line p-q, corners rounded; None when one has no area to speak of."""
    a, b, c = _edge(p, q, 0)
    out = [], []
    for u, v in zip(piece, piece[1:] + piece[:1]):
        f, g = (a * w[0] + b * w[1] + c for w in (u, v))
        for part, sign in zip(out, (1, -1)):
            if sign * f >= 0:
                part.append(u)
        if f * g < 0:
            at = tuple(round(m + (n - m) * Fraction(f, f - g)) for m, n in zip(u, v))
            out[0].append(at)
            out[1].append(at)
    halves = [blocks.clean(part) if len(part) > 2 else [] for part in out]
    fine = all(len(h) > 2 and not blocks.problems(h) and len(blocks.decompose(h)) == 1 for h in halves)
    return halves if fine else None


def roads(ground, lo, hi, own):
    """The rings of the floors of the track (Ground) that may share an area with the rectangle lo..hi. own: the rings
    of the own floors: where these are built already they are among the ground, maybe cut in two."""
    corners = [set(r) for r in own]
    return [r for r, _ in ground.over(lo, hi) if not any(c.issuperset(r) for c in corners)]


def on_track(payload, obstacles, drive_entries, aside=None):
    """[(Stand, number of the own face (drive.faces) it passes through or None)] of the well-formed obstacles.
    payload: the track, with or without the own things on it. aside: a list that gets (number of the obstacle, that of
    the own face or None for a road of the track) where figures can jump over it beside this floor (limit.beside)."""
    out, ground = [], None
    for n, b in enumerate(obstacles if isinstance(obstacles, list) else [], 1):
        got = blocks._read(b, "", [])               # the build reports broken ones
        if got is None:
            continue
        if ground is None:
            ground, planes = Ground(payload), blocks.floors_xy(payload)
            faces = drive.faces(drive_entries)
            own, new = [f.ring for f in faces], new_track(payload)
        ring, height, want = got[:3]
        on = section = low = None
        if b.get("boden") is None and (new or "bodenhoehe" in b):
            on, _ = on_road(payload, ground, ring, own, b.get("gezeichnet"), blocks.below(b), None if new else b["bodenhoehe"])
            if on is not None:
                section, low, high = on.section, on.low, on.high
        elif b.get("boden") is None:
            section, low, _ = blocks._ground_under(planes, ring, want)
            high = low
        else:
            on, _ = on_floor(b, drive_entries)
            if on is not None:
                low, high = on.low, on.high
        if low is None:
            out.append((Stand(n, ring, None, None, None, None, None), None))
            continue
        lo, hi = ([f(p[k] for p in ring) for k in (0, 1)] for f in (min, max))
        others = roads(ground, lo, hi, own)
        found, through = limit.over(ring, high - height, high, own + others)
        out.append((Stand(n, ring, section, on, low, high - height, limit.highest(high - height, found)),
                    through if through is not None and through < len(own) else None))
        if aside is not None:
            found = limit.beside([ring], high - height, high, out[-1][0].reach, own + others, faces)
            if found:
                aside.append((n, found[0] if found[0] < len(own) else None))
    return out


def read(orig_gt, j):
    """The Stand of every well-formed obstacle of track.json j on the original .GT bytes, as the build gives it."""
    from . import trackdir                          # here: it needs this module
    if not isinstance(j.get("blocks"), list) or not j["blocks"]:
        return []
    return [s for s, _ in on_track(trackdir.ground_payload(gt.read(orig_gt), j), j["blocks"], j.get("befahrbar"))]


def original_walls(payload, drive_entries):
    """{(section, index): z of the highest feet it holds} of the walls of the original track (boxes with a wall chain
    and no cap), with the limits that the build gives them (limit.apply). payload: the track without anything own."""
    surfaces, geo = [f.ring for f in drive.faces(drive_entries)], gt.Geometry(payload)
    secs, polys = spatial.sections(payload), objects._poly_at(geo)
    return {(o.section, o.index): limit.highest(o.bbox[2], limit._original(
                o, objects._base(secs[o.section]), polys, surfaces) if o.type in limit.ORIGINAL else None)
            for o in objects.read(payload) if list(o.trees) == [0x40]}
