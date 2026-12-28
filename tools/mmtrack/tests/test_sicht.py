"""What decor hides from the camera of the race (sicht.py)."""
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

from mmtrack import project, road, schmuck, sicht  # noqa: E402
from test_project import track  # noqa: E402
from test_schmuck import OVAL, SIZES, entry  # noqa: E402


class LookTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.look, cls.start = sicht.Look(OVAL), OVAL.at(0)

    def hints(self, art, x, y, masse=None, ueber=0, turn=0.0, **wahl):
        """x, y beside the start, as in the game."""
        e = entry(art, masse, ((self.start[0] + x) / 1000, -(self.start[1] + y) / 1000), turn, ueber, **wahl)
        return self.look.hints("X", art, schmuck.build(e, OVAL, SIZES).faces)

    def test_a_house_on_the_side_of_the_camera(self):
        size = {"breite": 1200, "laenge": 1400, "hoehe": 1500}
        got, = self.hints("haus", 0, 1100, size, dach="flach")
        self.assertRegex(got, r"^X verdeckt die Figuren auf 1\d00 Länge der Straße\. Niedriger")
        # in the game the edge of its roof just reaches the middle of the road from here (the picture of the trial)
        self.assertEqual(self.hints("haus", 0, 1300, size, dach="flach"), [])
        self.assertEqual(self.hints("haus", 0, -1100, size, dach="flach"), [])

    def test_an_arch_is_no_reason(self):
        for x in range(-2000, 2001, 500):
            self.assertEqual(self.hints("bogen", x, 0), [])

    def test_never_seen(self):
        self.assertEqual(self.hints("saeule", 0, 6000), [sicht.UNSEEN % "X"])
        self.assertEqual(self.hints("saeule", 0, -1500), [])
        self.assertEqual(self.hints("boden", 0, 0), [])

    def test_in_the_way(self):
        self.assertEqual(self.hints("kiste", 0, 0), [sicht.THROUGH % "X"])
        self.assertEqual(self.hints("kiste", 0, 0, {"breite": 100, "laenge": 100, "hoehe": 100}, 700), [])
        self.assertEqual(self.hints("kiste", 0, 0, {"breite": 100, "laenge": 100, "hoehe": 100}, 600), [sicht.THROUGH % "X"])

    def test_how_far_a_wall_hides(self):
        """A wall across the view, 1500 high: what is less than 0.66 * 1500 behind it is hidden."""
        x, y, z = self.start
        for back in range(100, 1500, 100):
            d = back / 2 ** .5
            a, b = ([round(x - d + k), round(y + d + k)] for k in (-700, 700))
            faces = [{"v": [[*a, z - 1500], [*b, z - 1500], [*b, z], [*a, z]]}]
            hidden = any(begin <= 0 <= end or begin <= OVAL.length <= end for begin, end in self.look.hides(faces))
            if abs(back - 2457 / 3686 * 1400) > 200:
                self.assertEqual(hidden, back < 2457 / 3686 * 1400, back)

    def test_the_picture_is_that_of_the_game(self):
        """The figure is in its middle, and a place that the camera sees at the rim is at the rim."""
        self.assertAlmostEqual(sicht.ACROSS, 1 / 3, 3)
        x, y, z = self.start
        deep = (2457 ** 2 + 3686 ** 2) ** .5
        for far, seen in ((deep / 3 * .95, True), (deep / 3 * 1.4, False)):
            p = [round(x + far / 2 ** .5), round(y + far / 2 ** .5), z - 100]
            look = sicht.Look(OVAL)
            view, = look.views.values()
            view.places = view.places[:1]
            self.assertEqual(look.seen([{"v": [p, p, p]}]), seen, far)

    def test_in_the_editor(self):
        x, y, _ = self.start
        p = project.Project(track(road.oval(), images={"muster_" + n: {"file": "x.png", "size": [128, 128]} for n in ("holz", "karo")}), None)
        state = dict(p.state(), deko=[entry("kiste", mitte=(x / 1000, -y / 1000)), entry("schild", mitte=(28.0, -8.0))])
        got = [(m["text"], m["deko"]) for m in p.follow(state, None)["hinweise"] if "deko" in m]
        self.assertEqual(got, [(sicht.THROUGH % "Kiste 1", [0]), (sicht.UNSEEN % "Schild 1", [1])])

    def test_fast(self):
        big = road.oval()
        for q in big["punkte"]:
            q["x"], q["y"] = 16000 + round((q["x"] - 10486) * 2.3), 16000 + round((q["y"] - 22000) * 4)
        big["punkte"] = [{k: a[k] + (b[k] - a[k]) * i // 4 for k in a} for a, b in zip(
            big["punkte"], big["punkte"][1:] + big["punkte"][:1]) for i in range(4)]
        r = road.survey(big)[0]
        parts = [schmuck.build(entry(list(schmuck.PARTS)[i % 9], mitte=(4 + .24 * i, -4.0 - i * 7 % 25)), r, SIZES).faces
                 for i in range(100)]
        begin = time.perf_counter()
        look = sicht.Look(r)
        for f in parts:
            look.hints("X", "haus", f)
        took = time.perf_counter() - begin
        self.assertLess(took, .5)
        if os.environ.get("MMTRACK_ZEITEN"):
            print(int(r.length), took)


if __name__ == "__main__":
    unittest.main()
