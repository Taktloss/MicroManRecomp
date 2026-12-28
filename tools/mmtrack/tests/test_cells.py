"""The nodes in the cells of a new track: every lane counts its laps, and the messages where one cannot."""
import math
import os
import random
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

import synth  # noqa: E402
import test_base  # noqa: E402
from mmtrack import base, cells, gt, road, spatial, trackdir  # noqa: E402
from mmtrack.sections import _grids  # noqa: E402

# an oval after a few soft pulls (part 17): with cells named after the nearest piece of the line, the lane at 0.55 of
# the width lost node 9 in the bend at (6020, 20670)
PULLED = [
    (9924, 22918, -4790), (10774, 22955, -4866), (11609, 23032, -4892), (12425, 23137, -4866),
    (13232, 23302, -4790), (14045, 23421, -4677), (14782, 23342, -4543), (15369, 23058, -4410),
    (15750, 22580, -4296), (15884, 21942, -4221), (15759, 21197, -4194), (15389, 20472, -4194),
    (14814, 19897, -4194), (14089, 19527, -4194), (13286, 19400, -4194), (12486, 19400, -4194),
    (11686, 19400, -4194), (10886, 19400, -4194), (10126, 19401, -4184), (9439, 19405, -4156),
    (8808, 19410, -4114), (8208, 19417, -4065), (7591, 19503, -4016), (6997, 19743, -3974),
    (6479, 20120, -3946), (6081, 20608, -3936), (5848, 21171, -3946), (5805, 21768, -3974),
    (5968, 22354, -4016), (6328, 22817, -4092), (6860, 23063, -4216), (7521, 23072, -4372),
    (8252, 22979, -4533), (9067, 22926, -4677)]
LANES = 21
STEP = 5


def pulled(way=1):
    return dict(road.oval(), punkte=[{"x": x, "y": y, "z": z, "breite": 800} for x, y, z in PULLED[::way]])


def lanes(r, parts, payload):
    """For each of LANES lanes, from 80 beside one wall to 80 beside the other: the node of the cell every STEP units
    of a lap."""
    grids, now = _grids(payload, spatial.sections(payload)), []
    of = {i: grids[k] for k, part in enumerate(parts, 1) for i in part}
    for k in range(LANES):
        ends = []
        for a, b in zip(r.left, r.right):
            share = 80 / math.dist(a[:2], b[:2])
            share += (1 - 2 * share) * k / (LANES - 1)
            ends.append([a[c] + (b[c] - a[c]) * share for c in (0, 1)])
        got = []
        for i, (a, b) in enumerate(zip(ends, ends[1:] + ends[:1])):
            count = math.ceil(math.dist(a, b) / STEP)
            for m in range(count):
                x, y = (int(a[c] + (b[c] - a[c]) * m / count) for c in (0, 1))
                (w, h), corner = of[i].size, [of[i].rows[c][3] >> 12 for c in (0, 1)]
                got.append(of[i].cells[8 * ((y + corner[1]) // h * (of[i].ends[0] // w) + (x + corner[0]) // w) + 2])
        now.append(got)
    return now


def counted(got, nodes, speed):
    """Laps in two rounds: the node of a cell counts when it is a neighbour of the one the figure has (0x8008FA38)."""
    have, laps_, step = got[0], 0, speed // STEP
    for k in range(0, 2 * len(got) + step, step):
        node = got[k % len(got)]
        if nodes[have].next == node:
            laps_ += node == 0
            have = node
        elif nodes[node].next == have:
            laps_ -= have == 0
            have = node
    return laps_


class LaneTest(unittest.TestCase):
    def check(self, t, r):
        payload, nodes = t.chunk(0, 0).payload, t.racing_line(0)
        for lane, got in enumerate(lanes(r, base._parts(r), payload)):
            for speed in (35, 50, 70):
                self.assertGreaterEqual(counted(got, nodes, speed), 2, (lane, speed))

    def build(self, s, by_hand):
        """(the track with this racing line, the hints)."""
        hints = []
        with tempfile.TemporaryDirectory() as folder:
            trackdir.write_json(os.path.join(folder, "track.json"), {
                "format": 1, "track": "RATMAZE1", "disc_sha256": "x", "lists": [], "floors": [], "textures": {},
                "blocks": [], "decor": [], "strasse": s, "racing_line": by_hand})
            return gt.read(trackdir.build(test_base.stock(), folder, hints)), hints

    def test_new_track(self):
        for way in (1, -1):
            s = pulled(way)
            self.check(test_base.track(s), road.read(s))

    def test_line_by_hand(self):
        """Also with fewer points."""
        s = pulled()
        entries = trackdir.whole(gt.read(trackdir.original(test_base.stock(), {"strasse": s})), {"strasse": s})[
            "racing_line"]
        by_hand = [dict(e) for k, e in enumerate(entries) if k % 7 != 3]
        by_hand[4]["y"] += 60
        t, _ = self.build(s, by_hand)
        self.assertEqual(len(t.racing_line(0)), len(by_hand))
        self.check(t, road.read(s))


    def test_points_too_close(self):
        """Some in a bunch: all laps count, and no hint says otherwise."""
        s = pulled()
        r = road.read(s)
        points = [dict(zip("xyz", map(round, r.at(r.length * k / 400)))) for k in range(400)]
        points[0]["id"] = 0
        t, hints = self.build(s, points[:96:13] + points[100:120] + points[121::13])
        self.check(t, r)
        self.assertTrue([m for m in hints if "Die Runden zählen" in m], hints)
        self.assertFalse([m for m in hints if "erkennt" in m or "zählt die Runde nicht" in m], hints)


class StoreyTest(LaneTest):
    """The road leads over itself."""
    test_new_track = test_line_by_hand = test_points_too_close = None

    def test_laps_count_on_both_storeys(self):
        for name, s in test_base.StoreyTest.CASES.items():
            with self.subTest(name):
                r, t = road.read(s), test_base.track(s)
                self.check(t, r)
                nodes = t.racing_line(0)
                there = cells.Cells(t.chunk(0, 0).payload, r, base._parts(r))
                self.assertEqual((there.faults(nodes), there.astray(nodes)), ([], []))
                self.assertEqual(cells.laps_of(r, [(n.x, n.y, n.z) for n in nodes]), 1)

    def test_random_roads(self):
        for seed in range(20):
            s = synth.chain(random.Random(seed), seed % 3 + 1)
            r, t = road.read(s), test_base.track(s)
            self.assertEqual(len(r.crossings), seed % 3 + 1)
            parts, nodes = base._parts(r), t.racing_line(0)
            self.assertFalse([p for c in r.crossings for p in c.pairs for part in parts if set(p) <= set(part)], seed)
            there = cells.Cells(t.chunk(0, 0).payload, r, parts)
            self.assertEqual((there.faults(nodes), there.astray(nodes)), ([], []), seed)
            if seed < 3:
                self.check(t, r)

    def test_along_tells_the_storeys_apart(self):
        r = road.read(synth.eight())
        (x, y), z = r.crossings[0].place, [r.points[w[0]][2] for w in (r.crossings[0].upper, r.crossings[0].lower)]
        up, low = (cells.along(r, x, y, v) for v in z)
        self.assertGreater(min(abs(up - low), r.length - abs(up - low)), 8000)


class CellsTest(unittest.TestCase):
    def setUp(self):
        self.road = road.read(road.oval())
        self.parts = base._parts(self.road)
        t = test_base.track(road.oval())
        self.payload, self.nodes = t.chunk(0, 0).payload, t.racing_line(0)

    def there(self, payload=None):
        return cells.Cells(payload or self.payload, self.road, self.parts)

    def test_a_node_names_a_later_one(self):
        there = self.there()
        self.assertEqual(there.astray(self.nodes), [])
        place, names = {i: p for p, i in enumerate(cells._order(self.nodes))}, there.read()
        for i, n in enumerate(self.nodes):
            piece = there.spots[round(n.x / cells.MESH), round(n.y / cells.MESH)][0]
            self.assertIn((place[names[there.cell(piece, n.x, n.y)]] - place[i]) % len(place), (1, 2), i)

    def test_fault_is_found(self):
        there = self.there()
        self.assertEqual(there.faults(self.nodes), [])
        cell = there.spots[min(there.spots)][1]
        raw = bytearray(self.payload)
        at = cells._at(raw, there.secs[cell[0]], cell[1]) + 2
        raw[at] = (raw[at] + len(self.nodes) // 2) % len(self.nodes)
        places = self.there(bytes(raw)).faults(self.nodes)
        x, y = min(there.spots)
        self.assertLess(min(math.dist(p, (x * cells.MESH, y * cells.MESH)) for p in places), 1000)

    def test_only_the_node_changes(self):
        after, fits = cells.label(self.payload, self.road, self.parts, self.nodes)
        self.assertEqual((after, fits), (self.payload, True))
        blank = bytearray(self.payload)
        there = self.there()
        for section, cell in there.along:
            blank[cells._at(blank, there.secs[section], cell) + 2] = 0
        self.assertEqual(cells.label(bytes(blank), self.road, self.parts, self.nodes)[0], self.payload)

    def test_too_many_points(self):
        """More than the cells along the lap can name one after the other: the end is found, and the fault as well."""
        points = [self.road.at(self.road.length * k / 200) for k in range(200)]
        nodes = [gt.RacingNode(*p[:3], 1, (i + 1) % 200, -1, 0, 4096, 4096) for i, p in enumerate(points)]
        there = self.there()
        raw = bytearray(self.payload)
        for (section, cell), places in there.along.items():
            raw[cells._at(raw, there.secs[section], cell) + 2] = int(200 * places[0] / there.length + 1) % 200
        there = self.there(bytes(raw))
        there.mended(nodes)
        self.assertTrue(there.faults(nodes))

    def test_direction(self):
        points = [(n.x, n.y) for n in self.nodes]
        self.assertEqual(cells.laps_of(self.road, points), 1)
        self.assertEqual(cells.laps_of(self.road, points[::-1]), -1)
        self.assertEqual(cells.laps_of(self.road, points[:3]), 0)


if __name__ == "__main__":
    unittest.main()
