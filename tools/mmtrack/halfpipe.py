"""The half pipe: a stretch of a new road whose sides go up. In track.json a part "form" of an entry of "belag",
"halfpipe:<degrees>:<height>", counts like the surfaces from there to the next change; "strecke" is flat.

The level floor stays under it, for laps and computer drivers, who keep to the level middle. On top lie three
faces a side, each steeper than the one before. Trial and numbers: NOTES.md, "Halfpipe"."""
import math

from .drive import _pieces
from .sections import _normal
from .sprache import T

NAME = "halfpipe"
ANGLE, HEIGHT = (20, 55), (100, 600)    # what may be asked for; the game takes floors up to 60 degrees
FLAT = 250                              # half of the level middle, less only on roads under 1000
FACES = 3                               # of a side
ALONG = .45                             # so steep at most the sides begin and end
STEEPEST = .53                          # height of the unit normal of a face at least: 58 degrees
RAIL, SEEN = 150, 40                    # so far the bodies of the walls and the drawn ones stand over the sides
BEFORE, AFTER = 900, 700               # of the start line the road stays level
LEAST = 40                              # lower sides are none
LIGHT = -.7, .7                         # where the light on the sides comes from

WRONG = T("strasse: belag: Eintrag %d: form muss strecke oder halfpipe:Winkel:Höhe sein, Winkel %d bis %d, Höhe %d bis %d (%r).")
NARROW = T("%s: Für so hohe Seiten ist die Straße zu schmal, sie werden %d statt %d hoch. Nötig ist die Breite %d.")


def read(style):
    """(degrees, height) of a style, None where it is none."""
    parts = style.split(":") if isinstance(style, str) else []
    if len(parts) != 3 or parts[0] != NAME or not all(p.isascii() and p.isdigit() and len(p) < 5 for p in parts[1:]):
        return None
    angle, height = map(int, parts[1:])
    return (angle, height) if ANGLE[0] <= angle <= ANGLE[1] and HEIGHT[0] <= height <= HEIGHT[1] else None


def _tan(degrees):
    """Up to 60. math.tan may differ from computer to computer, and the bytes must not (road.py)."""
    x = degrees * 3.141592653589793 / 180
    sine, cosine, part = 0.0, 0.0, 1.0
    for k in range(20):
        if k % 2:
            sine += part if k % 4 == 1 else -part
        else:
            cosine += part if k % 4 == 0 else -part
        part = part * x / (k + 1)
    return sine / cosine


def _steps(angle):
    """How high the outer edges of the faces are, from the middle out, when a side is 1 wide."""
    out, high = [], 0
    for k in range(1, FACES + 1):
        high += _tan(angle * k / FACES) / FACES
        out.append(high)
    return out


class Banks:
    """The sides of a road. lines: across it from left to right, every one [(x, y, z)] at the points; pieces: those that
    are not level; heights: of the sides at the points; narrow: [(point, height, wanted, width that it takes)]."""

    def __init__(self, road, forms):
        n = len(road.points)
        level = self._level(road)
        wide, self.heights, self.narrow, shapes = [0] * n, [0] * n, [], [None] * n
        for i in range(n):
            near = [forms[k] for k in (i - 1, i)]
            if None in near or level & {(i - 1) % n, i}:
                continue
            angle, height = min(near, key=lambda f: f[1])
            steps, room = _steps(angle), self._room(road, i)
            wide[i], shapes[i] = min(height / steps[-1], room), steps
            self.heights[i] = wide[i] * steps[-1]
            if self.heights[i] < height - 5:
                self.narrow.append((i, round(self.heights[i]), height, math.ceil(2 * (height / steps[-1] + FLAT) / 10) * 10))
        self._soften(road)
        for i in range(n):                              # where they begin they are as wide as next to it
            if shapes[i] is None:
                k = max(((i - 1) % n, (i + 1) % n), key=lambda k: wide[k] if shapes[k] else 0)
                wide[i] = min(wide[k], self._room(road, i))
        self._wide, self._shapes = wide, [s or _steps(ANGLE[0]) for s in shapes]
        while True:                                     # on a slope or in a bend they may come out too steep
            self._draw(road)
            steep = {k % n for i, _, ring in self.faces() for k in (i, i + 1) if self._steep(ring)}
            if not any(self.heights[i] for i in steep):
                break
            for i in steep:
                self.heights[i] = self.heights[i] * .85 if self.heights[i] > LEAST else 0
            self._draw(road)

    @staticmethod
    def _room(road, i):
        half = road.points[i][3] / 2
        return half - min(FLAT, half / 2)

    @staticmethod
    def _level(road):
        """Pieces without sides: at the start and where the road crosses itself."""
        out = {i for c in road.crossings for i in (*c.upper, *c.lower)}
        s = -BEFORE
        while s < AFTER:
            out.add(road._locate(s)[0])
            s += 50
        return out

    def _soften(self, road):
        n, far = len(road.points), [(b - a) / 256 for a, b in zip(road._sums, road._sums[1:])]
        for i in range(2 * n):
            i %= n
            self.heights[i] = min(self.heights[i], self.heights[i - 1] + ALONG * far[i - 1])
        for i in reversed(range(2 * n)):
            i %= n
            self.heights[i] = min(self.heights[i], self.heights[(i + 1) % n] + ALONG * far[i])
        self.heights = [h if h >= LEAST else 0 for h in self.heights]

    def _draw(self, road):
        n = len(road.points)
        self.pieces = {i for i in range(n) if self.heights[i] or self.heights[(i + 1) % n]}
        def line(side, k, beyond=None):
            """The outer edge of face k of a side, 0 the foot; beyond: that of the drawn road behind it."""
            ups = [0 if not k else h * s[k - 1] / s[-1] for h, s in zip(self.heights, self._shapes)]
            edge = beyond or road._edge(side, [-w * (FACES - k) / FACES for w in self._wide])
            return [(x, y, z - round(up)) for (x, y, z), up in zip(edge, ups)]
        order = range(FACES, -1, -1)
        self.lines = ([line("links", FACES, road.floor_left)] + [line("links", k) for k in order]
                      + [line("rechts", k) for k in reversed(order)] + [line("rechts", FACES, road.floor_right)])

    @staticmethod
    def _steep(ring):
        x, y, z = _normal(*ring[:3])
        return z * z < STEEPEST ** 2 * (x * x + y * y + z * z)

    def ring(self, i, k):
        """The piece i between the lines k and k + 1, as the rings of road.floors."""
        a, b, j = self.lines[k], self.lines[k + 1], (i + 1) % len(self.heights)
        return [a[i], a[j], b[j], b[i]]

    def along(self, i, tile):
        """How many tiles the piece takes along the road, the same for all its bands."""
        j = (i + 1) % len(self.heights)
        most = max(sum((q - p) ** 2 for p, q in zip(line[i], line[j])) for line in self.lines)
        return max(1, -(-math.isqrt(most) // tile))

    def across(self, k, tile):
        """And the band from line k on across, the same for all pieces."""
        most = max(sum((q - p) ** 2 for p, q in zip(*ends)) for ends in zip(self.lines[k], self.lines[k + 1]))
        return max(1, -(-math.isqrt(most) // tile))

    def faces(self):
        """[(piece, line, ring)] of the sides that carry, cut like the floors. What is level is left out."""
        out, n = [], len(self.heights)
        for i in sorted(self.pieces):
            for k in (*range(1, FACES + 1), *range(FACES + 2, 2 * FACES + 2)):
                foot = self.lines[FACES + 1][i][2], self.lines[FACES + 1][(i + 1) % n][2]
                for ring in _pieces(self.ring(i, k))[0]:
                    ends = self.ring(i, k)
                    if any(p[2] != foot[ends.index(p) in (1, 2)] for p in ring):
                        out.append((i, k, ring))
        return out


def light(ring):
    """How bright a face of the road is, 1 when level."""
    x, y, z = _normal(*ring[:3])
    size = math.sqrt(x * x + y * y + z * z) or 1
    way = -1 if z > 0 else 1
    return 1 + .4 * way * (x * LIGHT[0] + y * LIGHT[1]) / size
