"""The racing line node that each cell of the second grids names, on a new track (part 17).

- The game takes the node of a cell only when it is the one the figure has or a neighbour of it (0x8008FA38; NOTES.md,
  "Welchen Knoten das Spiel annimmt"). Where any two cells that a figure can read one after the other name the same node
  or neighbours, no way over the road loses one, whichever lane, speed or side of an obstacle. That is what this module
  makes sure of (_even) and checks (faults).
- A cell gets its node from its place ALONG THE ROAD, not from the nearest piece of the line: so a cross-section names
  one node from wall to wall. In a sharp bend the cells at the inner edge are still too coarse for that. There the
  nodes that come too soon after another are pulled forward.
- Same bytes on every computer: whole numbers, and floats only with + - * / and sqrt.
"""
import math
import struct
from bisect import bisect_right
from collections import deque

from . import spatial
from .laps import _inside
from .road import ROOM, UNIT
from .sections import _grids, _turn
from .spatial import far

AHEAD = 400                 # so far before a node a cell names the one after it. A computer driver steers at the node
                            # until its cell names another: without this one circled around a node (laps.pass_on)
RIM = 60                    # so close to the edge no figure's middle comes
MESH, FINE = 40, 10         # between the places looked at on the road, and along the edges of its pieces
SEAM = 3                    # so many times MESH over the end of a section a figure may read the next cell
WALL_GAP = 200              # further apart along the road touching cells lie on two sides of a wall
STEP = 20                   # between the places looked at on the racing line


class Cells:
    """The cells under a road. parts: its pieces in every section from 1 on (base._parts), obstacles: [(outline
    where nobody drives, the pieces where that counts)]."""

    def __init__(self, payload, road, parts, obstacles=()):
        self.payload, self.road, self.length = payload, road, road._sums[-1] / UNIT
        self._reaches = {}
        self.secs = spatial.sections(payload)
        # x and y in a grid count from its corner, base.py does not turn the sections
        self.grids = [(g.rows[0][3] >> 12, g.rows[1][3] >> 12, *g.size, g.ends[0] // g.size[0], g.ends[1] // g.size[1])
                      for g in _grids(payload, self.secs)]
        self.section = {i: k for k, part in enumerate(parts, 1) for i in part}
        self.spots = {}                                 # {place: (piece, cell, distance along the road)}
        self.over = {}                                  # the same where another way of the road has the place already
        self.partners = {}                              # {piece: those above or below it}
        for pair in (p for c in road.crossings for p in c.pairs):
            for i, j in pair, pair[::-1]:
                self.partners.setdefault(i, set()).add(j)
        self.along = {}                                 # {cell: distances along the road of its places}
        for i in range(len(road.points)):
            self._look_at(i, obstacles)
        self.beside = {cell: set() for cell in self.along}      # those a figure can read just before or after it
        for k, c in self.along:
            nx = self.grids[k][4]
            right = c % nx < nx - 1
            for d, there in (c + 1, right), (c + nx, True), (c + nx + 1, right), (c + nx - 1, c % nx):
                if there and (k, d) in self.along and self._joined((k, c), (k, d)):
                    self._join((k, c), (k, d))
        for (x, y), (i, cell, _) in self._places():             # where a section ends the next one has the cells
            if self.section[i] != self.section[(i + 1) % len(road.points)]:
                for a, b in ((a, b) for a in range(-SEAM, SEAM + 1) for b in range(-SEAM, SEAM + 1)):
                    for spots in self.spots, self.over:
                        other = spots.get((x + a, y + b))
                        if other and other[0] == (i + 1) % len(road.points):
                            self._join(cell, other[1])
        self.beside = {cell: sorted(near) for cell, near in self.beside.items()}

    def _places(self):
        return [*self.spots.items(), *self.over.items()]

    def spot(self, x, y, z):
        """The entry of spots nearest to a place on the road, of two storeys that at the height z."""
        at = (x + MESH // 2) // MESH, (y + MESH // 2) // MESH
        one, two = self.spots.get(at), self.over.get(at)
        return min((one, two), key=lambda s: abs(self.road.points[s[0]][2] - z)) if one and two else one or two

    def _join(self, a, b):
        self.beside[a].add(b)
        self.beside[b].add(a)

    def _joined(self, a, b):
        """Whether the road goes from one of two cells that touch to the other: not through a wall, behind which it
        is far away along the road."""
        (lo, hi), (low, high) = (self._reach(cell, self.along[a][0]) for cell in (a, b))
        return max(lo, low) - min(hi, high) < WALL_GAP

    def _reach(self, cell, start):
        """(first, last) distance along the road of the places in the cell, from start."""
        if cell not in self._reaches:
            first = self.along[cell][0]
            off = [self._apart(first, s) for s in self.along[cell]]
            self._reaches[cell] = first, min(off), max(off)
        first, lo, hi = self._reaches[cell]
        return self._apart(start, first) + lo, self._apart(start, first) + hi

    def _look_at(self, i, obstacles):
        """Fills spots and along with the piece i."""
        road, k = self.road, (i + 1) % len(self.road.points)
        ring = [p[:2] for p in (road.left[i], road.left[k], road.right[k], road.right[i])]
        sides = list(zip(ring, ring[1:] + ring[:1]))
        sizes = [far(p, q) or 1 for p, q in sides]
        lo, hi = ([f(p[k] for p in ring) for k in (0, 1)] for f in (min, max))
        near = [r for r, there in obstacles if i in there and all(min(p[k] for p in r) <= hi[k] and max(p[k] for p in r) >= lo[k]
                                            for k in (0, 1))]
        start, size = road._sums[i] / UNIT, (road._sums[i + 1] - road._sums[i]) / UNIT

        def look(x, y):
            left, ahead, right, behind = (_turn(u, v, (x, y)) / size for (u, v), size in zip(sides, sizes))
            if min(left, right) < RIM or min(ahead, behind) < 0 or any(_inside(r, x, y) for r in near):
                return None
            cell, s = self.cell(i, x, y), start + size * (behind / (ahead + behind) if ahead + behind else 0)
            self.along.setdefault(cell, []).append(s)
            return i, cell, s
        for x in range(-(-lo[0] // MESH), hi[0] // MESH + 1):
            for y in range(-(-lo[1] // MESH), hi[1] // MESH + 1):
                spots = self.spots
                if (x, y) in spots and spots[x, y][0] in self.partners.get(i, ()):
                    spots = self.over
                spot = (x, y) not in spots and look(x * MESH, y * MESH)
                if spot:
                    spots[x, y] = spot
        for (a, b), long, off in zip(sides, sizes, (RIM + 2, 2) * 2):       # of some cells the road has less than MESH
            dx, dy = (b[0] - a[0]) / long, (b[1] - a[1]) / long             # at its edges and where a section ends
            for k in range(0, int(long) + 1, FINE):
                look(math.floor(a[0] + k * dx - off * dy), math.floor(a[1] + k * dy + off * dx))

    def cell(self, i, x, y):
        """(section, number of the cell) at a place on the piece i."""
        x0, y0, w, h, nx, _ = self.grids[self.section[i]]
        return self.section[i], (y + y0) // h * nx + (x + x0) // w

    def _apart(self, a, b):
        """From the distance a to b along the road, the short way."""
        return (b - a + self.length / 2) % self.length - self.length / 2

    def names(self, nodes):
        """{cell: node} for the automatic line (course.py), for every cell of the grids."""
        order = _order(nodes)
        ends = [along(self.road, nodes[i].x, nodes[i].y, nodes[i].z) for i in order]
        first = min(range(len(ends)), key=ends.__getitem__)
        order, ends = order[first:] + order[:first], ends[first:] + ends[:first]

        def name(s):
            return order[bisect_right(ends, (s + AHEAD) % self.length) % len(order)]
        out = {}
        for cell, places in self.along.items():
            out[cell] = name(places[0] + sum(self._reach(cell, places[0])) / 2)
        out = self._even(out, nodes)
        for (x, y), (_, cell, _) in self._places():             # a figure that flies keeps its section
            for k, (x0, y0, w, h, nx, ny) in enumerate(self.grids[1:], 1):
                column, row = (x * MESH + x0) // w, (y * MESH + y0) // h
                if k != cell[0] and 0 <= column < nx and 0 <= row < ny:
                    out.setdefault((k, row * nx + column), out[cell])
        for k, (*_, nx, ny) in enumerate(self.grids[1:], 1):                    # beside the road like the nearest
            todo = deque(sorted(c for s, c in out if s == k))
            while todo:
                c = todo.popleft()
                right, below = c % nx < nx - 1, c < nx * ny - nx
                for d, there in (c - 1, c % nx), (c + 1, right), (c - nx, c >= nx), (c + nx, below):
                    if there and (k, d) not in out:
                        out[k, d] = out[k, c]
                        todo.append(d)
        out.update({(0, c): order[0] for c in range(self.grids[0][4] * self.grids[0][5])})
        return out

    def read(self):
        """{cell: node} as the payload has it, for the cells of the road."""
        return {(k, c): self.payload[_at(self.payload, self.secs[k], c) + 2] for k, c in self.along}

    def mended(self, nodes):
        """{(section, offset of the cell in its grid): node} for the cells of the road that have to name another one so
        that no lane loses a node, after the line was changed."""
        now = self.read()
        if not all(node < len(nodes) for node in now.values()):
            return {}
        new = self._even(now, nodes)
        return {(k, 8 * c): node for (k, c), node in new.items() if node != now[k, c]}

    def _even(self, names, nodes):
        """names in which cells side by side name the same node or neighbours. Either those that come later are raised
        or those before lowered, whichever is better for the computer drivers. As they were when neither is possible:
        with more nodes than cells along the lap, one would chase the other around it for ever."""
        order = _order(nodes)
        n, place = len(order), {node: p for p, node in enumerate(order)}
        best = None
        for by in (1, -1):
            at, moved = {cell: place[node] for cell, node in names.items()}, dict.fromkeys(names, 0)
            todo = deque(sorted(at))
            while todo and moved is not None:
                cell = todo.popleft()
                for other in self.beside[cell]:
                    more = _wrap(at[cell] - at[other], n) * by - 1
                    if more > 0:
                        at[other] = (at[other] + by * more) % n
                        moved[other] += more
                        todo.append(other)
                        if moved[other] > n:
                            moved = None
                            break
            if moved is None:
                continue
            now = {cell: order[p] for cell, p in at.items()}
            wrong = len(self.astray(nodes, now))
            if best is None or wrong < best[1]:
                best = now, wrong
        return best[0] if best else names

    def astray(self, nodes, names=None):
        """Places [(x, y)] on the line where the cell names a node that lies behind, or one after the next. names:
        {cell: node}, else those of the payload."""
        order, names = _order(nodes), names or self.read()
        out, n, place = [], len(order), {node: p for p, node in enumerate(order)}
        for p, i in enumerate(order):
            a, b = nodes[i], nodes[order[(p + 1) % n]]
            size = far((a.x, a.y), (b.x, b.y))
            count = max(1, int(size / STEP))
            for k in range(count):
                x, y = a.x + (b.x - a.x) * k // count, a.y + (b.y - a.y) * k // count
                spot = self.spot(x, y, a.z + (b.z - a.z) * k // count)
                now = spot and place.get(names.get(self.cell(spot[0], x, y)))
                if now is not None and not 0 <= _wrap(now - p - 1, n) <= 1 + (size * (count - k) < AHEAD * count):
                    out.append((x, y))
        return out

    def faults(self, nodes):
        """[(x, y)] where a figure on the road may lose a node: at two cells side by side that do not fit. When all fit
        and a whole lap in the middle of the road still does not name every node, its start."""
        order, now = _order(nodes), self.read()
        n, place = len(order), {node: p for p, node in enumerate(order)}
        out, seen = [], set()
        for (x, y), (_, cell, _) in self._places():
            for other in self.beside[cell]:
                pair = min(cell, other), max(cell, other)
                if pair not in seen:
                    seen.add(pair)
                    if now[cell] not in place or now[other] not in place or \
                            abs(_wrap(place[now[cell]] - place[now[other]], n)) > 1:
                        out.append((x * MESH, y * MESH))
        if out:
            return out
        total, last, road = 0, None, self.road
        for i, (p, q) in enumerate(zip(road.points, road.points[1:] + road.points[:1])):
            for k in range(8):
                spot = self.spot(*(p[c] + (q[c] - p[c]) * k // 8 for c in range(3)))
                if spot:
                    here = place[now[spot[1]]]
                    first = here if last is None else first
                    total, last = total + (0 if last is None else _wrap(here - last, n)), here
        return [] if last is not None and total + _wrap(first - last, n) == n else [road.at(0)[:2]]


def label(payload, road, parts, nodes):
    """(payload with the node in every cell, whether the computer drivers find their way on it). nodes: the automatic
    line."""
    cells = Cells(payload, road, parts)
    names = cells.names(nodes)
    out = bytearray(payload)
    for (k, c), node in names.items():
        out[_at(payload, cells.secs[k], c) + 2] = node
    return bytes(out), not cells.astray(nodes, names)


def leash(payload, road, deadly, reach):
    """The payload in which every cell of the road's sections whose middle is more than reach beside the road has the
    pattern deadly."""
    out, edges = bytearray(payload), []
    for i in range(len(road.points)):
        k = (i + 1) % len(road.points)
        ring = [p[:2] for p in (road.left[i], road.left[k], road.right[k], road.right[i])]
        edges.append(list(zip(ring, ring[1:] + ring[:1])))
    secs = spatial.sections(payload)
    for k, g in enumerate(_grids(payload, secs)):
        if not k:
            continue
        (w, h), x0, y0 = g.size, g.rows[0][3] >> 12, g.rows[1][3] >> 12
        nx, ny = g.ends[0] // w, g.ends[1] // h
        near = set()
        for sides in edges:
            (lo, hi), (low, high) = ((min(p[c] for p, _ in sides) - reach, max(p[c] for p, _ in sides) + reach) for c in (0, 1))
            for column in range(max(0, int((lo + x0) // w)), min(nx, int((hi + x0) // w) + 1)):
                for row in range(max(0, int((low + y0) // h)), min(ny, int((high + y0) // h) + 1)):
                    if row * nx + column not in near and _close(sides, column * w + w // 2 - x0, row * h + h // 2 - y0, reach):
                        near.add(row * nx + column)
        for c in set(range(nx * ny)) - near:
            out[_at(payload, secs[k], c) + 3] = deadly
    return bytes(out)


def _close(sides, x, y, reach):
    """Whether a place is on a quad or at most reach beside it."""
    if min(_turn(p, q, (x, y)) for p, q in sides) >= 0:
        return True
    for (px, py), (qx, qy) in sides:
        dx, dy = qx - px, qy - py
        t = max(0.0, min(1.0, ((x - px) * dx + (y - py) * dy) / ((dx * dx + dy * dy) or 1)))
        ex, ey = px + t * dx - x, py + t * dy - y
        if ex * ex + ey * ey <= reach * reach:
            return True
    return False


def along(road, x, y, z=None):
    """Distance along the road from its point 0, beside the road that of the nearest place on its middle line. z tells
    two storeys apart."""
    n, best, apart = len(road.points), None, ROOM // 2
    if not road.crossings:
        z = None
    for i in range(n):
        k = (i + 1) % n
        if z is not None and not min(road.points[i][2], road.points[k][2]) - apart < z < \
                max(road.points[i][2], road.points[k][2]) + apart:
            continue
        ring = [p[:2] for p in (road.left[i], road.left[k], road.right[k], road.right[i])]
        start, size = road._sums[i] / UNIT, (road._sums[i + 1] - road._sums[i]) / UNIT
        turns = [_turn(u, v, (x, y)) for u, v in zip(ring, ring[1:] + ring[:1])]
        if min(turns) >= 0:
            ahead, behind = turns[1] / (far(*ring[1:3]) or 1), turns[3] / (far(ring[3], ring[0]) or 1)
            return start + size * (behind / (ahead + behind) if ahead + behind else 0)
        (px, py), (qx, qy) = road.points[i][:2], road.points[k][:2]
        dx, dy = qx - px, qy - py
        t = max(0.0, min(1.0, ((x - px) * dx + (y - py) * dy) / (dx * dx + dy * dy)))
        ex, ey = px + t * dx - x, py + t * dy - y
        if best is None or ex * ex + ey * ey < best[0]:
            best = ex * ex + ey * ey, start + size * t
    return best[1] if best else along(road, x, y)


def laps_of(road, points):
    """How often the closed line through the points [(x, y) or (x, y, z)] goes round the road: 1 in its direction, -1 against it."""
    length = road._sums[-1] / UNIT
    at = []
    for a, b in zip(points, points[1:] + points[:1]):       # close enough to tell the way between two
        count = 1 + int(far(a[:2], b[:2]) // 500)
        at += [along(road, *(p + (q - p) * k / count for p, q in zip(a, b))) for k in range(count)]
    total = sum((b - a + length / 2) % length - length / 2 for a, b in zip(at, at[1:] + at[:1]))
    return round(total / length)


def _order(nodes):
    out = [0]
    while nodes[out[-1]].next != 0:
        out.append(nodes[out[-1]].next)
    return out


def _wrap(d, n):
    return (d + n // 2) % n - n // 2


def _at(payload, section, c):
    return section.offset + struct.unpack_from("<I", payload, section.offset + 0xB8)[0] + 8 * c
