"""The nodes that a figure driving along a changed racing line gets from the grid cells (part 16; NOTES.md, "Knoten der
Ideallinie"). Whole numbers but for lengths on the line. Messages are German.

- The game takes the node a cell names only when it is the one the figure has, a neighbour of it or one beyond a
  fork (0x8008FA38, once per picture). A node that no cell on the way names keeps the figure at the node before it,
  and its laps never count. The direction in the cell plays no part.
- line.retag gives a cell the piece of the line nearest to its centre. With pieces hardly longer than a cell none
  may be left for a node on the way. mend finds these nodes on the ground the figure drives on, and hands the cells
  around them out anew: each node gets a stretch of the way that nobody misses.
- Cells that another part of the line uses, or that name no node, stay as they are, and those of another road where
  a wrong node eliminates (bit 5) or the line runs near.
"""
import math
import struct

from . import spatial
from .line import NO_NODE
from .sections import ABYSS, SHORTCUT, _Track, _spot

STEP = 10                   # between the places looked at along the line
STRIDE = 80                 # the fastest figures drive just under this per picture: a shorter stretch may be missed
BESIDE = (-100, 100, -200, 200)         # ways beside the line that shall find every node too
NEAR = 3                    # a cell that names a node further from the one ahead belongs to another road
TRIES = 3                   # over all missing nodes of a way: the cells for one may help another
CUT = 3                     # cutting a corner is so much worse for the computer drivers than going on behind a node
WIDEST = 4                  # nodes before and after a missing one that may give cells
NO_CELL = ("Hinweis: Fahrlinie, Punkt %d (%d, %d): Das Spiel erkennt diesen Punkt beim Fahren entlang der Linie "
           "nicht, die Runden des Spielers zählen dann nicht. Punkte dort weiter auseinander setzen oder den Punkt "
           "löschen.")


def way(nodes):
    """Node numbers from node 0 along next until it comes back to node 0; over a fork the first way."""
    out = [0]
    while nodes[out[-1]].next != 0:
        out.append(nodes[out[-1]].next)
        if len(out) > len(nodes):
            raise ValueError("racing line does not come back to node 0")
    return out


def _side(a, b, c, beside):
    """(dx, dy) from the corner b of the way a-b-c to the way so far beside it, at most twice as far away."""
    ways = [(q[0] - p[0], q[1] - p[1]) for p, q in ((a, b), (b, c)) if p[:2] != q[:2]]
    turned = [(y / math.hypot(x, y), -x / math.hypot(x, y)) for x, y in ways]
    x, y = (sum(t[k] for t in turned) for k in (0, 1))
    size = max(x * x + y * y, len(ways) / 2)            # 2 / size: 1 / cos of half the turn, squared, up to 60 degrees
    return (len(ways) * beside * x / size, len(ways) * beside * y / size) if ways else (0, 0)


def _beside(p, a, b):
    """Distance of the point p from the straight way a-b."""
    d = [b[k] - a[k] for k in range(3)]
    size = sum(v * v for v in d)
    u = max(0, min(1, sum((p[k] - a[k]) * d[k] for k in range(3)) / size)) if size else 0
    return math.dist(p, [a[k] + u * d[k] for k in range(3)])


class _Visit:
    """A stretch of the way over one cell: place in driving order of the node ahead at its start, distance of the start
    from node 0, length, cell (grid, offset) or None."""

    def __init__(self, ahead, at, cell):
        self.ahead, self.start, self.length, self.cell = ahead, at, 0, cell


class _Lap:
    def __init__(self, payload, nodes, own=()):
        self.track, self.nodes, self.own = _Track(payload, b"", nodes), nodes, own
        self.order = way(self.nodes)
        self.place = {node: i for i, node in enumerate(self.order)}
        self.names = {}                                 # {cell: new node}
        self.spare = set()                              # cells of other roads that no way along the line uses
        self.ends = [0.0]                               # distance of every node in driving order, then of node 0
        for i in range(len(self.order)):
            self.ends.append(self.ends[-1] + math.dist(self.at(i), self.at(i + 1)))

    def at(self, place):
        """The point of the node at the place in driving order, counted on over node 0."""
        n = self.nodes[self.order[place % len(self.order)]]
        return n.x, n.y, n.z

    def name(self, cell):
        """The node the cell names, None for none."""
        node = self.names.get(cell)
        if node is None:
            node = self.track.grids[cell[0]].cells[cell[1] + 2]
        return node if node != NO_NODE and node < len(self.nodes) else None

    def near(self, node, to):
        """The place of the node in driving order that is nearest to the place to, counted on over node 0."""
        n = len(self.order)
        return to + (self.place[node] - to + n // 2) % n - n // 2

    def visits(self, beside=0):
        """[_Visit] of a lap so far beside the line."""
        out, section, n = [], None, len(self.order)
        at = [self.at(i) for i in range(n)]
        side = [_side(at[i - 1], at[i], at[(i + 1) % n], beside) for i in range(n)]
        for i in range(n):
            j, size = (i + 1) % n, self.ends[i + 1] - self.ends[i]
            count = max(1, int(size // STEP))
            for k in range(count):
                x, y, z = (int(p + (q - p) * k / count) for p, q in zip(*(
                    (at[e][0] + side[e][0], at[e][1] + side[e][1], at[e][2]) for e in (i, j))))
                cell, section = self._cell(x, y, z, section)
                if not out or out[-1].cell != cell:
                    out.append(_Visit(i + 1, self.ends[i] + size * k / count, cell))
                out[-1].length += size / count
        return out

    def _cell(self, x, y, z, section):
        """(cell, section) for a figure on the ground nearest to the point; in the air it keeps its section."""
        ground = min(((abs(g[0] - z), g[0], g[1]) for g in self.track.ground.column(x, y)), default=None)
        if ground is not None and ground[1] - z <= ABYSS:
            z, section = ground[1:]
        if section is None:
            return None, None
        spot = _spot(self.track, section, (x, y, z))
        return spot and spot[:2], section

    def find_spare(self, visits):
        """Fills in spare from the visits on all ways beside the line."""
        far, used = set(), set()
        for v in visits:
            place = self._named(v, 0)
            if place is not None:
                (used if abs(place - v.ahead) <= NEAR else far).add(v.cell)
        self.spare = {(i, k) for i, k in far - used if not self.track.grids[i].cells[k] & SHORTCUT}

    def missing(self, visits):
        """Places in driving order of the nodes that a figure on its second lap over the visits does not get."""
        n, out, now = len(self.order), set(), None
        for turn in (0, n):
            for v in visits:
                ahead = v.ahead + turn
                if v.cell and v.cell[0] in self.own:
                    now = None
                    continue
                node = None if v.cell is None or v.length < STRIDE else self.name(v.cell)
                if node not in self.place:
                    node = None
                to = ahead - 1 if node is None else self.near(node, ahead)
                if now is None:
                    now = to
                if ahead - now > 2:                     # the whole piece to the next node lies behind the figure
                    to = max(to if to <= ahead + 1 else ahead - 1, now + 1)
                    if turn:
                        out |= {p % n for p in range(now + 1, to)} or {to % n}
                    now = to
                have = self.order[now % n]
                if node not in (None, have) and self.track.neighbours(have, node):
                    now = self.near(node, now)
        return sorted(out)

    def mend(self, visits, place, fixed):
        """Hands out the cells of the visits around the node at the place so that every node there gets a stretch.
        fixed: cells that keep their node."""
        found = [self._share(visits, place - width, place + width, fixed) for width in range(1, WIDEST + 1)]
        found = [w for w in found if w]
        if found:
            self.names.update(min(found, key=lambda w: w[0])[1])

    def _share(self, visits, lo, hi, fixed):
        """(cost, {cell: node}) for the visits on the pieces to the nodes lo..hi (places in driving order), or None.
        The cheapest by what new names do to the computer drivers (_astray)."""
        n = len(self.order)
        if hi - lo + 3 > n:
            return None
        around = [(v, t, self._named(v, t)) for t in (-n, 0, n) for v in visits if lo - 2 <= v.ahead + t <= hi + 2]
        inside = [w for w in around if lo <= w[0].ahead + w[1] <= hi]
        here = [w[0] for w in inside]
        fixed = fixed | {v.cell for v in visits if not any(v is w for w in here)}
        before = [p for v, t, p in around if v.ahead + t < lo and p is not None and lo - 3 <= p <= lo + 1]
        after = [p for v, t, p in around if v.ahead + t > hi and p is not None and hi - 1 <= p <= hi + 3]
        if not before or not after or before[-1] >= after[0]:
            return None
        first, last = before[-1], after[0]
        inside = [w for w in inside if w[2] is not None and (
            abs(w[2] - w[0].ahead - w[1]) <= NEAR or w[0].cell in self.spare)]
        final = {v.cell: k for k, (v, _, _) in enumerate(inside)}
        # {(node, length of its stretch so far, nodes of the cells that come again): (cost, {cell: node})}
        ways = {(first, STRIDE, ()): (0, {})}
        for k, (v, t, now) in enumerate(inside):
            new = {}
            for (node, length, _), (cost, names) in ways.items():
                for p in (node - 1, node, node + 1):
                    if (not first <= p <= last or p > node and length < STRIDE or p != names.get(v.cell, p)
                            or p < node and v.cell not in names or v.cell in fixed and p != now):
                        continue
                    got = cost + (0 if p == now else self._astray(v, t, p) ** 2), {**names, v.cell: p}
                    run = STRIDE if p < node else min(STRIDE, (length if p == node else 0) + int(v.length))
                    key = p, run, tuple((c, q) for c, q in got[1].items() if final[c] > k)
                    if key not in new or got[0] < new[key][0]:
                        new[key] = got
            ways = new
        done = [w for (node, length, _), w in ways.items() if node == last or node == last - 1 and length >= STRIDE]
        if not done:
            return None
        cost, names = min(done, key=lambda w: w[0])
        return cost, {c: self.order[p % n] for c, p in names.items()}

    def _astray(self, v, t, p):
        """How far a computer driver strays from the line when the cell of the visit names the node at the place p. It
        steers straight at that node (0x8008E340): too early it cuts the corners before it, too late it turns back."""
        i = v.ahead - 1
        a, b, size = self.at(i), self.at(i + 1), self.ends[i + 1] - self.ends[i]
        u = (v.start - self.ends[i]) / size if size else 0
        here, to = [a[k] + u * (b[k] - a[k]) for k in range(3)], self.at(p)
        cut = [_beside(self.at(q), here, to) for q in range(v.ahead + t, p)]
        return max([CUT * c for c in cut] + [v.start + v.length + self._turn(t) - self._end(p), 0])

    def _named(self, v, t):
        """The place of the node that the cell of the visit names, in the turn t; None for none."""
        node = v.cell and self.name(v.cell)
        return self.near(node, v.ahead + t) if node in self.place else None

    def _turn(self, t):
        return t // len(self.order) * self.ends[-1]

    def _end(self, place):
        """Distance of the node at the place in driving order, counted on over node 0."""
        turn, i = divmod(place, len(self.order))
        return turn * self.ends[-1] + self.ends[i]


def touched(old, new, ids):
    """Numbers of the nodes at the ends of the pieces of the new line that the old one did not have, and the next."""
    def at(n):
        return n.x, n.y, n.z
    out = set()
    for i, n in enumerate(new):
        a, b = ids[i], ids[n.next]
        if None in (a, b) or old[a].next != b or at(old[a]) != at(n) or at(old[b]) != at(new[n.next]):
            out |= {i, n.next, new[n.next].next}
    return out


def _missing(lap, visits, changed):
    return [p for p in lap.missing(visits) if lap.order[p] in changed]


def mend(payload, nodes, changed, own=()):
    """{(section, offset of a cell in its grid): node} that give a figure on a changed racing line every node; empty
    when it gets them already. changed: the nodes that may lack a cell (touched); own: sections whose cells are
    filled in later (ownsection)."""
    lap = _Lap(payload, nodes, own)
    lines = {0: lap.visits()}
    if not _missing(lap, lines[0], changed):
        return {}
    lines.update((beside, lap.visits(beside)) for beside in BESIDE)
    lap.find_spare([v for visits in lines.values() for v in visits])
    fixed = set()
    for visits in lines.values():
        for _ in range(TRIES):
            before, kept = _missing(lap, visits, changed), dict(lap.names)
            for p in before:
                if p in _missing(lap, visits, changed):
                    lap.mend(visits, p, fixed)
            if len(_missing(lap, visits, changed)) >= len(before):
                lap.names = kept
                break
        fixed |= {v.cell for v in visits}
    return {(i, k): node for (i, k), node in lap.names.items() if lap.track.grids[i].cells[k + 2] != node}


def rename(payload, names):
    """Chunk-0 payload with the nodes names (mend) in its cells."""
    out, secs = bytearray(payload), spatial.sections(payload)
    for (section, k), node in names.items():
        at = secs[section].offset
        out[at + struct.unpack_from("<I", payload, at + 0xB8)[0] + k + 2] = node
    return bytes(out)


def hints(payload, nodes, changed):
    """A hint for every node of changed that a figure on the line of the built track does not get."""
    lap = _Lap(payload, nodes)
    return [NO_CELL % (p + 1, *lap.at(p)[:2]) for p in _missing(lap, lap.visits(), changed)]
