import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.dirname(__file__))
from mmtrack import derive, gt, line  # noqa: E402
import synth  # noqa: E402

# driving order 0 -> 1 -> 2 -> 5 -> 3 -> 4 -> 0 (nodes 5 appended later, as on CONSOLE)
PTS = {0: (0, 0, 0), 1: (1000, 0, 0), 2: (2000, 0, 0), 5: (3000, 0, 0), 3: (3000, 1000, 0), 4: (0, 1000, 0)}
NEXT = {0: 1, 1: 2, 2: 5, 5: 3, 3: 4, 4: 0}


def line6():
    ns = []
    for i in range(6):
        x, y, z = PTS[i]
        ns.append(gt.RacingNode(x, y, z, 1 if i != 2 else 0, NEXT[i], -1, 0, 4096, 4096 + i))
    for n, d in zip(ns, derive.racing_distances(ns)):
        n.distance = d
    return ns


def err(fn, *a):
    with unittest.TestCase().assertRaises(line.LineError) as c:
        fn(*a)
    return " ".join(c.exception.messages)


class FormatTest(unittest.TestCase):
    def test_walk(self):
        self.assertEqual(line.walk(line6()), [0, 1, 2, 5, 3, 4])

    def test_to_json_follows_next(self):
        j = line.to_json(line6())
        self.assertEqual([e["id"] for e in j], [0, 1, 2, 5, 3, 4])
        self.assertEqual(j[3], {"id": 5, "x": 3000, "y": 0, "z": 0})

    def test_unchanged_is_none(self):
        self.assertIsNone(line.nodes(line.to_json(line6()), line6()))

    def test_moved_keeps_numbers(self):
        j = line.to_json(line6())
        j[3]["x"] = 3100
        ns, ids = line.nodes(j, line6())
        self.assertEqual(ns[5].x, 3100)
        self.assertEqual([n.next for n in ns], [1, 2, 5, 4, 0, 3])
        self.assertEqual(ids, [0, 1, 2, 3, 4, 5])

    def test_insert_renumbers(self):
        j = line.to_json(line6())
        j.insert(3, {"x": 2500, "y": 0, "z": 0})
        ns, ids = line.nodes(j, line6())
        self.assertEqual(len(ns), 7)
        self.assertEqual([n.next for n in ns], [1, 2, 3, 4, 5, 6, 0])
        self.assertEqual(ids, [0, 1, 2, None, 5, 3, 4])
        o2 = line6()[2]
        self.assertEqual((ns[3].a, ns[3].b, ns[3].w1, ns[3].w2), (o2.a, o2.b, o2.w1, o2.w2))
        self.assertEqual([n.distance for n in ns], derive.racing_distances(ns))
        self.assertEqual((ns[4].x, ns[4].w2), (3000, 4096 + 5))

    def test_delete(self):
        j = [e for e in line.to_json(line6()) if e["id"] != 3]
        ns, ids = line.nodes(j, line6())
        self.assertEqual(ids, [0, 1, 2, 5, 4])
        self.assertEqual([n.next for n in ns], [1, 2, 3, 4, 0])

    def test_id0_first(self):
        j = line.to_json(line6())
        j[0], j[2] = j[2], j[0]
        self.assertIn("Punkt 0", err(line.nodes, j, line6()))

    def test_id0_missing(self):
        self.assertIn("Punkt 0", err(line.nodes, line.to_json(line6())[1:], line6()))

    def test_duplicate_id(self):
        j = line.to_json(line6())
        j[4]["id"] = 2
        self.assertIn("doppelt", err(line.nodes, j, line6()))

    def test_unknown_id(self):
        j = line.to_json(line6())
        j[4]["id"] = 6
        self.assertIn("id 6", err(line.nodes, j, line6()))

    def test_too_few(self):
        self.assertIn("mindestens 3", err(line.nodes, line.to_json(line6())[:2], line6()))

    def test_too_many(self):
        j = line.to_json(line6()) + [{"x": 5, "y": 5, "z": 0} for _ in range(995)]
        self.assertIn("höchstens 1000", err(line.nodes, j, line6()))

    def test_bad_coordinate(self):
        j = line.to_json(line6())
        j[1]["x"] = 1.5
        self.assertIn("Punkt 2", err(line.nodes, j, line6()))

    def test_old_format_same_count(self):
        old = [{"x": n.x, "y": n.y, "z": n.z, "next": n.next} for n in line6()]
        old[5]["x"] = 3100
        ns, ids = line.nodes(old, line6())
        self.assertEqual(ns[5].x, 3100)
        self.assertEqual([n.next for n in ns], [1, 2, 5, 4, 0, 3])

    def test_old_format_unchanged(self):
        old = [{"x": n.x, "y": n.y, "z": n.z, "next": n.next} for n in line6()]
        self.assertIsNone(line.nodes(old, line6()))

    def test_old_format_other_count(self):
        old = [{"x": n.x, "y": n.y, "z": n.z, "next": n.next} for n in line6()][:5]
        self.assertIn("neu exportieren", err(line.nodes, old, line6()))

    def test_fork_change_count(self):
        ns = line6()
        ns[4].b = 3
        j = line.to_json(ns)
        j.insert(2, {"x": 1500, "y": 0, "z": 0})
        self.assertIn("Abzweigung", err(line.nodes, j, ns))


def grid_section(cells, matrix=(4096, 0, 0, 0, 4096, 0, 0, 0, 4096), size=1000, nx=4, ny=1):
    """Section whose second grid (+0xB0..+0xB8) holds cells = [(flags, node)] row by row."""
    g = b"".join(bytes([f, 0x10, n, 3, 0, 0, 1, 1]) for f, n in cells)
    sec = bytearray(synth.section((1, 1, 1), {0: [synth.poly0([(0, 0, 0), (1, 0, 0), (0, 1, 0)])]}, grid2=g))
    struct.pack_into("<9h", sec, 0x3C, *matrix)
    struct.pack_into("<4H", sec, 0xB0, size, size, nx, ny)
    return bytes(sec)


def cells_of(payload):
    off = struct.unpack_from("<I", payload, 0xB8)[0]
    nx, ny = struct.unpack_from("<2H", payload, 0xB4)
    return [payload[off + 8 * k + 2] for k in range(nx * ny)]


def straight(xs, y=500):
    """Closed line along x (out at y, back at y+3000), nodes in index order."""
    pts = [(x, y, 0) for x in xs] + [(xs[-1], y + 3000, 0), (xs[0], y + 3000, 0)]
    ns = [gt.RacingNode(x, yy, z, 1, (i + 1) % len(pts), -1, 0, 4096, 4096) for i, (x, yy, z) in enumerate(pts)]
    for n, d in zip(ns, derive.racing_distances(ns)):
        n.distance = d
    return ns


class RetagTest(unittest.TestCase):
    def test_retag_insert(self):
        old = straight([0, 4000])                  # 0 (0) -> 1 (4000) -> 2 -> 3
        sec = grid_section([(0, 1)] * 4)
        j = line.to_json(old)
        j.insert(1, {"x": 2000, "y": 500, "z": 0})
        ns, ids = line.nodes(j, old)
        self.assertEqual(cells_of(line.retag(sec, old, ns, ids)), [1, 1, 2, 2])

    def test_retag_delete(self):
        old = straight([0, 2000, 4000])            # 0 -> 1 (2000) -> 2 (4000) -> 3 -> 4
        sec = grid_section([(0, 1), (0, 1), (0, 2), (0, 2)])
        j = [e for e in line.to_json(old) if e["id"] != 1]
        ns, ids = line.nodes(j, old)
        self.assertEqual(cells_of(line.retag(sec, old, ns, ids)), [1, 1, 1, 1])

    def test_retag_renumbers_untouched_sections(self):
        old = straight([0, 2000, 4000])
        sec = grid_section([(0, 3), (0, 4), (0, 0), (0, 1)])
        j = [e for e in line.to_json(old) if e["id"] != 2]
        ns, ids = line.nodes(j, old)            # 0, 1, 3->2, 4->3
        out = cells_of(line.retag(sec, old, ns, ids))
        self.assertEqual(out, [2, 3, 0, 1])

    def test_retag_skips_ff_and_offroad(self):
        old = straight([0, 4000])
        sec = grid_section([(0, 0xFF), (1, 1), (0, 1), (0, 1)])
        j = line.to_json(old)
        j.insert(1, {"x": 2000, "y": 500, "z": 0})
        ns, ids = line.nodes(j, old)
        out = line.retag(sec, old, ns, ids)
        self.assertEqual(cells_of(out)[:2], [0xFF, 1])
        self.assertEqual(out[struct.unpack_from("<I", out, 0xB8)[0] + 8], 1)     # flags kept

    def test_retag_rotated_section(self):
        # local x = -world y, local y = world z (RATMAZE1 section 3 matrix); line along world y
        m = (0, -4096, 0, 0, 0, 4096, -4096, 0, 0)
        pts = [(0, 0, 500), (0, -4000, 500), (3000, -4000, 500), (3000, 0, 500)]
        old = [gt.RacingNode(x, y, z, 1, (i + 1) % 4, -1, 0, 4096, 4096) for i, (x, y, z) in enumerate(pts)]
        for n, d in zip(old, derive.racing_distances(old)):
            n.distance = d
        sec = grid_section([(0, 1)] * 4, matrix=m)
        j = line.to_json(old)
        j.insert(1, {"x": 0, "y": -2000, "z": 500})
        ns, ids = line.nodes(j, old)
        self.assertEqual(cells_of(line.retag(sec, old, ns, ids)), [1, 1, 2, 2])

    def test_retag_unchanged_numbering_identical(self):
        old = straight([0, 4000])
        sec = grid_section([(0, 1)] * 4)
        j = line.to_json(old)
        j[1]["x"] = 3900
        ns, ids = line.nodes(j, old)
        self.assertEqual(line.retag(sec, old, ns, ids), sec)


if __name__ == "__main__":
    unittest.main()
