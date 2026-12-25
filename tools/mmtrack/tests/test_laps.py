import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.dirname(__file__))
from mmtrack import gt, laps, line, trackdir  # noqa: E402
import synth  # noqa: E402

NONE = 0xFF
CORNERS = [(250, 250), (5750, 250), (5750, 1250), (250, 1250)]
# 12 x 3 cells of 500: out to node 1 in the first row, back to node 3 in the last one
CELLS = [1] * 12 + [0] + [NONE] * 10 + [2] + [3] * 12


def section(cells=CELLS, z=0, flags=()):
    grid = b"".join(bytes([dict(flags).get(k, 0), 0, node, 0, 0, 0, 0, 0]) for k, node in enumerate(cells))
    out = bytearray(synth.section((3, 1, 1), {0: [synth.poly0([(0, 0, z), (9, 0, z), (0, 9, z)])]},
                                  objects=[synth.plane(z, (0, 0, 6000, 1500))], grid2=grid))
    struct.pack_into("<4H", out, 0xB0, 500, 500, 12, 3)
    struct.pack_into("<3hH", out, 0xBC, 0, 0, -z, 1)
    return bytes(out)


def nodes_of(points, z=0):
    out = [gt.RacingNode(x, y, z, 1, (i + 1) % len(points), -1, 0, 4096, 4096) for i, (x, y) in enumerate(points)]
    line._distances(out)
    return out


def cells_of(payload):
    at = struct.unpack_from("<I", payload, 0xB8)[0]
    return [payload[at + 8 * k + 2] for k in range(36)]


class LapsTest(unittest.TestCase):
    def changed(self, new, payload=None):
        """(payload as retag leaves it, as it is built, the hints then) for the line with new points behind node 0."""
        old = nodes_of(CORNERS)
        entries = line.to_json(old)
        entries[1:1] = [{"x": x, "y": y, "z": 0} for x, y in new]
        nodes, ids = line.nodes(entries, old)
        tagged = line.retag(payload or section(), old, nodes, ids)
        self.nodes, self.touched = nodes, laps.touched(old, nodes, ids)
        built = laps.rename(tagged, laps.mend(tagged, nodes, self.touched))
        return tagged, built, laps.hints(built, nodes, self.touched)

    def hints(self, payload):
        return laps.hints(payload, self.nodes, self.touched)

    def test_nothing_missing_nothing_changed(self):
        tagged, built, hints = self.changed([(2000, 250), (4000, 250)])
        self.assertEqual(cells_of(tagged)[:12], [1] * 4 + [2] * 4 + [3] * 4)
        self.assertEqual((built, hints), (tagged, []))

    def test_short_piece_gets_a_cell(self):
        # 2100-2400 lies in one cell whose centre is nearer to the piece before
        tagged, built, hints = self.changed([(2300, 250), (2700, 250)])
        self.assertNotIn(2, cells_of(tagged)[:12])
        self.assertIn("Punkt 3 (2700, 250)", self.hints(tagged)[0])
        self.assertEqual(hints, [])
        self.assertEqual(sorted(set(cells_of(built)[:12])), [1, 2, 3])
        self.assertEqual(sum(a != b for a, b in zip(tagged, built)), 1)

    def test_more_points_than_cells_nearby(self):
        # four points within one cell: the cells before and behind it have to help
        new = [(2550, 250), (2650, 250), (2750, 250), (2850, 250)]
        tagged, built, hints = self.changed(new)
        self.assertTrue(self.hints(tagged))
        self.assertEqual(hints, [])
        row = cells_of(built)[:12]
        self.assertEqual(row, sorted(row))
        self.assertEqual(set(row), {1, 2, 3, 4, 5})

    def test_too_many_points_give_a_hint(self):
        new = [(2510 + 20 * k, 250) for k in range(20)]
        _, _, hints = self.changed(new)
        self.assertTrue(hints)
        self.assertRegex(hints[0], r"^Hinweis: Fahrlinie, Punkt \d+ \(\d+, 250\): Das Spiel erkennt diesen Punkt")

    def test_beside_the_line(self):
        # the detour bends into the middle row; ways 100 and 200 beside it find the nodes as well
        cells = [1] * 24 + [3] * 12
        _, built, hints = self.changed([(2000, 250), (2300, 750), (3300, 750), (3600, 250)], section(cells))
        self.assertEqual(hints, [])
        lap = laps._Lap(built, self.nodes)
        for beside in laps.BESIDE:
            self.assertEqual([p for p in lap.missing(lap.visits(beside)) if p in self.touched], [], beside)

    def test_cells_without_a_node_stay(self):
        cells = [1] * 4 + [NONE] * 3 + [1] * 5 + CELLS[12:]
        tagged, built, _ = self.changed([(2300, 250), (2700, 250)], section(cells))
        self.assertEqual(cells_of(built)[4:7], [NONE] * 3)

    def test_other_road_keeps_cells_that_eliminate(self):
        # the line bends into cells of the way back: taken only where a wrong node does no harm
        cells = CELLS[:12] + [0] + [9] * 10 + [2] + CELLS[24:]
        old = nodes_of(CORNERS + [(250, 1200 - 50 * k) for k in range(16)])
        payload = section(cells)
        entries = line.to_json(old)
        entries[1:1] = [{"x": x, "y": 750, "z": 0} for x in (2250, 3750)]
        nodes, ids = line.nodes(entries, old)
        for flags in (0, 0x20):
            payload = section(cells, flags=[(k, flags) for k in range(13, 23)])
            tagged = line.retag(payload, old, nodes, ids)
            names = laps.mend(tagged, nodes, laps.touched(old, nodes, ids))
            middle = {k // 8 for _, k in names} & set(range(13, 23))
            self.assertEqual(bool(middle), not flags)

    def test_short_stretch_may_be_missed(self):
        nodes = nodes_of([(250, 250), (3000 + 50, 250)] + CORNERS[1:])
        for x, want in ((3050, False), (3000 + laps.STRIDE + 20, False)):
            nodes[1].x = x
            cells = [1] * 6 + [2] * 6 + [0] + [NONE] * 10 + [3] + [4] * 12
            self.assertEqual(bool(laps.hints(section(cells), nodes, {0, 1, 2, 3, 4})), want)
        # the line only touches the cell with 2, on 60 units of its corner
        nodes = nodes_of([(250, 250), (2470, 250), (2530, 530), (2590, 250), (5750, 250), (5750, 1250), (250, 1250)])
        cells = [1] * 5 + [3] + [4] * 6 + [0] + [NONE] * 3 + [NONE, 2] + [NONE] * 5 + [5] + [6] * 12
        self.assertTrue(laps.hints(section(cells), nodes, {2}))

    def test_only_the_ground_under_the_line_counts(self):
        # a second storey names every node, the road itself does not
        nodes = nodes_of([(250, 250), (3000, 250)] + CORNERS[1:])
        good = [1] * 6 + [2] * 6 + [0] + [NONE] * 10 + [3] + [4] * 12
        bad = [1] * 6 + [3] * 6 + good[12:]
        everything = {0, 1, 2, 3, 4}
        self.assertEqual(laps.hints(section(good) + section(bad, z=-900), nodes, everything), [])
        self.assertTrue(laps.hints(section(bad) + section(good, z=-900), nodes, everything))

    def test_fork_leads_past_a_node(self):
        nodes = nodes_of([(250, 250), (2000, 250), (3000, 250)] + CORNERS[1:])
        cells = [1] * 4 + [3] * 8 + [0] + [NONE] * 10 + [4] + [5] * 12       # no cell names 2
        self.assertTrue(laps.hints(section(cells), nodes, {2, 3, 4}))
        nodes[1].b = 3
        self.assertEqual(laps.hints(section(cells), nodes, {3, 4}), [])

    def test_section_filled_in_later_is_not_judged(self):
        nodes = nodes_of([(250, 250), (3000, 250)] + CORNERS[1:])
        self.assertEqual(laps.mend(section([NONE] * 36), nodes, {0, 1, 2, 3, 4}, {0}), {})

    def test_touched(self):
        old = nodes_of(CORNERS)
        new = nodes_of([CORNERS[0], (3000, 250)] + CORNERS[1:])
        self.assertEqual(laps.touched(old, new, [0, None, 1, 2, 3]), {0, 1, 2, 3})
        moved = nodes_of([CORNERS[0], CORNERS[1], (5700, 1250), CORNERS[3]])
        self.assertEqual(laps.touched(old, moved, [0, 1, 2, 3]), {0, 1, 2, 3})
        self.assertEqual(laps.touched(old, nodes_of(CORNERS), [0, 1, 2, 3]), set())


class BuildTest(unittest.TestCase):
    def build(self, change):
        orig = synth.make_gt(geo=section(), nodes=[(x, y, 0, (i + 1) % 4) for i, (x, y) in enumerate(CORNERS)])
        with tempfile.TemporaryDirectory() as tmp:
            trackdir.export(gt.read(orig), "RATMAZE1", "ab" * 32, tmp)
            j = trackdir.read_json(tmp)
            change(j["racing_line"])
            trackdir.write_json(os.path.join(tmp, "track.json"), j)
            hints = []
            built = trackdir.build(orig, tmp, hints)
            self.assertEqual(built, trackdir.build(orig, tmp))
        return orig, gt.read(built), [h for h in hints if "Fahrlinie, Punkt" in h]

    def test_unchanged(self):
        orig, built, hints = self.build(lambda entries: None)
        self.assertEqual((gt.write(built), hints), (orig, []))

    def test_new_points_get_cells_in_both_entries(self):
        def change(entries):
            entries[1:1] = [{"x": x, "y": 250, "z": 0} for x in (2300, 2700)]
        _, built, hints = self.build(change)
        for e in range(2):
            self.assertIn(2, cells_of(built.chunk(e, 0).payload)[:12])
        self.assertEqual(hints, [])

    def test_hint_once(self):
        def change(entries):
            entries[1:1] = [{"x": 2510 + 20 * k, "y": 250, "z": 0} for k in range(20)]
        _, _, hints = self.build(change)
        self.assertTrue(hints)
        self.assertEqual(len(hints), len(set(hints)))


if __name__ == "__main__":
    unittest.main()
