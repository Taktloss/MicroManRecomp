"""What an obstacle of track.json ("blocks") stands on: its "boden", the name of an entry of "befahrbar".

The obstacle lies wholly on the faces of that entry that become floor, and those it covers lie in one plane: the
level upper edge and the box know only one floor. It covers a face when it reaches more than EDGE into it, as in
drive.clearance, or an obstacle at the foot of a ramp would lie over a bend. The outline may reach EDGE beyond the
faces, and gaps between them may be as wide: rounded corners lie a fraction beside a slanting edge.
Messages are German, without the obstacle's name.
"""
import math
from fractions import Fraction
from typing import NamedTuple

from . import blocks, drive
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
    for margin in (-EDGE, 0):               # 0: a very small obstacle that reaches so far into none
        covered = _covered(pieces, rings, margin)
        if covered:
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
