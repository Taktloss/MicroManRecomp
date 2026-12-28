"""The road of a circuit of the game, as far as decor (schmuck.py) and hints (sicht.py) need one: a circuit has no road,
only ground and the line that the computer drivers follow. Its middle is that line on the ground below it, its edges
are where the ground ends or jumps, across the line. Offers what these use of road.Road."""
import math
import struct
from bisect import bisect_right

from . import line, sections, spatial, stand
from .ground import Ground

PIECE = 500                 # between two points, at most
PACE = 50                   # between the places looked at across the line
STEP = 200                  # from one to the next: more is an edge
WIDEST, NARROWEST = 700, 200        # from the line to an edge: many a circuit lies on a wide open floor
NEAR = 600                  # further from the ground the line is a jump and stays in the air
BESIDE = 500                # a part beside the road stands on ground that is no further above or below it


def nodes_of(entries, orig):
    """The nodes of "racing_line" of a track.json; the original ones where it is broken."""
    try:
        got = line.nodes(entries, orig)
    except line.LineError:
        got = None
    return got[0] if got else orig


class Bahn:
    def __init__(self, payload, nodes, ground=None):
        self.ground = ground or Ground(payload)
        try:
            order = line._loop(nodes)
        except ValueError:
            order = range(len(nodes))
        ring = [(nodes[i].x, nodes[i].y, nodes[i].z) for i in order]
        ring = [p for i, p in enumerate(ring) if p[:2] != ring[i - 1][:2]] or [ring[0], (ring[0][0] + 1, *ring[0][1:])]
        self.points = []
        for a, b in zip(ring, ring[1:] + ring[:1]):
            n = math.ceil(math.dist(a[:2], b[:2]) / PIECE)
            for k in range(n):
                x, y, z = (round(p + (q - p) * k / n) for p, q in zip(a, b))
                if not self.points or self.points[-1][:2] != (x, y):
                    at = stand.ground_at(self.ground, x, y, z)
                    self.points.append((x, y, z if at is None or abs(at - z) > NEAR else at))
        steps = [[q - p for p, q in zip(a, b)] for a, b in zip(self.points, self.points[1:] + self.points[:1])]
        self._units = [(x / math.hypot(x, y), y / math.hypot(x, y)) for x, y, _ in steps]
        self._sums = [0.0]
        for s in steps:
            self._sums.append(self._sums[-1] + math.hypot(*s))
        self.length = self._sums[-1]
        self.crossings, self.sides = [], ()
        self.left, self.right, self.wide = [], [], []
        for i, p in enumerate(self.points):
            (u0, v0), (u, v) = self._units[i - 1], self._units[i]
            size = math.hypot(u0 + u, v0 + v)
            if size > .1:                               # else it turns round here
                u, v = (u0 + u) / size, (v0 + v) / size
            far = [self._reach(p, a, b) for a, b in ((v, -u), (-v, u))]
            self.left.append((round(p[0] + v * far[0]), round(p[1] - u * far[0]), p[2]))
            self.right.append((round(p[0] - v * far[1]), round(p[1] + u * far[1]), p[2]))
            self.wide.append(2 * min(far))
        self._rings = [[r[k] for r in ring for k in (0, 1)] + [i, ring] for i, ring in self.floors()]

    def _reach(self, p, u, v):
        """How far the ground goes on from a point in a direction."""
        z = p[2]
        for far in range(PACE, WIDEST + 1, PACE):
            at = stand.ground_at(self.ground, round(p[0] + u * far), round(p[1] + v * far), z)
            if at is None or abs(at - z) > STEP:
                return max(far - PACE, NARROWEST)
            z = at
        return WIDEST

    def _find(self, s):
        """(piece, 0..1 along it)."""
        s %= self.length
        i = min(bisect_right(self._sums, s) - 1, len(self.points) - 1)
        return i, (s - self._sums[i]) / (self._sums[i + 1] - self._sums[i])

    def at(self, s):
        i, t = self._find(s)
        return tuple(p + (q - p) * t for p, q in zip(self.points[i], self.points[(i + 1) % len(self.points)]))

    def way(self, s):
        return self._units[self._find(s)[0]]

    def width(self, s):
        i, t = self._find(s)
        return self.wide[i] + (self.wide[(i + 1) % len(self.wide)] - self.wide[i]) * t

    def floors(self):
        """[(piece, ring)]: two triangles for every piece, counter-clockwise."""
        out, n = [], len(self.points)
        for i in range(n):
            k = (i + 1) % n
            for ring in ([self.left[i], self.left[k], self.right[k]], [self.left[i], self.right[k], self.right[i]]):
                area = (ring[1][0] - ring[0][0]) * (ring[2][1] - ring[0][1]) - (ring[1][1] - ring[0][1]) * (ring[2][0] - ring[0][0])
                if area:
                    out.append((i, ring if area > 0 else ring[::-1]))
        return out

    def near(self, x, y):
        """z of the place of the line that is nearest to a point."""
        def far(i):
            a, b = self.points[i], self.points[(i + 1) % len(self.points)]
            dx, dy = b[0] - a[0], b[1] - a[1]
            t = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy)))
            return math.hypot(a[0] + dx * t - x, a[1] + dy * t - y), a[2] + (b[2] - a[2]) * t
        return min(map(far, range(len(self.points))))[1]

    def height(self, x, y, z=None):
        """z of the ground at a place of the road, None beside it. Of several floors the one nearest to z, or to the
        line."""
        for x0, y0, x1, y1, x2, y2, _, ring in self._rings:
            if min(x0, x1, x2) <= x <= max(x0, x1, x2) and min(y0, y1, y2) <= y <= max(y0, y1, y2) and \
                    sections._inside(ring, x, y):
                return stand.ground_at(self.ground, round(x), round(y), self.near(x, y) if z is None else z)
        return None

    def beside(self, x, y, z):
        """z of what a part beside the road stands on. z: of the road next to it."""
        at = stand.ground_at(self.ground, round(x), round(y), z)
        return z if at is None or abs(at - z) > BESIDE else at


def cameras(payload, presets):
    """A function (x, y, z) -> the 8 bytes of chunk 5 with which the game shows a figure there: byte 4 of its cell is
    the number of the preset. The last one, with which a race starts, where there is no cell."""
    grids, count = sections._grids(payload, spatial.sections(payload)), len(presets) // 8

    def at(x, y, z):
        found = []
        for i, g in enumerate(grids):
            if g.search:
                local = sections._local(g, (round(x), round(y), round(z)))
                if local[2] <= 0 and all(0 <= v < end for v, end in zip(local, g.ends)):
                    found.append((local[2], -i, local))
        number = count - 1
        if found:
            _, i, (x, y, _) = max(found)
            g = grids[-i]
            cell = 8 * (y // g.size[1] * (g.ends[0] // g.size[0]) + x // g.size[0])
            number = min(g.cells[cell + 4], number)
        return presets[8 * number:8 * number + 8]
    return at


def view(preset):
    """(how far beside the figure, how far above it, (x, y) of the direction it looks into) of a preset."""
    far, high, turn = struct.unpack_from("<2Hh", preset)
    a = math.radians(turn * 360 / 4096)
    return far, high, (math.sin(a), -math.cos(a))
