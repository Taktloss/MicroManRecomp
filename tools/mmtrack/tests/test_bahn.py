"""The road of a circuit of the game as far as decor and hints need it (bahn.py)."""
import math
import os
import struct
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

import synth  # noqa: E402
from mmtrack import bahn, gt, schmuck, sicht  # noqa: E402
from test_schmuck import entry  # noqa: E402
from test_stand import flat, ground  # noqa: E402

LAP = [(1000, 1000, -300, 1), (5000, 1000, -300, 2), (5000, 3000, -300, 3), (1000, 3000, -300, 0)]


def nodes(places=LAP):
    return gt.read(synth.make_gt(geo=ground([flat(-300)]), nodes=places)).racing_line(0)


class BahnTest(unittest.TestCase):
    def road(self, payload=None, places=LAP):
        return bahn.Bahn(payload or ground([flat(-300)]), nodes(places))

    def test_it_follows_the_line(self):
        r = self.road()
        self.assertAlmostEqual(r.length, 12000)
        self.assertEqual([round(v) for v in r.at(0)], [1000, 1000, -300])
        self.assertEqual([round(v) for v in r.at(4500)], [5000, 1500, -300])
        u, v = r.way(4500)
        self.assertAlmostEqual(math.atan2(v, u), math.pi / 2)
        self.assertLess(max(math.dist(a[:2], b[:2]) for a, b in zip(r.points, r.points[1:])), 501)
        self.assertEqual((r.crossings, r.sides), ([], ()))

    def test_it_lies_on_the_ground_near_the_line(self):
        r = self.road(ground([flat(-300)], planes=[-2000]), [(x, y, -350, n) for x, y, _, n in LAP])
        self.assertEqual({p[2] for p in r.points}, {-300})
        r = self.road(ground([flat(-300)]), [(x, y, -1700, n) for x, y, _, n in LAP])           # a jump
        self.assertEqual({p[2] for p in r.points}, {-1700})

    def test_how_far_it_goes_to_both_sides(self):
        r = self.road(ground([flat(-300)]))
        k = next(i for i, p in enumerate(r.points) if p[:2] == (3000, 1000))        # towards +x: left is -y
        self.assertAlmostEqual(r.left[k][1], 1000 - bahn.WIDEST, delta=1)
        self.assertAlmostEqual(r.right[k][1], 1000 + bahn.WIDEST, delta=1)
        edge = self.road(ground([flat(-300, x1=5200), flat(-900, x0=5200)]))        # a step down
        k = next(i for i, p in enumerate(edge.points) if p[:2] == (5000, 2000))
        self.assertAlmostEqual(edge.left[k][0], 5200, delta=bahn.PACE)

    def test_height(self):
        r = self.road(ground([flat(-300)], planes=[-2000]))
        self.assertEqual(r.height(3000, 1200), -300)
        self.assertEqual(r.height(3000, 1200, -1900), -2000)
        self.assertIsNone(self.road(ground([flat(-300, x1=5200)])).height(5700, 2000))

    def test_an_arch_stands_beside_it(self):
        r = self.road(ground([flat(-300, x1=5200), flat(-900, x0=5200)]))
        got = schmuck.build(entry("bogen", mitte=(5.0, -2.0)), r)
        self.assertEqual(got.place[:2], (5000, 2000))
        self.assertGreater(max(p[0] for p in got.outline), 5200)
        self.assertLess(min(p[0] for p in got.outline), 5000 - bahn.WIDEST)

    def test_beside_the_road_a_part_stands_on_what_is_there(self):
        r = self.road(ground([flat(-300, x1=5200), flat(-500, x0=5200)]))
        self.assertEqual(schmuck.ground(r, 5700, 2000), -500)
        r = self.road(ground([flat(-300, x1=5200), flat(4000, x0=5200)]))           # deep below: it hangs, as on a new track
        self.assertEqual(schmuck.ground(r, 5700, 2000), -300)

    def test_there_and_back(self):
        r = self.road(places=[(1000, 1000, -300, 1), (5000, 1000, -300, 0)])
        self.assertAlmostEqual(r.length, 8000)
        self.assertTrue(sicht.Look(r).places)


class LookTest(unittest.TestCase):
    """The camera of a circuit turns: every place has its own."""

    def hidden(self, turn, x, y):
        r = bahn.Bahn(ground([flat(-300)]), nodes())
        look = sicht.Look(r, at=lambda x, y, z: struct.pack("<2H2h", 2457, 3686, turn, 0))
        wall = schmuck.build(entry("kiste", {"breite": 1000, "laenge": 1000, "hoehe": 1500}, (3 + x, -(1 + y))), r).faces
        return bool(look.hides(wall))

    def test_what_is_on_the_side_of_the_camera_hides(self):
        # preset 512: it looks towards (+x, -y); 0: towards -y; 1024: towards +x (measured)
        self.assertTrue(self.hidden(0, 0, .9))
        self.assertFalse(self.hidden(0, 0, -.9))
        self.assertTrue(self.hidden(2048, 0, -.9))


if __name__ == "__main__":
    unittest.main()
