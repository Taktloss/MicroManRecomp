import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import gt, objects, spatial  # noqa: E402
import synth  # noqa: E402

FOOT = [(100, 200, -10), (100, 900, -10), (300, 200, -10), (300, 900, -10)]
TRI = [(2100, 10, 0), (2110, 10, 0), (2100, 20, 0)]


def payload(foot=FOOT, extra_tree=None):
    """Cell 0: the footprint list (record at list+4 -> index 1); cell 1: a triangle list."""
    tree = extra_tree or synth.quad_tree(1)
    objs = [synth.plane(-50), synth.box((100, 200, -400, 300, 900, -10), {0x40: tree})]
    return synth.section((2, 1, 1), {0: [synth.poly4(foot)], 1: [synth.poly8(TRI)]}, objects=objs)


def payload_tri_first():
    """Cell 0: triangle list (the index base), cell 1: footprint at x 2100.. (index 14 = (0x10C - 0xD4) / 4)."""
    foot = [(x + 2000, y, z) for x, y, z in FOOT]
    tri = [(x - 2000, y, z) for x, y, z in TRI]
    objs = [synth.box((2100, 200, -400, 2300, 900, -10), {0x40: synth.quad_tree(14)})]
    return synth.section((2, 1, 1), {0: [synth.poly8(tri)], 1: [synth.poly4(foot)]}, objects=objs)


def swap(r):
    r.vertices = [(x - 2000 if r.kind == 4 else x + 2000, y, z) for x, y, z in r.vertices]


def moved(p, fn):
    """Apply fn(poly) to every polygon, rebuild the cell table as the build does."""
    geo = gt.Geometry(p)
    for q in geo.polys():
        fn(q)
    return spatial.build(gt.Geometry(geo.encode()))


def shift(dx, dy=0, kind=4):
    def f(q):
        if q.kind == kind:
            q.vertices = [(x + dx, y + dy, z) for x, y, z in q.vertices]
    return f


def box_of(p):
    return [o for o in objects.read(p) if o.type == 1][0]


class ObjectsTest(unittest.TestCase):
    def test_read_box_tree_refs(self):
        p = payload()
        b = box_of(p)
        self.assertEqual(b.bbox, (100, 200, -400, 300, 900, -10))
        self.assertEqual(b.trees[0x40], synth.quad_tree(1))
        self.assertEqual(b.refs, [0xCC + 8 + 4])          # header, 2-cell table, list header

    def test_update_bbox_follows_footprint(self):
        p = payload()
        q = moved(p, shift(-50, 30))
        self.assertEqual(objects.check(p, q), [])
        self.assertEqual(box_of(objects.update(p, q)).bbox, (50, 230, -400, 250, 930, -10))

    def test_update_bbox_follows_footprint_z(self):
        p = payload()
        q = moved(p, lambda r: setattr(r, "vertices", [(x, y, z - 100) for x, y, z in r.vertices])
                  if r.kind == 4 else None)
        self.assertEqual(objects.check(p, q), [])
        self.assertEqual(box_of(objects.update(p, q)).bbox, (100, 200, -500, 300, 900, -110))

    def test_check_reports_box_overflow(self):
        objs = [synth.box((100, 200, -400, 32600, 900, -10), {0x40: synth.quad_tree(1)})]   # box at the edge
        p = synth.section((2, 1, 1), {0: [synth.poly4(FOOT)], 1: [synth.poly8(TRI)]}, objects=objs)
        q = moved(p, shift(345))
        msg = " ".join(objects.check(p, q))
        self.assertIn("32945", msg)
        self.assertIn("Wand-Objekt 0", msg)

    def test_floor_leaving_wall_height_rejected(self):
        p = payload()                                      # box z -400..-10: reach -2360..235
        errors = []
        objects.set_floors(p, [{"section": 0, "index": 0, "z": -450}], errors)
        self.assertEqual(errors, [])
        objects.set_floors(p, [{"section": 0, "index": 0, "z": -3000}], errors)
        self.assertIn("Wand-Objekt 1", " ".join(errors))

    def test_update_rebases_after_cell_swap(self):
        p = payload_tri_first()
        q = moved(p, swap)                                 # footprint list is now the base
        self.assertEqual(objects.check(p, q), [])
        out = objects.update(p, q)
        self.assertEqual(box_of(out).refs, box_of(p).refs)  # same record, new index base
        self.assertEqual(box_of(out).trees[0x40], synth.quad_tree(1))

    def test_base_behind_footprint_rejected(self):
        p = payload()
        q = moved(p, lambda r: setattr(r, "vertices", [(x + 2000 if r.kind == 4 else x - 2000, y, z)
                                                       for x, y, z in r.vertices]))
        self.assertIn("Reihenfolge", " ".join(objects.check(p, q)))

    def test_unchanged_is_identity(self):
        p = payload()
        self.assertEqual(objects.check(p, p), [])
        self.assertEqual(objects.update(p, p), p)

    def test_nonconvex_footprint_rejected(self):
        p = payload()
        q = moved(p, lambda r: setattr(r, "vertices", [(400, 500, -10)] + r.vertices[1:]) if r.kind == 4 else None)
        self.assertIn("konvex", " ".join(objects.check(p, q)))

    def test_flipped_winding_rejected(self):
        p = payload()
        q = moved(p, lambda r: setattr(r, "vertices", [(x, 1100 - y, z) for x, y, z in r.vertices]) if r.kind == 4 else None)
        self.assertIn("Drehrichtung", " ".join(objects.check(p, q)))

    def test_big_tree_requires_rigid_move(self):
        tree = [(1, 0x48, 1, -1), (1, 0x49, 2, -1), (1, 0x42, 3, 4), (1, 0xDF, 1, -1), (1, 0xDF, 1, -1)]
        p = payload(extra_tree=tree)
        self.assertEqual(objects.check(p, moved(p, shift(-50, 30))), [])
        q = moved(p, lambda r: setattr(r, "vertices", [(120, 200, -10)] + r.vertices[1:]) if r.kind == 4 else None)
        self.assertIn("gemeinsam", " ".join(objects.check(p, q)))

    def test_floor_z_roundtrip(self):
        p = payload()
        self.assertEqual(objects.floors(p), [{"section": 0, "index": 0, "z": -50}])
        errors = []
        out = objects.set_floors(p, [{"section": 0, "index": 0, "z": -450}], errors)
        self.assertEqual(errors, [])
        self.assertEqual(objects.floors(out), [{"section": 0, "index": 0, "z": -450}])
        o = objects.read(out)[0].offset
        self.assertEqual(struct.unpack_from("<i", out, o + 0x2C)[0], 450)

    def test_floor_unknown_object_reported(self):
        errors = []
        objects.set_floors(payload(), [{"section": 0, "index": 1, "z": 0}], errors)
        self.assertTrue(errors)


if __name__ == "__main__":
    unittest.main()
