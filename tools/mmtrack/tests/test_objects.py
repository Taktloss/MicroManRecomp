import hashlib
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


GRID2 = bytes(range(16))
SQ = [(500, 500, -10), (500, 600, -10), (600, 500, -10), (600, 600, -10)]


def with_new_quad(objs=True):
    """Footprint payload plus one inserted kind-4 record; returns (payload, record offset, base)."""
    from mmtrack import insert
    o = [synth.plane(-50), synth.box((100, 200, -400, 300, 900, -10), {0x40: synth.quad_tree(1)})] if objs else ()
    p = synth.section((2, 1, 1), {0: [synth.poly4(FOOT)], 1: [synth.poly8(TRI)]}, objects=o, grid2=GRID2)
    p, offs = insert.add_polys(p, 0, [gt.Poly(4, synth.poly4(SQ))])
    return p, offs[0], 0xCC + 8


class AddBoxTest(unittest.TestCase):
    def test_add_box_readable(self):
        p, off, base = with_new_quad()
        new = objects.add_box(p, 0, [(off, 4, k) for k in range(4)], (0, 0, -300, 100, 100, 0))
        o = objects.read(new)[-1]
        self.assertEqual((o.type, o.bbox, o.refs), (1, (0, 0, -300, 100, 100, 0), [off]))
        self.assertEqual(o.trees[0x40], synth.quad_tree((off - base) // 4))
        head = bytearray(new[o.offset:o.offset + 0x44])
        for k in (0, 2, 4, 8, 10, 12):
            head[k:k + 2] = b"\0\0"
        head[0x40:0x44] = b"\0\0\0\0"
        self.assertEqual(bytes(head), objects.BOX_HEAD)

    def test_add_box_keeps_existing_objects(self):
        p, off, _ = with_new_quad()
        new = objects.add_box(p, 0, [(off, 4, k) for k in range(4)], (0, 0, -300, 100, 100, 0))
        old, cur = objects.read(p), objects.read(new)
        self.assertEqual(len(cur), len(old) + 1)
        for a, b in zip(old, cur):
            self.assertEqual(p[a.offset:a.offset + 52], new[b.offset:b.offset + 52])
            self.assertEqual(a.refs, b.refs)
        self.assertEqual(struct.unpack_from("<I", new, 0)[0], len(new))
        b8 = struct.unpack_from("<I", new, 0xB8)[0]
        self.assertEqual(new[b8:], GRID2)

    def test_chain_leaf_over_0x7fff_is_stored_unsigned(self):
        # originals hold 10 116 solid leaves over 0x7FFF: the game reads them unsigned
        tree = objects._chain_tree([(4 * 0x8000, 4, 0)], 0)
        packed = struct.pack("<HHhh", *tree[-1])
        self.assertEqual(struct.unpack_from("<H", packed, 4)[0], 0x8000)
        with self.assertRaises(gt.FormatError):
            objects._chain_tree([(4 * 0xFFFF, 4, 0)], 0)

    def test_add_box_triangle_tree(self):
        from mmtrack import insert
        p, _, base = with_new_quad()
        p, offs = insert.add_polys(p, 0, [gt.Poly(0, synth.poly0(TRI))])
        new = objects.add_box(p, 0, [(offs[0], 0, k) for k in range(3)], (0, 0, -300, 100, 100, 0))
        i = (offs[0] - base) // 4
        self.assertEqual(objects.read(new)[-1].trees[0x40], [(i, 0x08, 1, -1), (i, 0x09, 2, -1), (i, 0x1E, i, -1)])

    def test_add_box_chain_over_three_quads(self):
        from mmtrack import insert
        p, _, base = with_new_quad()
        p, offs = insert.add_polys(p, 0, [gt.Poly(4, synth.poly4(SQ)) for _ in range(3)])
        chain = [(offs[0], 4, 0), (offs[0], 4, 1), (offs[0], 4, 2), (offs[1], 4, 1), (offs[1], 4, 2),
                 (offs[2], 4, 1), (offs[2], 4, 2), (offs[2], 4, 3)]
        tree = objects.read(objects.add_box(p, 0, chain, (0, 0, -300, 100, 100, 0)))[-1].trees[0x40]
        i = [(o - base) // 4 for o in offs]
        self.assertEqual(tree, [(i[0], 0x48, 1, -1), (i[0], 0x49, 2, -1), (i[0], 0x4A, 3, -1),
                                (i[1], 0x49, 4, -1), (i[1], 0x4A, 5, -1), (i[2], 0x49, 6, -1),
                                (i[2], 0x4A, 7, -1), (i[2], 0xDF, i[2], -1)])

    def test_add_box_section_without_objects(self):
        p, off, _ = with_new_quad(objs=False)
        new = objects.add_box(p, 0, [(off, 4, k) for k in range(4)], (0, 0, -300, 100, 100, 0))
        objs = objects.read(new)
        self.assertEqual(len(objs), 1)
        self.assertEqual(objs[0].refs, [off])
        self.assertEqual(new[struct.unpack_from("<I", new, 0xB8)[0]:], GRID2)

    def test_add_box_over_max_objects_raises(self):
        p, off, _ = with_new_quad()
        b = bytearray(p)
        struct.pack_into("<H", b, 0x9E, objects.MAX_OBJECTS)
        with self.assertRaises(gt.FormatError):
            objects.add_box(bytes(b), 0, [(off, 4, k) for k in range(4)], (0, 0, -300, 100, 100, 0))

    def test_add_box_bytes(self):
        # output of add_box before add_object was taken out of it
        for objs, sha in ((True, "fed7b5b97f82612f4472f22fd493a663ebf3447cda09aa1cd163303c9a99ba07"),
                          (False, "ce9e304395e50f213db8ca0d91f3c1834e7ee56be4bac5982138f1984831f110")):
            p, off, _ = with_new_quad(objs)
            new = objects.add_box(p, 0, [(off, 4, k) for k in range(4)], (0, 0, -300, 100, 100, 0))
            self.assertEqual(hashlib.sha256(new).hexdigest(), sha)

    def test_add_object(self):
        p, off, base = with_new_quad()
        i = (off - base) // 4
        nodes = [(i, 0x144, -1, 1), (i, 0x45, -1, 2), (i, 0x46, -1, 3), (i, 0x16F, -1, i)]
        head = bytearray(objects.BOX_HEAD)
        struct.pack_into("<hhh", head, 0, 1, 2, -300)
        struct.pack_into("<hhh", head, 8, 100, 200, 0)
        struct.pack_into("<I", head, 0x3C, len(head))
        new = objects.add_object(p, 0, head, nodes)
        o = objects.read(new)[-1]
        self.assertEqual((o.type, o.bbox, o.trees, o.refs), (1, (1, 2, -300, 100, 200, 0), {0x3C: nodes}, [off]))
        self.assertEqual(new[o.offset:o.offset + 0x44], bytes(head))
