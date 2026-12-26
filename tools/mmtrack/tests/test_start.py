import math
import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.dirname(__file__))
from mmtrack import gt, stand, start, trackdir  # noqa: E402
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
    def check(self, s, payload=None, blocks_=(), floors=FLOORS, entries=LINE, drive=None):
        """The obstacles stand on the given level floors, a section for each."""
        ground = b"".join(synth.section((1, 1, 1), {0: [synth.poly0([(0, 0, 0)] * 3)]}, objects=[
            synth.plane(z, (x0, y0, x1 - x0, y1 - y0))]) for _, z, x0, y0, x1, y1 in floors)
        payload = payload or synth.geometry_payload([synth.poly0([(0, 0, 0)] * 3)])
        return start.check(s, ORIG, payload + ground, [v for v, _ in stand.on_track(ground, list(blocks_), drive)],
                           entries, drive)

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
        b = dict(block(x - 50, y - 50, x + 50, y + 50), section=1)     # 2000 away from the start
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

    def at(self, i=0, s=ORIG):
        x, y = start.slots(s)[i]
        return block(x - 50, y - 50, x + 50, y + 50)

    def test_obstacle_found_by_its_real_height_only(self):
        # the game tests feet up to 1960 over its top; such projects were built, so it is a hint
        for up, errors, hints in ((500, 1, 0), (501, 0, 1), (700, 0, 1), (2260, 0, 1), (2261, 0, 0), (-245, 1, 0),
                                  (-500, 1, 0), (-501, 0, 0)):
            e, h = self.check(dict(ORIG, z=-4194 - up), blocks_=[dict(self.at(), height=300)])
            self.assertEqual((len(e), len(h)), (errors, hints), (up, e, h))
            self.assertTrue(all("Platz 1" in m and "Hindernis 1" in m for m in e + h))

    DECK = {"name": "deck", "offen": True, "faces": [{"v": [[8000, 9000, -4594], [8000, 11500, -4594],
                                                            [11000, 11500, -4594], [11000, 9000, -4594]]}]}

    def test_obstacle_below_the_floor_of_the_start(self):
        up = dict(ORIG, z=-4594)
        low = dict(self.at(), height=200)
        self.assertEqual(len(self.check(up, blocks_=[low])[0]), 1)              # 400 over its floor: an error so far
        self.assertEqual(self.check(up, blocks_=[low], drive=[self.DECK]), ([], []))
        self.assertEqual(len(self.check(ORIG, blocks_=[low], drive=[self.DECK])[0]), 1)     # below it still holds

    def test_obstacle_on_the_floor_of_the_start(self):
        on = dict(self.at(), boden="deck")
        e, h = self.check(dict(ORIG, z=-4594), blocks_=[on], drive=[self.DECK])
        self.assertEqual((len(e), h), (1, []))
        self.assertIn("Platz 1", e[0])
        self.assertEqual(self.check(ORIG, blocks_=[on], drive=[self.DECK]), ([], []))       # the road below

    def wall(self, z, high=-4400, field=0x40, **kw):
        """check of a start moved to x 10500 at the height z with slot 3 in a wall from high to -4000."""
        moved = dict(ORIG, x=10500, z=z)
        x, y = start.slots(moved)[2]
        a, b, c, d = ((x + p, y + q, -4000) for p, q in ((-30, -30), (30, -30), (-30, 30), (30, 30)))
        pay = synth.section((1, 1, 1), {0: [synth.poly4([a, b, c, d])]}, objects=[
            synth.box((x - 30, y - 30, high, x + 30, y + 30, -4000), {field: synth.quad_tree(1)})])
        return self.check(moved, payload=pay, entries=[], **kw)

    def test_wall_found_by_its_real_height_only(self):
        for z, errors, hints in ((-4900, 1, 0), (-4901, 0, 1), (-6360, 0, 1), (-6361, 0, 0), (-3500, 1, 0), (-3499, 0, 0)):
            e, h = self.wall(z)
            self.assertEqual((len(e), len(h)), (errors, hints), (z, e, h))
        self.assertEqual(self.wall(-5500, field=0x3C), ([], []))                # a cap: that is ground

    def test_moved_wall_counts_at_its_new_place(self):
        # a wall that moved with its polygons (trackdir.ground_payload)
        def track(x, y):
            return synth.section((1, 1, 1), {0: [synth.poly0([(0, 0, 0)] * 3)]}, objects=[
                synth.box((x - 30, y - 30, -4400, x + 30, y + 30, -4000), {0x40: synth.quad_tree(1)})])
        moved = dict(ORIG, x=10500)
        (x, y), old = start.slots(moved)[2], start.slots(ORIG)[2]
        for before, now, errors in (((x, y), (x + 900, y), 0), ((x + 900, y), (x, y), 1), ((x, y), (x, y), 1),
                                    (old, (x, y), 0)):          # the original grid stood in it: no real wall
            e, _ = start.check(moved, ORIG, track(*before), [], [], None, track(*now))
            self.assertEqual(len(e), errors, (before, now, e))

    def test_wall_below_the_floor_of_the_start(self):
        self.assertEqual(len(self.wall(-4594)[0]), 1)
        self.assertEqual(self.wall(-4594, drive=[self.DECK]), ([], []))
        self.assertEqual(len(self.wall(-4400, drive=[self.DECK])[0]), 1)

    @staticmethod
    def floor(name, x0, y0, x1, y1, z0, z1):
        """A face from z0 at x0 to z1 at x1."""
        return {"name": name, "offen": True, "faces": [{"v": [[x0, y0, z0], [x0, y1, z0], [x1, y1, z1], [x1, y0, z1]]}]}

    def test_slot_beside_the_bridge(self):
        # the slots lie at x 9307, 9148, 9277, 9302 and y 9991, 10170, 10173, 10308
        up, text = dict(ORIG, z=-4794), "Hinweis: Startplatz: Platz %d (%d, %d) steht neben der Brücke."
        wide = self.floor("deck", 8500, 9900, 9500, 10500, -4794, -4794)
        narrow = self.floor("deck", 8500, 10100, 9500, 10500, -4794, -4794)
        first = [text % (1, *start.slots(up)[0])]
        self.assertEqual(self.check(up, drive=[wide]), ([], []))
        self.assertEqual(self.check(up, drive=[narrow]), ([], first))
        other = self.floor("andere", 8500, 9000, 9500, 10050, -5594, -5594)                 # not the same bridge
        self.assertEqual(self.check(up, drive=[narrow, other]), ([], first))
        more = self.floor("mehr", 8500, 9000, 9500, 10100, -4794, -4794)                    # part of it
        self.assertEqual(self.check(up, drive=[narrow, more]), ([], []))
        for off, hints in ((75, first), (-75, first), (76, []), (-76, [])):                 # not on the bridge at all
            self.assertEqual(self.check(dict(up, z=up["z"] + off), drive=[narrow]), ([], hints), off)

    def test_slot_beside_the_bridge_on_the_ground(self):
        for up, hints in ((75, 0), (76, 1)):
            low = self.floor("deck", 8500, 10100, 9500, 10500, -4194 - up, -4194 - up)
            self.assertEqual(len(self.check(dict(ORIG, z=-4194 - up), drive=[low])[1]), hints, up)

    def test_start_on_a_ramp(self):
        ramp = self.floor("rampe", 8500, 9900, 9500, 10500, -4194, -4694)                   # -4590 at x 9293
        self.assertEqual(self.check(dict(ORIG, z=-4590), drive=[ramp]), ([], []))

    def behind(self, s, entries=LINE, **kw):
        """How many slots the hint about a lap for free names."""
        got = [m for m in self.check(s, entries=entries, **kw)[1] if "Runde gutgeschrieben" in m]
        self.assertLessEqual(len(got), 1)
        self.assertTrue(all("Start vor Punkt 0 setzen oder Punkt 0 in Fahrtrichtung weiter nach vorn legen" in m for m in got))
        return int(got[0].split("Bei ")[1].split(" von 4 ")[0]) if got else 0

    def test_nearer_to_point_1_than_point_0(self):
        # slots 14, -145, -16 and 9 ahead of the start; point 0 at x 9478. The first to get there is slot 4
        for x, count in ((9478 - 500, 0), (9478 - 24, 0), (9469, 0), (9470, 1), (9500, 3), (9478 + 422, 4)):
            self.assertEqual(self.behind(dict(ORIG, x=x)), count, x)

    def test_nearer_in_space(self):
        # 22 behind point 0, but 500 higher on a ramp: no rival got a lap there in the game
        ramp = self.floor("rampe", 8500, 9000, 10500, 11500, -4194, -5194)                  # -4694 at x 9500
        up = dict(ORIG, x=9500, z=-4694)
        self.assertEqual(self.behind(up, drive=[ramp]), 0)
        self.assertEqual(self.behind(up), 3)                                    # without it they drop to the ground
        self.assertEqual(self.behind(up, floors=[]), 0)                         # no ground known: the height given
        self.assertEqual(self.behind(up, floors=[floor(0, FLOORS[0][2:])]), 0)  # too far below to be the ground
        high = [dict(e, z=-4694) for e in LINE]
        self.assertEqual(self.behind(up, high, drive=[ramp]), 3)

    def test_compared_exactly(self):
        # slot 4 at (9302, 10308): as far from point 1 as point 0 is, then 1 nearer
        for x0, count in ((9302, 0), (9301, 1)):
            entries = [{"x": x0, "y": 10308, "z": -4194}, {"x": 12000, "y": 10308, "z": -4194}]
            self.assertEqual(self.behind(ORIG, entries), count, x0)

    def test_nearer_not_when_far_away(self):
        x0, y0 = LINE[0]["x"], LINE[0]["y"]
        wide = [floor(-4194, (0, 0, 20000, 20000))]
        self.assertEqual(self.behind(dict(ORIG, x=x0 + 2048, y=y0), floors=wide), 4)
        _, h = self.check(dict(ORIG, x=x0 + 2049, y=y0), floors=wide)
        self.assertEqual(len(h), 1, h)
        self.assertIn("2049 Einheiten von Punkt 0", h[0])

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

    def folder(self, data):
        with tempfile.TemporaryDirectory() as d:
            trackdir.export(gt.read(data), "RATMAZE1", "0" * 64, d)
            return trackdir.read_json(d)

    def track(self):
        """The start 10 before point 0 on level ground."""
        geo = synth.section((3, 1, 1), {0: [synth.poly0([(1, 2, 0), (4, 5, 0), (7, 8, 0)])]},
                            objects=[synth.plane(0, (0, 0, 10000, 4000))])
        nodes = [(1000, 1000, 0, 1), (9000, 1000, 0, 2), (9000, 3000, 0, 3), (1000, 3000, 0, 0)]
        return synth.make_gt(geo=geo, nodes=nodes, extra_chunks=[synth.start_chunk(990, 1000, 0)])

    DECK = {"name": "deck", "offen": True, "faces": [
        {"v": [[500, 900, -600], [500, 1500, -600], [6000, 1500, -600], [6000, 900, -600]]}]}

    def test_hints_on_a_changed_line(self):
        data = self.track()
        j = dict(self.folder(data), befahrbar=[self.DECK])
        j["racing_line"][0]["x"] = 2000
        j["start"].update(x=2111, z=-600)
        errors, hints = start.problems(data, j)
        self.assertEqual((errors, len(hints)), ([], 2), hints)
        self.assertIn("Platz 1 (2125, 751) steht neben der Brücke.", hints[0])
        self.assertIn("Bei 3 von 4 bekannten Startplätzen", hints[1])
        j["racing_line"][0]["x"] = 2500
        self.assertEqual(len(start.problems(data, j)[1]), 1)

    def test_unchanged_start_gets_no_new_hints(self):
        data = self.track()
        j = self.folder(data)
        j["racing_line"][0]["x"] = 800                                          # now the start is behind point 0
        self.assertEqual(start.problems(data, j), ([], []))
        j["blocks"] = [dict(block(900, 600, 1200, 900), height=300)]
        self.assertEqual(len(start.problems(data, j)[0]), 1)                    # the user's own obstacle as before

    def test_obstacles_as_the_build_has_them(self):
        data = self.track()
        j = dict(self.folder(data), befahrbar=[self.DECK])
        j["start"].update(x=900, y=1150, z=-600)
        on = dict(block(800, 1000, 1000, 1300), height=300)
        self.assertEqual(start.problems(data, dict(j, blocks=[on])), ([], []))
        errors, _ = start.problems(data, dict(j, blocks=[dict(on, boden="deck")]))
        self.assertTrue(errors and "Hindernis 1" in errors[0], errors)

    def test_invalid_start(self):
        e, h = start.problems(synth.make_gt(extra_chunks=[c11()]), {"start": 5})
        self.assertTrue(e and e[0].startswith("Startplatz: "))
        self.assertEqual(h, [])



if __name__ == "__main__":
    unittest.main()
