"""The curve of a road: the points one works with, and the cross-sections of "strasse"."""
import copy
import math
import os
import struct
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

from mmtrack import curve, road  # noqa: E402


def f32(x):
    """What Blender keeps: float32."""
    return struct.unpack("<f", struct.pack("<f", x))[0]


def controls(samples):
    """The points of road_to_curve with handles that make every piece straight."""
    return [(co, None, None, radius) for co, radius in samples]


class RoadTest(unittest.TestCase):
    """The field strasse from a curve and back."""
    def setUp(self):
        self.road = road
        self.strasse = self.road.oval()
        self.j = {"format": 1, "track": "RATMAZE1", "disc_sha256": "ab" * 32, "lists": [], "floors": [], "textures": {},
                  "blocks": [], "decor": [], "strasse": self.strasse}

    def curve(self, strasse=None):
        return [(tuple(f32(c) for c in co), f32(radius)) for co, radius in curve.road_to_curve(strasse or self.strasse)]

    def back(self, lines, props=None, old=None):
        errors = []
        out = curve.road_from_curve(lines, props or curve.road_props(self.strasse), errors, old)
        return out, errors

    def test_there_and_back(self):
        points = self.strasse["punkte"]
        for i, breite in enumerate((800, 650, 933, 3000)):
            points[i]["breite"] = breite
            points[i]["z"] -= 17 * i
        out, errors = self.back([("Straße", True, self.curve())])
        self.assertEqual((out, errors), (self.strasse, []))
        self.assertTrue(curve.keep_road(self.j, out["punkte"]))
        self.assertEqual(self.curve()[4][1], 1.0)               # the usual width is radius 1

    def test_moved(self):
        line = [((x + 1.5, y - 0.25, z + 0.1), r) for (x, y, z), r in self.curve()]
        out, errors = self.back([("Straße", True, line)])
        self.assertEqual(errors, [])
        self.assertEqual(out["punkte"], [{"x": p["x"] + 1500, "y": p["y"] + 250, "z": p["z"] - 100, "breite": 800}
                                         for p in self.strasse["punkte"]])
        self.assertFalse(curve.keep_road(self.j, out["punkte"]))

    def test_point_deleted(self):
        line = self.curve()
        for i in (0, 7):                                        # at the start; in a bend
            out, errors = self.back([("Straße", True, line[:i] + line[i + 1:])])
            self.assertEqual(errors, [])
            self.assertEqual(out["punkte"], self.strasse["punkte"][:i] + self.strasse["punkte"][i + 1:])
            self.assertFalse(curve.keep_road(self.j, out["punkte"]))

    def test_open_curve(self):
        _, errors = self.back([("Straße", False, self.curve())])
        self.assertEqual(len(errors), 1)
        self.assertIn("nicht geschlossen", errors[0])

    def test_radius_zero(self):
        for bad in (0.0, -1.0, math.nan):
            line = self.curve()
            line[3] = (line[3][0], bad)
            _, errors = self.back([("Straße", True, line)])
            self.assertEqual(len(errors), 1)
            self.assertIn("Radius", errors[0])
            self.assertIn("(%d, %d)" % (self.strasse["punkte"][3]["x"], self.strasse["punkte"][3]["y"]), errors[0])

    def test_two_roads(self):
        line = self.curve()
        _, errors = self.back([("Straße", True, line), ("Straße.001", True, line)])
        self.assertEqual(len(errors), 1)
        self.assertIn("Straße.001", errors[0])
        self.assertEqual(len(self.back([])[1]), 1)

    def test_two_points_at_one_place(self):
        """As where a curve turns back on itself: one of them is enough, the shape gives the message."""
        line = self.curve()
        out, errors = self.back([("Straße", True, line[:5] + line[4:] + line[:1])])
        self.assertEqual((out["punkte"], errors), (self.strasse["punkte"], []))

    def test_not_a_number(self):
        line = self.curve()
        line[3] = ((math.inf, 0.0, 0.0), 1.0)
        self.assertEqual(len(self.back([("Straße", True, line)])[1]), 1)

    def test_straight_points_joined(self):
        """Up to 1024 in plan view; not where the width or the height bends."""
        def points(change):
            ps = [{"x": 1000 + 200 * i, "y": 1000, "z": -100 * i, "breite": 800} for i in range(11)]
            ps[5].update(change)
            ps.append({"x": 2000, "y": 9000, "z": -500, "breite": 800})
            return self.back([("Straße", True, self.curve(dict(self.strasse, punkte=ps)))])[0]["punkte"]
        self.assertEqual([p["x"] for p in points({})], [1000, 2000, 3000, 2000])
        self.assertEqual([p["x"] for p in points({"breite": 900})], [1000, 1800, 2000, 2200, 3000, 2000])
        self.assertEqual([p["x"] for p in points({"z": -450})], [1000, 1800, 2000, 2200, 3000, 2000])
        dense = points({})
        self.assertEqual(self.back([("Straße", True, self.curve(dict(self.strasse, punkte=dense)))])[0]["punkte"], dense)

    def test_keep_what_the_curve_would_change(self):
        """A curve that was not touched since the import, though it gives other points than the file has."""
        dense = [{"x": 1, "y": 2, "z": 3, "breite": 4}]
        known = {"punkte": self.strasse["punkte"], "kurve": dense}
        self.assertTrue(curve.keep_road(self.j, dense, known))
        self.assertFalse(curve.keep_road(self.j, dense))
        self.assertFalse(curve.keep_road(self.j, dense + dense, known))
        other = copy.deepcopy(self.j)
        other["strasse"]["punkte"][0]["x"] += 1                 # written anew since the import
        self.assertFalse(curve.keep_road(other, dense, known))

    def test_props(self):
        props = curve.road_props(self.strasse)
        self.assertEqual(props, {"breite": 800, "hoehe": 500, "links": True, "rechts": True, "material": None,
                                 "boden": ["farbe:78603f", "farbe:967850"], "wand": ["farbe:c83c32", "farbe:dcdcdc"],
                                 "hintergrund": True, "zielzeit": None})
        props.update(breite=1000, hoehe=300, links=False, material=2, boden=["bild:a"], hintergrund=False, zielzeit=1620)
        out, errors = self.back([("Straße", True, self.curve())], props, self.strasse)
        self.assertEqual(errors, [])
        self.assertEqual({p["breite"] for p in out.pop("punkte")}, {1000})
        self.assertEqual(out, {"wand": {"hoehe": 300, "links": False, "rechts": True}, "material": 2,
                               "aussehen": {"boden": ["bild:a"], "wand": ["farbe:c83c32", "farbe:dcdcdc"]},
                               "hintergrund": False, "zielzeit": 1620})
        out["punkte"] = self.strasse["punkte"]
        self.assertEqual(curve.road_props(dict(out, aussehen={"boden": ["bild:a", "farbe:0000FF", "x"], "wand": ["y"]}), pair=True)["boden"],
                         ["bild:a", "farbe:0000ff"])
        again = curve.road_props(out)
        self.assertEqual((again["material"], again["zielzeit"], again["boden"]), (2, 1620, ["bild:a"]))
        # back to automatic: the keys go
        props.update(material=None, zielzeit=None)
        out, _ = self.back([("Straße", True, self.curve())], props, out)
        self.assertFalse({"material", "zielzeit"} & set(out))

    def test_fields_the_panel_does_not_show_stay(self):
        three = ["farbe:AA0000", "farbe:00aa00", "farbe:0000aa"]
        old = dict(self.strasse, aussehen={"boden": three, "wand": ["farbe:c83c32"]}, eigenes=5)
        del old["hintergrund"]
        out, errors = self.back([("Straße", True, self.curve())], curve.road_props(old), old)
        self.assertEqual((out, errors), (old, []))

    def test_bad_props(self):
        for bad, text in (({"material": -1}, "material"), ({"material": "x"}, "material"), ({"zielzeit": 0}, "zielzeit"), ({"zielzeit": 9601}, "zielzeit"),
                          ({"hintergrund": 1}, "hintergrund"), ({"aussehen": []}, "aussehen"),
                          ({"aussehen": {"boden": [5]}}, "boden"), ({"aussehen": {"wand": []}}, "wand"),
                          ({"teile": 5}, "teile"), ({"teile": [{"x": 1, "y": 2, "z": 3}]}, "teile")):
            with self.assertRaises(curve.CurveError) as e:
                curve.road_props(dict(self.strasse, **bad))
            self.assertEqual(len(e.exception.messages), 1, bad)
            self.assertIn(text, e.exception.messages[0])

    def test_sampling(self):
        """A circle of four points: pieces of the same length, none longer than 1024, turning at most 20 degrees."""
        r, k = 5.0, 5.0 * 0.5523
        dirs = [(1, 0), (0, -1), (-1, 0), (0, 1)]
        ring = [((16 + r * x, -16 + r * y, 4.0), (16 + r * x + k * -y, -16 + r * y + k * x, 4.0),
                 (16 + r * x + k * y, -16 + r * y + k * -x, 4.0), 1.0) for x, y in dirs]
        line = curve.sample_line(ring, True)
        out, errors = self.back([("Straße", True, line)])
        self.assertEqual(errors, [])
        got = self.road.read(out)
        steps = [math.dist(a[:2], b[:2]) for a, b in zip(got.points, got.points[1:] + got.points[:1])]
        self.assertTrue(700 < min(steps) and max(steps) <= 1024 and max(steps) - min(steps) < 60, steps)
        self.assertTrue(all(abs(math.dist(p[:2], (16000, 16000)) - 5000) < 10 for p in got.points))

    def test_sampling_leaves_straight_and_short_pieces_alone(self):
        samples = self.curve()
        self.assertEqual(curve.sample_line(controls(samples), True), samples)
        far = [((0.0, 0.0, 0.0), None, None, 1.0), ((3.0, 0.0, 0.0), None, None, 2.0)]
        line = curve.sample_line(far, False)
        self.assertEqual([round(co[0], 3) for co, _ in line], [0.0, 0.75, 1.5, 2.25, 3.0])
        self.assertEqual([round(radius, 3) for _, radius in line], [1.0, 1.25, 1.5, 1.75, 2.0])

    def test_tight_bend_gets_more_points(self):
        """A right angle of radius 600 at width 800 is a road that can be driven, not a corner."""
        points, k = [], 0.6 * 0.5523
        for (x, y), (dx, dy) in (((10, -10), (0, 1)), ((20, -10), (1, 0)), ((20, -20), (0, -1)), ((10, -20), (-1, 0))):
            ex, ey = dy, -dx                                    # clockwise: in along d, out along e
            a, b = (x - .6 * dx, y - .6 * dy, 4.0), (x + .6 * ex, y + .6 * ey, 4.0)
            points += [(a, a, (a[0] + k * dx, a[1] + k * dy, 4.0), 1.0), (b, (b[0] - k * ex, b[1] - k * ey, 4.0), b, 1.0)]
        out, errors = self.back([("Straße", True, curve.sample_line(points, True))])
        self.assertEqual(errors, [])
        self.assertLess(len(self.road.read(out).points), 80)

    def test_rounded_crest(self):
        """A hill of points with smooth handles gets no kink of more than 10 degrees, one that the user drew stays."""
        def kinks(line):
            ups = [math.degrees(math.atan2(q[2] - p[2], math.dist(p[:2], q[:2])))
                   for (p, _), (q, _) in zip(line, line[1:])]
            return max(abs(a - b) for a, b in zip(ups, ups[1:]))
        for high in (.5, 1.0, 2.0):
            places = [(0.0, 0.0, 0.0), (4.0, 0.0, 0.0), (6.5, 0.0, high), (9.0, 0.0, 0.0), (13.0, 0.0, 0.0)]
            hill = [(co, *curve.auto_handles(places[max(i - 1, 0)], co, places[min(i + 1, 4)]), 1.0)
                    for i, co in enumerate(places)]
            line = curve.sample_line(hill, False)
            self.assertLessEqual(kinks(line), 10)
            self.assertLess(len(line), 60)
        sharp = [(co, co, co, 1.0) for co in places]
        self.assertGreater(kinks(curve.sample_line(sharp, False)), 60)

    # ---- few points

    def fit(self, strasse):
        """(points as Blender keeps them [[index, point, types]], what the curve remembers)"""
        points = [[i, tuple(tuple(f32(c) for c in q) for q in p[:3]) + (f32(p[3]),), kinds]
                  for i, p, kinds in curve.fit_curve(strasse)]
        return points, curve.curve_marks(strasse, [i for i, _, _ in points], [p for _, p, _ in points])

    def moved(self, points, k, by):
        """The points after k was moved, with the handles that Blender then gives the automatic ones."""
        places = [p[0] for _, p, _ in points]
        places[k] = tuple(c + d for c, d in zip(places[k], by))
        out = []
        for m, (i, (_, left, right, radius), kinds) in enumerate(points):
            if m == k:
                left, right = (tuple(c + d for c, d in zip(q, by)) for q in (left, right))
            if kinds[0] == "AUTO":
                left, right = curve.auto_handles(places[m - 1], places[m], places[(m + 1) % len(places)])
            out.append([i, (places[m], left, right, radius), kinds])
        return out

    def drawn(self, points, known, old):
        out, errors = self.back([("Straße", True, curve.sample_line([p for _, p, _ in points], True, known))],
                                curve.road_props(old), old)
        self.assertEqual(errors, [])
        return out

    def off(self, a, b):
        """How far the cross-sections of a are from the line through those of b: (in plan view, in height)."""
        a, b = ([(p["x"], p["y"], p["z"]) for p in s["punkte"]] for s in (a, b))
        worst = [0, 0]
        for x, y, z in a:
            (far, t), p, q = min((curve._aside(p, q, x, y), p, q) for p, q in zip(b, b[1:] + b[:1]))
            worst = [max(worst[0], far), max(worst[1], abs(p[2] + (q[2] - p[2]) * t - z))]
        return worst

    def test_few_points(self):
        points, known = self.fit(self.strasse)
        self.assertLessEqual(len(points), 8)
        self.assertEqual(points[0][0], 0)
        self.assertLessEqual({k for _, _, kinds in points for k in kinds}, {"AUTO", "ALIGNED"})
        self.assertEqual(self.drawn(points, known, self.strasse), self.strasse)     # untouched: number for number
        again = self.drawn(points, None, self.strasse)                              # what the curve itself says
        self.assertLess(self.off(self.strasse, again)[0], 45)   # 25, and what a straight cuts off a bend
        self.assertLess(self.off(again, self.strasse)[0], 60)

    def test_drag_any_point(self):
        points, known = self.fit(self.strasse)
        for k in range(len(points)):
            a, b = points[k - 1][1][0], points[(k + 1) % len(points)][1][0]
            x, y, _ = curve._unit((b[0] - a[0], b[1] - a[1], 0.0))
            for dx, dy in ((x, y), (-x, -y), (y, -x), (-y, x)):
                self.road.read(self.drawn(self.moved(points, k, (1.5 * dx, 1.5 * dy, 0.0)), known, self.strasse))

    def test_rest_stays(self):
        """Where nobody changed the curve the points of the file stay; moved as a whole they move."""
        points, known = self.fit(self.strasse)
        out = self.drawn(self.moved(points, 2, (0.7, 0.0, 0.3)), known, self.strasse)["punkte"]
        begin = points[4][0]
        self.assertEqual(out[-(34 - begin):], self.strasse["punkte"][begin:])
        whole = [[i, tuple((x + 1.0, y, z + 0.5) for x, y, z in p[:3]) + p[3:], kinds] for i, p, kinds in points]
        self.assertEqual(self.drawn(whole, known, self.strasse)["punkte"],
                         [dict(p, x=p["x"] + 1000, z=p["z"] - 500) for p in self.strasse["punkte"]])

    def test_five_cycles(self):
        """Change, export, import, export: the same file, and what was not changed does not wander."""
        now = self.strasse
        for n in range(5):
            points, known = self.fit(now)
            k = min(range(len(points)), key=lambda k: abs(now["punkte"][points[k][0]]["x"] - 15886))
            now = self.drawn(self.moved(points, k, (0.4 * (-1) ** n, 0.2 * (-1) ** n, 0.1 * (-1) ** n)), known, now)
            self.road.read(now)
            again, known = self.fit(now)
            self.assertEqual(self.drawn(again, known, now), now)
            left = [p for p in self.strasse["punkte"] if p["x"] < 7000]
            self.assertEqual([p for p in now["punkte"] if p["x"] < 7000], left)
        # even drawn anew from its curve every time
        now = self.strasse
        for n in range(5):
            now = self.drawn(self.fit(now)[0], None, now)
        self.assertLess(max(self.off(now, self.strasse)[0], self.off(self.strasse, now)[0]), 75)

    def test_sharp_road_keeps_more(self):
        """Corners, a kink in the slope and a step in the width by hand."""
        ps = [(3000 + 1000 * k, 3000) for k in range(6)] + [(8000, 3000 + 1000 * k) for k in range(1, 6)]
        ps += [(8000 - 1000 * k, 8000) for k in range(1, 6)] + [(3000, 8000 - 1000 * k) for k in range(1, 5)]
        ps = [{"x": x, "y": y, "z": -4000, "breite": 800} for x, y in ps]
        j = dict(self.strasse, punkte=ps)
        points, known = self.fit(j)
        self.assertEqual(len(points), 4)
        self.assertEqual(max(self.off(j, self.drawn(points, None, j))), 0)
        ps[2]["z"] = ps[3]["z"] = -4600
        ps[7]["breite"] = 1100
        self.road.read(j)
        points, known = self.fit(j)
        self.assertTrue({1, 2, 3, 4, 6, 7, 8} <= {i for i, _, _ in points}, points)
        again = self.drawn(points, None, j)
        self.assertLess(max(self.off(j, again) + self.off(again, j)), 26)
        self.assertIn(ps[7], again["punkte"])
        self.assertEqual(self.drawn(points, known, j), j)

    def test_place_of_an_error(self):
        self.strasse["punkte"][15]["breite"] = 300
        with self.assertRaises(self.road.RoadError) as e:
            self.road.read(self.strasse)
        self.assertEqual(curve.error_place(e.exception.messages, self.strasse["punkte"]),
                         curve.to_view((12486, 19400, -4194)))
        self.assertIsNone(curve.error_place(["Die Runde ist 5 lang."], self.strasse["punkte"]))
        self.assertIsNone(curve.error_place(["Punkt 99 bei (1, 2): x"], self.strasse["punkte"]))


class PlaceTest(unittest.TestCase):
    def test_there_and_back(self):
        self.assertEqual(curve.to_view((12345, 678, -4194)), (12.345, -0.678, 4.194))
        self.assertEqual(curve.from_view((12.345, -0.678, 4.194)), [12345, 678, -4194])

    def test_not_a_number(self):
        for bad in (math.nan, math.inf, "1", None):
            with self.assertRaises(curve.CurveError) as e:
                curve.from_view((1.0, bad, 0.0))
            self.assertEqual(len(e.exception.messages), 1)


class SettleTest(unittest.TestCase):
    """Anchors: (co, left, right, radius, (type of the left handle, of the right one))."""
    def test_settle_moves_automatic_handles_only(self):
        anchors = [(*p, kinds) for _, p, kinds in curve.fit_curve(road.oval())]
        self.assertIn(("AUTO", "AUTO"), [a[4] for a in anchors])
        moved = [((a[0][0] + 1, *a[0][1:]), *a[1:]) if i == 0 else a for i, a in enumerate(anchors)]
        got = curve.settle(moved)
        for i, a in enumerate(moved):
            if a[4] == ("AUTO", "AUTO"):
                self.assertEqual(got[i][1:3], curve.auto_handles(moved[i - 1][0], a[0], moved[(i + 1) % len(moved)][0]))
            else:
                self.assertEqual(got[i], a)
        self.assertEqual([a[0] for a in got], [a[0] for a in moved])

    def test_settle_keeps_free_handles(self):
        for kind in ("FREE", "ALIGNED"):
            a = [((0., 0., 0.), (-1., 0., 0.), (0., 2., 0.), 1., (kind, kind))] * 3
            self.assertEqual(curve.settle(a), a)

    def test_settle_straightens_a_corner(self):
        o = (9., 9., 9.)
        a = [((0., 0., 0.), o, o, 1., ("VECTOR", "FREE")), ((3., 0., 0.), o, o, 1., ("AUTO", "VECTOR")),
             ((3., 3., 0.), o, o, 1., ("VECTOR", "VECTOR"))]
        got = curve.settle(a)
        self.assertEqual(got[0][1:3], ((1., 1., 0.), o))
        self.assertEqual(got[1][1], curve.auto_handles(a[0][0], a[1][0], a[2][0])[0])
        self.assertEqual(got[1][2], (3., 1., 0.))
        self.assertEqual(got[2][1:3], ((3., 2., 0.), (2., 2., 0.)))

    def test_settle_of_what_was_fitted(self):
        """Settled at once nothing moves, or opening a road would change it."""
        anchors = [(*p, kinds) for _, p, kinds in curve.fit_curve(road.oval())]
        self.assertEqual(curve.settle(anchors), anchors)


if __name__ == "__main__":
    unittest.main()
