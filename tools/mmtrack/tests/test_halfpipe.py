"""The half pipe: strasse["belag"] with "form"."""
import copy
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

from mmtrack import base, gt, halfpipe, project, road, stand  # noqa: E402
from mmtrack.ground import Ground  # noqa: E402
from mmtrack.sections import _normal  # noqa: E402
from synth import eight  # noqa: E402
from test_base import BEES, OVAL, stock  # noqa: E402
from test_project import through_json, track  # noqa: E402

PIPE = "halfpipe:55:500"


def oval(form=PIPE, width=1800, first=0, last=None, **wall):
    s = copy.deepcopy(OVAL)
    for p in s["punkte"]:
        p["breite"] = width
    s["wand"].update(wall)
    s["belag"] = [{"ab": [s["punkte"][i][k] for k in "xyz"], "form": f} for i, f in ((first, form), (last, "strecke")) if i is not None]
    return s


def level_at(r, s):
    return r._locate(s)[0] not in r.banks.pieces


class StyleTest(unittest.TestCase):
    def test_read(self):
        self.assertEqual(halfpipe.read("halfpipe:55:500"), (55, 500))
        for bad in ("strecke", "halfpipe", "halfpipe:55", "halfpipe:19:500", "halfpipe:56:500", "halfpipe:50:99", "halfpipe:50:601",
                    "halfpipe:5.5:500", "halfpipe:-50:500", "halfpipe:50:500:1", "halfpipe:٥٠:500", "rohr:50:500", 5, None):
            self.assertIsNone(halfpipe.read(bad), bad)

    def test_the_tangent_is_right(self):
        for a in (0, 7, 20, 45, 55, 60):
            self.assertAlmostEqual(halfpipe._tan(a), math.tan(math.radians(a)), 12)

    def test_a_wrong_one_is_an_error(self):
        with self.assertRaises(road.RoadError) as e:
            base.build(stock(), oval("halfpipe:80:500"))
        self.assertIn("Winkel 20 bis 55", str(e.exception))


class BanksTest(unittest.TestCase):
    def test_a_flat_road_has_none(self):
        s = oval("strecke")
        self.assertIsNone(road.read(s).banks)
        plain = dict(s)
        del plain["belag"]
        self.assertEqual(gt_bytes(s), gt_bytes(plain))

    def test_from_there_to_the_next_change(self):
        r = road.read(oval(first=8, last=20))
        self.assertTrue(r.banks.pieces <= set(range(8, 20)))
        self.assertEqual(round(max(r.banks.heights)), 500)
        self.assertEqual((r.banks.heights[8], r.banks.heights[20]), (0, 0))

    def test_level_at_the_start(self):
        r = road.read(oval())
        for s in range(-halfpipe.BEFORE, halfpipe.AFTER, 50):
            self.assertTrue(level_at(r, s), s)
        self.assertGreater(len(r.banks.pieces), len(r.points) / 2)

    def test_level_where_it_crosses_itself(self):
        s = eight(width=1600)
        s["belag"] = [{"ab": [s["punkte"][0][k] for k in "xyz"], "form": PIPE}]
        r = road.read(s)
        self.assertTrue(r.crossings and r.banks.pieces)
        for c in r.crossings:
            self.assertFalse(r.banks.pieces & {*c.upper, *c.lower})

    def test_every_face_can_be_ridden(self):
        """In bends and on hills too: not steeper than the game takes, edges short enough, facing up."""
        hills = oval()
        for i, p in enumerate(hills["punkte"]):
            p["z"] -= round(500 * (1 - math.cos(2 * math.pi * i / len(hills["punkte"]))))
        for s in (oval(), hills):
            faces = road.read(s).banks.faces()
            self.assertGreater(len(faces), 60)
            up = math.copysign(1, _normal(*road.read(s).floors()[0][1][:3])[2])
            for i, _, ring in faces:
                x, y, z = _normal(*ring[:3])
                self.assertGreater(z * up, 0, i)
                self.assertGreaterEqual(z * up / math.sqrt(x * x + y * y + z * z), .5, i)

    def test_it_begins_and_ends_softly(self):
        r = road.read(oval())
        for i, (a, b) in enumerate(zip(r.banks.heights, r.banks.heights[1:] + r.banks.heights[:1])):
            far = (r._sums[i + 1] - r._sums[i]) / 256
            self.assertLessEqual(abs(a - b), halfpipe.ALONG * far + halfpipe.LEAST, i)

    def test_the_middle_stays_level(self):
        r = road.read(oval())
        k = halfpipe.FACES + 1
        for i in r.banks.pieces:
            a, b = r.banks.lines[k][i], r.banks.lines[k + 1][i]
            self.assertEqual((a[2], b[2]), (r.points[i][2],) * 2)
            self.assertGreaterEqual(math.dist(a, b), 2 * halfpipe.FLAT - 3)

    def test_a_narrow_road_gets_lower_ones_and_a_hint(self):
        r = road.read(oval(width=900))
        self.assertLess(max(r.banks.heights), 499)
        texts = [str(p.text) for p in r.remarks()]
        self.assertTrue(any("zu schmal" in t and "statt 500" in t for t in texts), texts)
        needed = int(next(t for t in texts if "zu schmal" in t).rsplit(" ", 1)[1].rstrip("."))
        wide = road.read(oval(width=needed))
        self.assertEqual((round(max(wide.banks.heights)), wide.banks.narrow), (500, []))

    def test_walls_stand_higher_than_the_sides(self):
        r = road.read(oval(hoehe=300))
        for i, _, _, low, high in r.walls():
            if i in r.banks.pieces:
                self.assertGreaterEqual(r.points[i][2] - high, max(r.banks.heights[i], r.banks.heights[(i + 1) % len(r.points)]))

    def test_the_height_of_the_road_there(self):
        r = road.read(oval())
        i = max(range(len(r.points)), key=lambda i: r.banks.heights[i])
        x, y, z = r.banks.lines[1][i]
        a, b, _ = r.banks.lines[2][i]
        self.assertLess(r.height((x + a) / 2, (y + b) / 2), r.points[i][2] - 100)


def gt_bytes(s):
    return base.build(stock(), s)


class BuildTest(unittest.TestCase):
    def test_the_solid_floor_goes_up(self):
        flat, pipe = (base._parts(road.read(s)) for s in (oval("strecke"), oval()))
        self.assertGreaterEqual(len(pipe), len(flat))
        self.assertNotEqual(gt_bytes(oval()), gt_bytes(oval("strecke")))

    def test_without_walls_and_with_a_picture(self):
        for s in (oval(links=False, rechts=False), oval(links=False)):
            self.assertTrue(gt.read(gt_bytes(s)))

    def test_bees_have_none(self):
        with self.assertRaises(road.RoadError) as e:
            base.build(stock(**BEES), oval(links=False, rechts=False))
        self.assertIn("keine Halfpipe", str(e.exception))


class ProjectTest(unittest.TestCase):
    def test_the_page_gets_the_cross_sections(self):
        p = project.Project(track(oval()), None)
        state = through_json(p.state())
        self.assertIn({"form": PIPE}, [e.get("belag") for e in state["stuetzen"]])
        shape = through_json(p.shape(state))
        self.assertTrue(shape["halfpipe"])
        self.assertEqual(set(shape["stile"]), {"boden", "wand"})
        for i, (near, far) in shape["quer"].items():
            self.assertEqual((len(near), len(far)), (2 * halfpipe.FACES + 4,) * 2)
            j = str((int(i) + 1) % len(shape["mitte"]))
            if j in shape["quer"]:
                self.assertEqual(far, shape["quer"][j][0])

    def test_there_and_back(self):
        p = project.Project(track(oval("strecke")), None)
        state = through_json(p.state())
        state["stuetzen"][2]["belag"] = {"form": PIPE, "boden": "farbe:abcdef"}
        j, side = through_json(p.result(state))
        self.assertIn(PIPE, [e.get("form") for e in j["strasse"]["belag"]])
        again = project.Project(copy.deepcopy(j), side)
        self.assertEqual(through_json(again.result(through_json(again.state()))), [j, side])
        for bad in ("halfpipe:80:500", "rohr"):
            state["stuetzen"][2]["belag"] = {"form": bad}
            with self.assertRaises(project.ProjectError):
                p.shape(state)

    def test_obstacles_on_the_sides(self):
        """Where the build puts them the page shows them, and nobody takes a side for a bridge."""
        j = track(oval("halfpipe:50:400"))
        r = road.read(j["strasse"])
        i = r.banks.heights.index(max(r.banks.heights))
        a, b = (r.points[k] for k in (i, i + 1))
        x, y = (a[0] + b[0]) // 2, (a[1] + b[1]) // 2
        u, v = ((b[k] - a[k]) / math.dist(a[:2], b[:2]) for k in (0, 1))
        for size in (100, 200, 400, 600, 1000):
            for off in (0, 200, 400, 600):
                if off + size / 2 > 800:
                    continue
                cx, cy, h = x - v * off, y + u * off, size / 2
                ring = [[round(cx + p * u - q * v), round(cy + p * v + q * u)] for p, q in ((-h, -h), (h, -h), (h, h), (-h, h))]
                payload = gt.read(gt_bytes(j["strasse"])).chunk(0, 0).payload
                on, problem = stand.on_road(payload, Ground(payload), [tuple(p) for p in ring])
                self.assertIsNone(problem, (size, off))
                self.assertIsNone(on.most, (size, off))
                seen = [tuple(p) for p in ring]
                near = project.floors_near(r)(seen)
                self.assertEqual(stand.lie(seen, seen, near), (on.low, on.high, None), (size, off))
                self.assertEqual(len(stand.storeys(seen, near)[:1]), 1)


if __name__ == "__main__":
    unittest.main()
