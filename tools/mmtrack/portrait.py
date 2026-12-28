"""The picture of a new track for the track selection: drawn from the road, or an own PNG.

Drawn: the whole track on dark ground, seen from above at a slant, turned so that it fills the picture best.
All in whole pixels of a larger picture, from the back to the front, then made smaller."""
import functools
import math
import os
import struct

from . import curve, images, mdec, png, visual
from .sprache import T

SIZE = mdec.SIZE
BLUE = (0, 128, 232)            # of the menu, where the pictures of the game end in too
GROUND = (20, 38, 62)         # dark, so that every road stands out
GREY = (128, 128, 128)          # for textures of the game
FINE = 4                        # drawn this much larger
MARGIN = 9                      # of the drawn track to the edge, in pixels of the picture
SLANT = math.radians(58)        # above the ground
WALLS = .5                      # of their height, or they hide the road
TURNS = range(0, 180, 15)
LIGHT = .62, .8, 1              # of a wall seen from the side and from the front, and of its top
LINE = 400                      # length of the starting line
MOST = 2048 * 2048              # pixels of an own picture; more takes too much memory


class PortraitError(Exception):
    pass


def _colour(style, mean):
    if style.startswith(images.STYLE):
        return mean.get(style[len(images.STYLE):], GREY)
    return visual.parse_color(style) or GREY


def _dim(colour, light):
    return tuple(round(c * light) for c in colour)


def _faces(road, looks, mean):
    """[(corners in the view of curve.to_view, colour, how much nearer)]"""
    floor, wall = ([_colour(s, mean) for s in looks[part]] for part in ("boden", "wand"))
    out = [([curve.to_view(p) for p in ring], floor[i % len(floor)], 0) for i, ring in road.floors()]
    for i, _, ring, low, high in road.walls():
        colour = wall[i % len(wall)]
        high = low - (low - high) * WALLS
        base, top = ([curve.to_view((x, y, z)) for x, y in ring] for z in (low, high))
        out.append((top, _dim(colour, LIGHT[2]), 0))
        for a, b, c, d in zip(base, base[1:] + base[:1], top[1:] + top[:1], top):
            far = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
            front = abs(b[0] - a[0]) / far
            out.append(([a, b, c, d], _dim(colour, LIGHT[0] + (LIGHT[1] - LIGHT[0]) * front), 0))
    (x, y, z), (ux, uy), half = map(float, road.at(0)), road.way(0), road.width(0) / 2
    n = math.hypot(ux, uy)
    ux, uy, long = ux / n, uy / n, LINE / 2
    out.append(([curve.to_view((x + ux * a - uy * b, y + uy * a + ux * b, z)) for a, b in (
        (-long, -half), (long, -half), (long, half), (-long, half))], (255, 255, 255), 1))
    return out


def _seen(p, turn):
    """(right, up, away) of a place"""
    c, s = math.cos(turn), math.sin(turn)
    x, y = p[0] * c - p[1] * s, p[0] * s + p[1] * c
    return x, y * math.sin(SLANT) + p[2] * math.cos(SLANT), y * math.cos(SLANT) - p[2] * math.sin(SLANT)


def _placed(faces, turn):
    """(scale, middle) with which everything fits into the picture"""
    spots = [_seen(p, turn) for corners, _, _ in faces for p in corners]
    (x0, x1), (y0, y1) = ((min(c), max(c)) for c in list(zip(*spots))[:2])
    w, h = (n - 2 * MARGIN for n in SIZE)
    return min(w / max(x1 - x0, 1e-6), h / max(y1 - y0, 1e-6)), (x0 + x1) / 2, (y0 + y1) / 2


def _fill(rows, corners, colour):
    """A convex polygon; what is thinner than a pixel gets one."""
    ys = [y for _, y in corners]
    for y in range(max(0, math.floor(min(ys))), min(len(rows), math.floor(max(ys)) + 1)):
        xs = []
        for (xa, ya), (xb, yb) in zip(corners, corners[1:] + corners[:1]):
            low, high = max(min(ya, yb), y), min(max(ya, yb), y + 1)
            if low <= high:
                xs += [xa + (xb - xa) * (v - ya) / (yb - ya) for v in (low, high)] if ya != yb else [xa, xb]
        if xs:
            a, b = max(0, math.floor(min(xs))), min(len(rows[y]), math.floor(max(xs)) + 1)
            rows[y][a:b] = [colour] * max(0, b - a)


def _smaller(rows, x0, y0, w, h):
    """The part of rows (r, g, b, a) or (r, g, b) in the size of the picture, on the blue of the menu."""
    out = []
    for y in range(SIZE[1]):
        ya = y0 + y * h // SIZE[1]
        yb = max(ya + 1, y0 + (y + 1) * h // SIZE[1])
        line = []
        for x in range(SIZE[0]):
            xa = x0 + x * w // SIZE[0]
            xb = max(xa + 1, x0 + (x + 1) * w // SIZE[0])
            part = [p for row in rows[ya:yb] for p in row[xa:xb]]
            r, g, b, a = (sum(c) for c in zip(*(
                (p[0] * p[3], p[1] * p[3], p[2] * p[3], p[3]) if len(p) == 4 else (*(255 * c for c in p), 255)
                for p in part)))
            whole = 255 * len(part)
            line.append(tuple(round((c + (whole - a) * back) / whole) for c, back in zip((r, g, b), BLUE)))
        out.append(line)
    return out


def draw(road, looks, mean):
    """looks: {"boden", "wand": styles that the pieces take in turn}; mean: {name of an own picture: its colour}"""
    faces = _faces(road, looks, mean)
    turn = max((math.radians(t) for t in TURNS), key=lambda t: _placed(faces, t)[0])
    scale, x0, y0 = _placed(faces, turn)
    w, h = SIZE[0] * FINE, SIZE[1] * FINE
    seen = []
    for corners, colour, nearer in faces:
        spots = [_seen(p, turn) for p in corners]
        seen.append((nearer - sum(p[2] for p in spots) / len(spots), colour,
                     [(w / 2 + (p[0] - x0) * scale * FINE, h / 2 - (p[1] - y0) * scale * FINE) for p in spots]))
    rows = [[GROUND] * w for _ in range(h)]
    for _, colour, corners in sorted(seen, key=lambda f: f[0]):
        _fill(rows, corners, colour)
    return _smaller(rows, 0, 0, w, h)


def mean(path):
    """The mean colour of a picture that lies on the road, GREY where there is none."""
    try:
        return _mean(path, os.stat(path).st_mtime_ns)
    except (OSError, ValueError, png.PngError):
        return GREY


@functools.lru_cache(64)
def _mean(path, _):
    w, h, rows = png.read(path)
    seen = [p for row in images.shrink(w, h, rows)[2] for p in row if p[3] >= 128]
    return tuple(sum(p[k] for p in seen) // len(seen) for k in range(3)) if seen else GREY


def own(path):
    """An own PNG: its middle in the shape of the picture."""
    name = os.path.basename(path)
    try:
        with open(path, "rb") as fh:
            head = fh.read(24)
        if head[:8] == png.SIG and len(head) == 24:
            w, h = struct.unpack(">II", head[16:])
            if w * h > MOST:
                raise PortraitError(T("menue: %s ist mit %d × %d zu groß; höchstens so viele Bildpunkte wie 2048 × "
                                      "2048.")
                                    % (name, w, h))
        w, h, rows = png.read(path)
    except (OSError, ValueError, png.PngError) as e:
        raise PortraitError(T("menue: %s nicht lesbar (%s).") % (name, e))
    cw, ch = min(w, 2 * h), min(h, max(1, w // 2))
    return _smaller(rows, (w - cw) // 2, (h - ch) // 2, cw, ch)


def soften(rows):
    """The picture with a soft edge into the blue of the menu, like those of the game."""
    def mask(n, edge):
        return [(math.erf((i + .5 - edge) / 5.6) - math.erf((i + .5 - n + edge) / 5.6)) / 2 for i in range(n)]
    across, down = mask(SIZE[0], 7), mask(SIZE[1], 6)
    return [[tuple(round(b + (c - b) * a * d) for c, b in zip(p, BLUE)) for p, a in zip(row, across)]
            for row, d in zip(rows, down)]
