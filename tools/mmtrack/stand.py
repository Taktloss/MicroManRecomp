"""What an obstacle of track.json ("blocks") stands on, and the heights at which the game tests it (Stand, read).
"boden" is the name of an entry of "befahrbar"; without it the obstacle stands on a level floor of the track.

With "boden" it lies wholly on the faces of that entry that become floor, and those it covers lie in one plane: the
level upper edge and the box know only one floor. It covers a face when it reaches more than EDGE into it, as in
drive.clearance, or an obstacle at the foot of a ramp would lie over a bend. The outline may reach EDGE beyond the
faces, and gaps between them may be as wide: rounded corners lie a fraction beside a slanting edge. Where the faces
it covers do not carry it alone, those it only shares an area with count as well: a ramp may be cut into strips that
are too narrow to reach into.
Messages are German, without the obstacle's name.
"""
import math
from fractions import Fraction
from typing import NamedTuple

from . import blocks, drive, gt, limit, objects, spatial
from .ground import Ground
from .sections import EDGE, _all, _edge, _minus, _normal, _plane

UNKNOWN = "Den Boden %s gibt es nicht."
TWICE = "Der Name %s kommt mehrmals vor; Boden umbenennen."
BESIDE = "liegt nicht ganz auf %s; verschieben oder kleiner machen."
BEND = "liegt über einem Knick von %s; dort teilen."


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


class Stand(NamedTuple):
    """An obstacle as the game tests it. number: in "blocks", from 1; ring: its outline; section: of the floor of the
    track it stands on, None on an own floor (the build chooses it); on: the own floor, or None; low: z of its lower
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
    pieces = [p[::-1] for p in blocks.decompose(block["polygon"])]
    rings = {i: f.ring for i, f in enumerate(drive.faces([entry]))}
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
            own = [f.ring for f in faces]
        ring, height, want = got[:3]
        on = section = low = None
        if b.get("boden") is None:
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
