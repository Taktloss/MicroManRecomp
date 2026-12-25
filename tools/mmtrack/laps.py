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
- Cells that another part of the line uses, or that name no node, stay as they are, and those of another road where
  a wrong node eliminates (bit 5) or the line runs near.
"""
import math
import struct

from . import spatial
from .line import NO_NODE
from .sections import ABYSS, SHORTCUT, _Track, _spot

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
FEW = 5                     # so many hints of a kind stand alone, more go into one
ON = "Das Spiel erkennt %s beim Fahren entlang der Linie nicht, die Runden des Spielers zählen dann nicht. "
BESIDE = ("Das Spiel erkennt %s nicht überall, wenn man bis zu 100 neben der Linie fährt; die Runden des Spielers "
          "zählen dann nicht. ")
ONE = "Hinweis: Fahrlinie, Punkt %d (%d, %d): %sPunkte dort weiter auseinander setzen oder den Punkt löschen."
MANY = ("Hinweis: Fahrlinie, %d Punkte: %sPunkte dort weiter auseinander setzen oder welche löschen. Es sind die "
        "Punkte %s.")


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
    """A stretch of a way over one cell: place of the node ahead at its start (counted on over node 0) and at its end,
    distance of the start from node 0, length, cell (grid, offset) or None, whether a node out of turn eliminates."""

    def __init__(self, ahead, at, cell, deadly):
        self.ahead = self.last = ahead
        self.start, self.length, self.cell, self.deadly = at, 0, cell, deadly


class _Lap:
    def __init__(self, payload, nodes, own=()):
        self.track, self.nodes, self.own = _Track(payload, b"", nodes), nodes, own
        self.order = way(self.nodes)
        self.place = {node: i for i, node in enumerate(self.order)}
        self.names = {}                                 # {cell: new node}
        self.ends = [0.0]                               # distance of every node in driving order, then of node 0
        for i in range(len(self.order)):
            self.ends.append(self.ends[-1] + math.dist(self.at(i), self.at(i + 1)))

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

    def stretches(self, nodes):
        """[(lo, hi)]: the pieces to the places lo..hi show whether a figure gets the nodes."""
        n = len(self.order)
        need = {(self.place[i] + d) % n for i in nodes if i in self.place for d in range(-MARGIN, MARGIN + 1)}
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
        out = [self.visits(lo, hi, beside)]
        return out + [self.visits(lo, hi, beside, HIGH)] if self.high else out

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
                    got = cost + (0 if p == now else self.astray(v, p) ** 2), {**names, v.cell: p}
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
        i = v.ahead - 1
        a, b, size = self.at(i), self.at(i + 1), self._end(i + 1) - self._end(i)
        u = (v.start - self._end(i)) / size if size else 0
        here, to = [a[k] + u * (b[k] - a[k]) for k in range(3)], self.at(p)
        cut = [_beside(self.at(q), here, to) for q in range(v.ahead, p)]
        return max([CUT * c for c in cut] + [v.start + v.length - self._end(p), 0])

    def named(self, v):
        """The place of the node that the cell of the visit names, None for none."""
        node = self.name(v.cell)
        return None if node is None else self.near(node, v.ahead)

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


class Change:
    """A changed racing line. payload: chunk 0 of the entry as it is on the disc, old: its racing line."""

    def __init__(self, payload, old, nodes, ids):
        self.payload, self.old, self.ids = payload, old, ids
        self.touched = touched(old, nodes, ids)         # the nodes where a figure may get stuck now
        self.lap, self.known = None, {}

    def lacking(self, lap, visits, beside, known=False):
        """Places of the nodes that a figure on the visits so far beside the line may not get, without those that the
        original line lacks just there: a figure on it gets stuck in the same way. known: with them, when a touched
        node has a part in it."""
        out = lap.missing(visits)
        if out and beside not in self.known:
            self.lap = self.lap or _Lap(self.payload, self.old)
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
                    cost[v.cell] = max(cost.get(v.cell, 0), lap.astray(v, lap.named(v)) ** 2)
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


def mend(payload, nodes, change, own=()):
    """{(section, offset of a cell in its grid): node} that give a figure on a changed racing line every node; empty
    when it gets them already. The line itself gets those too that the original one lacks. own: sections whose cells
    are filled in later (ownsection)."""
    lap = _Lap(payload, nodes, own)
    ways = _ways(lap, change, NARROW)
    lacks = _lacking(lap, change, ways, (0,))
    if not any(lacks.values()):
        return {}
    ways.update(_ways(lap, change, WIDE))
    work, left = _Mend(lap, change, ways), dict.fromkeys(range(len(lap.order)), TRIES)
    while True:
        lacks = _lacking(lap, change, ways, (0,))
        place = next((p for b in ways for p in sorted(lacks[b]) if left[p]), None)
        if place is None:
            break
        left[place] = left[place] - 1 if work.improve(place) else 0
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
    lap = _Lap(payload, nodes)
    lacks = _lacking(lap, change, _ways(lap, change, NARROW))
    beside = set().union(*lacks.values()) - lacks[0]
    out = []
    for text, places in (ON, sorted(lacks[0])), (BESIDE, sorted(beside)):
        if len(places) <= FEW:
            out += [ONE % (p + 1, *lap.at(p)[:2], text % "diesen Punkt") for p in places]
        else:
            out.append(MANY % (len(places), text % "sie", ", ".join(_runs(lap, places))))
    return out


def _runs(lap, places):
    """The places (from 0) as runs of points (from 1), each with where it begins."""
    runs = []
    for p in places:
        if runs and runs[-1][1] == p - 1:
            runs[-1][1] = p
        else:
            runs.append([p, p])
    return ["%d%s (%d, %d)" % (a + 1, " bis %d ab" % (b + 1) if b > a else "", *lap.at(a)[:2]) for a, b in runs]
