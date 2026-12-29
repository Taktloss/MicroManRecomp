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

from . import halfpipe
from .blocks import MAX_VISIBLE_HEIGHT
from .drive import _overlap, _pieces
from .line import _int
from .limit import GAP, JUMP
from .sections import _all, _edge, _normal, _plane, _turn
from .sprache import T

MIN_WIDTH, MAX_WIDTH = 400, 3000
START_WIDTH, START_RUN = 700, 900       # the start line lies in the middle of a stretch at least so wide and so long
PARTS = "boden", "wand"         # of "aussehen" and "belag"
FORM = "form"                   # of "belag" too: the shape, halfpipe.py
WHOLE = "strecke"               # style in "belag": from here on what the whole road has
NO_SURFACE = T("strasse: belag: Eintrag %d braucht ab mit drei ganzen Zahlen (x, y, z) und boden oder wand mit einem "
               "Stil (%r).")
MIN_XY, MAX_XY, MIN_Z = 500, 32000, -20000
MIN_LAP, MAX_LAP = 12000, 160000
MAX_SPACING, FEWEST = 1024, 8
WALL = 100                              # thickness
LINE = 70                   # width of a line on the ground, where a road without walls has one
BEHIND = 60                             # so far behind the line that holds the middle of a figure the walls are drawn,
                                        # as on RATMAZE1: else half of the figure is in them
FRONT = 120                             # so high at most a wall is drawn that stands across between camera and road
SEAM = 12                               # so far the drawn road goes on under them, or slits show
ROOM = JUMP + GAP                       # from road to road at least where one leads over the other (limit.py)
THICK = 100                             # of the upper one
HIDDEN = 1700                           # way of a figure in a second
ASIDE = 300                             # so far before and behind a bridge a place still counts as under it
UNIT = 256                              # lengths are whole numbers of 1/UNIT
STRAIGHT = 64                           # of 4096: a stretch that turns less (about 1 degree) counts as straight
SIDES = "links", "rechts"

NARROW = T("Die Straße ist hier %d breit, nötig sind mindestens %d; breiter machen.")
WIDE = T("Die Straße ist hier %d breit, erlaubt sind höchstens %d; schmaler machen.")
OUTSIDE = T("%s ist %d, erlaubt ist %d bis %d; den Punkt dorthin verschieben.")
SAME = T("%s und %s liegen im Grundriss an derselben Stelle; einen davon löschen oder verschieben.")
FAR = T("Von %s bis %s sind es im Grundriss %d, erlaubt sind höchstens %d; Punkte dazwischen einfügen.")
START = T("%s: Der Start braucht ein Stück von %d Länge, das überall mindestens %d breit ist; hier, auf dem geradesten "
          "Stück, sind es nur %d. Die Straße hier breiter machen.")
TIGHT = T("Die Kurve ist zu eng für die Breite %d, der Innenrand überschlägt sich. Die Kurve weiter und runder "
          "ziehen oder die Straße hier schmaler machen.")
STEEP = T("Zwischen %s und %s ist die Straße zu steil, erlaubt sind höchstens 45° (in Kurven zählt der Innenrand). "
          "Den Höhenunterschied verringern oder über eine längere Strecke verteilen.")
NEAR = T("%s und %s: Die Straße kreuzt sich hier. Damit eine über die andere führt, fehlen %d Höhe.")
BESIDE = T("%s und %s: Zwei Teile der Straße kommen sich hier zu nah. Sie weiter auseinanderziehen oder schmaler "
           "machen.")
THREE = T("%s, %s und %s: Hier liegen drei Straßen übereinander, erlaubt sind höchstens zwei. Eine davon wegziehen.")
UNSEEN = T("%s: Unter der Brücke sieht man die Figuren hier etwa %s Sekunden lang nicht. Schmaler machen oder steiler "
           "kreuzen.")
OPEN = T("%s: Die Brücke hat keine Wand. Wer hinunterfällt, wird zurückgesetzt.")
RIM = T("Der Rand der Straße reicht hier bis (%d, %d), das Spiel kennt nur Orte bis 32767; Punkt nach innen "
        "verschieben.")
SHORT = T("Die Runde ist %d lang, nötig sind mindestens %d; die Straße größer ziehen.")
LONG = T("Die Runde ist %d lang, erlaubt sind höchstens %d; die Straße kleiner ziehen.")
SQUARE = 1024               # of the map, for height


class RoadError(Exception):
    def __init__(self, messages):
        super().__init__("; ".join(messages))
        self.messages = messages


# where both points are the same one to the user
AT_ONE = (
    (STEEP, T("Bei %s ist die Straße zu steil, erlaubt sind höchstens 45° (in Kurven zählt der Innenrand). Den "
              "Höhenunterschied verringern oder über eine längere Strecke verteilen.")),
    (NEAR, T("%s: Die Straße kreuzt sich hier. Damit eine über die andere führt, fehlen %d Höhe.")),
    (BESIDE, T("%s: Zwei Teile der Straße kommen sich hier zu nah. Sie weiter auseinanderziehen oder schmaler "
               "machen.")),
    (SAME, T("%s: Zwei Punkte liegen im Grundriss an derselben Stelle; einen davon löschen oder verschieben.")),
    (THREE, T("%s und %s: Hier liegen drei Straßen übereinander, erlaubt sind höchstens zwei. Eine davon wegziehen.")),
    (T("%s und %s: Hier liegen drei Straßen übereinander, erlaubt sind höchstens zwei. Eine davon wegziehen."),
     T("%s: Hier liegen drei Straßen übereinander, erlaubt sind höchstens zwei. Eine davon wegziehen.")))
NAME = T("Punkt %d bei (%d, %d)")


def at_one(text):
    """A message that names the same point twice in a row names it once."""
    for two, one in AT_ONE:
        if text.key == two.key:
            for i in range(two.key.count("%s") - 1):
                if text.args[i] == text.args[i + 1]:
                    return at_one(one % (text.args[:i] + text.args[i + 1:]))
    return text


class Problem(NamedTuple):
    text: str
    places: list            # numbers of the cross-sections, from 0; empty: it has no place


class Crossing(NamedTuple):
    """A place where the road leads over itself, or would have to."""
    upper: list             # the pieces of the way above, in order
    lower: list
    pairs: list             # [(piece above, piece below)] that share an area in x/y, with their walls
    room: int               # smallest distance of the two floors there, 0 where neither is above all the time
    place: tuple            # (x, y) where the middle lines cross, else in the middle of the area
    unseen: list            # [(from, to)] in 1/UNIT from point 0 that the way below has any of it under the other
    way: int                # so much of its middle line is under it, in units of the game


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
        self._stretches = None          # of _find_start
        self.crossings = []             # [Crossing], by survey
        self.banks = None               # halfpipe.Banks, by survey
        self._tops = {}                 # {piece under a bridge: height of its walls}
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

    def height(self, x, y, z=None):
        """z of the road at the place, None beside it. Where it leads over itself that of the upper way, or that
        nearest to z."""
        if self._rings is None:
            self._rings = {}                                # by squares, for decor asks thousands of times
            for _, ring in self.carriers():
                (x0, x1), (y0, y1) = ((min(v) // SQUARE, max(v) // SQUARE) for v in list(zip(*ring))[:2])
                for i in range(int(x0), int(x1) + 1):
                    for k in range(int(y0), int(y1) + 1):
                        self._rings.setdefault((i, k), []).append(ring)
        found = []
        for ring in self._rings.get((x // SQUARE, y // SQUARE), ()):
            if min(p[0] for p in ring) <= x <= max(p[0] for p in ring) and self._in(ring, x, y):
                found.append(self._ring_z(ring, x, y))
                if not self.crossings and not self.banks:
                    break
        return min(found, key=lambda v: v if z is None else abs(v - z), default=None)

    @staticmethod
    def beside(x, y, z):
        """z of what a part of decor beside the road hangs on. z: of the road next to it."""
        return z

    @staticmethod
    def _in(ring, x, y):
        return min(_turn(a, b, (x, y)) for a, b in zip(ring, ring[1:] + ring[:1])) >= 0

    @staticmethod
    def _ring_z(ring, x, y):
        (x0, y0, z0), n = ring[0], _normal(*ring[:3])
        return z0 - (n[0] * (x - x0) + n[1] * (y - y0)) // n[2]

    def hidden(self, s):
        """Whether the place s lies under a bridge or less than ASIDE from it."""
        return bool(self.crossings) and self._covers(Fraction(s) * UNIT + self._start, 0)

    def _covers(self, d, length):
        """The same for all from d to d + length, in 1/UNIT from point 0."""
        total, aside = self._sums[-1], ASIDE * UNIT
        return any((d - a + aside) % total <= b - a + 2 * aside or (a - aside - d) % total <= length
                   for c in self.crossings for a, b in c.unseen)

    def remarks(self):
        """[Problem] that the build does not mind."""
        out = []
        for c in self.crossings:
            below, above = ([min(ways, key=lambda i: math.dist(self.points[i][:2], c.place))] for ways in (c.lower, c.upper))
            if c.way >= HIDDEN:
                tenths = (10 * c.way + HIDDEN // 2) // HIDDEN
                out.append(Problem(UNSEEN % (_name(self.points, below[0]), T("%d,%d") % divmod(tenths, 10)), below))
            if len(self.sides) < 2:
                out.append(Problem(OPEN % _name(self.points, above[0]), above))
        narrow = self.banks.narrow if self.banks else []
        runs = _runs(self, {i for i, *_ in narrow})
        for run in runs:
            i, got, wanted, width = min((e for e in narrow if e[0] in {k % len(self.points) for k in run}), key=lambda e: (e[1] - e[2], e[0]))
            out.append(Problem(halfpipe.NARROW % (_name(self.points, i), got, wanted, width), [i]))
        return out

    def walls(self):
        """[(piece, "links" or "rechts", ring, low, high)]: ring [(x, y)] clockwise; low: z of the lower end of the
        road, high: z of the top of the wall at its upper end. These are the bodies that hold the figures."""
        return self._walls(self.left, self.right)

    def seen_walls(self):
        """The walls as they are drawn, like walls: they begin BEHIND further out, the road is drawn up to them."""
        return self._walls(self.seen_left, self.seen_right)

    def lines(self):
        """[(piece, "links" or "rechts", ring)] of a line on the ground beside the road, on the sides without a wall: ring
        [(x, y, z)] near left, far left, far right, near right as seen in driving direction."""
        out, n = [], len(self.points)
        rims = {side: self._edge(side, LINE) for side in SIDES if side not in self.sides}
        for i in range(n):
            k = (i + 1) % n
            for side, rim in rims.items():
                a, b = (rim, self.left) if side == "links" else (self.right, rim)
                out.append((i, side, [a[i], a[k], b[k], b[i]]))
        return out

    def aprons(self, reach):
        """[(piece, ring)] of level ground beside the road on both sides, reach wide, rings like those of floors. Inside a
        bend it is as wide as the bend allows."""
        out, n = [], len(self.points)
        for side, edge in zip(SIDES, (self.left, self.right)):
            wide = [reach] * n
            while True:
                rim = self._edge(side, wide)
                quads = [[rim[i], rim[k], edge[k], edge[i]] if side == "links" else [edge[i], edge[k], rim[k], rim[i]]
                         for i, k in ((i, (i + 1) % n) for i in range(n))]
                tight = [i for i, q in enumerate(quads) if wide[i] + wide[(i + 1) % n] and min(
                    _turn(q[a][:2], q[(a + 1) % 4][:2], q[(a + 2) % 4][:2]) for a in range(4)) <= 0]
                if not tight:
                    break
                for i in {k % n for i in tight for k in (i, i + 1)}:
                    wide[i] = max(0, wide[i] - 50)
            out += [(i, ring) for i, q in enumerate(quads) if wide[i] and wide[(i + 1) % n] for ring in _pieces(q)[0]]
        return out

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
                most = [min(m, self._tops.get(i, m)) for i, m in enumerate(most)]
                self._heights[side] = [round(min(a, b)) for a, b in zip(most[-1:] + most, most)]
                if self.banks:
                    self._heights[side] = [max(a, round(b) + halfpipe.SEEN) if b else a
                                           for a, b in zip(self._heights[side], self.banks.heights)]
        return self._heights

    def carriers(self):
        """The floors, and on them the sides of a half pipe."""
        return self.floors() + ([(i, ring) for i, _, ring in self.banks.faces()] if self.banks else [])

    def bank(self, i):
        """How high the walls beside piece i are at least, for its sides go up."""
        if not self.banks or i not in self.banks.pieces:
            return 0
        return round(max(self.banks.heights[i], self.banks.heights[(i + 1) % len(self.points)])) + halfpipe.RAIL

    def free(self, s):
        """The width for the computer drivers: that of the level middle."""
        if self.banks and self._locate(s)[0] in self.banks.pieces:
            return min(self.width(s), 2 * halfpipe.FLAT)
        return self.width(s)

    def _walls(self, left, right):
        out, n = [], len(self.points)
        for i in range(n):
            k = (i + 1) % n
            z = self.points[i][2], self.points[k][2]
            for side in self.sides:
                a, b = (left, self._outer[side]) if side == "links" else (self._outer[side], right)
                out.append((i, side, [p[:2] for p in (a[i], a[k], b[k], b[i])], max(z),
                            min(z) - max(self._tops.get(i, self.wall_height), self.bank(i))))
        return out

    def _edge(self, side, beyond=0):
        out, sign = [], 1 if side == "links" else -1
        more = beyond if isinstance(beyond, list) else [beyond] * len(self.points)
        for (x, y, z, width), u, v, beyond in zip(self.points, self._units[-1:] + self._units, self._units, more):
            # a line that turns back on itself has no bisector: any far corner will do, _tight finds it
            k = sign * (width / 2 + beyond) / max(1 + u[0] * v[0] + u[1] * v[1], 1e-6)
            out.append((round(x + (u[1] + v[1]) * k), round(y - (u[0] + v[0]) * k), z))
        return out

    def _locate(self, s):
        """(piece, distance from its first point in 1/UNIT)"""
        return self._find((Fraction(s) * UNIT + self._start) % self._sums[-1])

    def _find(self, d):
        """The same for the distance d from point 0, in 1/UNIT."""
        i = bisect_right(self._sums, d) - 1
        return i, d - self._sums[i]

    def _between(self, s):
        i, d = self._locate(s)
        a, b = self.points[i], self.points[(i + 1) % len(self.points)]
        t = d / (self._sums[i + 1] - self._sums[i])
        return tuple(round(p + (q - p) * t) for p, q in zip(a, b))

    def _stretch(self, begin):
        """(how much the road turns, how narrow it gets) on the START_RUN from begin, in 1/UNIT from point 0."""
        def width(i, d):
            a, b = self.points[i][3], self.points[(i + 1) % len(self.points)][3]
            return a if a == b else round(a + (b - a) * Fraction(d, self._sums[i + 1] - self._sums[i]))
        i, d = self._find(begin)
        turn, narrow = 0, min(width(i, d), width(*self._find((begin + START_RUN * UNIT) % self._sums[-1])))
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
        straightest one begins or ends at a point; one under a bridge comes after all others. Without a wide one the
        straightest of all, which read refuses."""
        total, run = self._sums[-1], START_RUN * UNIT
        if self._stretches is None:             # survey asks again when it knows the crossings
            self._stretches = [(begin, *self._stretch(begin)) for begin in sorted(
                {(s - back) % total for s in self._sums[:-1] for back in (0, run)})]
        best = None
        for begin, turn, narrow in self._stretches:
            rate = narrow < START_WIDTH, bool(self.crossings) and self._covers(begin, run), turn // STRAIGHT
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
                problems.append(Problem(T("%s: %s") % (_name(points, i), OUTSIDE % (name, v, low, high)), [i]))
        if width < MIN_WIDTH:
            problems.append(Problem(T("%s: %s") % (_name(points, i), NARROW % (width, MIN_WIDTH)), [i]))
        if width > MAX_WIDTH:
            problems.append(Problem(T("%s: %s") % (_name(points, i), WIDE % (width, MAX_WIDTH)), [i]))
    if n < FEWEST:
        return None, problems + [Problem(T("Die Straße hat %d Punkte, nötig sind mindestens %d; Punkte hinzufügen.") % (
            n, FEWEST), [])]
    same = [i for i, p in enumerate(points) if p[:2] == points[(i + 1) % n][:2]]
    if same:
        return None, problems + [Problem(SAME % (_name(points, i), _name(points, i + 1)), [i, (i + 1) % n])
                                 for i in same]
    road = Road(points, wall)
    problems += _check(road)
    given = forms(strasse) if not belag(strasse) else []
    if any(given):
        banks = halfpipe.Banks(road, given)
        road.banks, road._heights, road._rings = banks if banks.pieces or banks.narrow else None, None, None
    return road, problems


def forms(strasse):
    """[(degrees, height) or None] of the pieces."""
    return [halfpipe.read(s) for s in _along(strasse, FORM, [WHOLE] * len(strasse["punkte"]))]


def styles(strasse):
    """{"boden": [style], "wand": [style]}, one for every piece of a road whose points and surfaces are right (belag).
    A surface counts from the point next to its place to the next change, past point 0 as well."""
    looks = {**oval()["aussehen"], **strasse.get("aussehen", {})}
    return {part: _along(strasse, part, [looks[part][i % len(looks[part])] for i in range(len(strasse["punkte"]))]) for part in PARTS}


def _along(strasse, part, usual):
    """What of "belag" holds on every piece, where nothing does the usual."""
    points = [(p["x"], p["y"], p["z"]) for p in strasse["punkte"]]
    at = {min(range(len(points)), key=lambda i: math.dist(points[i], e["ab"])): e[part] for e in strasse.get("belag", []) if part in e}
    now, out = at[max(at)] if at else WHOLE, []
    for i, style in enumerate(usual):
        now = at.get(i, now)
        out.append(style if now == WHOLE else now)
    return out


def belag(strasse):
    """What is wrong with the surfaces, but for the styles themselves."""
    entries = strasse.get("belag", [])
    if not isinstance(entries, list):
        return [T("strasse: belag muss eine Liste sein (%r).") % (entries,)]
    parts = *PARTS, FORM
    wrong = [NO_SURFACE % (n, e) for n, e in enumerate(entries, 1) if not (
        isinstance(e, dict) and isinstance(e.get("ab"), list) and len(e["ab"]) == 3
        and all(_int(v, -32768, 32767) for v in e["ab"]) and any(p in e for p in parts)
        and all(isinstance(e.get(p, ""), str) for p in parts))]
    return wrong or [halfpipe.WRONG % (n, *halfpipe.ANGLE, *halfpipe.HEIGHT, e[FORM]) for n, e in enumerate(entries, 1)
                     if e.get(FORM, WHOLE) != WHOLE and halfpipe.read(e[FORM]) is None]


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
        return [], None, [Problem(T("strasse muss ein Objekt mit punkte und wand sein."), [])]
    errors, points = [], []
    entries, wall = strasse.get("punkte"), strasse.get("wand")
    if not isinstance(entries, list):
        errors.append(Problem(T("strasse: punkte muss eine Liste von Punkten sein."), []))
        entries = []
    for i, e in enumerate(entries, 1):
        p = tuple(e.get(k) for k in ("x", "y", "z", "breite")) if isinstance(e, dict) else (None,)
        if not all(_int(v, -32768, 32767) for v in p):
            errors.append(Problem(T("Punkt %d: x, y, z und breite müssen ganze Zahlen von -32768 bis 32767 sein (%r).")
                                  % (i, e), [i - 1]))
        points.append(p)
    if not isinstance(wall, dict):
        errors.append(Problem(T("strasse: wand muss ein Objekt mit hoehe, links und rechts sein."), []))
    else:
        if not _int(wall.get("hoehe"), 1, MAX_VISIBLE_HEIGHT):
            errors.append(Problem(T("strasse: wand: hoehe muss eine ganze Zahl von 1 bis %d sein (%r).") % (
                MAX_VISIBLE_HEIGHT, wall.get("hoehe")), []))
        errors += [Problem(T("strasse: wand: %s muss true oder false sein (%r).") % (side, wall.get(side)), [])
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
    rims = [road._outer[side] if side in road.sides else edge for side, edge in zip(SIDES, (road.left, road.right))]
    outline = [[p[:2] for p in (rims[0][i], rims[0][(i + 1) % n], rims[1][(i + 1) % n], rims[1][i])]
               for i in range(n)]
    tight = _tight(road, outline)
    road.crossings, near = _crossings(road, outline, tight)
    if road.crossings:
        road._start, road._heights = road._find_start(), None
        for c in road.crossings:                # no wall goes through the way above
            road._tops.update((i, max(0, min(road.wall_height, road._tops.get(i, c.room), c.room - THICK))) for i in c.lower)
    begin = (road._start - START_RUN * UNIT // 2) % road._sums[-1]
    narrow = road._stretch(begin)[1]
    if narrow < START_WIDTH:
        i = road._find(begin)[0]
        errors.append(Problem(START % (name(i), START_RUN, START_WIDTH, narrow), [i]))

    for run in _runs(road, tight):
        i = min((k % n for i in run for k in (i, i + 1)), key=lambda k: (_straightness(road, k), k))
        errors.append(Problem(T("%s: %s") % (name(i), TIGHT % points[i][3]), [i]))
    for i in range(n):
        out = [p for p in (rims[0][i], rims[1][i]) if not all(-32768 <= v <= 32767 for v in p)]
        if out and not tight & {i, (i - 1) % n} and max(points[i][:2]) <= MAX_XY:
            errors.append(Problem(T("%s: %s") % (name(i), RIM % out[0][:2]), [i]))
    steep = set()
    for i, ring in road.floors():
        x, y, z = _normal(*ring[:3])
        if i not in tight and x * x + y * y > z * z:
            steep.add(i)
    errors += [Problem(STEEP % (name(run[0]), name(run[-1] + 1)), [run[0] % n, (run[-1] + 1) % n])
               for run in _runs(road, steep)]
    return errors + near


def _tight(road, outline):
    """The pieces that are not convex, with their walls or without."""
    rings = list(enumerate(outline))
    rings += [(i, [road.left[i], road.left[k], road.right[k], road.right[i]])
              for i, k in enumerate([*range(1, len(outline)), 0])]
    rings += [(i, ring[::-1]) for i, _, ring, _, _ in road.walls()]
    return {i for i, r in rings if any(_turn(r[k - 2], r[k - 1], r[k]) <= 0 for k in range(4))}


def _near(road, outline, tight):
    """[[(piece, piece)]]: for every place where two parts of the road, with their walls, share an area in x/y, all pairs
    of pieces, one way first; the pair whose middles are closest leads. Behind a bend that is too tight its two ends
    overlap as well, which is no error of its own."""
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
                    pair = (i + di) % n, (j + dj) % n
                    if tuple(sorted(pair)) in found:
                        found.discard(tuple(sorted(pair)))
                        place.append(pair)
        place.sort(key=lambda p: (sum((road.points[p[0]][k] - road.points[p[1]][k]) ** 2 for k in (0, 1)), sorted(p)))
        out.append(place)
    return sorted(out, key=lambda place: sorted(place[0]))


def _shared(*rings):
    """The corners of the area that convex counter-clockwise rings share, [] without any."""
    part = _all((rings[0], []), [(_edge(p, q), True) for r in rings[1:] for p, q in zip(r, r[1:] + r[:1])])
    return part[0] if part and len(part[0]) > 2 else []


def _cross(road, i, j):
    """The place (x, y) where the middle lines of two pieces cross, or None."""
    n = len(road.points)
    a, b, c, d = (road.points[k % n][:2] for k in (i, i + 1, j, j + 1))
    u, v, s, t = _turn(a, b, c), _turn(a, b, d), _turn(c, d, a), _turn(c, d, b)
    if u * v > 0 or s * t > 0 or u == v:
        return None
    return tuple(round(p + (q - p) * Fraction(u, u - v)) for p, q in zip(c, d))


def _crossings(road, outline, tight):
    """([Crossing], [Problem])"""
    places = _near(road, outline, tight)
    if not places:
        return [], []
    n, errors, out, planes = len(outline), [], [], {}
    for i, ring in road.floors():
        planes.setdefault(i, []).append(ring)

    def heights(i, spots):
        return [[a * x + b * y + c for x, y in spots]
                for ring in planes[i] for a, b, c in [_plane(ring[0], _normal(*ring[:3]))]]

    for place in places:
        areas, least, most = {}, [], []                 # how much the second way lies below the first
        for i, j in place:
            spots = _shared(outline[i], outline[j])
            if not spots:                               # they touch
                continue
            areas[i, j] = spots
            above, below = ([list(v) for v in zip(*heights(k, spots))] for k in (i, j))
            least.append(min(min(v) - max(u) for u, v in zip(above, below)))
            most.append(max(max(v) - min(u) for u, v in zip(above, below)))
        i, j = place[0]
        room = math.floor(max(min(least, default=0), -max(most, default=0), 0))
        spot = next(filter(None, (_cross(road, *pair) for pair in place)), None)
        if room < ROOM:
            errors.append(Problem(NEAR % (_name(road.points, i), _name(road.points, j), ROOM - room) if spot else
                                  BESIDE % (_name(road.points, i), _name(road.points, j)), [i, j]))
            if not spot:
                continue
        lean = sum(least) + sum(most)
        if not lean:                                    # level: the straighter way is the one to go up
            bends = [sum(1 - _straightness(road, k) for k in {p[side] for p in place}) for side in (0, 1)]
            lean = 1 if bends[0] <= bends[1] else -1
        pairs = {(p if lean > 0 else p[::-1]): spots for p, spots in areas.items()}
        middle = next(areas[p] for p in place if p in areas)
        out.append(Crossing(*(sorted({p[side] for p in pairs}) for side in (0, 1)), sorted(pairs), room,
                            spot or tuple(round(sum(p[k] for p in middle) / Fraction(len(middle))) for k in (0, 1)),
                            *_unseen(road, outline, pairs)))
    partners = {}
    for c in out:
        for i, j in c.pairs:
            partners.setdefault(i, set()).add(j)
            partners.setdefault(j, set()).add(i)
    seen = set()
    for i, others in sorted(partners.items()):
        for j in sorted(others):
            for k in sorted(others & partners[j]):
                if i < j < k and _shared(outline[i], outline[j], outline[k]) and not seen & {
                        (i + a, j + b, k + c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1)}:
                    errors.append(Problem(THREE % tuple(_name(road.points, p) for p in (i, j, k)), [i, j, k]))
                    seen.add((i, j, k))
    return sorted(out, key=lambda c: min(c.upper[0], c.lower[0])), errors


def _unseen(road, outline, pairs):
    """(unseen, way) of a Crossing. pairs: {(piece above, piece below): corners of the shared area}"""
    n, spans, way = len(outline), {}, {}
    for (i, j), spots in pairs.items():
        a, b = road.points[j][:2], road.points[(j + 1) % n][:2]
        d, size = (b[0] - a[0], b[1] - a[1]), road._sums[j + 1] - road._sums[j]
        d2 = d[0] ** 2 + d[1] ** 2

        def place(p):
            return road._sums[j] + math.floor(size * max(0, min(1, Fraction((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1]) / d2)))
        at = [place(p) for p in spots]
        at += spans.get(j, [])
        spans[j] = [min(at), max(at)]
        # the part of the middle line inside the outline above
        low, high = Fraction(0), Fraction(1)
        for u, v in zip(outline[i], outline[i][1:] + outline[i][:1]):
            e = _edge(u, v)
            f, g = (e[0] * p[0] + e[1] * p[1] + e[2] for p in (a, b))
            if f < 0 and g < 0:
                high = low
            elif f < 0 or g < 0:
                t = Fraction(f, f - g)
                low, high = (max(low, t), high) if f < 0 else (low, min(high, t))
        if low < high:
            way[j] = way.get(j, 0) + (high - low) * size
    return [spans[j] for j in sorted(spans)], math.floor(sum(way.values()) / UNIT)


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
    return NAME % (i + 1, *points[i][:2])


def _per(v, n2):
    """v * 4096 / sqrt(n2), rounded to the nearest whole number."""
    return (math.isqrt(v * v * 8192 * 8192 // n2) + 1) // 2 * (-1 if v < 0 else 1)
