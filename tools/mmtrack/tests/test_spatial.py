import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import gt, insert, spatial  # noqa: E402
import synth  # noqa: E402


def tri(x, y, z=0):
    return synth.poly8([(x, y, z), (x + 10, y, z), (x, y + 10, z)])


class SpatialTest(unittest.TestCase):
    def payload(self, translation=(0, 0, 0)):
        # 3x1x1 grid of 2048 units: list A near x=100 (cell 0), list B near x=4200 (cell 2)
        return synth.section((3, 1, 1), {0: [tri(100, 100)], 2: [tri(4200, 100)]}, translation)

    def test_decode_encode_identity(self):
        p = self.payload()
        idx = spatial.decode(gt.Geometry(p))
        self.assertEqual(len(idx.sections), 1)
        s = idx.sections[0]
        self.assertEqual(s.dims, (3, 1, 1))
        self.assertEqual([c != 0 for c in s.cells], [True, False, True])
        self.assertEqual(idx.encode(), p)

    def test_build_matches_original(self):
        p = self.payload()
        self.assertEqual(spatial.build(gt.Geometry(p)), p)

    def test_build_follows_moved_list(self):
        p = self.payload()
        geo = gt.Geometry(p)
        a = geo.lists()[0].groups[0][1][0]
        a.vertices = [(x + 2048, y, z) for x, y, z in a.vertices]      # cell 0 -> cell 1
        idx = spatial.decode(gt.Geometry(spatial.build(geo)))
        self.assertEqual([c != 0 for c in idx.sections[0].cells], [False, True, True])

    def test_build_uses_section_transform(self):
        # translation -2048 in x moves everything one cell down: A clamps to 0, B lands in cell 1
        p = self.payload(translation=(-2048, 0, 0))
        idx = spatial.decode(gt.Geometry(spatial.build(gt.Geometry(p))))
        self.assertEqual([c != 0 for c in idx.sections[0].cells], [True, True, False])

    def test_build_leaves_lists_without_a_cell(self):
        payload = synth.geometry_payload([synth.poly0([(0, 0, 0), (400, 0, 0), (0, 400, 0)])])
        payload, _ = insert.add_polys(payload, 0, [gt.Poly(0, synth.poly0([(1, 1, 0), (90, 0, 0), (0, 90, 0)]))])
        self.assertEqual(len(gt.Geometry(payload).lists()), 2)
        self.assertEqual(spatial.build(gt.Geometry(payload)), payload)

    def test_build_two_lists_one_cell_raises(self):
        p = self.payload()
        geo = gt.Geometry(p)
        b = geo.lists()[1].groups[0][1][0]
        b.vertices = [(x - 4096, y, z) for x, y, z in b.vertices]      # B into cell 0 as well
        with self.assertRaises(gt.FormatError) as cm:
            spatial.build(geo)
        self.assertIn("0x", str(cm.exception))

    def test_bad_section_header_raises(self):
        p = bytearray(self.payload())
        struct.pack_into("<I", p, 0x18, len(p) + 4)                      # cell table past the end
        with self.assertRaises(gt.FormatError):
            gt.Geometry(bytes(p))

    def _set_cell(self, p, ci, value):
        p = bytearray(p)
        struct.pack_into("<I", p, 0xCC + 4 * ci, value)
        return bytes(p)

    def test_misaligned_cell_raises(self):
        p = self.payload()
        cell2 = struct.unpack_from("<I", p, 0xCC + 8)[0]
        with self.assertRaises(gt.FormatError) as cm:
            gt.Geometry(self._set_cell(p, 2, cell2 + 2))
        self.assertIn("0x", str(cm.exception))

    def test_cell_into_other_list_raises(self):
        p = self.payload()
        cell0 = struct.unpack_from("<I", p, 0xCC)[0]
        with self.assertRaises(gt.FormatError):
            gt.Geometry(self._set_cell(p, 1, cell0 + 8))     # middle of list A

    def test_list_without_end_mark_into_next_raises(self):
        p = bytearray(self.payload())
        a_end = 0xCC + struct.unpack_from("<I", p, 0xCC + 8)[0] - 4     # A's end mark
        p[a_end:a_end + 4] = struct.pack("<HH", 8, 0)
        with self.assertRaises(gt.FormatError):
            gt.Geometry(bytes(p))

    def test_adding_polygon_rejected_on_encode(self):
        geo = gt.Geometry(self.payload())
        kind, polys = geo.lists()[0].groups[0]
        polys.append(polys[0])
        with self.assertRaises(gt.FormatError) as cm:
            geo.encode()
        self.assertIn("not supported", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
