"""The road of a new track as a closed curve with few points to work with, and back to the cross-sections of "strasse".
The Blender add-on and the editor use it. Works on data alone; the shape of the road and all checks are those of road.py.

Places of the curve are to_view: 1 = 1000 units, y and height upwards, as in Blender. A point of the curve is
(co, left handle, right handle, radius), radius 1 = the usual width; the types of the handles are Blender's: AUTO,
ALIGNED, FREE, VECTOR.
"""
import functools
import math
import re

from . import road
from .sprache import T

ROAD_PARTS = road.PARTS            # of "aussehen": the road and its walls
PIECE, PIECE_TURN = 800, math.radians(16)   # what one piece of the road spans at most, by a quarter more where that
SPARE = 0.25                                # saves a point: 1000 long, turning 20 degrees
PIECE_RISE = math.radians(8)            # so far its slope may change, or a quarter more: the build warns from 15 on
STEPS = 48                              # to measure one piece of the curve
OFF_PLACE, OFF_HEIGHT, OFF_WIDTH = 0.025, 0.015, 10     # the curve may leave the file's cross-sections by (width: units)
PLEASANT, FAR = 4.6, 12.0              # points this far apart are easy to work with; the most that is tried
LOOSE = 1.5                             # so many times that where the file has no cross-section between and turns gently
DENSE = 0.4                             # no two points closer than that, but for corners
CORNER = math.radians(4)                # the road has two directions at a point
ROUND = 0.39                            # a line that turns less at every point (22 degrees) stands for a round one
SAME = 2e-4                             # a fifth of a unit: the curve was not touched there
LONGEST = 9600                          # target time in 1/100 s, as far as the ghost reaches
MOST = 2 ** 31 - 1                      # as far as the add-on takes the number of a material
SCALE = 1000.0


class CurveError(Exception):
    def __init__(self, messages):
        self.messages = list(messages)
        super().__init__("\n".join(self.messages))


def to_view(p):
    """A place of the game as Blender and the editor show it: 1 = 1000 units, y and height upwards."""
    return (p[0] / SCALE, -p[1] / SCALE, -p[2] / SCALE)


def _place(p, what, errors):
    """[x, y, z] of the game; 0 for a number that is none, with a message about what."""
    out = []
    for c in p:
        if not isinstance(c, (int, float)) or not math.isfinite(c):
            errors.append(T("%s: ungültige Zahl %r") % (what, c))
            c = 0
        out.append(int(round(c * SCALE)))
    return [out[0], -out[1], -out[2]]


def from_view(p):
    errors = []
    out = _place(p, T("Ort"), errors)
    if errors:
        raise CurveError(errors)
    return out


def _numbers(p, n):
    return isinstance(p, (list, tuple)) and len(p) == n and all(
        isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in p)


def _color(style):
    return re.fullmatch("farbe:[0-9a-f]{6}", style.lower()) is not None


def road_props(strasse, pair=False):
    """What the panel shows of "strasse": {"breite": the usual width, "hoehe", "links", "rechts" of the walls,
    "material" and "zielzeit" (1/100 s) or None = automatic, "boden", "wand": two colours in turn or one other style,
    "hintergrund"}. pair: two styles in turn, whatever they are. For a road that road.read takes; CurveError lists what is wrong with the rest."""
    errors, wall, looks = [], strasse["wand"], strasse.get("aussehen", {})
    for key, low, high in (("material", 0, MOST), ("zielzeit", 1, LONGEST)):
        v = strasse.get(key)
        if v is not None and (isinstance(v, bool) or not isinstance(v, int) or not low <= v <= high):
            errors.append(T("strasse: %s muss eine ganze Zahl von %d bis %d sein oder fehlen (%r).")
                    % (key, low, high, v))
    if not isinstance(strasse.get("hintergrund", True), bool):
        errors.append(T("strasse: hintergrund muss true oder false sein (%r).") % (strasse["hintergrund"],))
    if not isinstance(looks, dict):
        errors.append(T("strasse: aussehen muss ein Objekt mit boden und wand sein (%r).") % (looks,))
        looks = {}
    shown = {}
    for part in ROAD_PARTS:
        styles = looks.get(part, road.oval()["aussehen"][part])
        if not isinstance(styles, list) or not styles or not all(isinstance(s, str) and s for s in styles):
            errors.append(T("strasse: aussehen: %s muss eine Liste von Farben oder Bildern sein (%r).")
                    % (part, styles))
        elif pair:
            shown[part] = [s.lower() if _color(s) else s for s in styles[:2]]
            shown[part] *= 2 if len(styles) == 1 and _color(styles[0]) else 1
        elif _color(styles[0]):
            shown[part] = [s.lower() for s in (styles * 2)[:2] if _color(s)]
            shown[part] = (shown[part] * 2)[:2]
        else:
            shown[part] = styles[:1]
    items = strasse.get("teile", [])
    if not isinstance(items, list) or not all(isinstance(t, dict) and _numbers([t.get(k) for k in (
            "x", "y", "z", "art")], 4) for t in items):
        errors.append(T("strasse: teile muss eine Liste von Teilen mit x, y, z und art (ganze Zahlen) sein."))
    if errors:
        raise CurveError(errors)
    return {"breite": _usual_width(strasse["punkte"]), "hoehe": wall["hoehe"], "links": wall["links"],
            "rechts": wall["rechts"], "material": strasse.get("material"), "boden": shown["boden"],
            "wand": shown["wand"], "hintergrund": strasse.get("hintergrund", True), "zielzeit": strasse.get("zielzeit")}


def _usual_width(punkte):
    widths = [p["breite"] for p in punkte]
    return max(widths, key=widths.count)


def _cross_sections(punkte, usual):
    return [(to_view((p["x"], p["y"], p["z"])), p["breite"] / usual) for p in punkte]


def road_to_curve(strasse):
    """[(co, radius)] of all cross-sections, radius 1 = the usual width (road_props). The curve has points at some of
    them (fit_curve)."""
    return _cross_sections(strasse["punkte"], _usual_width(strasse["punkte"]))


def _between(a, b, t):
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def _bezier(a, b, c, d, t):
    ab, bc, cd = _between(a, b, t), _between(b, c, t), _between(c, d, t)
    return _between(_between(ab, bc, t), _between(bc, cd, t), t)


def _angle(u, v):
    lu, lv = math.hypot(*u), math.hypot(*v)
    if lu < 1e-9 or lv < 1e-9:
        return 0.0
    return math.acos(max(-1.0, min(1.0, sum(p * q for p, q in zip(u, v)) / (lu * lv))))


def _slope(step):
    return math.atan2(step[2], math.hypot(*step[:2]))


def _piece(a, b, steps=STEPS):
    """The Bezier piece between two points [(co, left handle, right handle, radius)] (no handles: straight) as steps + 1
    places."""
    right = a[2] or _between(a[0], b[0], 1 / 3)
    left = b[1] or _between(a[0], b[0], 2 / 3)
    return [_bezier(a[0], right, left, b[0], k / steps) for k in range(steps + 1)]


@functools.lru_cache(4096)              # while the user drags a point, the other pieces stay
def _sampled(a, b):
    """[(co, radius)] of a and of as many places before b as the bends need (PIECE, PIECE_TURN, PIECE_RISE), evenly
    spread over length and turn."""
    out, spots = [(a[0], a[3])], _piece(a, b)
    if not all(math.isfinite(c) for p in spots for c in p):
        return out                                              # road_from_curve names the point
    steps = [[q - p for p, q in zip(*pair)] for pair in zip(spots, spots[1:])]
    sums = [0.0]
    for k, step in enumerate(steps):
        turn = _angle(steps[k - 1], step) if k else 0.0
        rise = abs(_slope(step) - _slope(steps[k - 1])) if k else 0.0
        sums.append(sums[-1] + max(math.hypot(*step[:2]) * SCALE / PIECE, turn / PIECE_TURN, rise / PIECE_RISE))
    n = max(1, math.ceil(sums[-1] - SPARE))
    k = 0
    for i in range(1, n):
        want = sums[-1] * i / n
        while sums[k + 1] < want:
            k += 1
        part = (want - sums[k]) / (sums[k + 1] - sums[k])
        out.append((_between(spots[k], spots[k + 1], part), a[3] + (b[3] - a[3]) * (k + part) / STEPS))
    return out


def _untouched(a, b, known):
    """The points of the file for the piece from a to b, where it still has the shape it was made with, wherever it was
    moved to; else None. known: see curve_marks."""
    best = None
    if known:
        marks = known["stuetzen"]
        for (i, *c), (k, *d) in zip(marks, marks[1:] + marks[:1]):
            move = [q - p for p, q in zip(c[0], a[0])]
            if all(abs(p + m - q) < SAME for old, new in ((c[2], a[2]), (d[0], b[0]), (d[1], b[1]))
                   for p, m, q in zip(old, move, new)) and abs(c[3] - a[3]) < SAME and abs(d[3] - b[3]) < SAME:
                far = max(map(abs, move))
                if best is None or far < best[0]:
                    best = far, move if far >= SAME else (0, 0, 0), i, k
    if best is None:
        return None
    _, move, i, k = best
    points = known["punkte"][i:k] if i < k else known["punkte"][i:] + known["punkte"][:k]
    return [(tuple(c + m for c, m in zip(co, move)), radius) for co, radius in _cross_sections(points, known["breite"])]


def sample_pieces(points, closed, known=None):
    """[[(co, radius)]] along a Bezier line of [(co, left handle, right handle, radius)], for every piece from its first
    point to before the next. known (curve_marks): its pieces that nobody changed keep the points of the file, so that a
    road does not wander from import to import."""
    def fixed(p):
        return (*(q and tuple(q) for q in p[:3]), p[3])
    return [closed and _untouched(a, b, known) or _sampled(fixed(a), fixed(b))
            for a, b in zip(points, points[1:] + points[:1] if closed else points[1:])]


def sample_line(points, closed, known=None):
    """[(co, radius)] of the whole line; see sample_pieces."""
    out = [spot for piece in sample_pieces(points, closed, known) for spot in piece]
    if not closed:
        out.append((points[-1][0], points[-1][3]))
    return out


def curve_marks(strasse, indices, points):
    """What the curve remembers of the file it was made from: known of sample_line. indices: of its points in "punkte"
    (fit_curve); points: as Blender has them, with handles."""
    return {"punkte": strasse["punkte"], "breite": _usual_width(strasse["punkte"]),
            "stuetzen": [[i, *p] for i, p in zip(indices, points)]}


def _along(p, way, far):
    return tuple(c + d * far for c, d in zip(p, way))


def _unit(v):
    size = math.hypot(*v)
    return tuple(c / size for c in v) if size > 1e-9 else (0.0, 0.0, 0.0)


def auto_handles(before, co, after):
    """The handles that Blender gives a point of the type AUTO between two others."""
    u, v = [q - p for p, q in zip(before, co)], [q - p for p, q in zip(co, after)]
    lu, lv = math.hypot(*u) or 1.0, math.hypot(*v) or 1.0
    way = [p / lu + q / lv for p, q in zip(u, v)]
    size = math.hypot(*way) * 2.5614
    if not size:
        return co, co
    lu, lv = min(lu, 5 * lv), min(lv, 5 * lu)
    return _along(co, way, -lu / size), _along(co, way, lv / size)


def settle(anchors):
    """The anchors [(co, left, right, radius, (type of the left handle, of the right one))] of a closed curve with the
    handles of the types AUTO and VECTOR as their neighbours want them; those of ALIGNED and FREE stay."""
    out = []
    for i, (co, left, right, radius, kinds) in enumerate(anchors):
        before, after = anchors[i - 1][0], anchors[(i + 1) % len(anchors)][0]
        auto = auto_handles(before, co, after)
        new = [{"AUTO": a, "VECTOR": _between(co, there, 1 / 3)}.get(kind, handle)
               for kind, handle, a, there in zip(kinds, (left, right), auto, (before, after))]
        out.append((co, *new, radius, kinds))
    return out


def _aside(p, q, x, y):
    """(distance of the place from the straight p-q in plan view, share of the way from p to q)"""
    dx, dy = q[0] - p[0], q[1] - p[1]
    d2 = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((x - p[0]) * dx + (y - p[1]) * dy) / d2)) if d2 else 0.0
    return math.hypot(p[0] + dx * t - x, p[1] + dy * t - y), t


class _Fit:
    """Bezier pieces from one cross-section to another that keep close to those between."""

    def __init__(self, points, usual):
        """points: _cross_sections, usual: their _usual_width"""
        self.points, self.usual, n = points, usual, len(points)
        cos = [co for co, _ in points]
        steps = [[q - p for p, q in zip(cos[i], cos[(i + 1) % n])] for i in range(n)]
        self.sizes = sizes = [math.hypot(*v) or 1e-9 for v in steps]
        ways = [_unit(v) for v in steps]
        self.into, self.out, self.bulge, self.turns = [], [], [], []
        for i in range(n):
            # the direction at the point three times: from the points before it, around it and after it. Where a
            # straight goes over into a bend the middle one is wrong, beside such a place one of the others
            a, b, c, d = ways[i - 2], ways[i - 1], ways[i], ways[(i + 1) % n]
            la, lb, lc, ld = sizes[i - 2], sizes[i - 1], sizes[i], sizes[(i + 1) % n]
            tries = [_unit([q + (q - p) * lb / (la + lb) for p, q in zip(a, b)]),
                     _unit([(p * lc + q * lb) / (lb + lc) for p, q in zip(b, c)]),
                     _unit([p - (q - p) * lc / (lc + ld) for p, q in zip(c, d)])]
            apart, u, v = min((_angle(u, v), u, v) for u, v in ((tries[0], tries[1]), (tries[1], tries[2]),
                                                               (tries[0], tries[2])))
            smooth = _unit([p + q for p, q in zip(u, v)]) if apart < CORNER else tries[1]
            corner = apart >= CORNER and _angle(b, c) > ROUND
            self.into.append(tries[0] if corner else smooth)
            self.out.append(tries[2] if corner else smooth)
            self.turns.append([q - p for p, q in zip(b, c)])
        for i in range(n):              # by how much a round road leaves the straight between two of its points
            u, v = self.turns[i], self.turns[(i + 1) % n]
            turn = min(math.hypot(*u), math.hypot(*v))
            round_ = sum(p * q for p, q in zip(u, v)) > 0 and turn < ROUND
            self.bulge.append(sizes[i] * turn / 8 if round_ else 0.0)

    def corner(self, i):
        return self.into[i] != self.out[i]

    def gentle(self, i):
        return math.hypot(*self.turns[i]) < ROUND

    def between(self, i, k):
        n = len(self.points)
        return [(i + m) % n for m in range(1, (k - i) % n or n)]

    def piece(self, i, k):
        """(length of the handle after point i, before point k) for the piece between them."""
        (p, _), (q, _), inner = self.points[i], self.points[k], self.between(i, k)
        u, v = self.out[i], self.into[k]
        chord = [d - c for c, d in zip(p, q)]
        far = math.hypot(*chord)
        lean = (_angle(u, chord) + _angle(chord, v)) / 2
        size = lengths = (far * 2 / (3 * (1 + max(0.0, math.cos(lean)))),) * 2      # of an arc
        if not inner:
            return lengths
        at, whole = [self.sizes[i]], self.sizes[i]
        for m in inner:
            whole += self.sizes[m]
            at.append(whole)
        at = [t / whole for t in at[:-1]]
        for turn in range(3):
            if turn:                    # where on the last curve the cross-sections really are
                spots = _piece((p, None, _along(p, u, lengths[0]), 0), (q, _along(q, v, -lengths[1]), None, 0), 24)
                at = [(s + part) / 24 for s, part in self._places(spots, inner)]
            uu = uv = vv = ru = rv = 0.0
            for t, m in zip(at, inner):
                b1, b2 = 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t)
                b3 = t ** 3
                rest = [c - (o * (1 - b2 - b3) + e * (b2 + b3)) for c, o, e in zip(self.points[m][0], p, q)]
                a1, a2 = [c * b1 for c in u], [-c * b2 for c in v]
                uu += sum(c * c for c in a1)
                uv += sum(c * d for c, d in zip(a1, a2))
                vv += sum(c * c for c in a2)
                ru += sum(c * d for c, d in zip(a1, rest))
                rv += sum(c * d for c, d in zip(a2, rest))
            det = uu * vv - uv * uv
            if det < 1e-6 * uu * vv or not det:
                return size
            lengths = (ru * vv - rv * uv) / det, (rv * uu - ru * uv) / det
            if not all(0.1 * far < c < 1.5 * far for c in lengths):
                return size
        return lengths

    def _places(self, spots, inner):
        """[(number of the step, share of it)] nearest to the cross-sections, one after the other."""
        out, last = [], 0
        for m in inner:
            x, y = self.points[m][0][:2]
            best = _aside(spots[last], spots[last + 1], x, y)
            for s in range(last + 1, min(last + 8, len(spots) - 1)):
                got = _aside(spots[s], spots[s + 1], x, y)
                if got[0] < best[0]:
                    best, last = got, s
            out.append((last, best[1]))
        return out

    def error(self, i, k, a, b):
        """How far the piece from a to b (points i and k, with handles) is off, 1 = as much as allowed."""
        inner = self.between(i, k)
        steps = max(16, min(64, 5 * (len(inner) + 1)))
        spots = _piece(a, b, steps)
        places, worst = self._places(spots, inner), 0.0
        for m, (s, part) in zip(inner, places):
            (x, y, z), radius = self.points[m]
            here = _between(spots[s], spots[s + 1], part)
            wide = abs(a[3] + (b[3] - a[3]) * (s + part) / steps - radius) * self.usual
            worst = max(worst, math.hypot(here[0] - x, here[1] - y) / OFF_PLACE, abs(here[2] - z) / OFF_HEIGHT,
                        wide / OFF_WIDTH)
        ends = [0] + [s for s, _ in places] + [steps]
        for m, lo, hi in zip([i] + inner, ends, ends[1:]):
            p, q = self.points[m][0], self.points[(m + 1) % len(self.points)][0]
            for x, y, z in spots[lo + 1:hi]:
                off, part = _aside(p, q, x, y)
                worst = max(worst, off / (OFF_PLACE + self.bulge[m]),
                            abs(p[2] + (q[2] - p[2]) * part - z) / (OFF_HEIGHT + self.bulge[m]))
        return worst

    def point(self, i, before, after):
        """The control point at cross-section i with handles of these lengths."""
        co, radius = self.points[i]
        return co, _along(co, self.into[i], -before), _along(co, self.out[i], after), radius


def fit_curve(strasse):
    """[(index in "punkte", (co, left, right, radius), (type of the left handle, of the right one))]: the few points of
    a curve that stays as close to all cross-sections as OFF_PLACE, OFF_HEIGHT and OFF_WIDTH say. The first is point 0.
    Handles are automatic where that is close enough, else aligned; at a corner each side has its own."""
    punkte = strasse["punkte"]
    usual, n = _usual_width(punkte), len(punkte)
    fit = _Fit(_cross_sections(punkte, usual), usual)
    along = [0.0]
    for size in fit.sizes:
        along.append(along[-1] + size)
    spots = [0]                         # where a point may be: not at every one of many close together
    for i in range(1, n):
        if fit.corner(i) or along[i] - along[spots[-1]] >= DENSE:
            spots.append(i)
    spots.append(n)
    ways = {i: (math.inf, None) for i in spots}                 # (cost, piece that ends there) of the best way from 0
    ways[0] = 0.0, None
    for at, i in enumerate(spots):
        missed = 0
        for nr, k in enumerate(spots[at + 1:]):
            far = along[k] - along[i]
            if nr and (far > FAR or far > along[n] / 3):
                break
            handles, line = fit.piece(i, k % n), False
            error = fit.error(i, k % n, fit.point(i, 0, handles[0]), fit.point(k % n, handles[1], 0))
            if error > (LOOSE if k == i + 1 and fit.gentle(i) and fit.gentle(k % n) else 1):
                missed += 1
                line = not nr                                   # as at a sharp corner
                if missed > 3 and nr > 2:
                    break
                if not line:
                    continue
            cost = ways[i][0] + 1 + (far / PLEASANT) ** 2 + (3 if line else error * error / 2)
            if cost < ways[k][0]:
                ways[k] = cost, (i, handles, line)
    pieces, k = [], n
    while k:
        pieces.insert(0, ways[k][1])
        k = pieces[0][0]
    out = []
    for (_, before, straight), (i, after, line) in zip(pieces[-1:] + pieces, pieces):
        kind = "FREE" if straight or line or fit.corner(i) else "ALIGNED"
        out.append((i, fit.point(i, before[1], after[0]), ("VECTOR" if straight else kind, "VECTOR" if line else kind)))
    cos = [p[1][0] for p in out]
    for k, (i, (co, left, right, radius), kinds) in enumerate(out):
        a, b = cos[k - 1], cos[(k + 1) % len(out)]
        if "VECTOR" in kinds:
            out[k] = i, (co, _between(co, a, 1 / 3) if kinds[0] == "VECTOR" else left,
                         _between(co, b, 1 / 3) if kinds[1] == "VECTOR" else right, radius), kinds
    for k, (i, (co, _, _, radius), kinds) in enumerate(out):
        before, after = out[k - 1], out[(k + 1) % len(out)]
        auto = (co, *auto_handles(before[1][0], co, after[1][0]), radius)
        if kinds == ("ALIGNED", "ALIGNED") and fit.error(before[0], i, before[1], auto) <= 1 and \
                fit.error(i, after[0], auto, after[1]) <= 1:
            out[k] = i, auto, ("AUTO", "AUTO")
    return out


def _joined(points, keep=()):
    """The cross-sections without those on a straight between two others at most 1024 apart in plan view. keep: places
    (x, y) of some that stay."""
    keep = {tuple(p[:2]) for p in keep}

    def straight(i, k):
        a, b = points[i], points[k % len(points)]
        d = [q - p for p, q in zip(a, b)]
        d2 = d[0] ** 2 + d[1] ** 2
        if not 0 < d2 <= road.MAX_SPACING ** 2:
            return False
        for p in points[i + 1:k]:
            if p[:2] in keep:
                return False
            t = ((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1]) / d2
            if not 0 < t < 1 or any(abs(v + t * w - q) > 1 for v, w, q in zip(a, d, p)):
                return False
        return True
    out, i = [], 0
    while i < len(points):
        out.append(points[i])
        k = i + 1
        while k < len(points) and straight(i, k + 1):
            k += 1
        i = k
    return out


def road_from_curve(samples, props, errors, old=None, pair=False, keep=()):
    """"strasse" (without "teile") from samples = [(object name, closed, [(co, radius)])], one for every line of every
    road in the scene, and props as from road_props (with the same pair). old: "strasse" so far; what the props say no different about
    stays as it is there. keep: places where a
    cross-section stays. Problems go into errors, the result is of use only without any."""
    out = {k: v for k, v in (old or {}).items() if k != "teile"}
    if len(samples) != 1:
        errors.append(T("Die Szene hat %d Straßen (%s), eine neue Strecke hat genau eine Linie. Die anderen löschen.")
                      % (len(samples), ", ".join(n for n, _, _ in samples)) if samples else
                      T("Die Straße hat keine Punkte mehr. Rückgängig machen oder die Strecke neu importieren."))
        return out
    name, closed, line = samples[0]
    if not closed:
        errors.append(T("%s: Die Linie ist nicht geschlossen. Im Bearbeitungsmodus alle Punkte auswählen und "
                        "Alt+C drücken (Kurve > Zyklisch umschalten).") % name)
    points, thin = [], []
    for co, radius in line:
        x, y, z = _place(co, name, errors)
        if not math.isfinite(radius) or radius <= 0:
            thin.append((x, y))
            radius = 0
        if not points or points[-1][:2] != (x, y):
            points.append((x, y, z, int(round(props["breite"] * radius))))
    if len(points) > 1 and points[-1][:2] == points[0][:2]:
        points.pop()
    if thin:
        errors.append(T("%s: Der Radius ist bei (%d, %d) nicht größer als 0, die Straße hätte dort keine Breite. Den "
                        "Punkt auswählen und den Radius größer machen (Alt+S; 1 = eingestellte Breite).")
                                % (name, *thin[0]))
    out["punkte"] = [dict(zip(("x", "y", "z", "breite"), p)) for p in _joined(points, keep)]
    was = road_props(old, pair) if old else {}

    def put(key, value, *names):
        if not old or any(was[n] != props[n] for n in names):
            out[key] = value
            if value is None:
                del out[key]
    put("wand", {k: props[k] for k in ("hoehe", "links", "rechts")}, "hoehe", "links", "rechts")
    put("material", props["material"], "material")
    put("zielzeit", props["zielzeit"], "zielzeit")
    put("hintergrund", props["hintergrund"], "hintergrund")
    looks = (old or {}).get("aussehen", {})
    put("aussehen", {part: looks[part] if part in looks and was[part] == props[part] else list(props[part])
                     for part in ROAD_PARTS}, *ROAD_PARTS)
    return out


def keep_road(j, new_punkte, known=None):
    """True when the curve still says what is in track.json j, whose points then stay number for number. known: the
    curve's mm_road_points: curve_marks and "kurve", what it gave untouched, which differs from the file where _joined
    leaves points out."""
    punkte = j["strasse"]["punkte"]
    return new_punkte == punkte or bool(known) and new_punkte == known["kurve"] and punkte == known["punkte"]


def error_place(messages, punkte):
    """Where the first message of road.read that names a point is (to_view), or None."""
    for m in messages:
        got = re.search(r"\bPunkt (\d+) bei \(", m)
        if got and 1 <= int(got[1]) <= len(punkte):
            p = punkte[int(got[1]) - 1]
            return to_view((p["x"], p["y"], p["z"]))
    return None
