"""What a track needs along its road (part 17): racing line, places where figures are put back, camera flight, items.

- A place s counts along the road from the start line (road.Road). The distances the game knows count along the racing
  line, which cuts the bends and begins BEHIND the start line.
- Same bytes on every computer: whole numbers, fractions, and floats only with + - * / and sqrt."""
import math
import struct
from bisect import bisect_right
from typing import NamedTuple

from . import gt
from .line import _in_ring, _int, _segment_d2
from .respawn import ENTRY, FORMATIONS, PACE, PAIR
from .road import SIDES, RoadError, _name
from .sections import CLEAR, STEP_WARN, _inside, _normal, _plane
from .sprache import T

BEHIND = 185                    # racing line point 0, behind the start line as on RATMAZE1
FEWEST, MOST = 14, 120          # points of the racing line
APART, NEAREST = 1000, 500      # between them: wanted on the straight, at least
CUTS = 100                      # cutting a bend by so much is as bad as one point more
STEP = 100                      # between the places tried for points
MARGIN = 40                     # so far from the edge of the road figures are put
BETWEEN = 2500                  # places where figures are put back
FARTHEST = 1200                 # straight on from there
FLYING = 1560                   # start of the time trial before the start line, as on RATMAZE1
WINDOW = 2500                   # road looked at around a place
KEYS, LEG = (6, 12), 5500       # key points of the flight, and the way between them
ABOVE, FREE = 3100, 1000        # the camera over the top of the walls: wanted at the key points, at least
FLIGHT = struct.Struct("<Ihh")  # size, key points, speed (30 on most tracks)
KEY = struct.Struct("<34h")     # eye and goal: place, then the factors of t, t^3 and t^2, each with a 0; two more 0
ITEM = struct.Struct("<3hH8x")  # place, kind
ITEMS, MOST_ITEMS = 10, 30      # without the field teile; no stock track has more than 30

SWING = 2400                    # the bow before and behind an obstacle. Round a sharp corner, as on foot, a figure that
                                # flies or slides is carried out of the next bend (measured on FLYONBEE and JETSKI)


class Bow(NamedTuple):
    """How the line leads round obstacles where the figures fly or slide."""
    clear: int                  # so far away it passes one
    inside: int                 # so far it stays from a wall
    outside: int                # so far beside a road without a wall it may lead


IN_AIR, ON_WATER = Bow(400, 200, 300), Bow(200, 60, -100)
HOLDS = 100                     # so close to the bow the line stays

NO_WAY = T("%s: Neben dem Hindernis ist beim Fliegen kein Platz mehr. Es kleiner machen, zur Seite schieben oder die "
           "Straße dort breiter ziehen.")
TOO_TIGHT = T("%s: Die Kurve ist zu eng für die Fahrlinie, sie käme zu nah an den Rand. Die Kurve weiter und "
              "runder ziehen.")
TOO_MANY = T("Die Straße hat zu viele enge Kurven: Die Fahrlinie bräuchte %d Punkte, erlaubt sind %d. Kurven weiter "
             "ziehen oder die Runde kürzen.")
NO_ROOM = T("%s: Die acht Startplätze passen hier nicht auf die Straße, sie brauchen 560 in der Breite und 240 gerades "
            "Stück hinter der Startlinie. Die Straße hier gerader ziehen oder breiter machen.")


def line(road, past=(), bow=IN_AIR):
    """The racing line: [gt.RacingNode] in driving order, as set_racing_line takes it. past: outlines [(x, y)] of the
    obstacles it leads round in wide bows, for figures that fly or slide. RoadError where there is no room beside one."""
    return _line(road, past, bow)[0]


def respawns(road, stock, past=(), bow=IN_AIR):
    """(chunk 11, number of its entries): the start, a place about every BETWEEN, the flying start. stock: the
    chunk's payload in the template. past: see line."""
    fill = ENTRY.unpack_from(stock)[-1]
    nodes, along = _line(road, past, bow)
    floor, n = _Floor(road), round(road.length / BETWEEN)
    place = floor.place(0, FORMATIONS[0][1])
    if place is None:
        raise RoadError([NO_ROOM % _name(road.points, road._locate(0)[0])])
    rows = [(0, 0, place, *FORMATIONS[0])]                 # (s, distance, place, number and slots of the formation)
    for k in range(1, n):
        want = round(road.length * k / n)
        spread = round(road.length / n / 4)
        tries = sorted(range(want - spread, want + spread + 1, STEP), key=lambda s: (abs(s - want), s))
        rows += _first(road, nodes, along, floor, _seen(road, tries))
    tries = [road.length - FLYING]
    if road.hidden(tries[0]):
        tries = sorted(range(round(tries[0]) - 1000, round(tries[0]) + 501, STEP), key=lambda s: (abs(s - tries[0]), s))
    rows += _first(road, nodes, along, floor, _seen(road, tries))
    out = b""
    for i, (s, distance, place, number, slots) in enumerate(rows):
        # the last entry is never found by its distance, the one before it goes on to the end of the lap
        end = nodes[0].distance if i + 2 >= len(rows) else rows[i + 1][1]
        reach = floor.reach(s, place, slots, min(FARTHEST, end - distance)) if i + 1 < len(rows) else 0
        out += ENTRY.pack(*place, *road.way(s), 0, number << 24 | distance, reach, fill)
    return out, len(rows)


def _seen(road, tries):
    """The places tried, those under a bridge last: there nobody sees the figures."""
    return sorted(tries, key=road.hidden) if road.crossings else tries


def flight(road):
    """Chunk 19 with one path: once around the road and back to the start. The camera stays above road and walls."""
    legs = min(KEYS[1], max(KEYS[0], 1 + round(road.length / LEG))) - 1
    inward = 1 if _area(road.points) > 0 else -1
    x0, y0, z0 = road.at(0)
    high = [[road.at(road.length * (8 * i + k) / (8 * legs))[2] for k in range(-8, 9)] for i in range(legs)]
    top, over = min(p[2] for p in road.points), road.wall_height + ABOVE
    # a large road may ask for more than 16 bits hold: then the way is drawn closer to the start
    for share in range(16, -1, -1):
        def near(s):
            return [a + (b - a) * share // 16 for a, b in zip((x0, y0, z0), road.at(s))]
        eyes, goals = [], []
        for i in range(legs):
            s = road.length * i / legs
            (x, y, _), (u, v) = near(s), road.way(s)
            aside = inward * (900 if i else -1700)
            eyes.append([min(32767, x - v * aside // 4096), min(32767, y + u * aside // 4096)])
            goals.append(near(s + 1500) if i else [x0, y0, z0])
        # a camera that comes too low between the key points flies at one height in the end
        for level in range(9):
            for eye, z in zip(eyes, high):
                eye[2:] = [min(z) + (top - min(z)) * level // 8 - over]
            keys = [_curve(path + path[:1]) for path in (eyes, goals)]
            if all(map(_fits, keys)) and _free(road, keys[0]):
                rows = [KEY.pack(*(v for part in key for p in part for v in (*p, 0)), 0, 0) for key in zip(*keys)]
                return FLIGHT.pack(FLIGHT.size + KEY.size * len(rows), len(rows), 30) + b"".join(rows)
    raise AssertionError("no flight")                      # share 0 at one height always does


def default_items(road, stock, rings=()):
    """The items of a road without the field teile, in the form of that field: ITEMS in even distances, left and right
    in turn. stock: payload of the template's chunk 6, b"" where it has none; its kinds are used in their order.
    rings: obstacles as blocks.rings gives them; an item in or beside one, or under a bridge, moves along the road to the next free
    place."""
    kinds = [v[3] for v in ITEM.iter_unpack(stock)]
    if not kinds:
        return []
    out, floor = [], _Floor(road)

    def free(p, s):
        i = road._locate(s)[0] if rings else None
        return not any(i in there and _beside(p, r) for r, there in rings)

    def place(s, side):
        (x, y, z), (u, v) = road.at(s), road.way(s)
        aside = min(200, road.width(s) // 4) * side
        return x - v * aside // 4096, y + u * aside // 4096, z
    for i in range(ITEMS):
        s, side = 1500 + (road.length - 3000) * i / (ITEMS - 1), 1 if i % 2 else -1
        steps = range(round(road.length / ITEMS / STEP)) if rings or road.crossings else (0,)
        s = next((t for n in steps for t in (s + n * STEP, s - n * STEP) if 0 <= t < road.length and not road.hidden(t)
                  and free(place(t, side)[:2], t)), s)
        x, y, z = place(s, side)
        under = floor.under(s, x, y)
        out.append({"x": x, "y": y, "z": z if under is None else under, "art": kinds[i * len(kinds) // ITEMS]})
    return out


def _beside(p, ring):
    """Whether the point lies in the outline or so near to it that an item there would stick in the obstacle."""
    return _in_ring(ring, p) or any(_segment_d2(p, a, b) < STEP ** 2 for a, b in zip(ring, ring[1:] + ring[:1]))


def items(road, strasse, stock, rings=()):
    """(chunk 6, number of items), or None when the track gets none and the chunk has to go. rings: see
    default_items. art is the word the
    template has for an item: the kind in the low byte, bit 15 for one that is not there at first."""
    teile = strasse["teile"] if "teile" in strasse else default_items(road, stock, rings)
    if not isinstance(teile, list):
        raise RoadError([T("strasse: teile muss eine Liste von Sammelteilen sein.")])
    if not teile:
        return None
    kinds = sorted({v[3] for v in ITEM.iter_unpack(stock)})
    if not kinds:
        raise RoadError([T("strasse: Die Vorlage hat keine Sammelteile; teile leer lassen oder eine andere Vorlage "
                           "wählen.")])
    errors = []
    if len(teile) > MOST_ITEMS:
        errors.append(T("strasse: %d Sammelteile sind zu viele, erlaubt sind höchstens %d.") % (len(teile), MOST_ITEMS))
    for i, e in enumerate(teile, 1):
        if not isinstance(e, dict) or not all(_int(e.get(k), -32768, 32767) for k in ("x", "y", "z")):
            errors.append(T("Sammelteil %d: x, y und z müssen ganze Zahlen von -32768 bis 32767 sein (%r).") % (i, e))
        elif not _int(e.get("art"), 0, 0xFFFF) or e["art"] not in kinds:
            errors.append(T("Sammelteil %d: art %r gibt es in der Vorlage nicht, möglich sind %s.") % (
                i, e.get("art"), ", ".join(map(str, kinds))))
    if errors:
        raise RoadError(errors)
    return b"".join(ITEM.pack(e["x"], e["y"], e["z"], e["art"]) for e in teile), len(teile)


# ---- racing line ----

def _line(road, past=(), bow=IN_AIR):
    """(nodes, the place s of each)"""
    n = round(road.length / STEP)
    along = [BEHIND + road.length * k / n for k in range(n + 1)]
    spots = [road.at(s) for s in along]
    room = [half * half for s in along for half in [road.width(s) / 2 - MARGIN]]
    if past:
        spots, near = _bows(road, along, spots, past, bow)
        room = [min(r, HOLDS * HOLDS) if k else r for r, k in zip(room, near)]
    apart = max(APART, float(road.length) / (MOST - 10))
    for _ in range(6):
        way = _route(road, along, spots, room, apart, CUTS * apart / APART)
        if len(way) <= MOST:
            break
        apart *= 1.5
    else:
        raise RoadError([TOO_MANY % (len(way), MOST)])
    nodes = [gt.RacingNode(*spots[k], 1, (i + 1) % len(way), -1, 0, 4096, 4096) for i, k in enumerate(way)]
    total = 0
    for a, b in zip(nodes, nodes[1:] + nodes[:1]):
        total += _length((a.x, a.y, a.z), (b.x, b.y, b.z))
        b.distance = total >> 32                           # point 0 comes last and so holds the lap
    return nodes, [along[k] for k in way]


def _bows(road, along, spots, past, bow):
    """(the spots moved aside where they come near the outlines past, whether each is on a bow or beside one of them)"""
    n = len(spots) - 1
    ways = [[c / 4096 for c in road.way(s)] for s in along]
    stops = []                                      # [first spot, last spot, [(from, to) where the line must not be]]
    for ring in past:
        seen = []
        for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
            parts = max(1, math.isqrt((bx - ax) ** 2 + (by - ay) ** 2) // STEP)
            for t in range(parts):
                x, y = ax + (bx - ax) * t / parts, ay + (by - ay) * t / parts
                k = min(range(n), key=lambda k: (spots[k][0] - x) ** 2 + (spots[k][1] - y) ** 2)
                seen.append((k, (y - spots[k][1]) * ways[k][0] - (x - spots[k][0]) * ways[k][1]))
        shut = min(d for _, d in seen) - bow.clear, max(d for _, d in seen) + bow.clear
        first = seen[0][0]                          # it may stand across the start line
        ks = [(k - first + n // 2) % n - n // 2 + first for k, _ in seen]
        low, high = _limits(road, along[first], bow)
        if shut[1] > low and shut[0] < high:
            stops.append([min(ks), max(ks), [shut]])
    stops.sort(key=lambda s: s[:2])
    groups = []
    for a, b, shut in stops:                        # those side by side are passed together
        if groups and a <= groups[-1][1]:
            groups[-1][1] = max(b, groups[-1][1])
            groups[-1][2] += shut
        else:
            groups.append([a, b, shut])
    bows, last = [], 0.0
    for a, b, shut in groups:
        low, high = _limits(road, along[(a + b) // 2 % n], bow)
        free = [d for d in [0.0] + [e for s in shut for e in s]
                if low <= d <= high and not any(s < d < e for s, e in shut)]
        if not free:
            raise RoadError([NO_WAY % _name(road.points, road._locate(along[(a + b) // 2 % n])[0])])
        last = min(free, key=lambda d: (abs(d) + abs(d - last) / 2, d))
        bows.append((a, b, last))
    beside = [_aside(k, n, bows, float(road.length) / n) for k in range(n)]
    beside.append(beside[0])
    return [(round(x - v * d), round(y + u * d), z) for (x, y, z), (u, v), d in zip(spots, ways, beside)], [
        d != 0 or any(a <= k + w <= b for a, b, _ in bows for w in (-n, 0, n)) for k, d in enumerate(beside)]


def _limits(road, s, bow):
    """How far (to the right, as a negative number, and to the left) of the middle of the road a bow may lead."""
    half = road.width(s) / 2
    left, right = (half - bow.inside if side in road.sides else half + bow.outside for side in SIDES)
    return -right, left


def _aside(k, n, bows, step):
    """How far to the left the spot k of n lies: by the bow it is on, softly over to the next one or back between two."""
    if not bows:
        return 0.0
    before = max(((b + w, d, a + w) for a, b, d in bows for w in (-n, 0, n) if a + w <= k), key=lambda e: e[0])
    after = min((a + w, d) for a, b, d in bows for w in (0, n, 2 * n) if a + w > k)
    if k <= before[0]:
        return before[1]
    gap, back, ahead = (after[0] - before[0]) * step, (k - before[0]) * step, (after[0] - k) * step
    if gap < 2 * SWING:
        t = back / gap
        return before[1] + (after[1] - before[1]) * t * t * (3 - 2 * t)
    t, d = (1 - back / SWING, before[1]) if back < SWING else (max(0.0, 1 - ahead / SWING), after[1])
    return d * t * t * (3 - 2 * t)


def _route(road, along, spots, room, apart, cuts):
    """Numbers of the spots that make the best line from the first to the last, which is the same place: pieces about
    apart long that stay close to the road between."""
    n = len(spots) - 1
    most = min(2 * apart, float(road.length) / FEWEST)
    best, back = [0.0] + [math.inf] * n, [0] * (n + 1)
    for a in range(n):
        if best[a] == math.inf:
            continue
        for b in range(a + 1, n + 1):
            if along[b] - along[a] > most:
                break
            size = sum((q - p) ** 2 for p, q in zip(spots[a], spots[b]))
            if size < NEAREST ** 2:
                continue
            worst = _worst(spots, room, a, b, size)
            cost = best[a] + size / (apart * apart) + 1 + worst / (cuts * cuts)
            if cost < best[b]:
                best[b], back[b] = cost, a
    if best[n] == math.inf:
        last = max(k for k in range(n) if best[k] < math.inf)
        raise RoadError([TOO_TIGHT % _name(road.points, road._locate(along[last] + NEAREST)[0])])
    out = [back[n]]
    while out[-1]:
        out.append(back[out[-1]])
    return out[::-1]


def _worst(spots, room, a, b, size):
    """The largest square distance of the spots between a and b from the piece a-b, infinite when one of them is
    further from it in x/y than its room."""
    p, worst = spots[a], 0.0
    d = [w - v for v, w in zip(p, spots[b])]
    for k in range(a + 1, b):
        e = [w - v for v, w in zip(p, spots[k])]
        t = max(0.0, min(1.0, (e[0] * d[0] + e[1] * d[1] + e[2] * d[2]) / size))
        x, y, z = (v - t * w for v, w in zip(e, d))
        flat = x * x + y * y
        if flat > room[k]:
            return math.inf
        worst = max(worst, flat + z * z)
    return worst


def _length(a, b):
    """In 1/2^32, whole."""
    return math.isqrt(sum((q - p) ** 2 for p, q in zip(a, b)) << 64)


# ---- places ----

class _Floor:
    """The floors of a road as figures find them."""

    def __init__(self, road):
        self.road, self.pieces = road, {}
        for i, ring in road.floors():
            self.pieces.setdefault(i, []).append((ring, _plane(ring[0], _normal(*ring[:3]))))

    def under(self, s, x, y, margin=0):
        """The height of the road at (x, y), looked for around the place s; None beside it or less than margin from an
        edge."""
        road, n = self.road, len(self.road.points)
        i, last = (road._locate(s + d)[0] for d in (-WINDOW, WINDOW))
        z = None
        while True:
            k = (i + 1) % n
            if any(_segment_d2((x, y), edge[i], edge[k]) < margin ** 2 for edge in (road.left, road.right)):
                return None
            if z is None:
                z = next((math.floor(a * x + b * y + c) for ring, (a, b, c) in self.pieces[i] if _inside(ring, x, y)),
                         None)
            if i == last:
                return z
            i = k

    def slots(self, s, x, y, slots):
        """The heights under the place (x, y) that looks along the road at s and under its slots; None when one of
        them has no room. Beside and ahead as in respawn.Places.points."""
        u, v = self.road.way(s)
        out = []
        for beside, ahead in ((0, 0), *slots):
            z = self.under(s, x + round((ahead * u + beside * v) / 4096), y + round((ahead * v - beside * u) / 4096),
                           MARGIN)
            if z is None:
                return None
            out.append(z)
        return out

    def place(self, s, slots):
        """(x, y, z) on the middle of the road, at the height of the highest floor under the slots: below a floor nobody
        would find it. Or None."""
        x, y, _ = self.road.at(s)
        z = self.slots(s, x, y, slots)
        return None if z is None or max(z) - min(z) >= CLEAR else (x, y, min(z))

    def reach(self, s, place, slots, most):
        """How far straight on from the place figures can be put, at its height."""
        (x, y, z), (u, v) = place, self.road.way(s)
        for d in range(PACE, most + 1, PACE):
            found = self.slots(s, x + round(d * u / 4096), y + round(d * v / 4096), slots)
            if found is None or min(found) < z - STEP_WARN or max(found) >= z + CLEAR:
                return d - PACE
        return max(0, most // PACE * PACE)


def _first(road, nodes, along, floor, tries):
    """[(s, distance, place, formation, slots)] for the first of the places tried that has room for eight figures, else
    for two."""
    for formations in FORMATIONS, ((1, PAIR),):
        for s in tries:
            for number, slots in formations:
                place = floor.place(s, slots)
                if place:
                    return [(s, _distance(nodes, along, road.at(s), s), place, number, slots)]
    return []


def _distance(nodes, along, p, s):
    """As the game measures it (0x8002958C): that of the node ahead less the way there."""
    i = bisect_right(along, s) - 1
    ahead = nodes[nodes[i].next]
    there = (ahead.distance << 32) - _length(p, (ahead.x, ahead.y, ahead.z)) >> 32
    return max(there, nodes[i].distance if i else 0)


# ---- flight ----

def _area(points):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))


def _curve(path):
    """[(place, factors of t, t^3, t^2)] for every key point, whole numbers: smooth, at rest at both ends."""
    way = [(0, 0, 0)] + [tuple((q - p) // 2 for p, q in zip(a, b)) for a, b in zip(path, path[2:])] + [(0, 0, 0)]
    out = []
    for p, q, m, w in zip(path, path[1:], way, way[1:]):
        d = [b - a for a, b in zip(p, q)]
        out.append((p, m, [a + b - 2 * c for a, b, c in zip(m, w, d)], [3 * c - 2 * a - b for a, b, c in zip(m, w, d)]))
    return out + [(path[-1],) + ((0, 0, 0),) * 3]


def _fits(keys):
    """True when all of it, and the sum the game forms first (0x8001AD28), has room in 16 bits."""
    return all(-32768 <= v <= 32767 for key in keys for part in key for v in part) and all(
        abs(c * t ** 3 + b * t * t * 16) < 32000 * 4096
        for _, _, cube, square in keys for c, b in zip(cube, square) for t in range(17))


def _free(road, keys):
    """True when the path is at least FREE above road and walls everywhere."""
    for p, *factors in keys[:-1]:
        for k in range(17):
            t = k / 16
            x, y, z = (a + b * t + c * t * t * t + d * t * t for a, b, c, d in zip(p, *factors))
            if any((x - q[0]) * (x - q[0]) + (y - q[1]) * (y - q[1]) < 3000 ** 2 and z > q[2] - road.wall_height - FREE
                   for q in road.points):
                return False
    return True
