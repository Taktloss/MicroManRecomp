"""The drive over bridges: which nodes of the racing line a figure brings onto drivable faces, whether the
game eliminates it there, and the sections of the faces that avoid it. Whole numbers and fractions only.

- The game follows the node a cell names only to neighbouring ones (0x8008FA38). A cell that names another
  one leaves the remembered node as it is; with bit 5 it eliminates a figure with contact. On a bridge the
  remembered node is the one brought along from the way up, not that of the road below: the two may share
  their cells, so the ground below a face is no excuse here (sections._strays compares with it).
- Faces that share a piece of an edge (JOIN, STEP_WARN) form a group. Ways up are the places on its outer
  edges at most STEP_WARN above or below the real ground; that ground gives the nodes a figure comes with,
  if they are the ends of the nearest stretch of the line or neighbours of these (near a node the ground often
  names the next one already). Where the ground names any other node nobody starts: that side of the bridge is
  not checked, which verdict reports (blind). Every way up is a way down as well: there the cells of the real
  ground must not eliminate the figure either. Ground less than CLEAR under other ground is hidden: the upper one
  counts.
- _Ride follows (face, point, remembered node) from point to point. The points are those of the 50 grid, the
  corners, the centre and all places where an edge crosses a line of that grid: points of one square of the
  grid are neighbours, and squares side by side share points. So the points of a face always hang together,
  however narrow it is. Common edges have points of their own on both faces. Neighbouring points with the
  same cell behave alike and are taken together (regions), which changes nothing in the result.
- Deadly faces are not driven on: they join nothing, and nothing is checked on them.
- Not worked out: jumps over a cell, and falling onto another road.
"""
import math
from collections import deque
from dataclasses import dataclass
from fractions import Fraction
from itertools import product

from .sections import (ACTING, CLEAR, DEADLY, SHORTCUT, SPACING, STEP_WARN, _cell, _centre, _inside, _normal,
                       _place, _points, _types, usable)

JOIN = 8                    # edges at most this far apart in x/y are one (rounded slanting edges)
TRIES = 200                 # combinations of sections per group


@dataclass
class Face:
    """A drivable face. ring: counter-clockwise in x/y (drive.drivable_faces); section: fixed by hand or
    because the entry is not open, else None; deadly faces keep theirs in any case."""
    where: str
    ring: list
    open: bool
    deadly: bool
    section: int | None


def groups(faces):
    """[[numbers of faces that hang together over common edges]], in the order of their first faces."""
    return _groups(len(faces), _joints(faces))


def choose(track, faces):
    """The section of every face: the fixed one, else one without elimination on the bridge and its ways
    down, then one whose cells carry the remembered node on, then without acting cells, then in the order of
    usable. None when no section will do. Without a way up the choice is that of part 13 (_place)."""
    ride = _Ride(track, faces)
    out = [f.section for f in faces]
    for group in ride.groups:
        loose = [i for i in group if faces[i].open and not faces[i].deadly and out[i] is None]
        if not loose:
            continue
        if not any(ride.starts[i] for i in group):
            for i in loose:
                out[i] = _place(track, faces[i].ring, None)[0]
            continue
        options = {i: sorted(usable(track, faces[i].ring), key=lambda s, r=faces[i].ring: bool(
            _types(track.grids, track.patterns, s, r) & ACTING)) for i in loose}
        for i, s in _search(ride, group, options, out).items():
            out[i] = s
    return out


def verdict(track, faces, chosen):
    """(killed, lonely, missed, blind): the faces on which, or on whose way down, a figure that drives there is
    eliminated; those in groups without a way up, where nothing can be said; those nobody reaches because the
    figure is eliminated before, {face: [the faces in killed that part it from the ways up]}; and those in groups
    with a way up that no drive starts from (_Ride.blind). Faces without a section are not driven on and in none
    of the first three."""
    ride = _Ride(track, faces)
    lonely = {i for g in ride.groups if not any(ride.starts[i] for i in g) for i in g if not faces[i].deadly}
    state = ride.drive(dict(enumerate(chosen)))
    reached = {i for i, _ in state.seen} | state.killed
    missed = {}
    for i, f in enumerate(faces):
        if i in reached or i in lonely or f.deadly or chosen[i] is None:
            continue
        found = [i]
        for k in found:
            if k not in reached:
                found += sorted({j for _, j, _ in ride.ports[k]} - set(found))
        missed[i] = sorted(state.killed.intersection(found))
    return state.killed, lonely, missed, {i for g in ride.groups if ride.blind(g) for i in g}


def _search(ride, group, options, fixed):
    """{face: section or None} for the faces of options, a group's faces with their sections to choose from.
    First one by one (_one_by_one). If a figure is eliminated then, all combinations of the faces up to the last
    one in killed, by order from the ways up, in lexicographic order; the faces behind are chosen one by one
    again each time, as other nodes may get there now. Then the same with one face more, and so on: a figure
    may then end further behind, and a node may also come back from there. At most TRIES combinations in all;
    if none is free of it, the first with the fewest open faces in killed."""
    order = ride.order(group)
    place = {i: n for n, i in enumerate(order)}

    def attempt(front):
        pick = _one_by_one(ride, order, options, fixed, front)
        killed = ride.drive(pick).killed
        rate = sum(ride.faces[i].open for i in killed), len(killed)
        return (rate, pick), max((place[i] for i in killed), default=-1)

    best, last = attempt({})
    if last < 0:                                                # nobody is eliminated
        return {i: best[1][i] for i in options}
    left, before = TRIES, []
    for end in range(last + 1, len(order) + 1):
        loose = [i for i in order[:end] if len(options.get(i, ())) > 1]
        if loose == before:
            continue
        before = loose
        for sections in product(*(options[i] for i in loose)):
            if not left:
                return {i: best[1][i] for i in options}
            left -= 1
            got, last = attempt(dict(zip(loose, sections)))
            best = min(best, got, key=lambda v: v[0])
            if last < 0:
                return {i: got[1][i] for i in options}
    return {i: best[1][i] for i in options}


def _one_by_one(ride, order, options, fixed, front):
    """{face: section or None}: those in front as given there, the others from the ways up inwards, each by what
    comes from the faces before it: not eliminated there, then the node carried on, then the order of options."""
    known, done = _State(), {}
    for i in order:
        best = None
        if i in front or i not in options:
            best = None, front.get(i, fixed[i])
        else:
            for s in options[i]:
                got = ride.spread({i: s}, ride.arrivals(i, s, done, known))
                key = i in got.killed, i in got.stale
                if best is None or key < best[0]:
                    best = key, s
                if not any(key):
                    break
        done[i] = best and best[1]
        if done[i] is not None:
            ride.spread(done, ride.arrivals(i, done[i], done, known), known)
    return done


# ---- common edges ----

def _groups(count, joints):
    head = list(range(count))

    def top(i):
        while head[i] != i:
            i = head[i]
        return i
    for i, _, j, _, _ in joints:
        a, b = sorted((top(i), top(j)))
        head[b] = a
    out = {}
    for i in range(count):
        out.setdefault(top(i), []).append(i)
    return list(out.values())


def _joints(faces):
    """[(face i, edge, face j > i, edge, stretch)] of the common edges of faces that are not deadly."""
    boxes = [[f(v[k] for v in face.ring) for f in (min, max) for k in (0, 1)] for face in faces]
    out = []
    for i, a in enumerate(faces):
        for j in range(i + 1, len(faces)):
            b, p, q = faces[j], boxes[i], boxes[j]
            if a.deadly or b.deadly or any(p[k] - q[k + 2] > JOIN or q[k] - p[k + 2] > JOIN for k in (0, 1)):
                continue
            for m in range(len(a.ring)):
                for n in range(len(b.ring)):
                    s = common(a.ring[m - 1], a.ring[m], b.ring[n - 1], b.ring[n])
                    if s:
                        out.append((i, m, j, n, s))
    return out


def common(a, b, c, d, reach=JOIN, whole=False):
    """(lo, hi, tc, td) when the edges a-b and c-d of two rings run opposite ways (as those of faces side by side
    do) and a piece of them lies at most reach apart in x/y and STEP_WARN in height, else None: the piece in
    parts of a-b, and where c and d lie on it. whole: the height must fit all along the piece that is near
    enough in x/y (for drive.step_hints)."""
    u = b[0] - a[0], b[1] - a[1]
    size = u[0] * u[0] + u[1] * u[1]
    if u[0] * (d[0] - c[0]) + u[1] * (d[1] - c[1]) >= 0:
        return None
    # distances of c and d to a-b, times its length
    beside, most = [u[0] * (p[1] - a[1]) - u[1] * (p[0] - a[0]) for p in (c, d)], math.isqrt(reach * reach * size)
    if min(beside) > most or max(beside) < -most:               # most edges, and quickly
        return None
    tc, td = (Fraction(u[0] * (p[0] - a[0]) + u[1] * (p[1] - a[1]), size) for p in (c, d))
    lo, hi = max(td, 0), min(tc, 1)
    # both are linear between c and d: the distance and the height over a-b
    over = [p[2] - a[2] - t * (b[2] - a[2]) for p, t in ((c, tc), (d, td))]
    for (at_c, at_d), most, all_of_it in ((beside, most, False), (over, STEP_WARN, whole)):
        slope = Fraction(at_d - at_c) / (td - tc)
        if not slope:
            if abs(at_c) > most:
                return None
            continue
        ends = sorted(tc + (v - at_c) / slope for v in (-most, most))
        if all_of_it and not ends[0] <= lo <= hi <= ends[1]:
            return None
        lo, hi = max(lo, ends[0]), min(hi, ends[1])
    return (lo, hi, tc, td) if lo < hi else None


# ---- points ----

def _crossings(p, q):
    """Where the edge p-q crosses the lines of the 50 grid, and its ends, in parts of it."""
    out = {Fraction(0), Fraction(1)}
    for k in (0, 1):
        lo, hi = sorted((p[k], q[k]))
        out |= {Fraction(v - p[k], q[k] - p[k]) for v in range(-(-lo // SPACING) * SPACING, hi + 1, SPACING) if lo < hi}
    return out


def _on_edge(ring, k, t):
    """The point at part t of edge k (it ends at corner k) in whole numbers, on the face if there is one."""
    p, q = ring[k - 1], ring[k]
    x, y = (p[i] + t * (q[i] - p[i]) for i in (0, 1))
    near = [(a, b) for a in sorted({math.floor(x), math.ceil(x)}) for b in sorted({math.floor(y), math.ceil(y)})]
    return next((v for v in near if _inside(ring, *v)), near[0])


def _neighbours(points):
    """For every point the numbers of those at most SPACING away in x and in y."""
    squares = {}
    for i, (x, y) in enumerate(points):
        squares.setdefault((x // SPACING, y // SPACING), []).append(i)
    return [[i for a in (-1, 0, 1) for b in (-1, 0, 1) for i in squares.get((x // SPACING + a, y // SPACING + b), ())
             if (abs(points[i][0] - x) <= SPACING and abs(points[i][1] - y) <= SPACING and points[i] != (x, y))]
            for x, y in points]


def _close(p, q):
    return abs(p[0] - q[0]) <= SPACING and abs(p[1] - q[1]) <= SPACING


def _foot(track, p, z):
    """(z, section, surface type) of the real ground a figure comes from to a face with height z at the point, or
    None."""
    ground = track.ground.under(*p, z, STEP_WARN)
    if ground is None or ground[0] - z > STEP_WARN:
        return None
    over = ground
    while over:                                                 # nobody fits between: the figure is on the upper one
        ground, over = over, next((g for g in track.ground.column(*p) if 0 < over[0] - g[0] < CLEAR), None)
    return ground


def _nearest(nodes, p):
    """The nodes at the ends of the stretches of the line that lie nearest to a point."""
    best, out = None, set()
    for i, n in enumerate(nodes):
        for j in (n.next, n.b):
            if not 0 <= j < len(nodes):
                continue
            a, b = ((v.x, v.y, v.z) for v in (n, nodes[j]))
            d, w = [b[k] - a[k] for k in range(3)], [p[k] - a[k] for k in range(3)]
            size, along = sum(v * v for v in d), sum(v * u for v, u in zip(d, w))
            far = sum(v * v for v in w)
            if along >= size:
                far = sum((p[k] - b[k]) ** 2 for k in range(3))
            elif along > 0:
                far -= Fraction(along * along, size)
            if best is None or far < best:
                best, out = far, set()
            if far == best:
                out |= {i, j}
    return out


# ---- the drive ----

class _State:
    """What a drive has found: seen {(face, region): remembered nodes}, killed: faces on which or on whose way
    down it ends, stale: faces with a cell that does not carry the remembered node on."""

    def __init__(self):
        self.seen, self.killed, self.stale = {}, set(), set()


class _Ride:
    """Faces with their points and ways up; the results of verdict and choose do not depend on the order in
    which sets are walked, as every drive runs until nothing new is found."""

    def __init__(self, track, faces):
        self.track, self.faces = track, faces
        joints = _joints(faces)
        self.groups = _groups(len(faces), joints)
        edges = [[_crossings(f.ring[k - 1], f.ring[k]) for k in range(len(f.ring))] for f in faces]
        common = [[[] for _ in f.ring] for f in faces]          # of every edge: its common stretches
        ports = [[] for _ in faces]                             # (point, other face, point there)
        for i, m, j, n, (lo, hi, tc, td) in joints:
            here = {t for t in edges[i][m] if lo < t < hi}
            here |= {t for t in (tc + s * (td - tc) for s in edges[j][n]) if lo < t < hi} | {lo, hi}
            for t in sorted(here):
                p, q = _on_edge(faces[i].ring, m, t), _on_edge(faces[j].ring, n, (t - tc) / (td - tc))
                ports[i].append((p, j, q))
                ports[j].append((q, i, p))
            common[i][m].append((lo, hi))
            common[j][n].append(tuple((t - tc) / (td - tc) for t in (hi, lo)))
        self.points, self.near, self.ports, self.starts, self.exits = [], [], [], [], []
        for i, f in enumerate(faces):
            outer = set()
            for k, ts in enumerate(edges[i]):
                free, at = [], Fraction(0)
                for lo, hi in sorted(common[i][k]):
                    if lo > at:
                        free.append((at + lo) / 2)              # a gap too short for a point of its own
                    at = max(at, hi)
                free += [(at + 1) / 2] if at < 1 else []
                free += [t for t in ts if not any(lo <= t <= hi for lo, hi in common[i][k])]
                outer |= {_on_edge(f.ring, k, t) for t in free}
            points = outer | {_on_edge(f.ring, k, t) for k, ts in enumerate(edges[i]) for t in ts}
            points |= {p for p, _, _ in ports[i]} | set(_points(f.ring)) | {tuple(int(v) for v in _centre(f.ring)[:2])}
            self.points.append(sorted(points))
            self.near.append(_neighbours(self.points[i]))
            self.ports.append(ports[i])
            starts, exits = {}, {}
            for p in sorted(outer) if not f.deadly else ():
                self._way_up(p, self._height(f.ring, p), starts, exits)
            self.starts.append(starts)
            self.exits.append(exits)
        self.known = {}

    @staticmethod
    def _height(ring, p):
        a, b, c = ring[0], ring[1], ring[-1]                    # the game's plane (drive._carrier)
        n = _normal(a, b, c)
        return a[2] - (n[0] * (p[0] - a[0]) + n[1] * (p[1] - a[1])) // n[2]

    def _way_up(self, p, z, starts, exits):
        """Notes the node of the real ground at an outer point as one to start with and its cell as one to
        drive down to. Without a node near the line there it is only a way down (see blind)."""
        track, ground = self.track, _foot(self.track, p, z)
        if ground is None:
            return
        cell = _cell(track, ground[1], (*p, ground[0]))
        if cell is None or (ground[2] or cell[2]) in DEADLY:
            return
        exits[p] = cell[1], bool(cell[0] & SHORTCUT)
        if any(track.neighbours(n, cell[1]) for n in _nearest(track.nodes, (*p, ground[0]))):
            starts[p] = cell[1]

    def places(self, group):
        """[[(face, point)]]: the places where figures can drive onto the group or off it, each a run of outer
        points on the ground, also over the common edges of faces. Sorted, the runs by their first points."""
        left, out = {(i, p) for i in group for p in self.exits[i]}, []
        number = {i: {p: k for k, p in enumerate(self.points[i])} for i in group}
        while left:
            todo = [min(left)]
            left.discard(todo[0])
            for i, p in todo:                                   # grows
                beside = [(i, self.points[i][k]) for k in self.near[i][number[i][p]]]
                beside += [(j, v) for a, j, b in self.ports[i] if _close(a, p) for v in self.exits[j] if _close(b, v)]
                new = left.intersection(beside)
                left -= new
                todo += new
            out.append(sorted(todo))
        return out

    def blind(self, group):
        """True when figures can drive onto the group at a place where no point has a node to start with, although
        others have one: the ground there names a node far from the line, and what a figure brings is not known."""
        return any(self.starts[i] for i in group) and not all(
            any(p in self.starts[i] for i, p in place) for place in self.places(group))

    def order(self, group):
        """The faces of a group from its ways up inwards; the lower number first."""
        out = [i for i in group if self.starts[i]]
        found = set(out)
        for i in out:
            new = sorted({j for _, j, _ in self.ports[i]} - found)
            found.update(new)
            out += new
        return out

    def regions(self, i, section):
        """(region of every point of face i in the section, and for every region: its cell (node, bit 5), the
        regions beside it, its ways out to other faces [(face, point)], the nodes to start with there and the
        cells of the ground to drive down to)."""
        got = self.known.get((i, section))
        if got:
            return got
        points, ring = self.points[i], self.faces[i].ring
        cells = [_cell(self.track, section, (*p, self._height(ring, p))) for p in points]
        cells = [c and (c[1], bool(c[0] & SHORTCUT)) for c in cells]
        of, out = [None] * len(points), []
        for first in range(len(points)):
            if of[first] is not None:
                continue
            of[first], todo = len(out), [first]
            while todo:
                for q in self.near[i][todo.pop()]:
                    if of[q] is None and cells[q] == cells[first]:
                        of[q] = len(out)
                        todo.append(q)
            out.append((cells[first], set(), set(), set(), set()))
        for p, at in enumerate(points):
            _, beside, _, starts, exits = out[of[p]]
            beside.update(of[q] for q in self.near[i][p])
            if at in self.starts[i]:
                starts.add(self.starts[i][at])
            if at in self.exits[i]:
                exits.add(self.exits[i][at])
        of = dict(zip(points, of))
        for p, j, q in self.ports[i]:
            out[of[p]][2].add((j, q))
        self.known[i, section] = of, out
        return of, out

    def arrivals(self, i, section, chosen, state):
        """[(face, region, node)] that come onto face i: from its ways up and from the faces in chosen, as far
        as state has seen them."""
        of, regions = self.regions(i, section)
        out = [(i, r, node) for r, (_, _, _, starts, _) in enumerate(regions) for node in starts]
        for p, j, q in self.ports[i]:
            if chosen.get(j) is not None:
                out += [(i, of[p], node) for node in state.seen.get((j, self.regions(j, chosen[j])[0][q]), ())]
        return out

    def spread(self, chosen, todo, state=None):
        """Drives on from the arrivals over the faces in chosen {face: section}, all ways and back."""
        state = state or _State()
        todo, track = deque(todo), self.track
        while todo:
            i, r, node = todo.popleft()
            cell, beside, out, _, exits = self.regions(i, chosen[i])[1][r]
            if cell and track.neighbours(node, cell[0]):
                node = cell[0]
            elif cell:
                state.stale.add(i)
                if cell[1]:
                    state.killed.add(i)
                    continue
            seen = state.seen.setdefault((i, r), set())
            if node in seen:
                continue
            seen.add(node)
            if any(cut and not track.neighbours(node, to) for to, cut in exits):
                state.killed.add(i)
            todo.extend((i, q, node) for q in beside if q != r)
            todo.extend((j, self.regions(j, chosen[j])[0][q], node) for j, q in out if chosen.get(j) is not None)
        return state

    def drive(self, chosen):
        """The whole drive from every way up over the faces with a section."""
        chosen = {i: s for i, s in chosen.items() if s is not None and not self.faces[i].deadly}
        return self.spread(chosen, [a for i in sorted(chosen) for a in self.arrivals(i, chosen[i], {}, None)])
