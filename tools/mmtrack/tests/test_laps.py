import os
import struct
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.dirname(__file__))
from mmtrack import gt, laps, line, trackdir  # noqa: E402
import synth  # noqa: E402

NONE = 0xFF
CORNERS = [(250, 250), (5750, 250), (5750, 1250), (250, 1250)]
# 12 x 3 cells of 500: out to node 1 in the first row, back to node 3 in the last one
CELLS = [1] * 12 + [0] + [NONE] * 10 + [2] + [3] * 12


def change(nodes, touched):
    """Every node of touched may lack a cell, whatever the original line does."""
    out = laps.Change(section(), nodes, nodes, [None] * len(nodes))
    out.touched = touched
    return out


def section(cells=CELLS, z=0, flags=(), rows=3, ground=((0, 0, 6000, 1500),)):
    grid = b"".join(bytes([dict(flags).get(k, 0), 0, node, 0, 0, 0, 0, 0]) for k, node in enumerate(cells))
    out = bytearray(synth.section((3, 1, 1), {0: [synth.poly0([(0, 0, z), (9, 0, z), (0, 9, z)])]},
                                  objects=[synth.plane(z, g) for g in ground], grid2=grid))
    struct.pack_into("<4H", out, 0xB0, 500, 500, 12, rows)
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
        self.nodes, self.change = nodes, laps.Change(payload or section(), old, nodes, ids)
        built = laps.rename(tagged, laps.mend(tagged, nodes, self.change))
        return tagged, built, laps.hints(built, nodes, self.change)

    def hints(self, payload):
        return laps.hints(payload, self.nodes, self.change)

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

    def test_too_many_points_give_one_hint(self):
        _, _, hints = self.changed([(2510 + 20 * k, 250) for k in range(12)])
        many = [h for h in hints if " Punkte: " in h]
        self.assertEqual(len(many), 1)
        self.assertRegex(many[0], r"^Hinweis: Fahrlinie, \d+ Punkte: Das Spiel erkennt sie beim Fahren entlang der "
                                  r"Linie nicht, .* Es sind die Punkte \d+( bis \d+ ab)? \(\d+, 250\)")

    def test_few_points_give_a_hint_each(self):
        nodes = nodes_of(CORNERS)
        cells = [NONE] * 11 + [1] + [NONE] * 11 + [2] + [NONE] * 11 + [3]
        hints = laps.hints(section(cells), nodes, change(nodes, {0, 3}))
        self.assertTrue(hints)
        for h in hints:
            self.assertRegex(h, r"^Hinweis: Fahrlinie, Punkt \d+ \(\d+, \d+\): Das Spiel erkennt diesen Punkt")

    def lacking(self, payload, nodes, touched, beside=0):
        lap, wanted = laps._Lap(payload, nodes), change(nodes, touched)
        return sorted(laps._lacking(lap, wanted, laps._ways(lap, wanted, [beside]))[beside])

    def test_beside_the_line(self):
        # the detour bends into the middle row; every way up to 100 beside it finds the nodes as well
        cells = [1] * 24 + [3] * 12
        _, built, hints = self.changed([(2000, 250), (2300, 750), (3300, 750), (3600, 250)], section(cells))
        self.assertEqual(hints, [])
        for beside in range(-100, 101, 5):
            self.assertEqual(self.lacking(built, self.nodes, {1, 2, 3, 4, 5}, beside), [], beside)

    def bump(self, y):
        """The line touches the middle row between node 1 and node 3 as far as y."""
        return nodes_of([(250, 250), (2000, 250), (2750, y), (3500, 250), (5750, 250), (5750, 1250), (250, 1250)])

    def test_gap_on_a_way_beside_the_line(self):
        """zw, 70 beside the line: only the line itself and ways far from it find the node."""
        nodes = nodes_of([(250, 250), (2000, 560), (3500, 560)] + CORNERS[1:])
        cells = [1] * 4 + [3] * 8 + [1] * 4 + [2] * 3 + [3] * 4 + [4] + [0] + [5] * 11
        payload, touched = section(cells), {1, 2, 3}
        self.assertEqual(self.lacking(payload, nodes, touched), [])
        self.assertTrue(self.lacking(payload, nodes, touched, 100) or self.lacking(payload, nodes, touched, -100))
        hints = laps.hints(payload, nodes, change(nodes, touched))
        self.assertIn("erkennt diesen Punkt nicht überall, wenn man bis zu 100 neben der Linie fährt", hints[0])
        names = laps.mend(payload, nodes, change(nodes, touched))
        self.assertTrue(names)
        self.assertEqual(laps.hints(laps.rename(payload, names), nodes, change(nodes, touched)), [])

    def test_gap_of_the_original_line_is_left(self):
        nodes = nodes_of([(250, 250), (2000, 560), (3500, 560)] + CORNERS[1:])
        cells = [1] * 4 + [3] * 8 + [1] * 4 + [2] * 3 + [3] * 4 + [4] + [0] + [5] * 11
        same = laps.Change(section(cells), nodes, nodes, list(range(6)))
        same.touched = {1, 2, 3}
        self.assertEqual((laps.mend(section(cells), nodes, same), laps.hints(section(cells), nodes, same)), ({}, []))

    def test_gap_of_the_original_line_on_the_line_is_mended_but_no_hint(self):
        nodes = nodes_of([(250, 250), (3000, 250)] + CORNERS[1:])
        payload = section([1] * 6 + [3] * 6 + [0] + [NONE] * 10 + [3] + [4] * 12)
        same = laps.Change(payload, nodes, nodes, list(range(5)))
        same.touched = {1, 2, 3}
        self.assertEqual(laps.hints(payload, nodes, same), [])
        self.assertIn(2, laps.mend(payload, nodes, same).values())
        same.touched = {1}                              # the node where the figure gets stuck
        self.assertIn(2, laps.mend(payload, nodes, same).values())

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
            names = laps.mend(tagged, nodes, change(nodes, {1, 2, 3}))
            middle = {k // 8 for _, k in names} & set(range(13, 23))
            self.assertEqual(bool(middle), not flags)

    def test_short_stretch_may_be_missed(self):
        # only the cell in the middle row names node 2: 73 units of the line are too few, 90 are enough
        cells = [1] * 5 + [3] * 2 + [4] * 5 + [NONE] * 5 + [2] + [NONE] * 5 + [5] + [0] + [6] * 11
        for y, want in ((512, [2]), (515, [])):
            self.assertEqual(self.lacking(section(cells), self.bump(y), {2}), want)

    def test_short_stretch_may_push_back(self):
        """BARBEQUE without point 48: whoever reads the 40 units that name node 1 is not let on to node 3."""
        nodes = nodes_of([(250, 250), (2000, 250), (2990, 510), (3990, 250)] + CORNERS[1:])
        cells = [1] * 4 + [2] * 2 + [3] * 2 + [4] * 4 + [NONE] * 5 + [1] + [NONE] * 5 + [5] + [0] + [6] * 11
        payload, everything = section(cells), {1, 2, 3, 4}
        self.assertEqual(self.lacking(payload, nodes, everything), [3])
        self.assertEqual(self.lacking(laps.rename(payload, {(0, 8 * 17): 2}), nodes, everything), [])
        names = laps.mend(payload, nodes, change(nodes, everything))
        self.assertEqual(laps.hints(laps.rename(payload, names), nodes, change(nodes, everything)), [])

    def test_high_over_the_ground_it_may_drive_or_fly(self):
        """JAP: the line runs 500 over the road. Whoever flies there reads the section above it."""
        nodes = nodes_of([(250, 250), (3000, 250)] + CORNERS[1:])
        good = [1] * 6 + [2] * 6 + [0] + [NONE] * 10 + [3] + [4] * 12
        bad = [1] * 6 + [3] * 6 + good[12:]
        for road, above, want in ((good, good, []), (bad, good, [2]), (good, bad, [2])):
            high = bytearray(section(above, z=5000))
            struct.pack_into("<3hH", high, 0xBC, 0, 0, -100, 1)
            self.assertEqual(self.lacking(section(road, z=500) + bytes(high), nodes, {1, 2, 3}), want)

    def test_figure_in_the_air_keeps_the_section_it_found(self):
        """RUNONCAR: the line runs high over the ground. Behind the grid of section 0 the game finds section 1 and
        stays there, though section 2 comes nearer (0x800940C8)."""
        def grid(first, count, z):
            out = bytearray(section([1] * 36, z=5000))
            struct.pack_into("<4H", out, 0xB0, 500, 500, count, 3)
            struct.pack_into("<3hH", out, 0xBC, -500 * first, 0, -z, 1)
            return bytes(out)
        nodes = nodes_of(CORNERS)
        lap = laps._Lap(grid(0, 6, 300) + grid(5, 7, 300) + grid(8, 4, 100), nodes)
        self.assertEqual([v.cell[0] for v in lap.visits(1, 1) if v.cell][5:8], [0, 1, 1])
        self.assertEqual({v.cell[0] for v in lap.visits(1, 1) if v.cell}, {0, 1})

    def test_only_the_ground_under_the_line_counts(self):
        # a second storey names every node, the road itself does not
        nodes = nodes_of([(250, 250), (3000, 250)] + CORNERS[1:])
        good = [1] * 6 + [2] * 6 + [0] + [NONE] * 10 + [3] + [4] * 12
        bad = [1] * 6 + [3] * 6 + good[12:]
        everything = {0, 1, 2, 3, 4}
        self.assertEqual(laps.hints(section(good) + section(bad, z=-900), nodes, change(nodes, everything)), [])
        self.assertTrue(laps.hints(section(bad) + section(good, z=-900), nodes, change(nodes, everything)))

    def test_fork_leads_past_a_node(self):
        nodes = nodes_of([(250, 250), (2000, 250), (3000, 250)] + CORNERS[1:])
        cells = [1] * 4 + [3] * 8 + [0] + [NONE] * 10 + [4] + [5] * 12       # no cell names 2
        self.assertTrue(laps.hints(section(cells), nodes, change(nodes, {2, 3, 4})))
        nodes[1].b = 3
        self.assertEqual(laps.hints(section(cells), nodes, change(nodes, {3, 4})), [])

    def test_section_filled_in_later_is_not_judged(self):
        nodes = nodes_of([(250, 250), (3000, 250)] + CORNERS[1:])
        self.assertEqual(laps.mend(section([NONE] * 36), nodes, change(nodes, {0, 1, 2, 3, 4}), {0}), {})

    def test_touched(self):
        old = nodes_of(CORNERS)
        new = nodes_of([CORNERS[0], (3000, 250)] + CORNERS[1:])
        self.assertEqual(laps.touched(old, new, [0, None, 1, 2, 3]), {0, 1, 2, 3})
        moved = nodes_of([CORNERS[0], CORNERS[1], (5700, 1250), CORNERS[3]])
        self.assertEqual(laps.touched(old, moved, [0, 1, 2, 3]), {0, 1, 2, 3})
        self.assertEqual(laps.touched(old, nodes_of(CORNERS), [0, 1, 2, 3]), set())


class OtherSideTest(unittest.TestCase):
    """A road of three rows; the line goes round an obstacle in the first one, and the last one leads past it on the
    other side, where no cell names node 2."""
    RING = [(2700, 600), (3300, 600), (3300, 900), (2700, 900)]
    ROW = [1] * 4 + [2] * 4 + [3] * 4
    WIDE = {"rows": 5, "ground": [(0, 0, 6000, 1490), (0, 1500, 500, 2000), (5500, 1500, 6000, 2000),
                                  (0, 2000, 6000, 2500)]}

    def setUp(self):
        self.old = nodes_of([(250, 750), (5750, 750), (5750, 2250), (250, 2250)])
        self.nodes = nodes_of([(250, 750), (2000, 250), (4000, 250), (5750, 750), (5750, 2250), (250, 2250)])
        self.bad = section(self.ROW * 2 + [1] * 6 + [3] * 6 + [0] + [NONE] * 10 + [4] + [5] * 12, **self.WIDE)

    def change(self, last=(1,) * 12, ring=RING):
        disc = [1] * 24 + list(last) + [0] + [NONE] * 10 + [2] + [3] * 12
        return laps.Change(section(disc, **self.WIDE), self.old, self.nodes, [0, None, None, 1, 2, 3], [ring])

    def test_cells_side_by_side_name_neighbours(self):
        change = self.change()
        self.assertIn("auf der anderen Seite des Hindernisses", laps.hints(self.bad, self.nodes, change)[0])
        built = laps.rename(self.bad, laps.mend(self.bad, self.nodes, change))
        self.assertEqual(laps._Field(laps._Lap(built, self.nodes), change).broken(), [])
        self.assertEqual(cells_of(built)[1:12], self.ROW[1:])
        self.assertIn(2, cells_of(built)[24:])
        self.assertEqual(laps.hints(built, self.nodes, change), [])

    def test_nothing_rather_than_something_worse(self):
        # every try would leave more cells side by side that do not fit
        change, named = self.change(), {}

        def worse(field, keep):
            names = {c: 1 if i % 2 else 3 for i, c in enumerate(sorted(field.beside)) if c not in keep}
            named.update(names)
            return names
        with mock.patch.object(laps._Field, "spread", worse):
            got = laps.mend(self.bad, self.nodes, change)
        self.assertTrue(named)
        self.assertFalse(set(got.items()) & set(named.items()))

    def test_cell_of_a_node_names_the_next(self):
        # else a computer driver, who steers at the node of its cell, circles around it
        late = section([1] * 5 + [2] * 3 + [3] * 4 + self.ROW * 2 + [0] + [NONE] * 10 + [4] + [5] * 12,
                       **self.WIDE)
        built = laps.rename(late, laps.mend(late, self.nodes, self.change()))
        self.assertEqual(cells_of(built)[4], 2)         # 2000-2500, node 1 lies at 2000

    def test_what_the_disc_does_not_join_stays(self):
        change = self.change([1] * 6 + [3] * 6)
        built = laps.rename(self.bad, laps.mend(self.bad, self.nodes, change))
        self.assertEqual(cells_of(built)[24:35], cells_of(self.bad)[24:35])

    def test_computer_drivers_do_not_steer_into_the_obstacle(self):
        ring = [(2000, 600), (2300, 600), (2300, 900), (2000, 900)]
        built = laps.rename(self.bad, laps.mend(self.bad, self.nodes, self.change(ring=ring)))
        for k, node in enumerate(cells_of(built)[24:36]):
            if node < len(self.nodes):
                n = self.nodes[node]
                self.assertFalse(laps._through(ring, (250 + 500 * k, 1250), (n.x, n.y)), k)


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
        return orig, gt.read(built), [h for h in hints if "Fahrlinie, " in h]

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
            entries[1:1] = [{"x": 2510 + 20 * k, "y": 250, "z": 0} for k in range(12)]
        _, _, hints = self.build(change)
        self.assertTrue(hints)
        self.assertEqual(len(hints), len(set(hints)))


if __name__ == "__main__":
    unittest.main()
