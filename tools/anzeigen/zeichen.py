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


def _box(a, b, c, d):
    return [(a, b), (c, b), (c, d), (a, d)]


def _light(w, h, polygons, holes=(), ground=()):
    """ground: where the original is black and yet drawn, so that it darkens in the game's average mode."""
    def paint(scale):
        out = umriss.fill(polygons, w, h, scale)
        if holes:
            out = [[a * (1 - b) for a, b in zip(r, q)] for r, q in zip(out, umriss.fill(holes, w, h, scale))]
        below = umriss.fill(ground, w, h, scale) if ground else [[0] * (w * scale)] * (h * scale)
        return [[(v, v > 0.004 or g >= 0.5) for v, g in zip(r, q)] for r, q in zip(out, below)]
    return paint


def _flat(w, h, layers, holes=()):
    """Opaque colours, five bits each: [(colour, polygons)], the later above."""
    def paint(scale):
        cut = umriss.fill(holes, w, h, scale) if holes else [[0] * (w * scale)] * (h * scale)
        out = [[(0, False)] * (w * scale) for _ in range(h * scale)]
        for colour, polygons in layers:
            colour = tuple(c / 31 for c in colour)
            for row, r, q in zip(out, umriss.fill(polygons, w, h, scale), cut):
                for i, (v, c) in enumerate(zip(r, q)):
                    if v >= 0.5 > c:
                        row[i] = (colour, True)
        return out
    return paint


def _name(w, h, polygons, rim=1.35):
    """White on a black rim."""
    def paint(scale):
        black = umriss.fill(umriss.wider(polygons, rim), w, h, scale)
        return [[(v, b >= 0.5 or v > 0.5) for v, b in zip(r, q)]
                for r, q in zip(umriss.fill(polygons, w, h, scale), black)]
    return paint


NAMES = {                         # x, y, palette, where each letter begins, em across, slant
    "Project-X": (128, 36, 6, (0.6, 11.3, 17.9, 28.0, 32.9, 42.9, 51.8, 58.3, 62.9), 16.8, 0.35),
    "Toxin": (128, 46, 6, (14.2, 24.3, 35.2, 46.1, 51.7), 17.6, 0.33),
    "Roach": (128, 56, 6, (10.2, 22.8, 34.1, 45.1, 54.8), 18.9, 0.42),
    "Dynamo": (128, 66, 6, (2.4, 15.1, 25.1, 36.7, 46.6, 63.9), 17.4, 0.39),
    "MawMaw": (128, 76, 6, (0.9, 16.2, 25.4, 39.0, 54.3, 63.3), 15.0, 0.43),
    "Beatbox": (128, 86, 6, (1.5, 13.6, 24.4, 34.3, 41.5, 51.7, 62.6), 17.9, 0.45),
    "Pyra": (128, 96, 6, (18.5, 30.5, 41.0, 48.2), 18.6, 0.42),
    "Waldo": (128, 106, 6, (9.6, 27.7, 38.5, 44.2, 55.2), 17.6, 0.4),
    "Mesme": (128, 116, 7, (8.1, 23.2, 34.5, 42.4, 57.6), 15.5, 0.41),
    "Twister": (256, 88, 6, (4.9, 14.5, 29.3, 36.3, 45.0, 53.2, 63.9), 16.6, 0.33),
    "Vortex": (256, 98, 6, (7.1, 19.2, 30.2, 37.2, 45.3, 56.3), 18.0, 0.35),
    "V4": (256, 108, 6, (26.5, 38.8), 17.6, 0.4),
}


def _names():
    for name, (x, y, clut, places, sx, slant) in NAMES.items():
        yield Field(name, x, y, 80, 10, ((896, clut),), False,
                    _name(80, 10, text(zip(name, places), (sx, 9.3, 7.85), slant)))


CALLS = {                         # x, y, w, h, palette, where each letter begins, (em across, em up, base line), slant
    "HURRYUP!": (256, 0, 184, 16, 0, (-3.5, 20.1, 44.2, 66.4, 89.1, 121.3, 144.3, 167.5), (33.9, 21.6, 15.6), 0.35),
    "PLAYOFF!": (256, 16, 176, 16, 1, (-2.0, 18.5, 37.6, 63.9, 95.3, 120.5, 138.6, 160.0), (33.9, 21.5, 15.6), 0.28),
    "GO!": (256, 32, 152, 40, 2, (-7.4, 52.8, 121.0), (82.8, 52.8, 38.8), 0.21),
    "WINNER!": (256, 72, 148, 16, 3, (-4.9, 27.9, 38.7, 63.8, 90.1, 110.4, 133.5), (32.0, 21.5, 15.6), 0.27),
    "POINT": (128, 0, 112, 18, 4, (-2.4, 19.3, 46.3, 58.1, 85.1), (34.4, 22.8, 17.0), 0.32),
    "WIN!": (128, 18, 104, 18, 5, (-5.3, 34.8, 53.5, 89.5), (34.0, 22.8, 16.9), 0.28),
}


def _calls():
    for call, (x, y, w, h, clut, places, size, slant) in CALLS.items():
        yield Field(call, x, y, w, h, ((896, clut),), True, _light(w, h, text(zip(call, places), size, slant)))


def _large():
    """The number of the lap. Two share a place: which one shows is up to the palette."""
    for z, x, y, w, clut, at, sx in (("1", 336, 88, 44, 10, -2.9, 75.8), ("2", 336, 88, 44, 11, -1.7, 77.6),
                                     ("3", 64, 29, 48, 10, -2.3, 79.7), ("4", 64, 29, 48, 11, -1.2, 82.4),
                                     ("5", 64, 68, 44, 10, -3.0, 80.8), ("6", 64, 68, 44, 11, -2.5, 80.7)):
        yield Field("large " + z, x, y, w, 39, ((896, clut),), True,
                    _light(w, 39, text([(z, at)], (sx, 52.6, 39.0 if z in "12" else 38.2))))


def _clock():
    signs = []
    for i, z in enumerate("1234567890"):
        signs += umriss.glyph(z, 1.4 + 22 * (i % 3), 17 + 19 * (i // 3), 34.8, 21.5, 0.0, "Bold")
    signs += [_box(67.6, 5.55, 73.4, 9), _box(67.6, 13.55, 73.4, 17), _box(67.6, 32.55, 73.4, 36)]
    signs.append(_box(26, 66.75, 40, 69.45))
    yield Field("clock", 256, 118, 76, 76, ((896, 8),), True, _light(76, 76, signs))


SMALL = (                       # every character from where to where: they touch in the original as well
    (194, (("A", 0.5, 10.9), ("B", 12.0, 20.4), ("C", 21.0, 30.0), ("D", 31.0, 41.0), ("E", 41.9, 49.4), ("I", 49.9, 52.9), ("!", 53.2, 56.0))),
    (201, (("F", 0.0, 7.1), ("G", 8.1, 18.6), ("H", 19.1, 27.9), ("J", 28.5, 33.6), ("K", 34.1, 43.0), ("L", 44.1, 50.9))),
    (208, (("M", 0.1, 13.9), ("N", 14.1, 24.3), ("O", 25.1, 35.5), ("P", 36.0, 44.4), ("Q", 45.1, 56.0))),
    (215, (("R", 0.0, 9.0), ("S", 9.1, 16.8), ("T", 17.1, 25.9), ("U", 26.0, 36.0), ("V", 36.2, 46.3), ("Z", 46.8, 55.6))),
    (222, (("W", 0.2, 15.5), ("X", 16.0, 27.0), ("Y", 27.2, 38.0), ("1", 40.0, 45.9), ("?", 48.1, 55.1))),
    (229, (("2", 0.9, 8.8), ("3", 11.2, 19.2), ("4", 20.0, 29.3), ("5", 30.9, 39.0), ("6", 41.0, 49.4))),
    (236, (("7", 0.9, 9.1), ("8", 10.9, 19.6), ("9", 21.1, 29.4), ("0", 29.9, 38.8), ("/", 40.4, 44.8), ("-", 47.5, 52.6))),
)


MARKS = {201: [_box(51, 0.1, 52.8, 2), _box(54.1, 0.1, 55.9, 2)],                       # "
         229: [_box(50, 1.15, 52, 2.45), _box(50, 4.55, 56, 5.85)]}                     # : and . side by side


def _small():
    for y, signs in SMALL:
        polygons = [p for z, a, b in signs for p in umriss.between(z, a, b, 8.6, 5.9)] + MARKS.get(y, [])
        yield Field("letters %d" % y, 256, y, 56, 7, ((896, 9),), True, _light(56, 7, polygons))


def _holes(x):
    return [umriss.circle(x + 7 * i, 13, 2.5, 2.0) for i in range(4)]


YELLOW, GREEN = (18, 21, 2), (2, 20, 17)            # the two groups of a team race


def _energy():
    line = [(0, 0), (9.5, 0), (5.9, 10), (35, 10), (35, 16), (3.4, 16), (2.8, 14.4), (4.3, 10), (7.2, 2), (3, 2), (3, 1), (0, 1)]
    yield Field("energy", 336, 233, 36, 16, ((896, 12),), True, _light(36, 16, [line], _holes(9.5)))
    line = [(0, 10), (30, 10), (33.2, 0), (38, 0), (38, 1), (42, 1), (42, 2), (35.4, 2), (32.2, 10.5), (29.6, 16), (0, 16)]
    yield Field("energy right", 64, 107, 44, 16, ((896, 12),), True, _light(44, 16, [line], _holes(4.5)))
    left = [(0, 0), (7.2, 0), (7.2, 2), (4.4, 10), (32, 10), (32, 16), (0.7, 16), (0, 14.8), (0, 13), (1, 10), (3.9, 2), (0, 2)]
    right = [(0, 10), (29.2, 10), (32.2, 1.5), (33.6, 0), (40, 0), (40, 2), (35.2, 2), (31.9, 10), (30, 16), (0, 16)]
    for row, colour in ((14, YELLOW), (15, GREEN)):
        yield Field("energy team %d" % row, 480, 160, 32, 16, ((896, row),), False,
                    _flat(32, 16, [(colour, [left])], _holes(6.5)))
        yield Field("energy right team %d" % row, 440, 234, 40, 16, ((896, row),), False,
                    _flat(40, 16, [(colour, [right])], _holes(4.5)))


def _places():
    plate = [(3.2, 0), (14.2, 0), (10.9, 9), (-0.2, 9)]
    for i, (z, x, sx, sy, slant) in enumerate((("4", 2.7, 11.9, 9.9, 0.2), ("3", 2.5, 10.9, 9.8, 0.26),
                                               ("2", 2.7, 11.6, 9.8, 0.2), ("1", 3.1, 9.0, 10.2, 0.2))):
        yield Field("plate " + z, 112, 84 + 9 * i, 16, 9, ((896, 12),), True,
                    _light(16, 9, [plate], text([(z, x)], (sx, sy, 8.0), slant)))
    for z, x, y, w, clut, at, sx, slant in (("1", 240, 108, 8, 12, -1.0, 12.2, 0.3), ("2", 240, 48, 12, 12, -0.6, 14.2, 0.24),
                                            ("3", 240, 99, 8, 12, -1.8, 14.2, 0.36), ("4", 240, 39, 12, 12, -1.9, 17.2, 0.34),
                                            ("5", 240, 90, 8, 13, -0.7, 12.5, 0.24)):
        yield Field("place " + z, x, y, w, 9, ((896, clut),), True,
                    _light(w, 9, text([(z, at)], (sx, 12.7, 9.0), slant)))
    yield Field("place large 1", 112, 58, 16, 13, ((912, 14),), True,
                _light(16, 13, text([("1", -2.3)], (25.2, 18.6, 13), 0.4), (), [_box(4, 0, 16, 13)]))
    yield Field("place large 2", 112, 45, 16, 13, ((912, 15),), True,
                _light(16, 13, text([("2", 1.0)], (23.0, 18.1, 13), 0.18)))
    yield Field("ground", 112, 71, 16, 13, ((912, 13),), True,
                _light(16, 13, [[(5, 0), (13, 0), (13, 13), (0, 13)]], (), [_box(0, 0, 16, 13)]))
    yield Field("ground large", 312, 194, 20, 17, ((912, 8),), True,
                _light(20, 17, [[(6.2, 0), (20, 0), (20, 17), (0, 17)]], (), [_box(0, 0, 20, 17)]))
    yield Field("slash", 312, 211, 16, 27, ((912, 16),), True,
                _light(16, 27, [[(11.8, 0), (14.7, 0), (2.8, 26), (0.6, 26.6), (0, 25.5)]]))
    cup = [(0, 0), (7, 0), (6.5, 3.4), (4.4, 6), (4.1, 8), (7, 9), (7, 11), (0, 11), (0, 9), (2.9, 8), (2.6, 6), (0.5, 3.4)]
    yield Field("cup", 240, 57, 8, 11, ((912, 27),), True, _light(8, 11, [cup]))
    yield Field("frame", 336, 127, 44, 28, ((896, 13),), True, _light(44, 28, [_box(0, 0, 44, 28)], [_box(2, 1, 42, 27)]))


BURSTS = (
    (480, 195, 28, 19, 14, YELLOW, ((6, .8), (16.3, 6.9), (17.4, 0), (20.3, 6.8), (28, .6), (25, 10), (23, 15.8), (21.6, 16.8),
                                    (27.5, 17), (27, 19), (3, 19), (11.2, 14.6), (5, 11.5), (3, 10), (12.2, 10), (11, 7))),
    (480, 214, 24, 20, 14, YELLOW, ((5, 0), (5.6, 0), (9.4, 7), (13.2, 0), (14, 0), (13.4, 7), (22, 2.7), (14.8, 11), (24, 11),
                                    (24, 11.6), (14.5, 15.4), (23, 20), (0, 20), (0, 18), (2.5, 17), (4, 12))),
    (480, 234, 24, 20, 15, GREEN, ((.5, 0), (24, 0), (21, 3), (20, 6), (19, 10), (19, 20), (18.2, 20), (15, 13), (13.6, 13),
                                   (10.9, 20), (10, 20), (10.8, 13), (8.8, 13), (2, 17), (9.5, 9), (0, 9), (0, 8), (9.5, 4.6))),
    (480, 176, 28, 19, 15, GREEN, ((1, 0), (25, 0), (16.8, 4.5), (25, 8.3), (25, 9), (16, 9.3), (17.5, 12), (21.5, 18),
                                   (13, 12.2), (11, 14), (11, 19), (10.3, 19), (7, 12.2), (.6, 18), (0, 17.5), (2.5, 10), (5, 2))),
)
# The eight figures' colours of a point, below and above.
POINTS = (((896, 127), (26, 24, 28), (29, 29, 30)), ((912, 0), (2, 6, 21), (5, 9, 25)), ((912, 1), (25, 0, 0), (31, 1, 1)),
          ((912, 2), (1, 12, 3), (3, 15, 2)), ((912, 3), (27, 21, 6), (31, 31, 10)), ((912, 4), (13, 14, 15), (23, 24, 25)),
          ((912, 5), (2, 17, 17), (1, 20, 19)), ((912, 6), (18, 9, 22), (25, 12, 30)), ((912, 7), (29, 10, 12), (31, 14, 14)))


def _points():
    """Bursts and turning points."""
    for x, y, w, h, row, colour, polygon in BURSTS:
        yield Field("burst %d %d" % (x, y), x, y, w, h, ((896, row),), False, _flat(w, h, [(colour, [polygon])]))
    turning = [(5, 5), (14.5, 4), (21, 2.6), (25.7, 2.3)]
    for clut, below, above in POINTS:
        def paint(scale, below=below, above=above):
            out = _flat(28, 7, [(below, [umriss.circle(x, 3.5, r, 3.5) for x, r in turning])])(scale)
            top = tuple(c / 31 for c in above)
            return [[(top if y < 3 * scale and v else c, v) for c, v in row] for y, row in enumerate(out)]
        yield Field("points %d %d" % clut, 336, 249, 28, 7, (clut,), False, paint)
    for x, y, w, r in ((208, 116, 16, 6.5), (240, 28, 12, 5), (240, 79, 8, 3.5), (240, 68, 8, 3)):
        yield Field("ring %d %d" % (x, y), x, y, w, 11, ((912, 12),), True,
                    _light(w, 11, [umriss.circle(r, 5.5, r, 5.5)], [umriss.circle(r, 5.5, r - 1.5, 4)]))
    yield Field("ring", 208, 52, 16, 16, ((896, 126),), True,
                _light(16, 16, [umriss.circle(8, 8, 8)], [umriss.circle(8, 8, 6.9)]))


def fields():
    for part in (_names, _calls, _large, _clock, _small, _energy, _places, _points):
        yield from part()
