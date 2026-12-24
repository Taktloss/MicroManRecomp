"""Bridges with a section of their own: how long the ways over them are beside those along the racing line, and
the nodes that the cells of their second grid name. Whole numbers and fractions only.

- A way up is a node to start with at a place (bridge._Ride.places). A bridge that spares a figure more than a
  quarter of the way along the line, and more than SPARED, between any two of them is a shortcut (is_shortcut).
  Between two at one place it takes SPARED_AT_PLACE: at one foot both stand on the same ground, and a corner of
  the line close beside it alone makes no shortcut. A foot deeper inside the corner may still count as one.
- A figure takes the node a cell names only when that is a neighbour of the one it has (bridge.py). So the cells
  must bring it from the node of one way up to that of any other, one node per cell at most (labels).
"""
import heapq
import math
from fractions import Fraction
from typing import NamedTuple

from . import line
from .bridge import _foot
from .ownsection import CELL
from .sections import CLEAR, _found

SPARED = 500                # a bridge that spares no more than this is no shortcut
SPARED_AT_PLACE = 1500      # the same between two ways up at one place
BESIDE = 50                 # the line runs over a bridge where it passes a point of it at most this far away in x/y
FINE = 10                   # lengths are added up in parts of 1 / 2 ** FINE


class Way(NamedTuple):
    """A way up: the face and the point on it that stand for it, the height there, the node of the ground
    and the number of its place."""
    face: int
    point: tuple
    z: int
    node: int
    place: int = 0


def ways(ride, group):
    """[Way] of the group, one for every node to start with at each place, in the order of places, then of nodes: of
    the points there with this node the one nearest to the middle of them, the lowest of several. A place may
    name nodes of several roads, where the side of a low plate lies on the ground from one to the other."""
    out = []
    for k, place in enumerate(ride.places(group)):
        starts = {}
        for i, p in place:
            if p in ride.starts[i]:
                starts.setdefault(ride.starts[i][p], []).append((i, p))
        for node, here in sorted(starts.items()):
            n, sums = len(here), [sum(p[v] for _, p in here) for v in (0, 1)]
            i, p = min(here, key=lambda s: (sum((n * s[1][v] - sums[v]) ** 2 for v in (0, 1)), s))
            out.append(Way(i, p, ride._height(ride.faces[i].ring, p), node, k))
    return out


# ---- lengths ----

def over(ride, group, a, b):
    """The length of the shortest way from a to b over the faces of the group, rounded down, or None: straight
    on every face, and from face to face at the points of their common edges."""
    return _over(ride, _reach(ride, group, a), b)


def _reach(ride, group, a):
    """{(face, point of a common edge): length of the shortest way there from a}."""
    spots = {i: [(p, (*p, ride._height(ride.faces[i].ring, p))) for p in sorted({p for p, _, _ in ride.ports[i]})]
             for i in group}
    across = {i: {} for i in group}
    for i in group:
        for p, j, q in ride.ports[i]:
            across[i].setdefault(p, []).append(((j, q), 0))

    def beside(at):
        i, p = at
        here = (*p, ride._height(ride.faces[i].ring, p))
        return [((i, q), _length(here, there)) for q, there in spots[i]] + across[i].get(p, [])
    return _shortest([(0, (a.face, a.point))], beside)


def _over(ride, reach, b):
    """over, from what _reach has found for the start."""
    ring = ride.faces[b.face].ring
    end = (*b.point, ride._height(ring, b.point))
    found = [far + _length((*p, ride._height(ring, p)), end) for (i, p), far in reach.items() if i == b.face]
    return min(found) >> FINE if found else None


def along(nodes, a, b):
    """The length of the shorter way from a to b along the line, rounded down. Both start where the nearest
    stretch that ends at the node of the way up, or at a neighbour of it, comes nearest to it."""
    links = [[] for _ in nodes]
    for i, j in _stretches(nodes):
        size = _length(_at(nodes[i]), _at(nodes[j]))
        links[i].append((j, size))
        links[j].append((i, size))
    ends, spots = [], []
    for way in (a, b):
        near = {way.node, *(j for j, _ in links[way.node])}
        (_, t), i, j = min((_onto(_at(nodes[i]), _at(nodes[j]), (*way.point, way.z)), i, j)
                           for i, j in _stretches(nodes) if i in near or j in near)
        size = _length(_at(nodes[i]), _at(nodes[j]))
        spots.append((i, j, t * size))
        ends.append([(t * size, i), ((1 - t) * size, j)])
    far = _shortest(ends[0], lambda i: links[i])
    found = [far[i] + rest for rest, i in ends[1] if i in far]
    if spots[0][:2] == spots[1][:2]:
        found.append(abs(spots[0][2] - spots[1][2]))
    return math.floor(min(found)) >> FINE


def is_shortcut(line, over, least=SPARED):
    """True when a bridge of length over is a forbidden shortcut beside the way along the line: it spares more than
    a quarter and more than least."""
    return 4 * (line - over) > line and line - over > least


def shortcut(ride, group):
    """The numbers of the points of the racing line at the ways up that forbidden gives, or None."""
    found = forbidden(ride, group)
    return found and numbers(ride.track.nodes, *found)


def numbers(nodes, a, b):
    """(point, point) of the racing line for two ways up, as the messages about it number them: from 1 in driving
    order."""
    try:
        order = line.walk(nodes)
    except ValueError:                                          # a fork: listed by number
        order = list(range(len(nodes)))
    return order.index(a.node) + 1, order.index(b.node) + 1


def forbidden(ride, group):
    """(Way, Way): the first two ways up between which the group is a shortcut, or None."""
    nodes, found = ride.track.nodes, ways(ride, group)
    for k, a in enumerate(found):
        reach = _reach(ride, group, a)
        for b in found[k + 1:]:
            least = SPARED_AT_PLACE if a.place == b.place else SPARED
            if is_shortcut(along(nodes, a, b), _over(ride, reach, b), least):
                return a, b
    return None


def _shortest(starts, beside):
    """{place: length of the shortest way to it} from the starts [(length, place)] on; beside(place) gives
    [(place, length)]."""
    out, todo = {}, sorted(starts)
    while todo:
        far, at = heapq.heappop(todo)
        if at not in out:
            out[at] = far
            for to, more in beside(at):
                if to not in out:
                    heapq.heappush(todo, (far + more, to))
    return out


def _length(p, q):
    return math.isqrt(sum((v - u) ** 2 for u, v in zip(p, q)) << 2 * FINE)


def _at(node):
    return node.x, node.y, node.z


def _stretches(nodes):
    """[(node, node)] of the line, from each one to the next and over the forks."""
    return [(i, j) for i, n in enumerate(nodes) for j in sorted({n.next, n.b}) if 0 <= j < len(nodes)]


def _onto(a, b, p):
    """(square of the distance, part of a-b) of the place on a-b nearest to a point, in as many dimensions as
    they have."""
    d, w = [v - u for u, v in zip(a, b)], [v - u for u, v in zip(a, p)]
    size = sum(v * v for v in d)
    t = min(max(Fraction(sum(v * u for v, u in zip(d, w)), size), 0), 1) if size else Fraction(0)
    return sum((v - t * u) ** 2 for v, u in zip(w, d)), t


# ---- cells ----

def labels(ride, group, lattice):
    """The node of every cell of the lattice (x0, y0, columns, rows), row by row. The cells go on beyond
    the lattice, for faces that stand beside it. ValueError without a way up: the caller looks at ways first.

    Nodes are counted along next from that of the first way up, the shorter way round. Cells the line runs
    through name the end of its nearest stretch, others with starting points the node of the lowest. Every cell
    takes the middle of what the distances to those allow. So cells side by side are never more than one apart;
    those named first keep their node unless two of them lie fewer cells than nodes apart. Cells without a point
    of the bridge name what the nearest one with a point does.

    No labels do for a bridge with more nodes than cells between two ways up, and these do not for one that carries
    more than half of the ring, where the count turns over: bridge.verdict finds that figures are eliminated."""
    x0, y0, columns, rows = lattice
    nodes = ride.track.nodes
    found = ways(ride, group)
    if not found:
        raise ValueError("the group has no way up with a node")
    first = found[0].node
    order = [first]
    while nodes[order[-1]].next != first:
        order.append(nodes[order[-1]].next)
    count = {n: k if 2 * k <= len(order) else k - len(order) for k, n in enumerate(order)}

    def cell(p):
        return (p[1] - y0) // CELL, (p[0] - x0) // CELL
    points, beside, fixed = {}, {}, {}                          # by (row, column)
    for i in group:
        ring, cells = ride.faces[i].ring, [cell(p) for p in ride.points[i]]
        for p, at, near in zip(ride.points[i], cells, ride.near[i]):
            points.setdefault(at, []).append((*p, ride._height(ring, p)))
            beside.setdefault(at, set()).update(cells[k] for k in near)
        for p, _, q in ride.ports[i]:
            beside[cell(p)].add(cell(q))
        for p in sorted(ride.starts[i]):
            fixed.setdefault(cell(p), count[ride.starts[i][p]])
    for at, here in points.items():
        end = _line_end(nodes, count, here, [v + CELL * k + CELL // 2 for v, k in ((x0, at[1]), (y0, at[0]))])
        if end is not None:
            fixed[at] = end
    low, high = {}, {}
    for at, value in fixed.items():
        for to, far in _steps(beside, at).items():
            low[to] = max(low.get(to, value - far), value - far)
            high[to] = min(high.get(to, value + far), value + far)
    named = {at: (low[at] + high[at]) // 2 for at in points}
    out = []
    for r in range(rows):
        for c in range(columns):
            at = min(named, key=lambda v: (max(abs(v[0] - r), abs(v[1] - c)), v))
            out.append(order[named[at] % len(order)])
    return out


def _line_end(nodes, count, points, middle):
    """The end, counted, of the stretch of the line that runs over the bridge in a cell with these points of it, or
    None. Of several the one nearest to the point next to the middle of the cell, then the first in count."""
    found = [(i, j) for i, j in _stretches(nodes) if any(_passes(_at(nodes[i]), _at(nodes[j]), p) for p in points)]
    if not found:
        return None
    p = min(points, key=lambda p: (sum((p[k] - middle[k]) ** 2 for k in (0, 1)), p))
    return min((_onto(_at(nodes[i]), _at(nodes[j]), p)[0], count[j]) for i, j in found)[1]


def _passes(a, b, p):
    """True when the stretch a-b passes a point at most BESIDE away in x/y and less than CLEAR above or below."""
    if any(not min(a[k], b[k]) - BESIDE <= p[k] <= max(a[k], b[k]) + BESIDE for k in (0, 1)):
        return False
    far, t = _onto(a[:2], b[:2], p[:2])
    return far <= BESIDE * BESIDE and abs(a[2] + t * (b[2] - a[2]) - p[2]) < CLEAR


def _steps(beside, at):
    """{cell: steps to it from a cell}."""
    out, todo = {at: 0}, [at]
    for v in todo:                                              # grows
        for to in beside[v]:
            if to not in out:
                out[to] = out[v] + 1
                todo.append(to)
    return out


def look(track, way):
    """(camera, material): bytes 4 and 7 of the cell of the real ground at a way up, the one that names its node."""
    ground = _foot(track, way.point, way.z)
    cell = _found(track, ground[1], (*way.point, ground[0]))[0]
    return cell[4], cell[7]
