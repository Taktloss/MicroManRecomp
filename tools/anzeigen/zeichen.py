"""The displays of a race drawn anew. All lengths are pixels of the original, so that every sign keeps its place."""
from collections import namedtuple

from . import umriss

# x, y, w, h: where the original lies (osd.LEFT). cluts: the palettes it is drawn with, first halfword and row.
# paint: rows of (level, visible), both 0..1, from the scale. light: drawn half transparent, the level is how bright.
Field = namedtuple("Field", "name x y w h cluts light paint")
SCALE = 8


def text(signs, size, slant=0.0, weight="Black"):
    """Polygons of [(characters, x)]... on a line. size: em across, em up, y of the base line."""
    sx, sy, base = size
    return [p for z, x in signs for p in umriss.glyph(z, x, base, sx, sy, slant, weight)]


def _light(w, h, polygons, holes=()):
    def paint(scale):
        out = umriss.fill(polygons, w, h, scale)
        if holes:
            out = [[a * (1 - b) for a, b in zip(r, q)] for r, q in zip(out, umriss.fill(holes, w, h, scale))]
        return [[(v, v > 0.004) for v in r] for r in out]
    return paint


def _name(w, h, polygons, rim=1.35):
    """White on a black rim."""
    def paint(scale):
        black = umriss.fill(umriss.wider(polygons, rim), w, h, scale)
        return [[(v, b >= 0.5 or v > 0.5) for v, b in zip(r, q)]
                for r, q in zip(umriss.fill(polygons, w, h, scale), black)]
    return paint


NAME = (896, 6)
NAMES = {
    "Waldo": (128, 106, (9.6, 27.7, 38.5, 44.2, 55.2)),
    "V4": (256, 108, (26.5, 38.8)),
}


def _names():
    for name, (x, y, places) in NAMES.items():
        yield Field(name, x, y, 80, 10, (NAME,), False,
                    _name(80, 10, text(zip(name, places), (17.6, 9.4, 7.85), 0.4)))


def _large():
    """The number of the lap. Two share a place: which one shows is up to the palette."""
    for z, x, y, w, h, clut, at, sx in (("1", 336, 88, 44, 40, (896, 10), -2.9, 75.8), ("2", 336, 88, 44, 40, (896, 11), -1.7, 77.6),
                                        ("3", 64, 29, 48, 39, (896, 10), -2.3, 79.7)):
        yield Field("large " + z, x, y, w, h, (clut,), True, _light(w, h, text([(z, at)], (sx, 52.6, h - 0.9))))


SMALL = (                       # every character from where to where: they touch in the original as well
    (194, (("A", 0.5, 10.9), ("B", 12.0, 20.4), ("C", 21.0, 30.0), ("D", 31.0, 41.0), ("E", 41.9, 49.4), ("I", 49.9, 52.9), ("!", 53.2, 56.0))),
    (201, (("F", 0.0, 7.1), ("G", 8.1, 18.6), ("H", 19.1, 27.9), ("J", 28.5, 33.6), ("K", 34.1, 43.0), ("L", 44.1, 50.9))),
    (208, (("M", 0.1, 13.9), ("N", 14.1, 24.3), ("O", 25.1, 35.5), ("P", 36.0, 44.4), ("Q", 45.1, 56.0))),
    (215, (("R", 0.0, 9.0), ("S", 9.1, 16.8), ("T", 17.1, 25.9), ("U", 26.0, 36.0), ("V", 36.2, 46.3), ("Z", 46.8, 55.6))),
    (222, (("W", 0.2, 15.5), ("X", 16.0, 27.0), ("Y", 27.2, 38.0), ("1", 40.0, 45.9), ("?", 48.1, 55.1))),
    (229, (("2", 0.9, 8.8), ("3", 11.2, 19.2), ("4", 20.0, 29.3), ("5", 30.9, 39.0), ("6", 41.0, 49.4))),
    (236, (("7", 0.9, 9.1), ("8", 10.9, 19.6), ("9", 21.1, 29.4), ("0", 29.9, 38.8), ("/", 40.4, 44.8), ("-", 47.5, 52.6))),
)


def _box(a, b, c, d):
    return [(a, b), (c, b), (c, d), (a, d)]


MARKS = {201: [_box(51, 0.1, 52.8, 2), _box(54.1, 0.1, 55.9, 2)],                       # "
         229: [_box(50, 1.15, 52, 2.45), _box(50, 4.55, 56, 5.85)]}                     # : and . side by side


def _small():
    for y, signs in SMALL:
        polygons = [p for z, a, b in signs for p in umriss.between(z, a, b, 8.6, 5.9)] + MARKS.get(y, [])
        yield Field("letters %d" % y, 256, y, 56, 7, ((896, 9),), True, _light(56, 7, polygons))


def _energy():
    line = [(0, 0), (9.5, 0), (5.9, 10), (35, 10), (35, 16), (3.4, 16), (2.8, 14.4), (4.3, 10), (7.2, 2), (3, 2), (3, 1), (0, 1)]
    yield Field("energy", 336, 233, 36, 16, ((896, 12),), True,
                _light(36, 16, [line], [umriss.circle(x, 13, 2.5, 2.0) for x in (9.5, 16.5, 23.5, 30.5)]))
    plate = [(3.2, 0), (14.2, 0), (10.9, 9), (-0.2, 9)]
    for i, (z, x, sx, sy, slant) in enumerate((("4", 2.7, 11.9, 9.9, 0.2), ("3", 2.5, 10.9, 9.8, 0.26),
                                               ("2", 2.7, 11.6, 9.8, 0.2), ("1", 3.1, 9.0, 10.2, 0.2))):
        yield Field("plate " + z, 112, 84 + 9 * i, 16, 9, ((896, 12),), True,
                    _light(16, 9, [plate], text([(z, x)], (sx, sy, 8.0), slant)))


def fields():
    for part in (_names, _large, _small, _energy):
        yield from part()
