import copy
import math
import os
import random
import sys
import unittest
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

from mmtrack import road  # noqa: E402

SQUARE = [(5000, 5000), (9800, 5000), (9800, 9800), (5000, 9800)]
# the lower side comes up to 900 below the upper one: 800 of road and two walls of 100 do not fit
WAIST = [(5000, 5000), (13000, 5000), (13000, 8000), (11000, 8000), (11000, 5900), (8000, 5900), (8000, 8000),
         (5000, 8000)]


def strasse(points, links=True, rechts=True):
    return {"punkte": [dict(zip(("x", "y", "z", "breite"), p)) for p in points],
            "wand": {"hoehe": 500, "links": links, "rechts": rechts}}


def loop(corners, step=800, z=lambda x, y: -4000, breite=800):
    """Points every step along the sides of a polygon whose sides are parallel to the axes."""
    out = []
    for (x, y), (u, v) in zip(corners, corners[1:] + corners[:1]):
        n = -(-max(abs(u - x), abs(v - y)) // step)
        out += [(x + (u - x) * k // n, y + (v - y) * k // n) for k in range(n)]
    return [(x, y, z(x, y), breite) for x, y in out]


def area(ring):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1]))


def off_line(p, a, b):
    """Distance in x/y of p from the straight line a-b."""
    return abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / math.dist(a[:2], b[:2])


def messages(j):
    try:
        road.read(j)
    except road.RoadError as e:
        return e.messages
    return []


def circle(wall):
    """Every direction occurs in it."""
    j = strasse([(round(16000 + 5000 * math.cos(k * math.pi / 24)), round(16000 + 5000 * math.sin(k * math.pi / 24)), 0, 800)
                 for k in range(48)])
    j["wand"]["hoehe"] = wall
    return j


class Shape(unittest.TestCase):
    def test_walls_before_the_figures_are_drawn_low(self):
        r = road.read(circle(500))
        seen = r.seen_heights()
        for side in road.SIDES:
            self.assertAlmostEqual(min(seen[side]), road.FRONT, delta=1)
            self.assertEqual(max(seen[side]), 500)
            steps = [abs(a - b) for a, b in zip(seen[side], seen[side][1:] + seen[side][:1])]
            self.assertLess(max(steps), 200)                    # it rises little by little
            edge = r.left if side == "links" else r.right
            near = min(range(48), key=lambda i: edge[i][0] - edge[i][1])            # where the camera stands
            outside = math.dist(edge[near][:2], (16000, 16000)) > 5000
            self.assertEqual(seen[side][near] < 130, outside)

    def test_low_walls_stay_as_they_are(self):
        self.assertEqual({h for v in road.read(circle(100)).seen_heights().values() for h in v}, {100})
        self.assertEqual(list(road.read(strasse(loop(SQUARE), links=False)).seen_heights()), ["rechts"])

    def test_bodies_of_the_walls_do_not_change(self):
        r = road.read(circle(500))
        self.assertEqual({high for _, _, _, _, high in r.walls()}, {-500})

    def test_oval_is_valid(self):
        r = road.read(road.oval())
        self.assertIsInstance(r.length, Fraction)
        self.assertAlmostEqual(float(r.length), 27500, delta=50)
        self.assertEqual(len(r.floors()), len(r.points))
        self.assertEqual(len(r.walls()), 2 * len(r.points))
        self.assertIsNot(road.oval()["punkte"], road.oval()["punkte"])

    def test_edges_meet(self):
        pts = loop(SQUARE, z=lambda x, y: -4000 + (x - 5000) // 4)
        for points in (pts, pts[::-1]):
            r = road.read(strasse(points))
            n = len(points)
            self.assertEqual((len(r.left), len(r.right), r.points), (n, n, points))
            corners = [set() for _ in range(n)]
            for i, ring in r.floors():
                corners[i].update(ring)
            walls = {(i, side): set(ring) for i, side, ring, _, _ in r.walls()}
            for i in range(n):
                k = (i + 1) % n
                self.assertEqual(corners[i], {r.left[i], r.right[i], r.left[k], r.right[k]})
                for side, edge in (("links", r.left), ("rechts", r.right)):
                    shared = walls[i, side] & walls[k, side]
                    self.assertEqual(len(shared), 2)
                    self.assertIn(edge[k][:2], shared)
            self.assertTrue(all(type(v) is int for p in r.left + r.right for v in p))

    def test_left_is_left(self):
        """Seen from above (Blender has y the other way round) the left of +x is -y."""
        r = road.read(strasse(loop(SQUARE)))
        self.assertEqual((r.left[3], r.right[3]), ((7400, 4600, -4000), (7400, 5400, -4000)))

    def test_width_in_a_bend(self):
        r = road.read(strasse(loop(SQUARE)))
        self.assertEqual(r.points[6][:2], (9800, 5000))
        for i in (5, 6):
            for a, b in ((r.left, r.right), (r.right, r.left)):
                self.assertAlmostEqual(off_line(a[6], b[i], b[i + 1]), 800, delta=2)
        for i, side, ring, _, _ in r.walls():
            edge = r.left if side == "links" else r.right
            a, b = edge[i], edge[(i + 1) % len(edge)]
            for p in ring:
                if p not in (a[:2], b[:2]):
                    self.assertAlmostEqual(off_line(p, a, b), 100, delta=2)

    def test_turning(self):
        for points in (loop(SQUARE), loop(SQUARE)[::-1]):
            r = road.read(strasse(points))
            self.assertTrue(all(area(ring) > 0 for _, ring in r.floors()))
            self.assertTrue(all(area(ring) < 0 for _, _, ring, _, _ in r.walls()))

    def test_slope_is_split(self):
        r = road.read(strasse(loop(SQUARE, z=lambda x, y: -4000 + (x - 5000) // 4)))
        pieces = {}
        for i, ring in r.floors():
            pieces.setdefault(i, []).append(ring)
        self.assertEqual([len(v) for v in pieces[3]], [4])          # a slope between two parallel edges is flat
        self.assertEqual([len(v) for v in pieces[6]], [4])          # level behind the corner
        self.assertEqual([len(v) for v in pieces[5]], [3, 3])       # up to the slanting edge in the corner
        self.assertTrue(all(area(ring) > 0 for ring in pieces[5]))

    def test_walls(self):
        r = road.read(strasse(loop(SQUARE, z=lambda x, y: -4000 + (x - 5000) // 4), links=False))
        self.assertEqual({side for _, side, _, _, _ in r.walls()}, {"rechts"})
        i, _, ring, low, high = r.walls()[3]
        self.assertEqual((i, len(ring), low, high), (3, 4, -3200, -3900))
        self.assertEqual(road.read(strasse(loop(SQUARE), False, False)).walls(), [])

    def test_along(self):
        r = road.read(strasse(loop(SQUARE)))
        self.assertEqual((r.length, r.at(0), r.way(0)), (19200, (5450, 5000, -4000), (4096, 0)))
        for s, p, w in ((100, (5550, 5000), (4096, 0)), (-1000, (5000, 5550), (0, -4096)),
                        (Fraction(8701, 2), (9800, 5000), (0, 4096)), (4351.4, (9800, 5001), (0, 4096))):
            for lap in (-1, 0, 2):
                self.assertEqual((r.at(s + lap * r.length)[:2], r.way(s + lap * r.length)), (p, w))
        wide = [p[:3] + (800 + 100 * (i == 4),) for i, p in enumerate(loop(SQUARE))]
        self.assertEqual(road.read(strasse(wide)).width(3200 - 450 - 400), 850)


class Start(unittest.TestCase):
    def straight(self, r):
        self.assertEqual({r.way(s) for s in range(-449, 450)}, {r.way(0)})
        self.assertGreaterEqual(min(r.width(s) for s in range(-449, 450)), 700)

    def test_start_on_straight(self):
        points = [tuple(p.values()) for p in road.oval()["punkte"]]
        for shift in range(len(points)):
            for turned in (1, -1):
                self.straight(road.read(strasse((points[shift:] + points[:shift])[::turned])))
        points = loop(SQUARE, 600)
        for changed in (points[1:], points[1:][::-1], points[7:] + points[:7]):
            self.straight(road.read(strasse(changed)))

    def test_start_is_wide(self):
        points = [(x, y, z, 800 if y == 9800 else 600) for x, y, z, _ in loop(SQUARE)]
        r = road.read(strasse(points))
        self.assertEqual((r.at(0)[1], r.way(0)), (9800, (-4096, 0)))
        self.straight(r)


class Errors(unittest.TestCase):
    def one(self, points, *parts, **walls):
        got = messages(strasse(points, **walls))
        self.assertEqual(len(got), 1, got)
        for part in parts:
            self.assertIn(part, got[0])

    def changed(self, i, **new):
        points = loop(SQUARE)
        points[i] = tuple(new.get(k, v) for k, v in zip(("x", "y", "z", "breite"), points[i]))
        return points

    def test_width(self):
        self.one(self.changed(15, breite=399), "Punkt 16 bei (7400, 9800)", "399", "400")
        self.one(self.changed(15, breite=3001), "Punkt 16 bei (7400, 9800)", "3001", "3000")
        for breite in (400, 1500):
            self.assertEqual(messages(strasse(self.changed(15, breite=breite))), [])

    def test_width_at_start(self):
        self.one(loop(SQUARE, breite=699), "Start", "Punkt 1 bei (5000, 5000)", "700", "699")

    def test_inner_edge(self):
        big = [(5000, 5000), (15000, 5000), (15000, 15000), (5000, 15000)]
        points = [p[:3] + (2200 if p[:2] == (15000, 5000) else 800,) for p in loop(big)]
        self.one(points, "Punkt 14 bei (15000, 5000)", "Innenrand")
        there = [(5000 + 500 * k, 5000, -4000, 800) for k in range(16)]
        self.assertTrue(any("Innenrand" in m for m in messages(strasse(there + there[-2:0:-1]))))

    def test_one_message_per_place(self):
        """Many points in a bend that is too tight, here at the end of the line: one message, not one per point."""
        r = 300
        bend = [(5000 + r - r * a // 65, 5000 + r - r * b // 65) for a, b in ((65, 0), (63, 16), (56, 33), (33, 56),
                                                                              (16, 63), (0, 65))]
        points = bend + [p[:2] for p in loop(SQUARE) if p[:2] != (5000, 5000)]
        for k in (0, 3):
            self.one([(*p, -4000, 800) for p in points[k:] + points[:k]], "Innenrand")

    def test_steep(self):
        self.one(self.changed(4, z=-4801), "Punkt 4 bei (7400, 5000)", "steil")
        self.assertEqual(messages(strasse(self.changed(4, z=-4800))), [])

    def test_too_near(self):
        heights = (lambda x, y: -4000), (lambda x, y: -4000 - (8000 - y) // 4)
        for z in heights:
            self.one(loop(WAIST, z=z), "Punkt", ", 5000)", ", 5900)", "zu nah")
            self.assertEqual(messages(strasse(loop(WAIST, z=z), False, False)), [])

    def test_bends_are_not_too_near(self):
        points = [tuple(p.values()) for p in road.oval()["punkte"]]
        self.assertEqual(messages(strasse([p[:3] + (3000,) for p in points])), [])

    def test_place(self):
        far = [(x + 22201, y, z, b) for x, y, z, b in loop(SQUARE)]
        got = messages(strasse(far))
        self.assertEqual(len(got), 7)
        self.assertIn("Punkt 7 bei (32001, 5000)", got[0])
        self.assertIn("32000", got[0])
        self.assertTrue(messages(strasse([(x - 4501, y, z, b) for x, y, z, b in loop(SQUARE)])))
        self.assertTrue(any("-20000" in m for m in messages(strasse(loop(SQUARE, z=lambda x, y: -20001)))))
        self.assertTrue(any("bis 0" in m for m in messages(strasse(loop(SQUARE, z=lambda x, y: 1)))))
        rim = [(x + 22200, y, z, 1600) for x, y, z, _ in loop(SQUARE, 1000)]
        self.assertTrue(all("Rand" in m for m in messages(strasse(rim))))
        self.assertTrue(messages(strasse(rim)))

    def test_lap(self):
        self.one(loop([(5000, 5000), (7900, 5000), (7900, 8000), (5000, 8000)]), "11800", "12000")

        def comb(teeth):
            """Up and down side by side, and back below."""
            out = [(1000, 1000)]
            for x in range(3000, 3000 + 4000 * teeth, 4000):
                out += [(x, 1000), (x, 12000), (x + 2000, 12000), (x + 2000, 1000)]
            return loop(out + [(x + 4000, 1000), (x + 4000, 14000), (1000, 14000)], 1000)
        self.assertEqual(road.read(strasse(comb(4))).length, 150000)
        self.one(comb(5), "Runde", "180000", "160000")

    def test_spacing(self):
        points = loop(SQUARE)
        self.one(points[:3] + points[4:], "Punkt 3 bei (6600, 5000)", "Punkt 4 bei (8200, 5000)", "1600", "1024")
        self.one(points[:3] + points[2:], "Punkt 3 bei (6600, 5000)", "Punkt 4", "derselben Stelle")

    def test_few_points(self):
        self.assertTrue(any("7 Punkte" in m and "8" in m for m in messages(strasse(loop(SQUARE)[:7]))))
        self.assertTrue(messages(strasse([])))

    def test_broken(self):
        good = strasse(loop(SQUARE))
        for path, value in ((("punkte", 2, "x"), "6000"), (("punkte", 2, "z"), True), (("punkte", 2, "breite"), None),
                            (("punkte", 2, "y"), 5000.0), (("punkte", 2), 7), (("punkte",), {}), (("wand",), None),
                            (("wand", "hoehe"), True), (("wand", "hoehe"), 0), (("wand", "hoehe"), 3001),
                            (("wand", "links"), 1), (("wand", "rechts"), "ja")):
            for missing in (False, True):
                j = copy.deepcopy(good)
                at = j
                for k in path[:-1]:
                    at = at[k]
                if not missing:
                    at[path[-1]] = value
                elif isinstance(at, dict):
                    del at[path[-1]]
                else:
                    continue
                got = messages(j)
                self.assertEqual(len(got), 1, (path, value, missing, got))
                self.assertIn("Punkt 3" if len(path) > 1 and path[0] == "punkte" else path[-1], got[0])
        for j in (None, [], "strasse"):
            self.assertEqual(len(messages(j)), 1)

    def test_height(self):
        """z at any place on the road, None beside it."""
        r = road.read(road.oval())
        self.assertEqual([r.height(10500, y) for y in (24199, 24200, 24600, 25000, 25001)],
                         [None, -4194, -4194, -4194, None])
        self.assertIsNone(r.height(10500, 22000))
        points = [tuple(p.values()) for p in road.oval()["punkte"]]
        points[1] = points[1][:2] + (-4594, 800)
        r = road.read(strasse(points))
        self.assertEqual([r.height(x, y) for x, y in ((10086, 24600), (10486, 24500), (10886, 24700))],
                         [-4194, -4394, -4594])

    def test_two_at_once(self):
        points = self.changed(15, breite=300)
        points[4] = points[4][:2] + (-4900, 800)
        got = messages(strasse(points))
        self.assertEqual(len(got), 2, got)
        self.assertIn("Punkt 16", got[0])
        self.assertIn("steil", got[1])

    def test_random(self):
        """Whatever comes in, there is a road with convex pieces or a RoadError; the same one every time."""
        rnd, good = random.Random(17), 0
        base = [tuple(p.values()) for p in road.oval()["punkte"]]
        for n in range(200):
            far = rnd.choice((20, 100, 300))
            j = strasse([(x + rnd.randint(-far, far), y + rnd.randint(-far, far), z + rnd.randint(-far, far),
                          rnd.randint(500, 1200)) for x, y, z, _ in base], rnd.random() < .5, rnd.random() < .5)
            try:
                r = road.read(j)
            except road.RoadError:
                continue
            good += 1
            again = road.read(j)
            self.assertEqual((r.floors(), r.walls(), r.at(0)), (again.floors(), again.walls(), again.at(0)))
            for ring in [f[1] for f in r.floors()] + [w[2][::-1] for w in r.walls()]:
                self.assertTrue(all(road._turn(ring[k - 2], ring[k - 1], ring[k]) > 0 for k in range(len(ring))))
            self.assertGreaterEqual(r.width(0), 700)
        self.assertGreater(good, 50)


class SurveyTest(unittest.TestCase):
    """The shape of a road together with its faults, for somebody who is still drawing it."""
    def places(self, s):
        got, problems = road.survey(s)
        self.assertIsNotNone(got)
        with self.assertRaises(road.RoadError) as e:
            road.read(s)
        self.assertEqual(e.exception.messages, [p.text for p in problems])
        return [p.places for p in problems]

    def test_sound_road(self):
        got, problems = road.survey(road.oval())
        self.assertEqual((got.points, problems), (road.read(road.oval()).points, []))

    def test_survey_gives_shape_and_faults(self):
        s = road.oval()
        s["punkte"][5]["breite"] = 300
        self.assertEqual(self.places(s), [[5]])
        self.assertEqual(len(road.survey(s)[0].points), 34)

    def test_survey_without_a_shape(self):
        s = road.oval()
        s["punkte"][1] = dict(s["punkte"][0])
        got, problems = road.survey(s)
        self.assertIsNone(got)
        self.assertEqual(problems[0].places, [0, 1])
        s = road.oval()
        s["punkte"][33] = dict(s["punkte"][0])                  # over the seam
        self.assertEqual(road.survey(s)[1][0].places, [33, 0])
        s["punkte"] = s["punkte"][:3]
        self.assertEqual([p.places for p in road.survey(s)[1]], [[]])

    def test_survey_of_nonsense(self):
        for s in (None, {}, {"punkte": 3, "wand": []},
                  {"punkte": [], "wand": {"hoehe": 1, "links": True, "rechts": True}}):
            got, problems = road.survey(s)
            self.assertIsNone(got)
            self.assertTrue(problems)
        s = road.oval()
        s["punkte"][4]["x"] = "5"
        self.assertEqual([p.places for p in road.survey(s)[1]], [[4]])

    def test_lap_has_no_place(self):
        s = road.oval()
        for p in s["punkte"]:
            p.update(x=8000 + p["x"] // 3, y=8000 + p["y"] // 3)
        got, problems = road.survey(s)
        self.assertIn([], [p.places for p in problems if "Runde" in p.text])

    def test_too_tight(self):
        s = strasse(loop(SQUARE))
        s["punkte"][6]["breite"] = 3000                         # at the corner
        self.assertIn([6], self.places(s))

    def test_too_steep(self):
        s = road.oval()
        s["punkte"][15]["z"] -= 1500
        self.assertEqual(self.places(s), [[14, 16]])

    def test_too_near(self):
        for (i, j) in self.places(strasse(loop(WAIST))):
            a, b = (loop(WAIST)[k] for k in (i, j))
            self.assertLess(math.dist(a[:2], b[:2]), 1500)

    def test_figure_of_eight(self):
        s = strasse([(round(16000 + 8000 * math.sin(k * math.tau / 80)), round(16000 + 5000 * math.sin(2 * k * math.tau / 80)),
                      -4000, 800) for k in range(80)])
        self.assertTrue(any(len(p) == 2 for p in self.places(s)))

    def test_any_whole_numbers(self):
        """Whatever is drawn: a shape or a message, never an error of another kind."""
        rnd = random.Random(18)
        for n in (7, 8, 12) * 40:
            s = strasse([tuple(rnd.choice((rnd.randint(-32768, 32767), 0, 5000, 5001)) for _ in range(4)) for _ in range(n)])
            got, problems = road.survey(s)
            self.assertTrue(got or problems)


if __name__ == "__main__":
    unittest.main()
