"""A road from a closed line: the field strasse of track.json (part 17).

- Point i is a cross-section, level and at right angles to the bisector of its two pieces; piece i runs from point
  i to the next one, the last back to point 0. Numbers here count from 0, those in messages from 1.
- left and right are seen from above in driving direction. The game's z grows downwards: driving to +x, left is -y.
- An edge runs parallel to the middle of its piece, so a bend is as wide as the straight; the cross-section in
  it is wider for that.
- Same bytes on every computer: whole numbers, fractions, and floats only with + - * / and sqrt, which IEEE 754 fixes.
"""
import math
from bisect import bisect_right
from fractions import Fraction
from typing import NamedTuple

from .blocks import MAX_VISIBLE_HEIGHT
from .drive import _overlap, _pieces
from .line import _int
from .sections import _normal, _turn

MIN_WIDTH, MAX_WIDTH = 400, 3000
START_WIDTH, START_RUN = 700, 900       # the start line lies in the middle of a stretch at least so wide and so long
MIN_XY, MAX_XY, MIN_Z = 500, 32000, -20000
MIN_LAP, MAX_LAP = 12000, 160000
MAX_SPACING, FEWEST = 1024, 8
WALL = 100                              # thickness
BEHIND = 60                             # so far behind the line that holds the middle of a figure the walls are drawn,
                                        # as on RATMAZE1: else half of the figure is in them
FRONT = 120                             # so high at most a wall is drawn that stands across between camera and road
SEAM = 12                               # so far the drawn road goes on under them, or slits show
UNIT = 256                              # lengths are whole numbers of 1/UNIT
STRAIGHT = 64                           # of 4096: a stretch that turns less (about 1 degree) counts as straight
SIDES = "links", "rechts"

NARROW = "Die Straße ist hier %d breit, nötig sind mindestens %d; breiter machen."
WIDE = "Die Straße ist hier %d breit, erlaubt sind höchstens %d; schmaler machen."
OUTSIDE = "%s ist %d, erlaubt ist %d bis %d; den Punkt dorthin verschieben."
SAME = "%s und %s liegen im Grundriss an derselben Stelle; einen davon löschen oder verschieben."
FAR = "Von %s bis %s sind es im Grundriss %d, erlaubt sind höchstens %d; Punkte dazwischen einfügen."
START = ("%s: Der Start braucht ein Stück von %d Länge, das überall mindestens %d breit ist; hier, auf dem geradesten "
         "Stück, sind es nur %d. Die Straße hier breiter machen.")
TIGHT = ("Die Kurve ist zu eng für die Breite %d, der Innenrand überschlägt sich. Die Kurve weiter und runder "
         "ziehen oder die Straße hier schmaler machen.")
STEEP = ("Zwischen %s und %s ist die Straße zu steil, erlaubt sind höchstens 45° (in Kurven zählt der Innenrand). "
         "Den Höhenunterschied verringern oder über eine längere Strecke verteilen.")
NEAR = ("%s und %s: Zwei Teile der Straße kommen sich hier zu nah, auch verschieden hoch geht das nicht. Sie weiter "
        "auseinander ziehen oder schmaler machen.")
RIM = "Der Rand der Straße reicht hier bis (%d, %d), das Spiel kennt nur Orte bis 32767; Punkt nach innen verschieben."
SHORT = "Die Runde ist %d lang, nötig sind mindestens %d; die Straße größer ziehen."
LONG = "Die Runde ist %d lang, erlaubt sind höchstens %d; die Straße kleiner ziehen."


class RoadError(Exception):
    def __init__(self, messages):
        super().__init__("; ".join(messages))
        self.messages = messages


class Problem(NamedTuple):
    text: str
    places: list            # numbers of the cross-sections, from 0; empty: it has no place


class Road:
    """points: [(x, y, z, width)] as given; left, right: the edges [(x, y, z)] at the points; length: of the middle
    line, with its slopes, like the distances of the racing line. at, way and width take a distance s from the start
    line, of any size and sign. Only read and survey check the shape."""

    def __init__(self, points, wall):
        self.points = points
        self.wall_height = wall["hoehe"]
        self.sides = [side for side in SIDES if wall[side]]
        steps = [[b[k] - a[k] for k in range(3)] for a, b in zip(points, points[1:] + points[:1])]
        self._units = [(x / math.sqrt(x * x + y * y), y / math.sqrt(x * x + y * y)) for x, y, _ in steps]
        self._ways = [tuple(_per(v, x * x + y * y) for v in (x, y, z)) for x, y, z in steps]
        self._sums = [0]                # distance of the points from point 0, in 1/UNIT
        for x, y, z in steps:
            self._sums.append(self._sums[-1] + math.isqrt((x * x + y * y + z * z) * UNIT * UNIT))
        self.length = Fraction(self._sums[-1], UNIT)
        self.left, self.right = self._edge("links"), self._edge("rechts")
        self._outer = {side: self._edge(side, WALL) for side in SIDES}
        (self.seen_left, self.seen_right), (self.floor_left, self.floor_right) = (
            [self._edge(side, beyond) if side in self.sides else edge
             for side, edge in zip(SIDES, (self.left, self.right))] for beyond in (BEHIND, BEHIND + SEAM))
        self._rings = None              # of floors, for height
        self._heights = None            # of seen_heights
        self._start = 0                 # in 1/UNIT from point 0, which is where _find_start counts from
        self._start = self._find_start()

    def at(self, s):
        return self._between(s)[:3]

    def way(self, s):
        return self._ways[self._locate(s)[0]][:2]

    def width(self, s):
        return self._between(s)[3]

    def floors(self):
        """[(piece, ring)], counter-clockwise in x/y: four corners, or two triangles where these are not flat."""
        n = len(self.points)
        return [(i, ring) for i in range(n) for ring in _pieces(
            [self.left[i], self.left[(i + 1) % n], self.right[(i + 1) % n], self.right[i]])[0]]

    def height(self, x, y):
        """z of the road at the place, None beside it."""
        self._rings = self._rings or [ring for _, ring in self.floors()]
        for ring in self._rings:
            if min(p[0] for p in ring) <= x <= max(p[0] for p in ring) and \
                    min(_turn(a, b, (x, y)) for a, b in zip(ring, ring[1:] + ring[:1])) >= 0:
                (x0, y0, z0), n = ring[0], _normal(*ring[:3])
                return z0 - (n[0] * (x - x0) + n[1] * (y - y0)) // n[2]
        return None

    def walls(self):
        """[(piece, "links" or "rechts", ring, low, high)]: ring [(x, y)] clockwise; low: z of the lower end of the
        road, high: z of the top of the wall at its upper end. These are the bodies that hold the figures."""
        return self._walls(self.left, self.right)

    def seen_walls(self):
        """The walls as they are drawn, like walls: they begin BEHIND further out, the road is drawn up to them."""
        return self._walls(self.seen_left, self.seen_right)

    def seen_heights(self):
        """{"links": [height], "rechts": [height]}: how high over the road the walls are drawn at every cross-section, of
        the sides that have one. The camera of a race always looks towards +x and -y: a wall that stands between it and
        the road would hide the figures. The more it stands across, the lower it is drawn; the bodies stay as they are."""
        if self._heights is None:
            self._heights = {}
            for side in self.sides:
                sign, most = 1 if side == "links" else -1, []
                for u, v in self._units:                            # (v, -u) looks out to the left
                    across = sign * -(u + v) / math.sqrt(2)
                    most.append(min(self.wall_height, FRONT / across) if across > 0 else self.wall_height)
                self._heights[side] = [round(min(a, b)) for a, b in zip(most[-1:] + most, most)]
        return self._heights

    def _walls(self, left, right):
        out, n = [], len(self.points)
        for i in range(n):
            k = (i + 1) % n
            z = self.points[i][2], self.points[k][2]
            for side in self.sides:
                a, b = (left, self._outer[side]) if side == "links" else (self._outer[side], right)
                out.append((i, side, [p[:2] for p in (a[i], a[k], b[k], b[i])], max(z), min(z) - self.wall_height))
        return out

    def _edge(self, side, beyond=0):
        out, sign = [], 1 if side == "links" else -1
        for (x, y, z, width), u, v in zip(self.points, self._units[-1:] + self._units, self._units):
            # a line that turns back on itself has no bisector: any far corner will do, _tight finds it
            k = sign * (width / 2 + beyond) / max(1 + u[0] * v[0] + u[1] * v[1], 1e-6)
            out.append((round(x + (u[1] + v[1]) * k), round(y - (u[0] + v[0]) * k), z))
        return out

    def _locate(self, s):
        """(piece, distance from its first point in 1/UNIT)"""
        d = (Fraction(s) * UNIT + self._start) % self._sums[-1]
        i = bisect_right(self._sums, d) - 1
        return i, d - self._sums[i]

    def _between(self, s):
        i, d = self._locate(s)
        a, b = self.points[i], self.points[(i + 1) % len(self.points)]
        t = d / (self._sums[i + 1] - self._sums[i])
        return tuple(round(p + (q - p) * t) for p, q in zip(a, b))

    def _stretch(self, begin):
        """(how much the road turns, how narrow it gets) on the START_RUN from begin."""
        i, d = self._locate(begin)
        turn, narrow = 0, min(self.width(begin), self.width(begin + START_RUN))
        left = START_RUN * UNIT - (self._sums[i + 1] - self._sums[i] - d)
        while left > 0:
            k = (i + 1) % len(self.points)
            turn += sum(abs(p - q) for p, q in zip(self._ways[i], self._ways[k]))
            narrow = min(narrow, self.points[k][3])
            left -= self._sums[k + 1] - self._sums[k]
            i = k
        return turn, narrow

    def _find_start(self):
        """The middle of the straightest stretch that is wide enough, of equal ones the first from point 0 on. The
        straightest one begins or ends at a point. Without a wide one the straightest of all, which read refuses."""
        total, run = self._sums[-1], START_RUN * UNIT
        best = None
        for begin in sorted({(s - back) % total for s in self._sums[:-1] for back in (0, run)}):
            turn, narrow = self._stretch(Fraction(begin, UNIT))
            rate = narrow < START_WIDTH, turn // STRAIGHT
            if best is None or rate < best[0]:
                best = rate, begin
        return (best[1] + run // 2) % total


def read(strasse):
    """The Road of the field strasse; RoadError with everything that is wrong with its shape. The other fields
    (material, aussehen ...) are not looked at."""
    road, problems = survey(strasse)
    if problems:
        raise RoadError([p.text for p in problems])
    return road


def survey(strasse):
    """(Road, [Problem]): the shape as far as it can be computed, though it may be no road that the game takes, and
    what is wrong with it. The Road is None where there is no shape: broken fields, too few points, two in a row at
    the same place."""
    points, wall, problems = _parse(strasse)
    if problems:
        return None, problems
    n = len(points)
    for i, (x, y, z, width) in enumerate(points):
        for name, v, low, high in (("x", x, MIN_XY, MAX_XY), ("y", y, MIN_XY, MAX_XY), ("z", z, MIN_Z, 0)):
            if not low <= v <= high:
                problems.append(Problem("%s: %s" % (_name(points, i), OUTSIDE % (name, v, low, high)), [i]))
        if width < MIN_WIDTH:
            problems.append(Problem("%s: %s" % (_name(points, i), NARROW % (width, MIN_WIDTH)), [i]))
        if width > MAX_WIDTH:
            problems.append(Problem("%s: %s" % (_name(points, i), WIDE % (width, MAX_WIDTH)), [i]))
    if n < FEWEST:
        return None, problems + [Problem("Die Straße hat %d Punkte, nötig sind mindestens %d; Punkte hinzufügen." % (
            n, FEWEST), [])]
    same = [i for i, p in enumerate(points) if p[:2] == points[(i + 1) % n][:2]]
    if same:
        return None, problems + [Problem(SAME % (_name(points, i), _name(points, i + 1)), [i, (i + 1) % n])
                                 for i in same]
    road = Road(points, wall)
    return road, problems + _check(road)


def oval():
    """The field strasse of a new track: the oval driven in the game before part 17, a lap of about 27500."""
    line = [(10086, 24600), (10886, 24600), (11686, 24600), (12486, 24600), (13286, 24600), (14089, 24473),
            (14814, 24103), (15389, 23528), (15759, 22803), (15886, 22000), (15759, 21197), (15389, 20472),
            (14814, 19897), (14089, 19527), (13286, 19400), (12486, 19400), (11686, 19400), (10886, 19400),
            (10086, 19400), (9286, 19400), (8486, 19400), (7686, 19400), (6883, 19527), (6158, 19897),
            (5583, 20472), (5213, 21197), (5086, 22000), (5213, 22803), (5583, 23528), (6158, 24103),
            (6883, 24473), (7686, 24600), (8486, 24600), (9286, 24600)]
    return {"punkte": [{"x": x, "y": y, "z": -4194, "breite": 800} for x, y in line],
            "wand": {"hoehe": 500, "links": True, "rechts": True},
            "aussehen": {"boden": ["farbe:78603f", "farbe:967850"], "wand": ["farbe:c83c32", "farbe:dcdcdc"]},
            "hintergrund": True}


def _parse(strasse):
    """(points, wall, [Problem])"""
    if not isinstance(strasse, dict):
        return [], None, [Problem("strasse muss ein Objekt mit punkte und wand sein.", [])]
    errors, points = [], []
    entries, wall = strasse.get("punkte"), strasse.get("wand")
    if not isinstance(entries, list):
        errors.append(Problem("strasse: punkte muss eine Liste von Punkten sein.", []))
        entries = []
    for i, e in enumerate(entries, 1):
        p = tuple(e.get(k) for k in ("x", "y", "z", "breite")) if isinstance(e, dict) else (None,)
        if not all(_int(v, -32768, 32767) for v in p):
            errors.append(Problem("Punkt %d: x, y, z und breite müssen ganze Zahlen von -32768 bis 32767 sein (%r)."
                                  % (i, e), [i - 1]))
        points.append(p)
    if not isinstance(wall, dict):
        errors.append(Problem("strasse: wand muss ein Objekt mit hoehe, links und rechts sein.", []))
    else:
        if not _int(wall.get("hoehe"), 1, MAX_VISIBLE_HEIGHT):
            errors.append(Problem("strasse: wand: hoehe muss eine ganze Zahl von 1 bis %d sein (%r)." % (
                MAX_VISIBLE_HEIGHT, wall.get("hoehe")), []))
        errors += [Problem("strasse: wand: %s muss true oder false sein (%r)." % (side, wall.get(side)), [])
                   for side in SIDES if not isinstance(wall.get(side), bool)]
    return points, wall, errors


def _check(road):
    """[Problem]"""
    points, n, errors = road.points, len(road.points), []

    def name(i):
        return _name(points, i)

    for i in range(n):
        d2 = sum((points[i][k] - points[(i + 1) % n][k]) ** 2 for k in (0, 1))
        if d2 > MAX_SPACING ** 2:
            errors.append(Problem(FAR % (name(i), name(i + 1), math.isqrt(d2 - 1) + 1, MAX_SPACING), [i, (i + 1) % n]))
    if road.length < MIN_LAP:
        errors.append(Problem(SHORT % (road.length, MIN_LAP), []))
    if road.length > MAX_LAP:
        errors.append(Problem(LONG % (math.ceil(road.length), MAX_LAP), []))
    begin = Fraction(-START_RUN, 2)
    narrow = road._stretch(begin)[1]
    if narrow < START_WIDTH:
        i = road._locate(begin)[0]
        errors.append(Problem(START % (name(i), START_RUN, START_WIDTH, narrow), [i]))

    rims = [road._outer[side] if side in road.sides else edge for side, edge in zip(SIDES, (road.left, road.right))]
    outline = [[p[:2] for p in (rims[0][i], rims[0][(i + 1) % n], rims[1][(i + 1) % n], rims[1][i])]
               for i in range(n)]
    tight = _tight(road, outline)
    for run in _runs(road, tight):
        i = min((k % n for i in run for k in (i, i + 1)), key=lambda k: (_straightness(road, k), k))
        errors.append(Problem("%s: %s" % (name(i), TIGHT % points[i][3]), [i]))
    for i in range(n):
        out = [p for p in (rims[0][i], rims[1][i]) if not all(-32768 <= v <= 32767 for v in p)]
        if out and not tight & {i, (i - 1) % n} and max(points[i][:2]) <= MAX_XY:
            errors.append(Problem("%s: %s" % (name(i), RIM % out[0][:2]), [i]))
    steep = set()
    for i, ring in road.floors():
        x, y, z = _normal(*ring[:3])
        if i not in tight and x * x + y * y > z * z:
            steep.add(i)
    errors += [Problem(STEEP % (name(run[0]), name(run[-1] + 1)), [run[0] % n, (run[-1] + 1) % n])
               for run in _runs(road, steep)]
    errors += [Problem(NEAR % (name(i), name(j)), [i, j]) for i, j in _near(road, outline, tight)]
    return errors


def _tight(road, outline):
    """The pieces that are not convex, with their walls or without."""
    rings = list(enumerate(outline))
    rings += [(i, [road.left[i], road.left[k], road.right[k], road.right[i]])
              for i, k in enumerate([*range(1, len(outline)), 0])]
    rings += [(i, ring[::-1]) for i, _, ring, _, _ in road.walls()]
    return {i for i, r in rings if any(_turn(r[k - 2], r[k - 1], r[k]) <= 0 for k in range(4))}


def _near(road, outline, tight):
    """[(piece, piece)]: one pair for every place where two parts of the road, with their walls, share an area in x/y,
    the closest one. Behind a bend that is too tight its two ends overlap as well, which is no error of its own."""
    n, found = len(outline), set()
    order = sorted((min(p[0] for p in ring), i) for i, ring in enumerate(outline) if i not in tight)
    for a, (_, i) in enumerate(order):
        end = max(p[0] for p in outline[i])
        for low, j in order[a + 1:]:
            if low >= end:
                break
            if (i - j) % n not in (1, n - 1) and _overlap(outline[i], outline[j]) and \
                    not _beside(road, tight, *sorted((i, j))):
                found.add((min(i, j), max(i, j)))
    out = []
    while found:
        place = [min(found)]
        found.discard(place[0])
        for i, j in place:
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    pair = tuple(sorted(((i + di) % n, (j + dj) % n)))
                    if pair in found:
                        found.discard(pair)
                        place.append(pair)
        out.append(min(place, key=lambda p: (sum((road.points[p[0]][k] - road.points[p[1]][k]) ** 2
                                                 for k in (0, 1)), p)))
    return sorted(out)


def _beside(road, tight, i, j):
    """True when the short way between the pieces i < j leads through a tight one."""
    n, sums = len(road.points), road._sums
    inner = sums[j] - sums[i + 1]
    outer = sums[-1] - sums[j + 1] + sums[i]
    between = range(i + 1, j) if inner <= outer else [*range(j + 1, n), *range(i)]
    reach = 2 * (road.points[i][3] + road.points[j][3]) * UNIT
    return min(inner, outer) <= reach and not tight.isdisjoint(between)


def _runs(road, pieces):
    """The pieces in runs, over the end of the line too: those less than a width apart belong to one place."""
    def joined(i, k):
        return (road._sums[k] - road._sums[i + 1]) % road._sums[-1] <= road.points[k][3] * UNIT

    out = []
    for i in sorted(pieces):
        if out and joined(out[-1][-1], i):
            out[-1].append(i)
        else:
            out.append([i])
    if len(out) > 1 and joined(out[-1][-1], out[0][0]):
        out[0] = out.pop() + out[0]
    return out


def _straightness(road, i):
    """1 where the line goes straight on at the point, -1 where it turns back."""
    (a, b), (c, d) = road._units[i - 1], road._units[i]
    return a * c + b * d


def _name(points, i):
    i %= len(points)
    return "Punkt %d bei (%d, %d)" % (i + 1, *points[i][:2])


def _per(v, n2):
    """v * 4096 / sqrt(n2), rounded to the nearest whole number."""
    return (math.isqrt(v * v * 8192 * 8192 // n2) + 1) // 2 * (-1 if v < 0 else 1)
