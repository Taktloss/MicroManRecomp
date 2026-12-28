"""Surfaces that change along the road: strasse["belag"]."""
import copy
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

from mmtrack import base, gt, images, menu, road, spatial, trackdir  # noqa: E402
from test_base import OVAL, stock  # noqa: E402

N = len(OVAL["punkte"])


def at(i, **parts):
    p = OVAL["punkte"][i % N]
    return {"ab": [p["x"] + 30, p["y"] - 20, p["z"]], **parts}


def oval(*belag):
    return dict(copy.deepcopy(OVAL), belag=list(belag))


def plain(part, i):
    styles = OVAL["aussehen"][part]
    return styles[i % len(styles)]


class StylesTest(unittest.TestCase):
    def test_a_surface_goes_on_to_the_next_change(self):
        got = road.styles(oval(at(9, boden="strecke"), at(5, boden="bild:holz")))
        self.assertEqual(got["boden"], ["bild:holz" if 5 <= i < 9 else plain("boden", i) for i in range(N)])
        self.assertEqual(got["wand"], [plain("wand", i) for i in range(N)])

    def test_it_goes_on_past_the_first_point(self):
        got = road.styles(oval(at(N - 2, boden="farbe:000001"), at(3, wand="farbe:000002"), at(4, boden="strecke")))
        self.assertEqual([i for i, s in enumerate(got["boden"]) if s == "farbe:000001"], [0, 1, 2, 3, N - 2, N - 1])
        self.assertEqual(set(got["wand"]), {"farbe:000002"})

    def test_without(self):
        for s in (OVAL, oval()):
            self.assertEqual(road.styles(s), {part: [plain(part, i) for i in range(N)] for part in ("boden", "wand")})
        self.assertEqual(road.styles({"punkte": OVAL["punkte"]}), road.styles(OVAL))

    def test_the_height_counts(self):
        """At a crossing the nearer one of the two roads is meant."""
        s = oval()
        s["punkte"][20] = dict(s["punkte"][5], z=-6000)
        for z, want in ((-4194, 5), (-6000, 20)):
            p = s["punkte"][5]
            s["belag"] = [{"ab": [p["x"], p["y"], z], "boden": "bild:a"},
                          {"ab": [s["punkte"][want + 1][k] for k in "xyz"], "boden": "strecke"}]
            self.assertEqual([i for i, v in enumerate(road.styles(s)["boden"]) if v == "bild:a"], [want])


class BuildTest(unittest.TestCase):
    def drawn(self, s, **more):
        payload = gt.read(base.build(stock(), s, **more)).chunk(0, 0).payload
        starts = {q for x in spatial.sections(payload) for q in x.list_starts()}
        return [p for pl in gt.Geometry(payload).lists() if pl.start in starts for _, g in pl.groups for p in g]

    def test_without_belag_nothing_changes(self):
        self.assertEqual(base.build(stock(), oval()), base.build(stock(), OVAL))

    def test_the_road_shows_it(self):
        s = oval(at(5, boden="farbe:010203", wand="farbe:040506"), at(7, boden="strecke", wand="strecke"))
        polys = self.drawn(s)
        xs = {OVAL["punkte"][i]["x"] for i in (5, 6, 7)}
        for rgb in ((1, 2, 3), (4, 5, 6)):
            own = [v for p in polys if p.colors and tuple(p.colors[0]) == rgb for v in p.vertices]
            self.assertTrue(own, rgb)
            self.assertTrue(all(min(xs) - 900 < v[0] < max(xs) + 900 for v in own), rgb)

    def test_a_picture(self):
        slot = images.Slot("a", 64, 32, page=0x19, clut=0x4036, u0=8, v0=32)
        polys = self.drawn(oval(at(5, boden="bild:a"), at(6, boden="strecke")), images={"a": slot}, tile=base.COARSE)
        self.assertEqual(sum(p.clut == 0x4036 for p in polys), 4)
        self.assertEqual(trackdir._road_images(oval(at(5, wand="bild:b", boden="bild:a"))), {"a", "b"})

    def test_broken_entries_are_named(self):
        for belag, text in ((5, "belag muss eine Liste"), ([5], "Eintrag 1"), ([at(1, boden="strecke"), {"boden": "strecke"}], "Eintrag 2"),
                            ([{"ab": [1, 2], "boden": "strecke"}], "Eintrag 1"), ([at(1)], "Eintrag 1"),
                            ([at(1, boden=5)], "Eintrag 1"), ([at(1, boden="gibtsnicht")], "belag: boden: Stil gibtsnicht"),
                            ([at(1, wand="farbe:xyz")], "belag: wand"), ([at(1, boden="bild:weg")], "belag: boden: Bild weg")):
            with self.assertRaises(road.RoadError, msg=belag) as e:
                base.build(stock(), dict(OVAL, belag=belag))
            self.assertIn(text, " ".join(e.exception.messages))
            trackdir._road_images(dict(OVAL, belag=belag))      # never fails

    def test_the_picture_for_the_menu(self):
        s, j = road.read(OVAL), {"strasse": OVAL}
        mine = {"strasse": oval(at(0, boden="farbe:ff00ff"))}
        self.assertTrue(menu.picture("", None, s, mine) != menu.picture("", None, s, j))


if __name__ == "__main__":
    unittest.main()
