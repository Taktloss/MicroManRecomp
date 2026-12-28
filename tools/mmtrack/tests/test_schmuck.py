"""Ready-made decor (schmuck.py): every part builds, stands where it should, and the game's build takes it."""
import math
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

import synth  # noqa: E402
import test_base  # noqa: E402
from mmtrack import base, decor, gt, images, road, schmuck  # noqa: E402

STOCK = test_base.stock()
OVAL = road.read(road.oval())
SIZES = {"bild:muster_" + n: (0, 0, 128, 32 if n == "karo" else 128) for n in (
    "laub", "busch", "ziegel", "holz", "karo", "gras")}
SLOTS = {k[5:]: images.Slot(k[5:], w, h, 5, 5, 0, 0) for k, (_, _, w, h) in SIZES.items()}


def entry(art, masse=None, mitte=(10.0, -21.0), drehung=0.0, ueber=0, **wahl):
    part = schmuck.PARTS[art]
    return {"art": art, "mitte": list(mitte), "drehung": drehung, "ueber": ueber,
            "masse": {k: v[2] for k, v in part.sizes.items()} | (masse or {}), "stile": dict(part.looks),
            "wahl": {k: v[0] for k, v in part.options.items()} | wahl, "eintrag": None}


def lowest(faces):
    return max(v[2] for f in faces for v in f["v"])


def highest(faces):
    return min(v[2] for f in faces for v in f["v"])


def nearest_middle(r, x, y):
    ends = [p[:2] for p in r.points]
    return min((tuple(p + (q - p) * k / 200 for p, q in zip(a, b)) for a, b in zip(ends, ends[1:] + ends[:1])
                for k in range(201)), key=lambda p: math.dist(p, (x, y)))


class PartsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = gt.read(base.build(STOCK, road.oval())).chunk(0, 0).payload

    def test_every_part_builds_in_every_size(self):
        for art, part in schmuck.PARTS.items():
            for pick in (0, 1, 2):
                for wahl in [{}] + [{k: v[1]} for k, v in part.options.items()]:
                    e = entry(art, {k: v[pick] for k, v in part.sizes.items()}, (16.0, -16.0), 33.3, **wahl)
                    faces = schmuck.build(e, OVAL, SIZES).faces
                    self.assertTrue(faces, (art, pick))
                    for f in faces:
                        for a, b in zip(f["v"], f["v"][1:] + f["v"][:1]):
                            self.assertLessEqual(math.dist(a, b), 1024, (art, pick))
                    if len(faces) <= 200:
                        errors = []
                        decor.apply(self.payload, [{"name": art, "faces": faces}], {}, errors, SLOTS, anywhere=True)
                        self.assertEqual(errors, [], (art, pick))

    def test_it_stands_on_the_height_of_the_road(self):
        for art in schmuck.PARTS.keys() - {"boden", "bogen"}:
            for ueber in (0, 250, -100):
                b = schmuck.build(entry(art, ueber=ueber), OVAL, SIZES)
                self.assertEqual(lowest(b.faces), -4194 - ueber, art)
                self.assertEqual(b.place, (10000, 21000, -4194 - ueber))
        self.assertEqual(lowest(schmuck.build(entry("boden"), OVAL).faces), -4194 + schmuck.SUNK)

    def test_sizes_are_kept(self):
        for art, key in (("haus", "hoehe"), ("kiste", "hoehe"), ("saeule", "hoehe"), ("nadelbaum", "hoehe"), ("zaun", "hoehe"),
                         ("laubbaum", "groesse")):
            faces = schmuck.build(entry(art, {key: 777}), OVAL, SIZES).faces
            self.assertEqual(lowest(faces) - highest(faces), 777, art)

    def test_a_picture_is_the_right_way_round_for_the_camera(self):
        """The camera looks towards +x and -y of the game: more u is more to the right for it, more v is lower."""
        faces = schmuck.build(entry("schild", drehung=schmuck.PARTS["schild"].turn), OVAL, SIZES).faces
        shown = [dict(f, uv=f.get("uv", [[0, 0], [127, 0], [127, 31], [0, 31]])) for f in faces if f["style"] == "bild:muster_karo"]
        left, right = (next(v for f in shown for v, uv in zip(f["v"], f["uv"]) if uv == [u, 0]) for u in (0, 127))
        self.assertGreater(right[0] - left[0], 400)             # right of (1, -1) is (1, 1)
        self.assertGreater(right[1] - left[1], 400)
        low = next(v for f in shown for v, uv in zip(f["v"], f["uv"]) if uv == [0, 31])
        self.assertEqual(low[:2], left[:2])
        self.assertGreater(low[2], left[2])

    def test_outline_holds_the_part(self):
        for art in schmuck.PARTS:
            b = schmuck.build(entry(art, drehung=20.0), OVAL, SIZES)
            for x, y, _ in (v for f in b.faces for v in f["v"]):
                for (ax, ay), (bx, by) in zip(b.outline, b.outline[1:] + b.outline[:1]):
                    turn = (bx - ax) * (y - ay) - (by - ay) * (x - ax)
                    self.assertLessEqual(turn / math.dist((ax, ay), (bx, by)), 2, art)

    def test_beside_the_map(self):
        with self.assertRaisesRegex(ValueError, "Haus: ragt über den Rand der Karte hinaus"):
            schmuck.build(entry("haus", mitte=(33.0, -16.0)), OVAL, SIZES)

    def test_fast(self):
        for art, most in [(a, .003) for a in schmuck.PARTS.keys() - {"boden"}] + [("boden", .04)]:
            e, best = entry(art, {"breite": 30000, "laenge": 30000} if art == "boden" else {}, (16.0, -16.0)), 9
            for _ in range(5):
                t = time.perf_counter()
                schmuck.build(e, OVAL, SIZES)
                best = min(best, time.perf_counter() - t)
            self.assertLess(best, most, art)


class ArchTest(unittest.TestCase):
    def test_an_arch_follows_the_road(self):
        for mitte in ((12.0, -18.0), (12.0, -19.4), (4.0, -22.5), (15.6, -20.0)):
            e = entry("bogen", mitte=mitte)
            b = schmuck.build(e, OVAL, SIZES)
            x, y, z = b.place
            self.assertLessEqual(math.dist((x, y), nearest_middle(OVAL, 1000 * mitte[0], -1000 * mitte[1])), 8)
            beam = [f for f in b.faces if f["style"] == "bild:muster_karo"]
            self.assertGreaterEqual(z - lowest(beam), 700)
            posts = [v for f in b.faces if f["style"].startswith("farbe") for v in f["v"]]
            for i, _, ring, _, _ in OVAL.walls():
                for p in posts:
                    self.assertFalse(road.Road._in([(*q, 0) for q in ring[::-1]], *p[:2]), (mitte, i, p))
                    self.assertIsNone(OVAL.height(*p[:2]))

    def test_the_posts_are_in_low_pieces(self):
        # they stand right behind a wall, and the game paints a high face by its middle: it came through the wall
        for look, high in ("farbe:3060c0", 1100), ("bild:muster_karo", 2900):
            e = entry("bogen", {"hoehe": high, "balken": 300}, (12.0, -19.4))
            e["stile"]["pfosten"] = look
            b = schmuck.build(e, OVAL, SIZES)
            posts = [f for f in b.faces if max(v[2] for v in f["v"]) > b.place[2] - high + 300]
            rise = [max(v[2] for v in f["v"]) - min(v[2] for v in f["v"]) for f in posts]
            self.assertLessEqual(max(rise), 160)
            self.assertEqual(sum(rise), 8 * (high - 300))
            if look.startswith("bild"):                     # the picture still goes on from piece to piece
                u, v, w, h = SIZES[look]
                self.assertEqual({v, v + h - 1}, {f(q[1] for p in posts for q in p["uv"]) for f in (min, max)})
                self.assertLess(max(abs(p["uv"][0][1] - p["uv"][2][1]) for p in posts), h / 4)

    def test_there_is_always_room_below(self):
        for art in ({"hoehe": 800, "balken": 1000}, {"hoehe": 800, "balken": 50}, {"hoehe": 3000, "balken": 300}):
            b = schmuck.build(entry("bogen", art, (12.0, -19.4)), OVAL, SIZES)
            beam = [f for f in b.faces if f["style"] == "bild:muster_karo"]
            self.assertEqual(b.place[2] - lowest(beam), max(700, art["hoehe"] - art["balken"]))

    def test_at_a_crossing_it_stands_on_the_upper_way(self):
        r = road.read(synth.eight())
        c, = r.crossings
        x, y = c.place
        b = schmuck.build(entry("bogen", mitte=(x / 1000, -y / 1000)), r, SIZES)
        self.assertLessEqual(abs(b.place[2] - r.height(x, y)), 1)


class CheckedTest(unittest.TestCase):
    def test_a_good_one_comes_back(self):
        for art in schmuck.PARTS:
            e = entry(art)
            self.assertEqual(schmuck.checked([e]), [e])

    def test_bad_ones(self):
        good = entry("haus")
        for bad in (None, {}, dict(good, art="ufo"), dict(good, art=[1]), dict(good, mitte=[1]), dict(good, mitte=[1e9, 0]),
                    dict(good, drehung=float("nan")), dict(good, ueber=1.5), dict(good, ueber=9999), dict(good, masse={}),
                    dict(good, masse=dict(good["masse"], hoehe=1)), dict(good, stile={}), dict(good, stile=dict(good["stile"], dach=None)),
                    dict(good, wahl={"dach": "rund"}), dict(good, eintrag=3), dict(good, eintrag={"name": 1})):
            with self.assertRaises(ValueError, msg=bad):
                schmuck.checked([bad])
        for bad in (None, [good] * 501):
            with self.assertRaises(ValueError):
                schmuck.checked(bad)


if __name__ == "__main__":
    unittest.main()
