"""What decor does to the picture of a race: whether it hides the figures, stands in their way, or is never seen.

The camera (base.CAMERA) keeps its place beside every figure and looks the same way all the time, on a new track towards
+x and -y. So all that lies on a line in this one direction covers each other: slid along it to z = 0, faces and figures
are compared in the plane. On a circuit of the game every place has one of several cameras (bahn.cameras)."""
import math

from . import bahn, base
from .sprache import T

STEP = 200                  # of the places on the road where a figure is thought to stand
HEAD = 100                  # over the road: the place of it that is looked at
FAR = 4000                  # what is further from the road is in no picture
UP = math.tan(math.radians(28.07 / 2))
ACROSS = UP * 4 / 3
LONG = 700                  # of the road hidden in one go: a hint
CLEAR = 700                 # over the road: a figure goes through below, as in schmuck.FREE
BUCKET = 512
HIDES = T("%s verdeckt die Figuren auf %d Länge der Straße. Niedriger machen oder auf die andere Seite stellen.")
UNSEEN = T("%s ist im Spiel nie zu sehen. Näher an die Straße rücken.")
THROUGH = T("%s ragt in die Fahrbahn. Man fährt hindurch; fest sind nur Hindernisse.")


class _View:
    """One camera and the places of the road that it shows."""

    def __init__(self, camera):
        far, self.high, (u, v) = bahn.view(camera)
        size = math.hypot(far, self.high)
        c, s = far / size, self.high / size
        self.side, self.across = (far * u, far * v), (-v, u)
        self.ahead, self.up = (c * u, c * v, s), (s * u, s * v, -c)
        self.places, self.slid = [], {}

    def add(self, p, place, middle):
        if middle:
            self.places.append(p)
        a, b = self._slide(p)
        self.slid.setdefault((a // BUCKET, b // BUCKET), []).append((a, b, p[2], place))

    def _slide(self, p):
        t = p[2] / self.high
        return p[0] - self.side[0] * t, p[1] - self.side[1] * t

    def hidden(self, faces, out):
        """Adds {place: {(x, y) of a figure there that is hidden}} to out."""
        for f in faces:
            ring = [(*self._slide(v), v[2]) for v in f["v"]]
            for a, b, c in [ring[:3]] + ([[ring[0], *ring[2:]]] if len(ring) == 4 else []):
                area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
                if abs(area) < 1:
                    continue
                x, y = (sorted(p[k] for p in (a, b, c)) for k in (0, 1))
                for i in range(int(x[0] // BUCKET), int(x[2] // BUCKET) + 1):
                    for j in range(int(y[0] // BUCKET), int(y[2] // BUCKET) + 1):
                        for px, py, pz, place in self.slid.get((i, j), ()):
                            v = ((px - a[0]) * (c[1] - a[1]) - (py - a[1]) * (c[0] - a[0])) / area
                            w = ((b[0] - a[0]) * (py - a[1]) - (b[1] - a[1]) * (px - a[0])) / area
                            if v >= 0 and w >= 0 and v + w <= 1 and \
                                    0 < pz - (a[2] + v * (b[2] - a[2]) + w * (c[2] - a[2])) < self.high:
                                out.setdefault(place, set()).add((px, py))

    def sees(self, corners, box):
        """Whether one of the corners is in the picture of a figure at a place in the box."""
        for px, py, pz in self.places:
            if not (box[0] <= px <= box[1] and box[2] <= py <= box[3]):
                continue
            ex, ey, ez = px - self.side[0], py - self.side[1], pz - self.high
            for x, y, z in corners:
                x, y, z = x - ex, y - ey, z - ez
                deep = x * self.ahead[0] + y * self.ahead[1] + z * self.ahead[2]
                if abs(x * self.across[0] + y * self.across[1]) <= deep * ACROSS and \
                        abs(x * self.up[0] + y * self.up[1] + z * self.up[2]) <= deep * UP:
                    return True
        return False


class Look:
    """at: a function (x, y, z) -> camera, where not every place has the same."""

    def __init__(self, road, camera=base.CAMERA, at=None):
        self.road, count = road, max(1, math.ceil(road.length / STEP))
        self.step = float(road.length) / count
        self.places, self.near, self.views = [], set(), {}
        for i in range(count):
            s = road.length * i / count
            (x, y, z), (u, v) = road.at(s), road.way(s)
            size, wide = math.hypot(u, v) or 1, road.width(s) / 4
            own = camera if at is None else at(x, y, z)
            view = self.views.get(own) or self.views.setdefault(own, _View(own))
            for k in (0, 1, -1):
                p = x - k * wide * v / size, y + k * wide * u / size, z - HEAD
                if not k:
                    self.places.append(p)
                view.add(p, i, not k)
            self.near.add((x // FAR, y // FAR))

    def _box(self, faces):
        """Of the places that a part could show up at, None where there are none."""
        x, y = zip(*(v[:2] for f in faces for v in f["v"]))
        box = min(x) - FAR, max(x) + FAR, min(y) - FAR, max(y) + FAR
        if not any((a, b) in self.near for a in range(int(box[0] // FAR), int(box[1] // FAR) + 1)
                   for b in range(int(box[2] // FAR), int(box[3] // FAR) + 1)):
            return None
        return box if any(box[0] <= p[0] <= box[1] and box[2] <= p[1] <= box[3] for p in self.places) else None

    def hides(self, faces):
        """[(begin, end)] along the road where the figures are hidden, the longest first; end may be beyond the finish."""
        hidden = {}
        for view in self.views.values():
            view.hidden(faces, hidden)
        n, at = len(self.places), sorted(i for i, spots in hidden.items() if len(spots) > 1)
        runs = []
        for i in at:
            if runs and runs[-1][1] == i - 1:
                runs[-1][1] = i
            else:
                runs.append([i, i])
        if len(runs) > 1 and runs[0][0] == 0 and runs[-1][1] == n - 1:
            runs[0] = [runs.pop()[0], runs[0][1] + n]
        return sorted((((a - .5) * self.step, (b + .5) * self.step) for a, b in runs), key=lambda r: r[0] - r[1])

    def seen(self, faces):
        """Whether a corner is in the picture of a figure somewhere on the road."""
        corners, box = {tuple(v) for f in faces for v in f["v"]}, self._box(faces)
        return box is not None and any(view.sees(corners, box) for view in self.views.values())

    def in_the_way(self, faces):
        """Whether a face stands on the road or hangs over it so low that a figure goes through."""
        if self._box(faces) is None:
            return False
        tried = set()
        for f in faces:
            for a, b in zip(f["v"], f["v"][1:] + f["v"][:1]):
                n = max(1, math.ceil(math.dist(a, b) / STEP))
                for k in range(n):
                    x, y, z = (p + (q - p) * k // n for p, q in zip(a, b))
                    if (x, y, z) not in tried:
                        tried.add((x, y, z))
                        floor = self.road.height(x, y, z)
                        if floor is not None and 0 < floor - z < CLEAR:
                            return True
        return False

    def hints(self, title, art, faces):
        """What to say about a part."""
        out = []
        if not faces:
            return out
        if not self.seen(faces):
            return [UNSEEN % title]
        if art != "boden":
            longest = next(iter(self.hides(faces)), (0, 0))
            if longest[1] - longest[0] >= LONG:
                out.append(HIDES % (title, round((longest[1] - longest[0]) / 100) * 100))
        if self.in_the_way(faces):
            out.append(THROUGH % title)
        return out
