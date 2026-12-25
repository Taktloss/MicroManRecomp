"""What an obstacle of track.json ("blocks") stands on: its "boden", the name of an entry of "befahrbar".

The obstacle lies wholly on the faces of that entry that become floor, and those it covers lie in one plane: the
level upper edge and the box know only one floor. Faces that merely share an edge with the outline do not count,
or an obstacle at the foot of a ramp would lie over a bend. Messages are German, without the obstacle's name.
"""
import math
from typing import NamedTuple

from . import blocks, drive
from .sections import _all, _edge, _minus, _normal, _plane, _turn

UNKNOWN = "Den Boden %s gibt es nicht."
TWICE = "Der Name %s kommt mehrmals vor; Boden umbenennen."
BESIDE = "liegt nicht ganz auf %s; verschieben oder kleiner machen."
BEND = "liegt über einem Knick von %s; dort teilen."


class On(NamedTuple):
    """The floor under an obstacle. faces: the numbers (drive.faces) of those it covers in part; plane: (a, b, c),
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


def _widest(points):
    """Three of the points far apart: the first, the one furthest from it, the one furthest from the line of both."""
    a = points[0]
    b = max(points, key=lambda p: (p[0] - a[0]) ** 2 + (p[1] - a[1]) ** 2)
    return a, b, max(points, key=lambda p: abs(_turn(a, b, p)))


def _common_plane(rings):
    """A plane from which no corner of the rings is more than 1 away (rounding, as in drive._pieces), or None.
    That of a face if one will do, as the game takes the height from it (drive._carrier). The rounded corners of a
    small one say little about a long ramp cut into many: then the plane through three corners far apart."""
    points = [v for r in rings for v in r]
    for a, b, c in [(r[0], r[1], r[-1]) for r in rings] + [_widest(points)]:
        n = _normal(a, b, c)
        if all(sum(n[k] * (v[k] - a[k]) for k in range(3)) ** 2 <= sum(q * q for q in n) for v in points):
            return _plane(a, n)
    return None


def on_floor(block, drive_entries):
    """(On, None) for an obstacle with "boden" and a valid outline (blocks.problems), or (None, message).
    drive_entries: "befahrbar" of track.json."""
    name = block["boden"]
    found = _rings(name, drive_entries)
    if len(found) != 1:
        return None, (TWICE if found else UNKNOWN) % name
    left = [(piece, []) for piece in blocks.decompose(block["polygon"])]
    pieces, covered = left, {}
    for i, ring in found[0].items():
        inside = [_edge(p, q) for p, q in zip(ring, ring[1:] + ring[:1])]
        if any(_all(p, [(f, False) for f in inside]) for p in pieces):          # strict: they share an area
            covered[i] = ring
            left = _minus(left, [(f, True) for f in inside])
    if left:
        return None, BESIDE % name
    plane = _common_plane(list(covered.values()))
    if plane is None:
        return None, BEND % name
    heights = [_height(plane, x, y) for x, y in blocks.clean(block["polygon"])]
    return On(name, list(covered), plane, max(heights), min(heights)), None
