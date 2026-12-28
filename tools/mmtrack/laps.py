"""The nodes that a figure driving along a changed racing line gets from the grid cells (part 16; NOTES.md, "Knoten der
Ideallinie"). Whole numbers but for lengths on the line. Messages are German.

- The game takes the node a cell names only when it is the one the figure has, a neighbour of it or one beyond a
  fork (0x8008FA38, once per picture). A node that no cell on the way names keeps the figure at the node before it,
  its laps never count, and a cell with bit 5 that names another one eliminates it. The direction in the cell plays
  no part.
- line.retag gives a cell the piece of the line nearest to its centre. With pieces hardly longer than a cell none
  may be left for a node on the way, or only the corner of one. mend finds these nodes on the ground the figure
  drives on, and hands the cells around them out anew.
- The line comes first, then the ways up to 100 beside it. Those up to 200 get what is left, without a hint.
- Further away, past an obstacle on its other side say, any way is possible. There cells side by side have to name the
  same node or neighbours, as far as they did on the disc: then no way across them loses a node (_Field).
- Cells that another part of the line uses, or that name no node, stay as they are, and those of another road where
  a wrong node eliminates (bit 5) or the line runs near.
"""
import hashlib
import math
import struct
from typing import NamedTuple

from . import spatial
from .line import NO_NODE
from .sections import ABYSS, SHORTCUT, _grids, _Track, _spot
from .spatial import far
from .sprache import T, listed

STEP = 10                   # between the places looked at along the line
STRIDE = 80 + STEP          # the fastest figures drive just under 80 per picture: a shorter stretch may be missed. Its
                            # length is known to a STEP
NARROW = sorted(range(-100, 101, 10), key=abs)      # ways beside the line that have to find every node; no figure keeps
WIDE = (-200, 200)                                  # its distance to less than 10. WIDE: as far as it goes
HIGH = 300                  # over ground so far below the line a figure may drive or fly: both have to do
NEAR = 3                    # a cell that names a node further from the one ahead belongs to another road
LAG = 5                     # nodes behind the line that a figure may still catch up
CUT = 3                     # cutting a corner is so much worse for the computer drivers than going on behind a node
TRIES = 3                   # for the cells around one node: those for the next one may take from it again
WIDEST = 4                  # nodes before and after a missing one that may give cells
CROWD, ALIKE = 1000, 20    # so many ways are followed at a time, else so many to a node and length
MARGIN = LAG + 1            # pieces around a changed one that show whether a figure gets on
SPAN = 100                  # between the points that show which cells lie side by side; the cells are 4 times as wide
FEW = 5                     # so many hints of a kind stand alone, more go into one
ON = T("Das Spiel erkennt diesen Punkt beim Fahren entlang der Linie nicht, die Runden des Spielers zählen dann nicht.")
ALL_ON = T("Das Spiel erkennt sie beim Fahren entlang der Linie nicht, die Runden des Spielers zählen dann nicht.")
BESIDE = T("Das Spiel erkennt diesen Punkt nicht überall, wenn man bis zu 100 neben der Linie fährt; die Runden des "
           "Spielers zählen dann nicht.")
ALL_BESIDE = T("Das Spiel erkennt sie nicht überall, wenn man bis zu 100 neben der Linie fährt; die Runden des "
               "Spielers zählen dann nicht.")
OTHER = T("Das Spiel erkennt diesen Punkt vielleicht nicht, wenn man weiter neben der Linie fährt, etwa auf der "
          "anderen Seite des Hindernisses; die Runden des Spielers zählen dann nicht.")
ALL_OTHER = T("Das Spiel erkennt sie vielleicht nicht, wenn man weiter neben der Linie fährt, etwa auf der anderen "
              "Seite des Hindernisses; die Runden des Spielers zählen dann nicht.")
ONE = T("Hinweis: Fahrlinie, Punkt %d (%d, %d): %s Punkte dort weiter auseinander setzen oder den Punkt löschen.")
MANY = T("Hinweis: Fahrlinie, %d Punkte: %s Punkte dort weiter auseinander setzen oder welche löschen. Es sind die "
         "Punkte %s.")


def _square(v):
    return v * v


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
    turned = [(y / size, -x / size) for x, y in ways for size in [math.sqrt(x * x + y * y)]]
    x, y = (sum(t[k] for t in turned) for k in (0, 1))
    size = max(x * x + y * y, len(ways) / 2)            # 2 / size: 1 / cos of half the turn, squared, up to 60 degrees
    return (len(ways) * beside * x / size, len(ways) * beside * y / size) if ways else (0, 0)


def _beside(p, a, b):
    """Distance of the point p from the straight way a-b."""
    d = [b[k] - a[k] for k in range(3)]
    size = sum(v * v for v in d)
    u = max(0, min(1, sum((p[k] - a[k]) * d[k] for k in range(3)) / size)) if size else 0
    return far(p, [a[k] + u * d[k] for k in range(3)])


class _Visit:
    """A stretch of a way over one cell: place of the node ahead at its start (counted on over node 0) and at its end,
    distance of the start from node 0, length, cell (grid, offset) or None, whether a node out of turn eliminates."""

    def __init__(self, ahead, at, cell, deadly):
        self.ahead = self.last = ahead
        self.start, self.length, self.cell, self.deadly = at, 0, cell, deadly


class _Point(NamedTuple):
    """A node of a way that is no racing line."""
    x: int
    y: int
    z: int
    next: int
    b: int


class _Lap:
    """walks: a dict that keeps the ways over the same ground for other laps, see rides."""

    def __init__(self, payload, nodes, own=(), walks=None):
        self.track, self.nodes, self.own = _Track(payload, b"", nodes), nodes, own
        self.walks = {} if walks is None else walks
        self.shape = shape(payload), tuple((n.x, n.y, n.z, n.next) for n in nodes)
        self.order = way(self.nodes)
        self.place = {node: i for i, node in enumerate(self.order)}
        self.names = {}                                 # {cell: new node}
        self.strays = {}                                # what astray gave
        self.ends = [0.0]                               # distance of every node in driving order, then of node 0
        for i in range(len(self.order)):
            self.ends.append(self.ends[-1] + far(self.at(i), self.at(i + 1)))

    def at(self, place):
        """The point of the node at the place in driving order, counted on over node 0."""
        n = self.nodes[self.order[place % len(self.order)]]
        return n.x, n.y, n.z

    def name(self, cell):
        """The node on the way that the cell names, None for none."""
        node = self.names.get(cell)
        if node is None and cell is not None:
            node = self.track.grids[cell[0]].cells[cell[1] + 2]
        return node if node != NO_NODE and node in self.place else None

    def near(self, node, to):
        """The place of the node in driving order that is nearest to the place to, counted on over node 0."""
        n = len(self.order)
        return to + (self.place[node] - to + n // 2) % n - n // 2

    def stretches(self, nodes, margin=MARGIN):
        """[(lo, hi)]: the pieces to the places lo..hi show whether a figure gets the nodes."""
        n = len(self.order)
        need = {(self.place[i] + d) % n for i in nodes if i in self.place for d in range(-margin, margin + 1)}
        if len(need) == n:
            return [(1 - MARGIN, n + MARGIN)]
        out, first = [], next(p for p in range(n) if p not in need)
        for p in range(first + 1, first + n):
            if p % n in need:
                if out and out[-1][1] == p - 1:
                    out[-1] = out[-1][0], p
                else:
                    out.append((p, p))
        return out

    def rides(self, lo, hi, beside=0):
        """[visits] on the pieces to the places lo..hi: of a figure on the ground and, where that lies far below the
        line, of one that flies there."""
        key = self.shape, lo, hi, beside
        if key not in self.walks:                       # the entries of a file and its versions while it is built are
            out = [self.visits(lo, hi, beside)]         # mostly the same here, and the ground takes long
            self.walks[key] = out + [self.visits(lo, hi, beside, HIGH)] if self.high else out
        return self.walks[key]

    def visits(self, lo, hi, beside=0, depth=ABYSS):
        """[_Visit] of a figure so far beside the line on the pieces to the places lo..hi. It stands on ground down to
        the depth below the line. Sets high: some of it lies deeper than HIGH."""
        out, section, self.high = [], None, False
        side = [_side(self.at(i - 1), self.at(i), self.at(i + 1), beside) for i in range(lo - 1, hi + 1)]
        for i in range(lo - 1, hi):
            start, size = self._end(i), self._end(i + 1) - self._end(i)
            count = max(1, math.ceil(size / STEP))
            (ax, ay, az), (bx, by, bz) = ((x + dx, y + dy, z) for (x, y, z), (dx, dy) in (
                (self.at(i), side[i - lo + 1]), (self.at(i + 1), side[i - lo + 2])))
            for k in range(count):
                u = k / count
                cell, section, deadly = self._cell(int(ax + u * (bx - ax)), int(ay + u * (by - ay)),
                                                   int(az + u * (bz - az)), section, depth)
                if not out or (out[-1].cell, out[-1].deadly) != (cell, deadly):
                    out.append(_Visit(i + 1, start + size * u, cell, deadly))
                out[-1].length += size / count
                out[-1].last = i + 1
        return out

    def _cell(self, x, y, z, section, depth):
        """(cell, section, whether it eliminates) for a figure on the ground nearest to the point, or in the air. There
        it keeps its section until it leaves the grid; then it has the one the game finds (0x800940C8)."""
        ground = min(((abs(g[0] - z), g[0], g[1]) for g in self.track.ground.column(x, y)), default=None)
        stands = ground is not None and ground[1] - z <= depth
        self.high = self.high or stands and ground[1] - z > HIGH
        if stands:
            z, section = ground[1:]
        spot = _spot(self.track, section, (x, y, z))
        if spot is None:
            return None, None, False
        return spot[:2], spot[0], stands and bool(self.track.grids[spot[0]].cells[spot[1]] & SHORTCUT)

    def missing(self, visits):
        """{place of a node that a figure on the visits may not get: {how it gets stuck}} (_read). It reads a cell at
        least every STRIDE, where it likes: a shorter stretch is read or not. One that is stuck is given its next node
        and goes on."""
        out, given = {}, visits[0].ahead - MARGIN       # given: the last node a figure was given, never one twice
        lag = self._lag()
        reads, k = [], 0                                # reads: [(distance, {(place it may be at, its furthest)})]
        while k < len(visits):
            v, k = visits[k], k + 1
            if v.cell and v.cell[0] in self.own:
                reads = []                              # nobody knows yet
                continue
            node, last = self.name(v.cell), v.start + v.length - STEP
            if len(reads) == 1 and len(reads[0][1]) == 1:                   # by far the most: nothing happens
                (p, _), = reads[0][1]
                if node in (None, self.order[p % len(self.order)]) and v.last - p <= lag:
                    reads = [(last, reads[0][1])]
                    continue
            alike = all(r[1] == reads[0][1] for r in reads)
            for d in range(0, STRIDE, STEP):
                here = v.start + d
                if d and here > last + STEP / 2:
                    break
                reads = [r for r in reads if r[0] >= here - STRIDE]
                at = set().union(*(r[1] for r in reads))
                now, stuck = self._read(v, node, at)
                for top, how in stuck.items():
                    out.setdefault((top + 1) % len(self.order), set()).update(how)
                if stuck and not now:
                    lost, reads = max(stuck) + 1, []
                    if given < lost <= v.last + NEAR:
                        given = lost
                        k = next((i for i in range(k) if visits[i].ahead > lost), k - 1)
                        reads = [(visits[k].start - STEP, {(lost, lost)})]
                    break
                if now:
                    reads.append((here, now))
                if alike and (now == at or v.length >= STRIDE):
                    reads = [(last, now)] if now else []
                    break
            else:
                reads = [(last, reads[-1][1])] if reads else []
        return out

    def _lag(self):
        return min(LAG, len(self.order) - 2)

    def _read(self, v, node, at):
        """(at after a figure has read the node of the visit, {furthest place of one that is stuck then: {how}}). How:
        (node it has, cell, node that eliminates it) or (node it has,). Nothing known: the node says where it is."""
        if not at:
            now = None if node is None else self.near(node, v.ahead)
            return ({(now, now)} if now is not None and -2 <= now - v.ahead <= NEAR else set()), {}
        now, stuck, lag = set(), {}, self._lag()
        for p, top in at:
            have = self.order[p % len(self.order)]
            if node not in (None, have) and self.track.neighbours(have, node):
                p, have = self.near(node, p), node
            if v.deadly and node not in (None, have):
                stuck.setdefault(top, set()).add((have, v.cell, node))
            elif v.last - p > lag:
                stuck.setdefault(max(top, p), set()).add((have,))
            else:
                now.add((p, max(top, p)))
        return now, stuck

    def share(self, visits, lo, hi, fixed, spare):
        """{cell: node} for the visits on the pieces to the places lo..hi so that every node there gets a stretch, or
        None. The cheapest by what new names do to the computer drivers (astray). fixed: cells that keep their node."""
        if hi - lo + 3 > len(self.order):
            return None
        around = [(v, self.named(v)) for v in visits if lo - 2 <= v.ahead <= hi + 2]
        fixed = fixed | {v.cell for v, _ in around if not lo <= v.ahead <= hi}
        before = [p for v, p in around if v.ahead < lo and p is not None and lo - 3 <= p <= lo + 1]
        after = [p for v, p in around if v.ahead > hi and p is not None and hi - 1 <= p <= hi + 3]
        if not before or not after or before[-1] >= after[0]:
            return None
        first, last = before[-1], after[0]
        inside = [(v, p) for v, p in around if lo <= v.ahead <= hi and p is not None and (
            abs(p - v.ahead) <= NEAR or v.cell in spare)]
        final = {v.cell: k for k, (v, _) in enumerate(inside)}
        # {(node, length of its stretch so far, nodes of the cells that come again): (cost, {cell: node})}
        ways = {(first, STRIDE, ()): (0, {})}
        for k, (v, now) in enumerate(inside):
            new = {}
            for (node, length, _), (cost, names) in ways.items():
                for p in (node - 1, node, node + 1):
                    if (not first <= p <= last or p > node and length < STRIDE or p != names.get(v.cell, p)
                            or p < node and v.cell not in names or v.cell in fixed and p != now):
                        continue
                    got = cost + (0 if p == now else _square(self.astray(v, p))), {**names, v.cell: p}
                    run = STRIDE if p < node else min(STRIDE, (length if p == node else 0) + int(v.length))
                    key = p, run, tuple((c, q) for c, q in got[1].items() if final[c] > k)
                    if key not in new or got[0] < new[key][0]:
                        new[key] = got
            ways = new if len(new) <= CROWD else _cheapest(new)
        done = [w for (node, length, _), w in ways.items() if node == last or node == last - 1 and length >= STRIDE]
        if not done:
            return None
        return {c: self.order[p % len(self.order)] for c, p in min(done, key=lambda w: w[0])[1].items()}

    def astray(self, v, p):
        """How far a computer driver strays from the line when the cell of the visit names the node at the place p. It
        steers straight at that node (0x8008E340): too early it cuts the corners before it, too late it turns back."""
        key = v.ahead, v.start, v.length, p
        if key in self.strays:
            return self.strays[key]
        i = v.ahead - 1
        a, b, size = self.at(i), self.at(i + 1), self._end(i + 1) - self._end(i)
        u = (v.start - self._end(i)) / size if size else 0
        here, to = [a[k] + u * (b[k] - a[k]) for k in range(3)], self.at(p)
        cut = [_beside(self.at(q), here, to) for q in range(v.ahead, p)]
        self.strays[key] = max([CUT * c for c in cut] + [v.start + v.length - self._end(p), 0])
        return self.strays[key]

    def named(self, v):
        """The place of the node that the cell of the visit names, None for none."""
        node = self.name(v.cell)
        return None if node is None else self.near(node, v.ahead)

    def _end(self, place):
        """Distance of the node at the place in driving order, counted on over node 0."""
        turn, i = divmod(place, len(self.order))
        return turn * self.ends[-1] + self.ends[i]


def shape(payload, named=False):
    """What the ways of a figure depend on in the payload: all of it, but only bit 5 of the cells. named: and what
    mend depends on, their nodes too."""
    out = bytearray(payload)
    for s in spatial.sections(payload):
        nx, ny, cells = struct.unpack_from("<2HI", payload, s.offset + 0xB4)
        for k in range(s.offset + cells, s.offset + cells + 8 * nx * ny, 8):
            out[k:k + 8] = bytes([out[k] & SHORTCUT, 0, out[k + 2] if named else 0, 0, 0, 0, 0, 0])
    return hashlib.sha256(out).digest()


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


class Change:
    """A changed racing line. payload: chunk 0 of the entry as it is on the disc, old: its racing line, obstacles:
    their outlines, walks: see _Lap."""

    def __init__(self, payload, old, nodes, ids, obstacles=(), walks=None):
        self.payload, self.old, self.ids, self.obstacles = payload, old, ids, obstacles
        self.walks = {} if walks is None else walks
        self.touched = touched(old, nodes, ids)         # the nodes where a figure may get stuck now
        self.lap, self.known = None, {}

    def lacking(self, lap, visits, beside, known=False):
        """Places of the nodes that a figure on the visits so far beside the line may not get, without those that the
        original line lacks just there: a figure on it gets stuck in the same way. known: with them, when a touched
        node has a part in it."""
        out = lap.missing(visits)
        if out and beside not in self.known:
            self.lap = self.lap or _Lap(self.payload, self.old, (), self.walks)
            rides = self.lap.rides(1 - MARGIN, len(self.lap.order) + MARGIN, beside)
            self.known[beside] = {how for r in rides for hows in self.lap.missing(r).values() for how in hows}
        return {p for p, hows in out.items()
                if known and self.touched & {lap.order[p]}.union(*((how[0], *how[2:]) for how in hows))
                or not all(self._before(how) in self.known[beside] for how in hows)}

    def _before(self, how):
        """How a figure gets stuck, in the numbers of the original line."""
        return (self.ids[how[0]], *((how[1], self.ids[how[2]]) if how[1:] else ()))


class _Mend:
    """The search of mend. ways: {distance beside the line: [visits of a stretch]}."""

    def __init__(self, lap, change, ways):
        self.lap, self.change, self.ways = lap, change, ways
        n = len(lap.order)
        far, used, self.feet = set(), set(), set()      # feet: next to a section filled in later, whose nodes fit them
        self.places = {}, {}                            # {cell: places ahead on any way}: driving, and flying too
        for beside in (0, -50, 50, -100, 100, *WIDE):               # no cell is so narrow that it lies between
            rides = lap.rides(1, n, beside)
            for a, b in (p for ride in rides for p in zip(ride, ride[1:])):
                if any(v.cell and v.cell[0] in lap.own for v in (a, b)):
                    self.feet |= {a.cell, b.cell}
            for v, flies in ((v, k) for k, ride in enumerate(rides) for v in ride):
                for places in self.places[flies:]:
                    places.setdefault(v.cell, set()).add(v.ahead % n)
                place = lap.named(v)
                if place is not None:
                    (used if abs(place - v.ahead) <= NEAR else far).add(v.cell)
        # cells of other roads that no way along the line uses
        self.spare = {(i, k) for i, k in far - used if not lap.track.grids[i].cells[k] & SHORTCUT}

    def around(self, place, size):
        """[(distance beside the line, visits)] on the pieces up to size from the place."""
        n, out = len(self.lap.order), []
        for beside, stretches in self.ways.items():
            for visits in stretches:
                turn = next((t for t in (0, n, -n) if visits[0].ahead <= place + t <= visits[-1].ahead), None)
                if turn is not None:
                    out.append((beside, place + turn, [v for v in visits if abs(v.ahead - place - turn) <= size]))
        return out

    def score(self, parts, best=(math.inf,)):
        """What is wrong on the parts, the worst first: nodes missing on the line, up to 100 and up to 200 beside it,
        computer drivers astray. Best itself when it is sure to be no better."""
        lap, lacks, cost = self.lap, [0, 0, 0], {}
        for beside, _, visits in parts:
            lacks[(beside != 0) + (beside in WIDE)] += len(self.change.lacking(lap, visits, beside, beside == 0))
            if (*lacks, 0) > best:
                return best
            for v in visits:
                if v.cell in lap.names and lap.names[v.cell] != lap.track.grids[v.cell[0]].cells[v.cell[1] + 2]:
                    cost[v.cell] = max(cost.get(v.cell, 0), _square(lap.astray(v, lap.named(v))))
        return (*lacks, sum(cost.values()))

    def tries(self, parts, fixed):
        """[{cell: node}] worth a look for the parts. fixed: cells that keep their node."""
        lap, out = self.lap, []
        for _, at, visits in parts:
            for width in range(1, WIDEST + 1):
                out.append(lap.share(visits, at - width, at + width, fixed, self.spare))
            for v in visits:
                now = lap.named(v)
                if (now is not None and abs(v.ahead - at) <= NEAR and v.cell not in fixed
                        and (abs(now - v.ahead) <= NEAR or v.cell in self.spare)):
                    out += [{v.cell: lap.order[p % len(lap.order)]} for p in range(at - 1, at + 2) if p != now]
        return out

    def pass_on(self, place):
        """Lets the cells the node lies in name the next one, as on the disc: a computer driver steers at the node until
        its cell names another one, and would circle around it. Not when a figure would get fewer nodes for it."""
        lap, n, size = self.lap, len(self.lap.order), WIDEST + MARGIN
        parts = self.around(place, size)
        lacks = [self.change.lacking(lap, visits, beside, beside == 0) for beside, _, visits in parts]
        fixed = self.feet | {c for c, ahead in self.places[1].items()
                             if any((p - place + size) % n > 2 * size for p in ahead)}
        for _, at, visits in parts:
            k = next((k for k, v in enumerate(visits) if v.ahead == at + 1), 0)
            now = lap.named(visits[k])
            if not k or now is None or not at - NEAR <= now <= at:
                continue
            kept, names = lap.names, {}
            for back, v in enumerate(reversed(visits[max(0, k - 2):k + 1])):       # those before it may have to follow
                if v.cell in fixed or v.cell in names or lap.named(v) is None:
                    break
                names[v.cell] = lap.order[(at + 1 - back) % n]
                lap.names = {**kept, **names}
                if all(self.change.lacking(lap, visits, beside, beside == 0) <= had
                       for (beside, _, visits), had in zip(parts, lacks)):
                    break
                lap.names = kept

    def circled(self):
        """How many cells name the node they lie behind, see pass_on."""
        firsts = {(b, v.ahead): (self.lap.named(v), v.cell) for b, rides in self.ways.items() for ride in rides
                  for v in reversed(ride) if v.ahead - 1 > ride[0].ahead}
        return len({cell for (_, ahead), (now, cell) in firsts.items() if now is not None and now < ahead})

    def improve(self, place):
        """Hands out the cells around the place in the best way found; False when none is better."""
        lap, n, size = self.lap, len(self.lap.order), WIDEST + MARGIN
        parts, kept = self.around(place, size), lap.names
        best, seen = (self.score(parts), kept), []
        for places in reversed(self.places):            # who flies there elsewhere comes last
            fixed = self.feet | {c for c, at in places.items() if any((p - place + size) % n > 2 * size for p in at)}
            for names in self.tries(parts, fixed):
                if names and names not in seen:
                    seen.append(names)
                    lap.names = {**kept, **names}
                    best = min(best, (self.score(parts, best[0]), lap.names), key=lambda b: b[0])
                    lap.names = kept
            if not any(best[0][:2]):
                break
        lap.names = best[1]
        return best[1] is not kept


class _Field:
    """The road around the changed pieces as cells side by side, wherever a figure can drive from one to the other. When
    all that lie side by side name the same node or neighbours, no way across them loses a node, on whichever side of
    an obstacle. Only pairs count that did so on the disc."""

    def __init__(self, lap, change):
        self.lap, self.obstacles, n = lap, change.obstacles, len(lap.order)
        near = {(lap.place[i] + d) % n for i in change.touched if i in lap.place for d in (-1, 0, 1)}
        self.cells = {(i, k) for i, g in enumerate(lap.track.grids) if i not in lap.own
                      for k in range(0, len(g.cells), 8) for node in [lap.name((i, k))]
                      if node is not None and lap.place[node] in near}
        self.middle = {}                                # {cell: a point of its road}
        self.feet = set()                               # next to a section filled in later, whose nodes fit them
        beside = self._beside()
        clear = {c for c in beside if lap.name(c) is None}
        self.beside = {c: d - clear for c, d in beside.items() if c not in clear}
        while clear:                                    # over cells without a node a figure keeps the one it has
            group, edge = [clear.pop()], set()
            for c in group:
                edge |= beside[c] - clear - set(group)
                group += beside[c] & clear
                clear -= beside[c]
            edge = {c for c in edge if lap.name(c) is not None}
            for c in edge:
                self.beside[c] |= edge - {c}
        grids, links = _grids(change.payload, spatial.sections(change.payload)), _links(change.old)

        def before(c):
            return grids[c[0]].cells[c[1] + 2] if c[0] < len(grids) else NO_NODE
        kept = {old: i for i, old in enumerate(change.ids) if old is not None}
        self.disc = {c: kept.get(before(c)) for c in self.beside}               # {cell: the node it named there}
        for c in self.beside:
            self.beside[c] = {d for d in self.beside[c] if max(before(c), before(d)) < len(links)
                              and (before(d) in links[before(c)] or before(c) in links[before(d)])}

    def _beside(self):
        """{cell: cells a figure can come to from it or the other way round}, from points every SPAN on the ground."""
        track, points, stands, out = self.lap.track, set(), {}, {}
        for i, k in self.cells:
            g = track.grids[i]
            (w, h), (y, x) = g.size, divmod(k // 8, g.ends[0] // g.size[0])
            corners = [[sum(m[q] * (v * 4096 - m[3]) for m, v in zip(g.rows, (a, b, 0))) // 4096 ** 2 for q in (0, 1)]
                       for a in (x * w, x * w + w) for b in (y * h, y * h + h)]
            lo, hi = ([f(c[q] for c in corners) // SPAN for q in (0, 1)] for f in (min, max))
            points |= {(a, b) for a in range(lo[0] - 1, hi[0] + 3) for b in range(lo[1] - 1, hi[1] + 3)}
        for a, b in sorted(points):
            x, y = a * SPAN, b * SPAN
            if any(_inside(ring, x, y) for ring in self.obstacles):
                continue
            for z, section, _ in track.ground.column(x, y):
                spot = _spot(track, section, (x, y, z))
                if spot is not None:
                    stands.setdefault((a, b), []).append((z, spot[:2]))
                    self.middle.setdefault(spot[:2], []).append((x, y))
        self.middle = {c: [sum(v) / len(v) for v in zip(*at)] for c, at in self.middle.items()}
        for (a, b), here in stands.items():
            for there in filter(None, (stands.get((a + p, b + q)) for p, q in ((1, 0), (0, 1), (1, 1), (1, -1)))):
                for z, c in here:
                    up, d = min(there, key=lambda s: abs(s[0] - z))
                    if c == d or abs(up - z) > 1.5 * SPAN:
                        continue
                    if c[0] in self.lap.own or d[0] in self.lap.own:
                        self.feet |= {c, d}
                    else:
                        out.setdefault(c, set()).add(d)
                        out.setdefault(d, set()).add(c)
        return out

    def broken(self):
        """[(cell, cell)] side by side that name nodes further apart."""
        name, track = self.lap.name, self.lap.track
        return sorted((c, d) for c, cells in self.beside.items() for d in cells
                      if c < d and not track.neighbours(name(c), name(d)))

    def spread(self, fixed):
        """{cell: node} for cells that are not fixed, so that fewer pairs are broken. As far as that goes they name the
        node they had on the disc: the computer drivers steer straight at it, and those past an obstacle would turn
        back for the points of the way round. Rather not into the obstacle, though, or back."""
        lap, n = self.lap, len(self.lap.order)
        near = sorted({lap.place[lap.name(c)] for c in self.cells})
        now = {c: lap.near(lap.name(c), near[len(near) // 2]) for c in self.beside}
        beside = {c: [d for d in cells if abs(now[c] - now[d]) < n // 2] for c, cells in self.beside.items()}
        free = {c: None for c in sorted(now) if c in self.cells and c not in fixed}
        held = {c: p for c, p in now.items() if c not in free}

        def widen(places, by):                          # every free cell at most by from those beside it
            out, todo = dict(places), list(places)
            for c in todo:
                for d in beside[c]:
                    if d in free and (d not in out or (out[c] + by - out[d]) * by < 0):
                        out[d] = out[c] + by
                        todo.append(d)
            return out

        wish = {c: now[c] if self.disc[c] is None else lap.near(self.disc[c], now[c]) for c in free}

        def cost(c, p):
            (x, y), a, b, to = self.middle[c], lap.at(p - 1), lap.at(p + 1), lap.at(p)
            behind = (b[0] - a[0]) * (x - to[0]) + (b[1] - a[1]) * (y - to[1]) > 0
            return abs(p - wish[c]) + 1000 * (behind or any(_through(ring, (x, y), to) for ring in self.obstacles))
        most, least, found = widen(held, 1), widen(held, -1), []
        start = {**now, **{c: max(least[c], min(most[c], wish[c])) for c in free if c in most}}
        for by in (1, -1):
            places, again = widen(start, by), True
            while again:
                again = False
                for c in free:
                    for p in (places[c] - 1, places[c] + 1):
                        if cost(c, p) < cost(c, places[c]) and all(abs(p - places[d]) <= 1 for d in beside[c]):
                            places[c], again = p, True
            found.append((sum(abs(places[c] - places[d]) > 1 for c in beside for d in beside[c]),
                          sum(cost(c, places[c]) for c in free), -by, places))
        places = min(found, key=lambda f: f[:3])[3]
        return {c: lap.order[places[c] % n] for c in free if places[c] != now[c]}


def _links(nodes):
    return [{i, n.next, n.b} for i, n in enumerate(nodes)]


def _inside(ring, x, y):
    return sum((b[1] > y) != (a[1] > y) and x < a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
               for a, b in zip(ring, ring[1:] + ring[:1])) % 2 == 1


def _through(ring, p, q):
    """Whether the straight way p-q in x/y goes through the outline."""
    def side(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return any(side(p, q, a) * side(p, q, b) < 0 and side(a, b, p) * side(a, b, q) < 0
               for a, b in zip(ring, ring[1:] + ring[:1]))


def _cheapest(ways):
    """The cheapest ways of _Lap.share to every node and length: many cells that come again make them too many."""
    out, seen = {}, {}
    for key, way in sorted(ways.items(), key=lambda w: w[1][0]):
        seen[key[:2]] = seen.get(key[:2], 0) + 1
        if seen[key[:2]] <= ALIKE:
            out[key] = way
    return out


def _ways(lap, change, besides):
    return {b: [ride for lo, hi in lap.stretches(change.touched) for ride in lap.rides(lo, hi, b)] for b in besides}


def _lacking(lap, change, ways, known=()):
    """{distance beside the line: places of the nodes that a figure there may not get}; known: distances at which
    those count that the original line lacks as well."""
    return {b: set().union(*(change.lacking(lap, visits, b, b in known) for visits in way)) for b, way in ways.items()}


def _other_side(lap, change):
    """Places of the points round an obstacle for which the laps of a figure that passes it on the other side do not
    count, though they do on the disc."""
    if not change.obstacles:
        return []
    n, at, new = len(lap.order), {}, [p for p, node in enumerate(lap.order) if change.ids[node] is None]
    for p in new:
        a, b = (next(q for q in range(p, p + by * n, by) if q % n not in new) for by in (-1, 1))
        a, b, (x, y, z) = lap.at(a), lap.at(b), lap.at(p)
        if any(_through(ring, a, b) for ring in change.obstacles):
            d, e = b[0] - a[0], b[1] - a[1]
            u = ((x - a[0]) * d + (y - a[1]) * e) / (d * d + e * e)
            at[lap.order[p]] = int(2 * (a[0] + u * d) - x), int(2 * (a[1] + u * e) - y), z
    if not at:
        return []
    other = _Lap(lap.track.payload, [_Point(*at.get(i, (m.x, m.y, m.z)), m.next, m.b)
                                     for i, m in enumerate(lap.nodes)], lap.own, change.walks)
    grids, links = _grids(change.payload, spatial.sections(change.payload)), _links(change.old)

    def before(cell):
        node = grids[cell[0]].cells[cell[1] + 2] if cell and cell[0] < len(grids) else NO_NODE
        return node if node < len(links) else None
    out = []
    for lo, hi in lap.stretches(at, min(MARGIN, (n - len(at)) // 2 - 1)):    # no whole lap: there it may catch up
        for ride in other.rides(lo, hi):
            if _counts(ride, before, links) and not _counts(ride, lap.name, lap.track.links, lap.own):
                out += [p for p in new if lap.order[p] in at and any((p + t) in range(lo, hi + 1) for t in (0, n, -n))]
    return sorted(set(out))


def _aside(lap, change):
    """Places of the points that a figure may miss further beside the line, where there is an obstacle to pass."""
    out = set(_other_side(lap, change))
    if change.obstacles:
        for pair in _Field(lap, change).broken():
            a = lap.place[lap.name(pair[0])]
            a, b = sorted((a, lap.near(lap.name(pair[1]), a)))
            out |= {p % len(lap.order) for p in range(a + 1, b) if b - a <= NEAR + 1}
    return sorted(out)


def _counts(visits, name, links, own=()):
    """Whether a figure on the visits has the node of its cell at the end, whichever of the short ones it reads."""
    at, last = set(), None
    for v in visits:
        node = name(v.cell)
        if v.cell and v.cell[0] in own:
            at = set()                                  # nobody knows yet
        if node is None or v.cell[0] in own:
            continue
        last, now = node, set()
        for have in at or {node}:
            if node in links[have] or have in links[node]:
                now.add(node)
            elif v.deadly:
                return False
            else:
                now.add(have)
        at = now | at if v.length < STRIDE else now
    return all(last in links[have] or have in links[last] for have in at)


def _hand_out(work, lap, change, ways):
    """Names of the lap that give a figure on the ways its nodes."""
    left = dict.fromkeys(range(len(lap.order)), TRIES)
    while True:
        lacks = _lacking(lap, change, ways, (0,))
        place = next((p for b in ways for p in sorted(lacks[b]) if left[p]), None)
        if place is None:
            break
        left[place] = left[place] - 1 if work.improve(place) else 0


def _widen(work, ways):
    """Names of the lap for the cells away from the line as well (_Field). What is left: (points round an obstacle that
    do not count on its other side, cells side by side that do not fit)."""
    lap, change = work.lap, work.change
    field = _Field(lap, change)
    if not field.broken():
        return len(_other_side(lap, change)), 0
    n, lacks, names, circled = len(lap.order), _lacking(lap, change, ways), lap.names, work.circled()
    near = {p % n for lo, hi in lap.stretches(change.touched) for p in range(lo, hi + 1)}
    rides = [(b, r) for b in (0, -50, 50, -100, 100) for r in lap.rides(1, n, b)]
    rides += [(b, r) for b, way in ways.items() for r in way]
    best = (len(_other_side(lap, change)), len(field.broken())), names      # rather nothing than something worse
    for free in range(3):           # 0: no cell that a figure up to 100 beside the line uses, 1: those beside the line,
        if free < 2:                # 2: and those on it that still do not fit
            keep = field.feet.union(v.cell for b, r in rides for v in r
                                    if v.ahead % n not in near or not free or b == 0)
        else:
            lap.names = best[1]
            keep = keep - {c for pair in field.broken() for c in pair}
        lap.names = names
        lap.names = {**names, **field.spread(keep)}
        left = len(_other_side(lap, change)), len(field.broken())
        if left < best[0] and work.circled() <= circled and not any(
                b - lacks[k] for k, b in _lacking(lap, change, ways).items()):
            best = left, lap.names
        if not any(best[0]):
            break
    lap.names = best[1]
    return best[0]


def mend(payload, nodes, change, own=()):
    """{(section, offset of a cell in its grid): node} that give a figure on a changed racing line every node; empty
    when it gets them already. The line itself gets those too that the original one lacks. Further away the cells
    follow (_Field). own: sections whose cells are filled in later (ownsection)."""
    lap = _Lap(payload, nodes, own, change.walks)
    ways = _ways(lap, change, NARROW)
    work = _Mend(lap, change, {**ways, **_ways(lap, change, WIDE)})
    if any(_lacking(lap, change, ways, (0,)).values()):
        _hand_out(work, lap, change, work.ways)
    names = lap.names
    for place in sorted(lap.place[i] for i in change.touched if i in lap.place):
        work.pass_on(place)
    aside, pairs = _widen(work, ways)
    if (aside or pairs) and lap.names != names:         # without it when that leaves less wrong in all
        left, passed, lap.names = (aside, pairs + work.circled()), lap.names, names
        aside, pairs = _widen(work, ways)
        if (aside, pairs + work.circled()) >= left:
            lap.names = passed
    return {(i, k): node for (i, k), node in lap.names.items() if lap.track.grids[i].cells[k + 2] != node}


def rename(payload, names):
    """Chunk-0 payload with the nodes names (mend) in its cells."""
    out, secs = bytearray(payload), spatial.sections(payload)
    for (section, k), node in names.items():
        at = secs[section].offset
        out[at + struct.unpack_from("<I", payload, at + 0xB8)[0] + k + 2] = node
    return bytes(out)


def hints(payload, nodes, change):
    """Hints for the nodes that a figure on the line of the built track, or up to 100 beside it, may not get."""
    lap = _Lap(payload, nodes, (), change.walks)
    lacks = _lacking(lap, change, _ways(lap, change, NARROW))
    beside = set().union(*lacks.values()) - lacks[0]
    out = []
    for one, many, places in (ON, ALL_ON, sorted(lacks[0])), (BESIDE, ALL_BESIDE, sorted(beside)), \
            (OTHER, ALL_OTHER, _aside(lap, change)):
        if len(places) <= FEW:
            out += [ONE % (p + 1, *lap.at(p)[:2], one) for p in places]
        else:
            out.append(MANY % (len(places), many, listed(_runs(lap, places))))
    return out


def _runs(lap, places):
    """The places (from 0) as runs of points (from 1), each with where it begins."""
    runs = []
    for p in places:
        if runs and runs[-1][1] == p - 1:
            runs[-1][1] = p
        else:
            runs.append([p, p])
    return [T("%d bis %d ab (%d, %d)") % (a + 1, b + 1, *lap.at(a)[:2]) if b > a else "%d (%d, %d)" % (
        a + 1, *lap.at(a)[:2]) for a, b in runs]
