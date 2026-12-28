"""A place where the road crosses itself becomes a bridge, or its two ways change places. As data like project.py.

Every place s of the road gets a lift d * w(s): w is 1 over the crossing and falls to 0 on both sides, along a ramp with
the shape 3t^2 - 2t^3. The curve gets a point at the foot and at the top of every ramp; all points and handles between
take the lift and its slope, which a Bezier piece follows closely. Nothing moves in x/y."""
import copy
import math
import re

from . import curve, project, road
from .sprache import T

WANTED = 800                # from road to road, a little more than needed
EXACT = 2                   # so near to it is good enough
SLOPE = 15.0                # degrees, of a ramp
ASIDE = .1                  # so far before and behind the crossing the lift is whole
NEAR = .3                   # a point as near as that serves as foot or top
SHORTEST = 1.0              # of a ramp, however small the lift
STEPS = 32                  # places looked at for every piece of the curve
SAME_PLACE = 1000           # as near as that a message is about the same as before

SHORT = T("Für die Rampen fehlen %d Länge. Die Straße vor oder hinter der Kreuzung verlängern.")
OTHER = T("Die Rampe käme einer anderen Kreuzung in die Quere. Zuerst dort Platz schaffen.")
HIGH = T("Hier geht es nicht höher hinauf. Zuerst die ganze Straße tiefer legen.")
GONE = T("Diese Kreuzung gibt es nicht mehr.")
FAILED = T("Hier gelingt die Brücke nicht. Die Straße an der Kreuzung gerader oder schmaler machen.")


class BridgeError(project.ProjectError):
    """The road stays as it is; the messages say what is in the way."""


class _Line:
    """The curve through the anchors, measured in x/y."""

    def __init__(self, anchors):
        self.anchors, n = anchors, len(anchors)
        self.tables, self.begins = [], [0.0]                    # of every piece: the way at 0, 1/STEPS ... 1
        for a, b in zip(anchors, anchors[1:] + anchors[:1]):
            spots = curve._piece(a, b, STEPS)
            table = [0.0]
            for p, q in zip(spots, spots[1:]):
                table.append(table[-1] + math.dist(p[:2], q[:2]))
            self.tables.append((table, spots))
            self.begins.append(self.begins[-1] + table[-1])
        self.length = self.begins[n]

    def near(self, x, y, piece):
        """The way to the place nearest to (x, y) on a piece or on those beside it."""
        n, best = len(self.anchors), (math.inf, 0)
        for k in {(piece + d) % n for d in (-1, 0, 1)}:
            table, spots = self.tables[k]
            for i, (p, q) in enumerate(zip(spots, spots[1:])):
                way = q[0] - p[0], q[1] - p[1]
                size = way[0] ** 2 + way[1] ** 2
                t = max(0.0, min(1.0, ((x - p[0]) * way[0] + (y - p[1]) * way[1]) / size)) if size else 0.0
                far = math.hypot(p[0] + way[0] * t - x, p[1] + way[1] * t - y)
                if far < best[0]:
                    best = far, self.begins[k] + table[i] + (table[i + 1] - table[i]) * t
        return best[1]

    def find(self, s):
        """(piece, t) of the place s."""
        s %= self.length
        k = max(i for i in range(len(self.anchors)) if self.begins[i] <= s)
        table = self.tables[k][0]
        s -= self.begins[k]
        for i in range(STEPS):
            if s <= table[i + 1]:
                return k, (i + (s - table[i]) / ((table[i + 1] - table[i]) or 1.0)) / STEPS
        return k, 1.0


def _span(drawn, line, pieces):
    """(from, to) along the line that the pieces of the road take, to maybe beyond the end of the line."""
    n, points = len(drawn.places), drawn.places
    gaps = [((b - a) % n or n, b) for a, b in zip(pieces[-1:] + pieces, pieces)]
    first = max(gaps)[1]
    last = pieces[pieces.index(first) - 1]
    begin, end = (line.near(points[i]["x"] / 1000, -points[i]["y"] / 1000, drawn.begins[i]) for i in (first, (last + 1) % n))
    return begin, end + (line.length if end < begin else 0)


class _Lift:
    """d around a stretch of the line; ramps: the lengths of the one before and the one behind it."""

    def __init__(self, line, span, d, ramps):
        self.d, self.total = d, line.length
        spots = [b % line.length for b in line.begins[:-1]]

        def settled(s, low=-NEAR, high=NEAR):                   # an anchor nearby serves as well
            best = min(((b - s + self.total / 2) % self.total - self.total / 2 for b in spots),
                       key=lambda far: abs(far) if low < far < high else math.inf)
            return (s + best, None) if low < best < high else (s, s)
        a, b = span[0] - ASIDE, span[1] + ASIDE
        marks = settled(a - ramps[0]), settled(a, high=ASIDE), settled(b, low=-ASIDE), settled(b + ramps[1])
        self.foot, self.top, self.end, self.off = (s for s, _ in marks)
        self.new = [s for _, s in marks if s is not None]       # where the line needs a point

    def at(self, s):
        """(lift, its slope) at the place s."""
        s = self.foot + (s - self.foot) % self.total
        if s >= self.off:
            return 0.0, 0.0
        if self.top <= s <= self.end:
            return self.d, 0.0
        size, t = ((self.top - self.foot, (s - self.foot) / (self.top - self.foot)) if s < self.top else
                   (self.end - self.off, (self.off - s) / (self.off - self.end)))
        return self.d * t * t * (3 - 2 * t), self.d * 6 * t * (1 - t) / size


def _cut(line, places):
    """The anchors with more of them at the places; the form of the curve stays."""
    cuts, out = {}, []
    for s in places:
        k, t = line.find(s)
        cuts.setdefault(k, []).append(t)
    anchors, n = [list(a) for a in line.anchors], len(line.anchors)
    for k in range(n):
        a, b = anchors[k], anchors[(k + 1) % n]
        out.append(a)
        straight, radius = a[4][1] == b[4][0] == "VECTOR", (a[3], b[3])
        done = 0.0
        for t in sorted(cuts.get(k, ())):
            part = (t - done) / (1 - done)
            done = t
            p, q, r, s = a[0], a[2], b[1], b[0]
            pq, qr, rs = curve._between(p, q, part), curve._between(q, r, part), curve._between(r, s, part)
            left, right = curve._between(pq, qr, part), curve._between(qr, rs, part)
            a[2], b[1] = pq, rs
            kind = "VECTOR" if straight else "ALIGNED"
            a = [curve._between(left, right, part), left, right, radius[0] + (radius[1] - radius[0]) * t, (kind, kind)]
            out.append(a)
    return out


def _settled(anchors):
    """The anchors with kinds of handles under which every handle stays where it is."""
    out = []
    for now, then in zip(anchors, curve.settle(anchors)):
        moved = [math.dist(now[i], then[i]) > 1e-7 for i in (1, 2)]
        kinds = [{"AUTO": "ALIGNED", "VECTOR": "FREE"}.get(k, k) if any(moved) and (k == "AUTO" or m) else k
                 for k, m in zip(now[4], moved)]
        out.append((*now[:4], tuple(kinds)))
    return out


def _lifted(line, lifts):
    """(anchors, steep): with the lifts, and whether a place is now too steep that was less so before."""
    before = _cut(line, sorted({s % line.length for f in lifts for s in f.new}))
    after = []
    for (co, left, right, radius, kinds), s in zip(before, _Line(before).begins):
        height, slope = (sum(v) for v in zip(*(f.at(s) for f in lifts)))
        after.append(((*co[:2], co[2] + height),
                      (*left[:2], left[2] + height - slope * math.dist(left[:2], co[:2])),
                      (*right[:2], right[2] + height + slope * math.dist(right[:2], co[:2])), radius, kinds))
    steep = False
    for pair in zip(before, before[1:] + before[:1], after, after[1:] + after[:1]):
        if all(p[i][2] == q[i][2] for p, q in (pair[::2], pair[1::2]) for i in (0, 1, 2)):
            continue
        old, new = (curve._piece(*ends, STEPS) for ends in (pair[:2], pair[2:]))
        for a, b, c, d in zip(old, old[1:], new, new[1:]):
            was, now = (abs(math.degrees(curve._slope([q - p for p, q in zip(*step)]))) for step in ((a, b), (c, d)))
            steep = steep or now > SLOPE + .05 and now > was + .5
    return _settled(after), steep


def _spot(drawn, p):
    return [(drawn.places[i]["x"], drawn.places[i]["y"]) for i in p.places]


def _judge(old, new, place):
    """BridgeError where the new road has a problem that the old one had not. Every crossing counts for itself: the
    message of one that had too little room does not excuse the same one beside it. place: that of the new bridge."""
    crossings = new.road.crossings if new.road is not None else []
    for c in crossings:
        was = min(old.road.crossings, key=lambda o: math.dist(o.place, c.place))
        if c.place != place and c.room < min(road.ROOM, was.room):
            raise BridgeError([OTHER])
    def kind(p):
        return re.sub(r"\(-?\d+, -?\d+\)|\d+", "", p.text)
    known, begin = [(kind(p), _spot(old, p)) for p in old.problems], "Der Start braucht"      # one for the whole road
    for p in new.problems:
        spots = _spot(new, p)
        if any(k == kind(p) and (not spots or begin in k or any(math.dist(a, b) < SAME_PLACE for a in spots for b in there))
               for k, there in known):
            continue
        if any(new.places[i]["z"] < road.MIN_Z for i in p.places):
            raise BridgeError([HIGH])
        if any(len(p.places) > 1 and c.room < road.ROOM and c.place != place and {*p.places} & {*c.upper, *c.lower}
               for c in crossings):
            raise BridgeError([OTHER])
        raise BridgeError([new.problem(p)["text"]])


def _gaps(line, one, other):
    """The way from one side of the crossing to the other, before and behind it: as much as a ramp may take."""
    return [v % line.length - 2 * ASIDE for v in (one[0] - other[1], other[0] - one[1])]


def _undone(line, span, d, gaps):
    """The lengths of ramps that go down by d with which the road gets the most even: about those it has."""
    out = []
    for side, gap in enumerate(gaps):
        begin = span[0] - ASIDE if side == 0 else span[1] + ASIDE
        # (distance from the top, height) of the line beside it
        spots = sorted(((begin - b - way if side == 0 else b + way - begin) % line.length, spot[2])
                       for b, (table, places) in zip(line.begins, line.tables)
                       for way, spot in zip(table[:-1:2], places[::2]))
        spots = [q for q in spots if q[0] <= gap]
        feet = [far for b in line.begins[:-1] for far in [(begin - b if side == 0 else b - begin) % line.length]
                if SHORTEST <= far <= gap]
        far = SHORTEST
        while far <= gap:
            feet.append(far)
            far *= 1.1

        def uneven(ramp):
            heights = []
            for far, z in spots:
                t = max(0.0, 1 - far / ramp)
                heights.append((far, z - d * t * t * (3 - 2 * t)))
            return max((abs(q[1] - p[1]) / (q[0] - p[0]) for p, q in zip(heights, heights[1:]) if q[0] - p[0] > .01),
                       default=0)
        out.append(min(feet, key=lambda ramp: (round(uneven(ramp), 4), ramp), default=SHORTEST))
    return out


def _turned(p, drawn, crossing, entries):
    """The obstacles at the crossing stay on their way when it goes up or down."""
    pieces = {*crossing.upper, *crossing.lower}
    rings = {i: ring for i, ring in drawn.road.floors() if i in pieces}
    out = []
    for e in entries:
        got = project.obstacles.checked([e])
        outline = project.blocks._read(project.obstacles.block(got[0]), "", [])
        two = outline and drawn.two(outline[0])
        here = two and any(project._in_ring(ring, q) for ring in rings.values() for q in outline[0])
        out.append(dict(e, unten=not e.get("unten", False)) if here else e)
    return out


def build(p, state, number, swap=False):
    """The state with a bridge at the crossing with this number in Road.crossings of its road, high enough for a figure to
    jump below; with swap the way that is above goes below. BridgeError where that cannot be."""
    drawn = p._draw(state)
    if drawn.road is None or not 0 <= number < len(drawn.road.crossings):
        raise BridgeError([GONE])
    try:
        return _built(p, state, drawn, number, swap)
    except BridgeError as e:
        if swap or e.messages != [OTHER] or drawn.road.crossings[number].room >= road.ROOM:
            raise
        try:                                    # no bridge yet, so either way may be the one above
            return _built(p, state, drawn, number, True)
        except BridgeError:
            raise e from None


def _built(p, state, drawn, number, swap):
    crossing, line = drawn.road.crossings[number], _Line(drawn.anchors)
    spans = [_span(drawn, line, side) for side in (crossing.upper, crossing.lower)]
    down, rise = crossing.room if swap else 0, WANTED - (0 if swap else crossing.room)
    top, factor = spans[swap], 1.0
    gaps = _gaps(line, *spans)
    lowered = [_Lift(line, spans[0], -down / 1000, _undone(line, spans[0], down / 1000, gaps))] if down else []
    for _ in range(8):
        while True:
            ramp = max(SHORTEST, 1.5 * abs(rise) / 1000 / math.tan(math.radians(SLOPE))) * factor
            if ramp > min(gaps):
                raise BridgeError([SHORT % math.ceil((ramp - min(gaps)) * 1000)])
            anchors, steep = _lifted(line, lowered + [_Lift(line, top, rise / 1000, (ramp, ramp))])
            if not steep:
                break
            factor *= 1.1
        out = dict(copy.deepcopy(state), stuetzen=project._entries(anchors, project.with_new(
            drawn.anchors, drawn.surfaces, anchors)))
        new = p._draw(out)
        found = [c for c in new.road.crossings if math.dist(c.place, crossing.place) < SAME_PLACE] if new.road else []
        if not found:
            break
        now = min(found, key=lambda c: math.dist(c.place, crossing.place))
        if abs(now.room - WANTED) <= EXACT:
            _judge(drawn, new, now.place)
            if swap and "hindernisse" in state:
                out["hindernisse"] = _turned(p, drawn, crossing, out["hindernisse"])
            return out
        rise += WANTED - now.room
    raise BridgeError([FAILED])
