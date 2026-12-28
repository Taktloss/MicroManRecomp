"""Fills outlines: closed polygons to a coverage of 0..1 for every pixel. Inside is where the winding number is not 0."""
import json
import math
import os

_FONT = None


def font():
    """{weight: {character: [contour]}}, 1000 units to the em, contour = [[x, y, on the curve]], TrueType's curves."""
    global _FONT
    if _FONT is None:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "schrift.json"), encoding="utf-8") as fh:
            _FONT = json.load(fh)
    return _FONT


def flat(contour, steps=8):
    """The contour as a polygon."""
    points = []
    for i, (x, y, on) in enumerate(contour):                                # between two off the curve one is on it
        px, py, before = contour[i - 1]
        if not on and not before:
            points.append(((px + x) / 2, (py + y) / 2, 1))
        points.append((x, y, on))
    out = []
    for i, (x, y, on) in enumerate(points):
        if on:
            out.append((x, y))
            continue
        (ax, ay, _), (bx, by, _) = points[i - 1], points[(i + 1) % len(points)]
        for s in range(1, steps):
            t = s / steps
            out.append(((1 - t) ** 2 * ax + 2 * t * (1 - t) * x + t * t * bx,
                        (1 - t) ** 2 * ay + 2 * t * (1 - t) * y + t * t * by))
    return out


def glyph(z, x, y, sx, sy, slant=0.0, weight="Black"):
    """Polygons of a character: its origin at (x, y), y downwards, em sizes sx and sy, slant = to the right per height."""
    return [[(x + px * sx / 1000 + slant * py * sy / 1000, y - py * sy / 1000) for px, py in flat(c)]
            for c in font()[weight][z]]


def between(z, left, right, sy, y, weight="Black"):
    """The character upright, its ink from left to right."""
    xs = [px for c in font()[weight][z] for px, _ in flat(c)]
    sx = (right - left) / (max(xs) - min(xs)) * 1000
    return glyph(z, left - min(xs) * sx / 1000, y, sx, sy, 0.0, weight)


def circle(x, y, rx, ry=None, n=48):
    ry = rx if ry is None else ry
    return [(x + rx * math.cos(2 * math.pi * i / n), y + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]


def wider(polygons, r):
    """Polygons whose union is what lies within r of these, inside or not."""
    out = [_turned(p) for p in polygons if _area(p) * _area(max(polygons, key=lambda q: abs(_area(q)))) > 0]
    for p in polygons:
        for (ax, ay), (bx, by) in zip(p, p[1:] + p[:1]):
            d = math.hypot(bx - ax, by - ay)
            if d > 1e-9:
                nx, ny = (by - ay) / d * r, (ax - bx) / d * r
                out.append(_turned([(ax + nx, ay + ny), (bx + nx, by + ny), (bx - nx, by - ny), (ax - nx, ay - ny)]))
                out.append(_turned(circle(ax, ay, r, n=16)))
    return out


def _area(p):
    return sum(ax * by - bx * ay for (ax, ay), (bx, by) in zip(p, p[1:] + p[:1]))


def _turned(p):
    return p if _area(p) >= 0 else p[::-1]


def fill(polygons, w, h, scale=1, sub=4):
    """Rows of coverages, w * scale by h * scale. The polygons are in units of w by h. Across it is exact, downwards it
    takes sub samples to a pixel."""
    W, H = w * scale, h * scale
    lines = [[] for _ in range(H * sub)]
    f = scale * sub
    for p in polygons:
        for (ax, ay), (bx, by) in zip(p, p[1:] + p[:1]):
            if ay == by:
                continue
            way = 1 if by > ay else -1
            if way < 0:
                ax, ay, bx, by = bx, by, ax, ay
            first, last = max(0, math.ceil(ay * f - 0.5)), min(H * sub, math.ceil(by * f - 0.5))
            k = (bx - ax) / (by - ay)
            for i in range(first, last):
                lines[i].append(((ax + ((i + 0.5) / f - ay) * k) * scale, way))
    out = []
    for y in range(H):
        row, full = [0.0] * (W + 1), [0.0] * (W + 1)                        # full: differences, for whole pixels
        for line in lines[y * sub:(y + 1) * sub]:
            line.sort()
            winding = 0
            for x, way in line:
                if not winding:
                    start = x
                winding += way
                if not winding:
                    a, b = min(max(start, 0.0), W), min(max(x, 0.0), W)
                    i, j = int(a), int(b)
                    if i == j:
                        row[i] += b - a
                    else:
                        row[i] += i + 1 - a
                        row[j] += b - j
                        full[i + 1] += 1
                        full[j] -= 1
        run = 0.0
        for x in range(W):
            run += full[x]
            row[x] = min(1.0, (row[x] + run) / sub)
        out.append(row[:W])
    return out
