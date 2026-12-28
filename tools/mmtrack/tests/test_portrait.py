import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.dirname(__file__))
from mmtrack import curve, png, portrait, road  # noqa: E402

W, H = portrait.SIZE
OVAL = road.oval()
LOOKS = OVAL["aussehen"]


def near(a, b, by=12):
    return max(abs(p - q) for p, q in zip(a, b)) <= by


def count(rows, colour, by=12):
    return sum(near(p, colour, by) for row in rows for p in row)


def ring(n, radius, height=0, looks=None, wall=500):
    return road.Road([(round(radius * math.cos(2 * math.pi * i / n)), round(-radius * math.sin(2 * math.pi * i / n)),
                       round(-height * (1 + math.sin(4 * math.pi * i / n)) / 2), 1200) for i in range(n)],
                     {"hoehe": wall, "links": True, "rechts": True})


class Draw(unittest.TestCase):
    def test_draw_oval(self):
        r = road.read(OVAL)
        rows = portrait.draw(r, LOOKS, {})
        self.assertEqual((len(rows), {len(row) for row in rows}), (H, {W}))
        self.assertGreater(count(rows, (0x78, 0x60, 0x3f)) + count(rows, (0x96, 0x78, 0x50)), 300)
        self.assertTrue(all(rows[y][x] == portrait.GROUND for x in (0, W - 1) for y in range(H)))
        self.assertEqual(rows, portrait.draw(r, LOOKS, {}))

    def test_draw_long_and_high(self):
        rows = portrait.draw(ring(600, 22000, 6000), LOOKS, {})
        edge = [rows[y][x] for x in range(W) for y in (0, H - 1)] + [rows[y][x] for y in range(H) for x in (0, W - 1)]
        self.assertEqual(set(edge), {portrait.GROUND})
        self.assertGreater(count(rows, portrait.GROUND), 1000)
        self.assertLess(count(rows, portrait.GROUND), W * H - 300)      # some 2 pixels wide

    def test_far_side_behind_near(self):
        looks = {"boden": ["farbe:00ff00"], "wand": ["farbe:ff0000"]}
        low = portrait.draw(ring(40, 4000, wall=50), looks, {})
        high = portrait.draw(ring(40, 4000, wall=4000), looks, {})

        def green(rows, ys):
            return sum(p[1] > 1.5 * max(p[0], p[2]) for y in ys for p in rows[y])
        self.assertGreater(green(low, range(H)), 2 * green(high, range(H)))     # the near walls hide the road

    def test_the_bridge_is_above(self):
        from test_base import StoreyTest as storeys
        for name, j in storeys.CASES.items():
            r = road.read(j)
            c = r.crossings[0]
            colours = ["farbe:ff0000" if i in c.upper else "farbe:0000ff" for i in range(len(r.points))]
            looks = {"boden": colours, "wand": ["farbe:00ff00"]}
            faces = portrait._faces(r, looks, {})
            turn = max((math.radians(t) for t in portrait.TURNS), key=lambda t: portrait._placed(faces, t)[0])
            scale, x0, y0 = portrait._placed(faces, turn)
            rows = portrait.draw(r, looks, {})
            seen = 0
            for i in c.upper:                       # where the ways cross, in the middle of the upper one
                p, q = r.points[i], r.points[(i + 1) % len(r.points)]
                for k in range(8):
                    spot = [p[n] + (q[n] - p[n]) * k / 8 for n in range(3)]
                    if math.dist(spot[:2], c.place) < 200:
                        x, y, _ = portrait._seen(curve.to_view(spot), turn)
                        got = rows[int(H / 2 - (y - y0) * scale)][int(W / 2 + (x - x0) * scale)]
                        seen += 1
                        self.assertGreater(got[0], 200, (name, i, k, got))        # or the white line
            self.assertTrue(seen, name)

    def test_template_texture_is_grey(self):
        rows = portrait.draw(ring(40, 4000, wall=50), {"boden": ["0123_4567"], "wand": ["farbe:ff0000"]}, {})
        self.assertGreater(count(rows, portrait.GREY), 200)

    def test_own_picture_of_the_road_gives_its_mean(self):
        rows = portrait.draw(ring(40, 4000, wall=50), {"boden": ["bild:gras"], "wand": ["farbe:ff0000"]},
                             {"gras": (10, 200, 30)})
        self.assertGreater(count(rows, (10, 200, 30)), 200)


    def test_mean(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "a.png")
            self.assertEqual(portrait.mean(path), portrait.GREY)
            png.write(path, 2, 2, [[(10, 20, 30, 255), (30, 40, 50, 255)], [(0, 0, 0, 0)] * 2])
            self.assertEqual(portrait.mean(path), (20, 30, 40))


class Own(unittest.TestCase):
    def own(self, w, h, pixel):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "menue.png")
            png.write(path, w, h, [[pixel(x, y) for x in range(w)] for y in range(h)])
            return portrait.own(path)

    def test_own_crops_to_two_to_one(self):
        high = self.own(100, 300, lambda x, y: (0, 255, 0, 255) if 125 <= y < 175 else (255, 0, 0, 255))
        self.assertEqual((len(high), len(high[0]), count(high, (0, 255, 0), 0)), (H, W, W * H))
        wide = self.own(400, 50, lambda x, y: (0, 255, 0, 255) if 150 <= x < 250 else (255, 0, 0, 255))
        self.assertEqual(count(wide, (0, 255, 0), 0), W * H)

    def test_own_with_transparency(self):
        rows = self.own(256, 128, lambda x, y: (200, 0, 0, 0 if x < 128 else 255))
        self.assertEqual((rows[5][5], rows[5][W - 5]), (portrait.BLUE, (200, 0, 0)))

    def test_own_tiny(self):
        for size in (1, 1), (1, 5), (3, 1), (2, 2):
            self.assertEqual(count(self.own(*size, lambda x, y: (9, 8, 7, 255)), (9, 8, 7), 0), W * H)

    def test_own_huge_or_broken(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "menue.png")
            png.write(path, 2, 2, [[(1, 2, 3, 255)] * 2] * 2)
            with open(path, "rb") as fh:
                good = fh.read()
            for bad in b"", b"no picture", good[:40], good[:16] + (8000).to_bytes(4, "big") * 2 + good[24:]:
                with open(path, "wb") as fh:
                    fh.write(bad)
                with self.assertRaises(portrait.PortraitError) as e:
                    portrait.own(path)
                self.assertIn("menue.png", str(e.exception))
            with self.assertRaises(portrait.PortraitError):
                portrait.own(os.path.join(d, "fehlt.png"))


class Soften(unittest.TestCase):
    def test_soften(self):
        rows = portrait.soften([[(250, 10, 20)] * W for _ in range(H)])
        self.assertEqual(rows[H // 2][W // 2], (250, 10, 20))
        for y, x in (0, 0), (0, W - 1), (H - 1, 0), (H - 1, W - 1):
            self.assertTrue(near(rows[y][x], portrait.BLUE, 3), rows[y][x])


if __name__ == "__main__":
    unittest.main()
