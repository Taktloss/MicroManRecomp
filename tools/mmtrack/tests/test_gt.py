import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import gt  # noqa: E402
import synth  # noqa: E402


class GtTest(unittest.TestCase):
    def test_roundtrip_synthetic(self):
        data = synth.make_gt()
        self.assertEqual(gt.write(gt.read(data)), data)

    def test_unknown_chunk_kept(self):
        data = synth.make_gt([synth.chunk(77, 3, bytes((i * 37) & 0xFF for i in range(30)))])
        t = gt.read(data)
        self.assertIn(77, [c.type for c in t.entries[0]])
        self.assertEqual(gt.write(t), data)

    def test_poly_fields(self):
        t = gt.read(synth.make_gt())
        polys = t.geometry(0).polys()
        self.assertEqual(len(polys), 2)
        p = polys[0]
        self.assertEqual(p.kind, 8)
        self.assertEqual(p.vertices, [(1, 2, 3), (4, 5, 6), (7, 8, 9)])
        self.assertEqual(p.surface_flags, 0xC0C0)
        before = bytes(p.raw)
        p.surface_flags = 0x0040
        self.assertEqual(sum(a != b for a, b in zip(before, p.raw)), 2)

    def test_geometry_edit_written(self):
        t = gt.read(synth.make_gt())
        g = t.geometry(0)
        g.polys()[1].vertices = [(-1, -2, -3), (4, 5, 6), (7, 8, 9)]
        t.set_geometry(0, g)
        again = gt.read(gt.write(t))
        self.assertEqual(again.geometry(0).polys()[1].vertices[0], (-1, -2, -3))
        self.assertEqual(again.geometry(1).polys()[1].vertices[0], (9, 9, 9))   # entry 1 untouched

    def test_record_size_is_fixed(self):
        t = gt.read(synth.make_gt())
        g = t.geometry(0)
        p = g.polys()[0]
        p.raw[44:47] = b"\x01\x02\x03"          # a write past the record end grows a bytearray
        with self.assertRaises(gt.FormatError) as cm:
            t.set_geometry(0, g)
        self.assertIn("44", str(cm.exception))

    def test_colors_and_uv_set(self):
        t = gt.read(synth.make_gt())
        p = t.geometry(0).polys()[0]
        self.assertEqual(p.colors, [(10, 20, 30)])
        p.colors = [(1, 2, 3)]
        self.assertEqual(p.raw[32:36], bytes((1, 2, 3, 0x24)))      # GPU code byte kept
        p.uv = [(5, 6), (7, 8), (9, 10)]
        self.assertEqual(p.uv, [(5, 6), (7, 8), (9, 10)])
        p.normal = (1, -2, 4095)
        self.assertEqual(p.normal, (1, -2, 4095))
        with self.assertRaises(ValueError):
            p.colors = [(1, 2, 3), (4, 5, 6)]

    def test_gouraud_colors_only_inside_record(self):
        p = gt.Poly(16, bytes(40))                  # 3 colours declared, record holds 2
        self.assertEqual(len(p.colors), 2)

    def test_surface_group(self):
        t = gt.read(synth.make_gt())
        p = t.geometry(0).polys()[0]
        p.surface_flags = 0xC000 | (5 << 6) | 0x3
        self.assertEqual(p.surface_group, 3 * 64 + 5)
        before = p.surface_flags
        p.surface_group = 2
        self.assertEqual(p.surface_flags, (before & ~0xCFC0) | (2 << 6))

    def test_quad_surface_at_1e(self):
        p = gt.Poly(12, bytes(52))
        struct.pack_into("<H", p.raw, 0x1E, 0xC000 | 2 << 6 | 45)
        self.assertEqual(p.surface_flags, 0xC000 | 2 << 6 | 45)
        self.assertEqual(p.surface, (45, 2))
        self.assertEqual(struct.unpack_from("<H", p.raw, 0x26)[0], 0)

    def test_triangle_surface_unchanged(self):
        t = gt.read(synth.make_gt())
        p = t.geometry(0).polys()[0]
        self.assertEqual(p.surface_flags, struct.unpack_from("<H", p.raw, 0x1E)[0])
        self.assertEqual(p.surface_flags, 0xC0C0)
        self.assertEqual(p.surface, (0, 3))

    def test_surface_setter_keeps_high_bits(self):
        p = gt.Poly(12, bytes(52))
        struct.pack_into("<H", p.raw, 0x1E, 0xC000)
        p.surface = (1, 3)
        self.assertEqual(struct.unpack_from("<H", p.raw, 0x1E)[0], 0xC000 | 3 << 6 | 1)
        p.surface_flags = 0x4000
        p.surface = (2, 4)
        self.assertEqual(p.surface_flags, 0x4000 | 4 << 6 | 2)

    def test_surface_setter_range(self):
        p = gt.Poly(12, bytes(52))
        for bad in ((64, 0), (0, 64), (-1, 0), (0, -1)):
            with self.assertRaises(ValueError):
                p.surface = bad

    def test_racing_line_read(self):
        t = gt.read(synth.make_gt())
        n = t.racing_line(0)
        self.assertEqual(len(n), 1)
        self.assertEqual((n[0].x, n[0].y, n[0].z, n[0].distance), (100, 200, 300, 5000))

    def test_racing_line_roundtrip(self):
        data = synth.make_gt()
        t = gt.read(data)
        t.set_racing_line(t.racing_line(0))
        self.assertEqual(gt.write(t), data)

    def test_racing_line_edit_all_entries(self):
        t = gt.read(synth.make_gt())
        nodes = t.racing_line(0)
        nodes[0].y = -1234
        t.set_racing_line(nodes)
        for e in range(2):
            self.assertEqual(struct.unpack_from("<h", t.chunk(e, 9).payload, 2)[0], -1234)

    def test_truncated_chunk_raises(self):
        data = bytearray(synth.make_gt())
        # first data block starts at 0x800: make chunk 0 claim more bytes than the block holds
        struct.pack_into("<I", data, 0x800 + 8, 0x100000)
        with self.assertRaises(gt.FormatError) as cm:
            gt.read(bytes(data))
        self.assertIn("0x", str(cm.exception))

    def test_indexed_list_past_chunk_end_raises(self):
        """A list the spatial index points at must parse; running past the chunk is an error
        with its offset, never silently kept raw."""
        geo = synth.geometry_payload([synth.poly8([(1, 2, 3)] * 3)] * 2)
        geo = geo.replace(struct.pack("<HH", 8, 2), struct.pack("<HH", 8, 3))[:-4]
        with self.assertRaises(gt.FormatError) as cm:
            gt.read(synth.make_gt(geo=geo))
        self.assertIn("0x", str(cm.exception))

    def test_indexed_list_beats_heuristic(self):
        """A record the heuristic would reject (GPU code 0) is still a list when the index says so."""
        geo = synth.geometry_payload([synth.poly8([(1, 2, 3)] * 3, code=0)])
        t = gt.read(synth.make_gt(geo=geo))
        self.assertEqual(len(t.geometry(0).polys()), 1)
        self.assertEqual(gt.write(t), synth.make_gt(geo=geo))

if __name__ == "__main__":
    unittest.main()
