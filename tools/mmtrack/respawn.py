"""Chunk 11, the places where the game puts figures back, on a changed racing line (part 15; NOTES.md,
"Chunk 11", read in the game code).

20 bytes per entry: s16 x, y, z; s16 dx, dy, dz (4096 = 1); u32 distance on the line (24 bits) and formation
(top byte, table 0x8006544C); s16 reach; 2 bytes of filling.
- The game keeps the furthest distance of a lap for every figure (+0x234). It takes the last entry whose
  distance is not greater (0x8002A4B0), puts the figure at most reach further straight on from there
  (0x8002A2C8) and goes on counting from that distance. In a duel everybody starts again at the entry of one
  figure, without that way (0x800B0510).
- Entry 0 is the start. The last entry is never found by its distance: there the time trial starts (0x800A3540).
- Code of single tracks names entries by number (DOB_BIN.MNG): their count and order stay.

adapt gives entries that still lie at the new line their new distance; those beside it move onto the line,
between the neighbours that stay. An unchanged line is not its business. Messages are German."""
import math
import struct
from dataclasses import dataclass

from . import gt, headroom, line, objects
from .sections import ABYSS, CLEAR, DEADLY, STEP_WARN, _cell, _inside, _plane
from .spatial import far
from .sprache import T

ENTRY = struct.Struct("<6hIhH")
FAR = 0xFFFFFF              # the bits of the distance
NEAR = 200                  # so much further from the new line than from the old one an entry still lies at it
TURN = 45                   # degrees, likewise for its direction
STEP = 100                  # between the places tried on the line
PACE = 50                   # between the points looked at on the way straight on
PAIR = ((80, 0), (-80, 0))  # (beside, ahead) of the first two figures in the formations 1 and 3
# formations for eight figures, the wide one first; the rows as far back as for the longest figures (1.5)
FORMATIONS = ((3, PAIR + ((240, 0), (-240, 0), (80, -240), (-80, -240), (240, -240), (-240, -240))),
              (1, tuple((x, y) for y in (0, -240, -482, -722) for x in (-80, 80))))
NO_PLACE = T("Hinweis: Rücksetzort %d: An der Fahrlinie um (%d, %d) ist kein sicherer Platz (tödlicher Boden, "
             "Hindernis, Lücke oder fremde Straße); wer dort ausscheidet, kommt beim Rücksetzort davor zurück.")
NO_TRIAL = T("Hinweis: Für den fliegenden Start im Zeitfahren ist an der neuen Fahrlinie kein sicherer Platz; "
             "er bleibt, wo er war.")

COVERED = T("Hinweis: Rücksetzort %d (%d, %d): Dort oder ein Stück dahinter liegt jetzt tödlicher Boden, ein "
            "Hindernis, ein massiver Körper, eine Lücke oder der Boden einer anderen Straße; wer dort zurückkommt, "
            "kann gleich wieder ausscheiden oder festhängen. "
            "Hindernis oder Fläche verschieben.")


@dataclass
class _Entry:
    x: int
    y: int
    z: int
    dx: int
    dy: int
    dz: int
    word: int
    reach: int
    fill: int

    @property
    def distance(self):
        return self.word & FAR

    @distance.setter
    def distance(self, v):
        self.word = self.word & ~FAR | v

    def ahead(self, s):
        """The point s straight on from the entry (the game leaves the height as it is)."""
        return self.x + self.dx * s / 4096, self.y + self.dy * s / 4096, self.z

    def move(self, distance, place, way, formation):
        self.x, self.y, self.z = place
        self.dx, self.dy, self.dz = way
        self.word, self.reach = formation << 24 | distance, 0


class _Line:
    """The racing line as pieces (start, end, distance at the end, number of the node there). The game measures
    from the node ahead (0x8002958C)."""

    def __init__(self, nodes):
        at = [(n.x, n.y, n.z) for n in nodes]
        self.lap = nodes[0].distance
        self.pieces = sorted(((at[i], at[n.next], nodes[n.next].distance, n.next) for i, n in enumerate(nodes)
                              if at[i] != at[n.next]), key=lambda p: p[2])

    def near(self, p, way=(0, 0)):
        """[(distance from the line, distance on it, turn against way in degrees, node ahead)] of the nearest
        point of every piece."""
        out = []
        for a, b, end, node in self.pieces:
            d, size = [b[k] - a[k] for k in range(3)], far(a, b)
            t = max(0.0, min(1.0, sum((p[k] - a[k]) * d[k] for k in range(3)) / (size * size)))
            turn = abs((math.degrees(math.atan2(d[1], d[0]) - math.atan2(way[1], way[0])) + 180) % 360 - 180)
            out.append((far(p, [a[k] + t * d[k] for k in range(3)]), end - (1 - t) * size, turn, node))
        return out

    def at(self, s):
        """(point, direction (dx, dy, 0) of length 4096 or None on an upright piece)."""
        a, b, end, _ = next((p for p in self.pieces if s <= p[2]), self.pieces[-1])
        flat = far(a[:2], b[:2])
        t = max(0.0, min(1.0, 1 - (end - s) / far(a, b)))
        way = (*(round(4096 * (b[k] - a[k]) / flat) for k in (0, 1)), 0) if flat else None
        return tuple(a[k] + t * (b[k] - a[k]) for k in range(3)), way

    def behind(self, a, b):
        """b - a the shorter way around the lap."""
        return (b - a + self.lap / 2) % self.lap - self.lap / 2


class Places:
    """A track as figures that are put back find it. track: sections._Track with the racing line that belongs to
    its cells; stands: the obstacles (stand.read)."""

    def __init__(self, track, stands=()):
        self.track, self.stands, self.line = track, stands, _Line(track.nodes)
        # bodies without an underside: [(box, [(ring, plane)] of the caps)]. The game lifts whoever is put into one
        # onto its top.
        polys = objects._poly_at(gt.Geometry(track.payload))
        self.solid = [(o.bbox, [(ring if n[2] > 0 else ring[::-1], _plane(ring[0], n)) for ring, n, _ in
                                headroom._leaves(o, 0x3C, objects._base(track.secs[o.section]), polys)])
                      for o in objects.read(track.payload) if 0x3C in o.trees and 0x40 not in o.trees]

    def _buried(self, x, y, z):
        """True when the point lies in a solid body, more than a step under its top."""
        for box, caps in self.solid:
            if (box[0] <= x <= box[3] and box[1] <= y <= box[4] and box[2] < z - STEP_WARN
                    and box[5] > z - headroom.HEAD and any(
                        _inside(ring, x, y) and a * x + b * y + c < z - STEP_WARN for ring, (a, b, c) in caps)):
                return True
        return False

    def look(self, x, y, z, node):
        """(height of the ground on which a figure put to the point stands, None), or (None, what is wrong there: an
        obstacle, no ground, deadly ground, too little room, a body, or a road other than the one to the node). The
        game drops the figure from z to the ground; on the way no obstacle may hold it (Stand.touches)."""
        x, y, track = round(x), round(y), self.track
        found = track.ground.under(x, y, z, STEP_WARN)
        if any(s.touches(z, None if found is None else found[0]) and line._in_ring(s.ring, (x, y))
               for s in self.stands):
            return None, "obstacle"
        if found is None:
            return None, "gap"
        cell = _cell(track, found[1], (x, y, found[0]))
        if (found[2] or cell and cell[2]) in DEADLY:
            return None, "deadly"
        if found[0] - z > ABYSS:
            return None, "gap"
        if any(0 < found[0] - g[0] < CLEAR for g in track.ground.column(x, y)):
            return None, "low"
        if self._buried(x, y, found[0]):
            return None, "body"
        if cell is None or cell[1] >= len(track.nodes) or not track.neighbours(node, cell[1]):
            return None, "road"
        return found[0], None

    def points(self, p, way, slots):
        """look at a place p that looks along way and at the slots there, one by one."""
        node, u, v = min(self.line.near(p))[3], way[0] / 4096, way[1] / 4096
        for beside, ahead in ((0, 0), *slots):
            yield self.look(p[0] + ahead * u + beside * v, p[1] + ahead * v - beside * u, p[2], node)

    def slots(self, p, way, slots):
        """The heights of the ground under a place p that looks along way and under the slots there, or None when
        no figure can be put to one of them."""
        out = []
        for z, _ in self.points(p, way, slots):
            if z is None:
                return None
            out.append(z)
        return out


class _Change:
    """The change from the track before (Places) to those in after, one for every entry of the file."""

    def __init__(self, before, after, every=False):
        self.every = every                      # whether every figure of a formation counts, not only the first two
        self.before, self.after, self.old, self.new = before, after, before.line, after[0].line

    def spoilt(self, p, way, e):
        """True when the place p of the entry e or one of the first two figures there (every: all of them) has a fault that it did not have before. What the
        original track does not keep to itself is no reason to move an entry."""
        slots = dict(FORMATIONS).get(e.word >> 24, PAIR) if self.every else PAIR
        before = [fault for _, fault in self.before.points(p, way, slots)]
        return any(fault not in (None, old) for t in self.after for old, (_, fault) in
                   zip(before, t.points(p, way, slots)))

    def was(self, e):
        """_Line.near of an entry on the old line; where that passes twice, the pass that fits its distance."""
        near = self.old.near((e.x, e.y, e.z), (e.dx, e.dy))
        most = min(near)[0] + NEAR
        return min((n for n in near if n[0] <= most), key=lambda n: abs(self.old.behind(e.distance, n[1])))

    def options(self, e):
        """[(new distance, how far its place on the line has moved)] of the places on the new line at which an entry
        may stay. What it had more or less than the distance of its place stays."""
        off, at, turn, _ = self.was(e)
        more, foot = self.old.behind(at, e.distance), self.old.at(at)[0]
        found = [(round(s + more), far(foot, self.new.at(s)[0])) for d, s, t, _ in
                 self.new.near((e.x, e.y, e.z), (e.dx, e.dy)) if d <= off + NEAR and t <= turn + TURN]
        return found if found and not self.spoilt((e.x, e.y, e.z), (e.dx, e.dy), e) else []

    def keep(self, entries):
        """{number: new distance} of the entries [(number, entry)] that stay: as many as lie at the new line in
        their order, and of those choices the one at which their places on the line move least."""
        steps = [(i, d, cost) for i, e in entries for d, cost in self.options(e) if 0 < d < self.new.lap]
        best = []                               # for every step: (count, -cost, the step before)
        for i, d, cost in steps:
            n, c, m = max(((best[m][0], best[m][1], m) for m, (j, f, _) in enumerate(steps[:len(best)])
                           if j < i and f < d), key=lambda b: b[:2], default=(0, 0.0, None))
            best.append((n + 1, c - cost, m))
        out, k = {}, max(range(len(best)), key=lambda k: best[k][:2], default=None)
        while k is not None:
            out[steps[k][0]] = steps[k][1]
            k = best[k][2]
        return out

    def place(self, lo, want, hi):
        """(distance, place, direction, formation) on the new line, as near to the distance want as there is one
        from lo to hi: with room for eight figures, else for two; or None."""
        tries = sorted({want, *range(math.ceil(lo), math.floor(hi) + 1, STEP)}, key=lambda s: (abs(s - want), s))
        for formations in FORMATIONS, ((1, PAIR),):
            for s in tries:
                p, way = self.new.at(s)
                for number, slots in formations if way else ():
                    found = [t.slots(p, way, slots) for t in self.after]
                    if None in found:
                        continue
                    z = [v for heights in found for v in heights]
                    if max(z) - min(z) < CLEAR:
                        return s, (round(p[0]), round(p[1]), min(z)), way, number
        return None

    def reach(self, e, gap, room):
        """How far straight on from an entry that stays figures are put. gap, room: from it to the next one before
        and now; where the original way ends only because the next entry comes, it still ends there."""
        most = e.reach if room <= gap else min(e.reach, max(0, gap))
        s, end = 0, min(most, room)
        while s < end:
            s = min(s + PACE, end)
            p = e.ahead(s)
            if min(self.new.near(p))[0] > min(self.old.near(p))[0] + NEAR or self.spoilt(p, (e.dx, e.dy), e):
                return max(0, s - PACE)
        return most


def adapt(payload, before, after, hints=None, every=False):
    """Chunk 11 for the changed line. before: the Places of the original track; after: those of the track that was
    built, one for every entry of the file. hints: a list that gets the hints. every: see
    _Change."""
    entries = [_Entry(*v) for v in ENTRY.iter_unpack(payload)]
    if len(entries) < 2:
        return payload
    change, said = _Change(before, after, every), []
    lap, olds = change.new.lap, [e.distance for e in entries]
    # an entry further than the lap switches off those behind it
    live = [i for i in range(1, len(entries) - 1) if max(olds[1:i + 1]) < change.old.lap]
    kept = change.keep([(i, entries[i]) for i in live])
    last = 0, 0
    for nxt in [*sorted(kept), None]:
        lost = [i for i in live if last[0] < i and (nxt is None or i < nxt)]
        end = lap if nxt is None else kept[nxt]
        share = (end - last[1]) / (len(lost) + 1)
        for n, i in enumerate(lost, 1):
            want = round(last[1] + n * share)
            got = change.place(want - share / 2, want, want + share / 2)
            if got is None:
                e = entries[i - 1]
                got = e.distance, (e.x, e.y, e.z), (e.dx, e.dy, e.dz), e.word >> 24
                said.append(NO_PLACE % (i, *(round(v) for v in change.new.at(want)[0][:2])))
            entries[i].move(*got)
        if nxt is not None:
            entries[nxt].distance = kept[nxt]
            last = nxt, kept[nxt]
    row = [0, *live]
    for i, k in zip(row, row[1:] + [None]):
        if i in kept or not i:
            gap, room = (change.old.lap, lap) if k is None else (olds[k], entries[k].distance)
            entries[i].reach = change.reach(entries[i], gap - olds[i], room - entries[i].distance)
    _trial(entries[-1], change, said)
    if hints is not None:
        hints += said
    return b"".join(ENTRY.pack(*vars(e).values()) for e in entries)


def check(payload, before, after):
    """Hints about what now lies on an entry, for a track whose line is the original one: there chunk 11 stays."""
    entries = [_Entry(*v) for v in ENTRY.iter_unpack(payload)]
    change, out = _Change(before, after), []
    olds = [e.distance for e in entries]
    for i, e in enumerate(entries[1:], 1):
        last = i == len(entries) - 1
        if not last and max(olds[1:i + 1]) >= change.old.lap:
            continue                                            # switched off, see adapt
        end = olds[i + 1] if i + 2 < len(entries) else change.old.lap
        way = 0 if last else max(0, min(e.reach, end - olds[i]))
        if change.spoilt((e.x, e.y, e.z), (e.dx, e.dy), e) or any(
                change.spoilt(e.ahead(s), (e.dx, e.dy), e) for s in [*range(PACE, way, PACE), way]):
            out.append(COVERED % (i, e.x, e.y))
    return out


def _trial(e, change, said):
    """The last entry, from which the time trial comes up to the start: it stays, or moves to the place on the new
    line that lies as far before the start."""
    before = change.old.behind(e.distance, 0)
    options = sorted((abs(change.new.behind(d, 0) - before), d % change.new.lap) for d, _ in change.options(e))
    if options:
        e.distance = options[0][1]
        return
    want = round(-change.old.behind(change.was(e)[1], 0)) % change.new.lap
    got = change.place(max(0, want - 1000), want, min(change.new.lap, want + 1000))
    if got is None:
        e.distance = want
        said.append(NO_TRIAL)
        return
    e.move(*got)
