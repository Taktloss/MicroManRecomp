import math
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.dirname(__file__))
from mmtrack import blocks, gt, start  # noqa: E402
import synth  # noqa: E402


def c11(dx=4096, dy=0, dz=0, x=9293, y=10240, z=-4194):
    return synth.start_chunk(x, y, z, dx, dy, dz)


def track(**kw):
    return gt.read(synth.make_gt(extra_chunks=[c11(**kw)]))


def node0(t, e):
    return struct.unpack_from("<6h", t.chunk(e, 11).payload, 0)


def floor(z, rect):
    return (1, z) + rect


FLOORS = [floor(-4194, (8000, 9000, 11000, 11500))]
LINE = [{"x": 9478, "y": 10252, "z": -4194}, {"x": 11534, "y": 10248, "z": -4194}]
ORIG = {"x": 9293, "y": 10240, "z": -4194, "angle": 0.0}


def block(x0, y0, x1, y1):
    return {"polygon": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]}


class StartTest(unittest.TestCase):
    def test_read_ratmaze_like(self):
        self.assertEqual(start.read(track()), {"x": 9293, "y": 10240, "z": -4194, "angle": 0.0})

    def test_read_rounds_angle(self):
        self.assertEqual(start.read(track(dx=-4076, dy=401))["angle"], 174.4)

    def test_slots_rotated(self):
        got = start.slots({"x": 9293, "y": 10240, "z": 0, "angle": -90})
        for g, w in zip(got, [(9044, 10226), (9223, 10384), (9226, 10255), (9360, 10231)]):
            self.assertLessEqual(abs(g[0] - w[0]), 2, got)
            self.assertLessEqual(abs(g[1] - w[1]), 2, got)

    def test_apply_unchanged_bytes(self):
        data = synth.make_gt(extra_chunks=[c11()])
        for a in (0.0, 359.97, -0.02):
            t = gt.read(data)
            s = dict(start.read(t), angle=a)
            self.assertFalse(start.apply(t, s))
            self.assertEqual(gt.write(t), data)
        t = gt.read(data)
        self.assertFalse(start.apply(t, None))
        self.assertEqual(gt.write(t), data)

    def test_apply_moves_both_entries(self):
        t = track()
        before = t.chunk(0, 11).payload
        self.assertTrue(start.apply(t, dict(start.read(t), x=10293)))
        for e in (0, 1):
            p = t.chunk(e, 11).payload
            self.assertEqual(node0(t, e)[:3], (10293, 10240, -4194))
            self.assertEqual(p[12:], before[12:])

    def test_apply_rotates(self):
        t = track()
        start.apply(t, dict(start.read(t), angle=270))
        self.assertEqual(node0(t, 0)[3:], (0, -4096, 0))

    def test_apply_keeps_dz(self):
        t = track(dx=-3974, dy=0, dz=-990)
        start.apply(t, dict(start.read(t), angle=90))
        dx, dy, dz = node0(t, 1)[3:]
        self.assertEqual(dz, -990)
        self.assertLessEqual(abs(dx), 1)
        self.assertLessEqual(abs(dy - 3974), 1)
        self.assertLessEqual(abs(math.sqrt(dx * dx + dy * dy + dz * dz) - 4096), 2)

    def test_parse_rejects(self):
        good = {"x": 1, "y": 2, "z": 3, "angle": 4.5}
        self.assertEqual(start.parse(good), good)
        bad = [5, "x", {"x": 1, "y": 2, "z": 3}, dict(good, x=True), dict(good, y=40000),
               dict(good, angle=float("nan")), dict(good, angle="9"), dict(good, z=1.5)]
        for b in bad:
            with self.assertRaises(start.StartError) as c:
                start.parse(b)
            self.assertTrue(all(m.startswith("Startplatz: ") for m in c.exception.messages), b)


class CheckTest(unittest.TestCase):
    def check(self, s, payload=None, blocks_=(), floors=FLOORS, entries=LINE):
        return start.check(s, ORIG, payload or synth.geometry_payload([synth.poly0([(0, 0, 0)] * 3)]),
                           floors, list(blocks_), entries)

    def test_clean(self):
        self.assertEqual(self.check(ORIG), ([], []))

    def test_block_error(self):
        x, y = start.slots(ORIG)[0]
        e, _ = self.check(ORIG, blocks_=[block(x - 50, y - 50, x + 50, y + 50)])
        self.assertEqual(len(e), 1)
        self.assertIn("Platz 1", e[0])
        self.assertIn("Hindernis 1", e[0])

    def test_block_other_level(self):
        x, y = start.slots(ORIG)[0]
        floors = FLOORS + [(2, -2194, x - 100, y - 100, x + 100, y + 100)]
        b = dict(block(x - 50, y - 50, x + 50, y + 50), section=2)     # 2000 away from the start
        self.assertEqual(self.check(ORIG, blocks_=[b], floors=floors)[0], [])

    def test_wall_error(self):
        moved = dict(ORIG, x=10500)
        x, y = start.slots(moved)[2]
        wall = synth.box((x - 30, y - 30, -4400, x + 30, y + 30, -4000), {0x3C: synth.quad_tree(0)})
        payload = synth.section((1, 1, 1), {0: [synth.poly0([(0, 0, 0)] * 3)]}, objects=[wall])
        e, _ = self.check(moved, payload=payload)
        self.assertEqual(len(e), 1)
        self.assertIn("Platz 3", e[0])
        self.assertIn("Wand", e[0])

    def test_wall_with_original_slot_ignored(self):
        x, y = start.slots(ORIG)[2]
        wall = synth.box((x - 30, y - 30, -4400, x + 30, y + 30, -4000), {0x3C: synth.quad_tree(0)})
        payload = synth.section((1, 1, 1), {0: [synth.poly0([(0, 0, 0)] * 3)]}, objects=[wall])
        self.assertEqual(self.check(ORIG, payload=payload)[0], [])

    def test_wall_other_level_ignored(self):
        moved = dict(ORIG, x=10500)
        x, y = start.slots(moved)[2]
        wall = synth.box((x - 30, y - 30, -1400, x + 30, y + 30, -1000), {0x3C: synth.quad_tree(0)})
        payload = synth.section((1, 1, 1), {0: [synth.poly0([(0, 0, 0)] * 3)]}, objects=[wall])
        self.assertEqual(self.check(moved, payload=payload)[0], [])

    def test_hints(self):
        self.assertEqual(self.check(ORIG, floors=[]), ([], []))       # no floor hint (unreliable)
        _, h = self.check(dict(ORIG, y=10240 - 3000), floors=[floor(-4194, (0, 0, 20000, 20000))])
        self.assertTrue(any("Punkt 0" in m for m in h), h)
        _, h = self.check(dict(ORIG, angle=180))
        self.assertTrue(any("Richtung" in m for m in h), h)


class ProblemsTest(unittest.TestCase):
    def test_without_start(self):
        self.assertEqual(start.problems(synth.make_gt(extra_chunks=[c11()]), {}), ([], []))

    def test_unchanged_start_not_checked(self):
        nodes = [(100, 200, 0, 1), (1100, 200, 0, 2), (1100, 1200, 0, 0)]   # far from the start
        data = synth.make_gt(nodes=nodes, extra_chunks=[c11()])
        s = start.read(gt.read(data))
        self.assertEqual(start.problems(data, {"start": dict(s, angle=359.98)}), ([], []))
        self.assertTrue(start.problems(data, {"start": dict(s, x=s["x"] + 10)})[1])

    def test_invalid_start(self):
        e, h = start.problems(synth.make_gt(extra_chunks=[c11()]), {"start": 5})
        self.assertTrue(e and e[0].startswith("Startplatz: "))
        self.assertEqual(h, [])



class RingsTest(unittest.TestCase):
    def test_floor_and_height(self):
        ring, far = [[0, 0], [100, 0], [100, 100]], [[900, 0], [1000, 0], [1000, 100]]
        got = start.rings([{"polygon": ring}, {"polygon": ring, "height": 2500}, {"polygon": far}, 5],
                          [(0, -300, 0, 0, 500, 500)])
        self.assertEqual([(n, z, height) for n, _, z, height in got], [(1, -300, 754), (2, -300, 2500), (3, None, 754)])


if __name__ == "__main__":
    unittest.main()
