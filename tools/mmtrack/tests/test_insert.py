import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import gt, insert, objects, spatial  # noqa: E402
import synth  # noqa: E402

FOOT = [(100, 200, -10), (100, 900, -10), (300, 200, -10), (300, 900, -10)]
TRI = [(2100, 10, 0), (2110, 10, 0), (2100, 20, 0)]
SQ = [(500, 500, -10), (500, 600, -10), (600, 500, -10), (600, 600, -10)]
GRID2 = bytes(range(16))


def sec(foot_idx, size_field=None):
    """Cell 0: triangle list (index base), cell 1: footprint list; one box on the footprint."""
    objs = [synth.plane(-50), synth.box((100, 200, -400, 300, 900, -10), {0x40: synth.quad_tree(foot_idx)})]
    return synth.section((2, 1, 1), {0: [synth.poly8(TRI)], 1: [synth.poly4(FOOT)]},
                         objects=objs, grid2=GRID2, size_field=size_field)


def two_sections(last_size_zero=False):
    a = sec(14)                                    # (0xCC + 8 + 4 + 44 + 4 + 4) - (0xCC + 8) = 0x38 -> 14
    b = sec(14, size_field=0 if last_size_zero else None)
    return a + b


def u32(p, o):
    return struct.unpack_from("<I", p, o)[0]


def polys_at(p):
    return objects._poly_at(gt.Geometry(p))


def new_quad():
    return gt.Poly(4, synth.poly4(SQ))


class InsertTest(unittest.TestCase):
    def test_add_polys_keeps_old_refs(self):
        p = two_sections()
        new, offs = insert.add_polys(p, 0, [new_quad()])
        at = polys_at(new)
        for o in objects.read(new):
            for r in o.refs:
                self.assertEqual(at[r].vertices, FOOT)
        self.assertEqual(at[offs[0]].vertices, SQ)
        self.assertEqual(at[offs[0]].kind, 4)

    def test_add_polys_updates_header_fields(self):
        p = two_sections()
        s0 = spatial.sections(p)[0]
        new, _ = insert.add_polys(p, 0, [new_quad()])
        n = len(new) - len(p)
        self.assertEqual(n, 4 + 40 + 4)
        self.assertEqual(u32(new, 0), u32(p, 0) + n)
        self.assertEqual(u32(new, 0xAC), u32(p, 0xAC) + n)
        self.assertEqual(u32(new, 0xB8), u32(p, 0xB8) + n)
        self.assertEqual(new[u32(new, 0xB8):u32(new, 0xB8) + 16], GRID2)
        self.assertEqual(new[s0.end + n:], p[s0.end:])            # section 1 untouched, just later

    def test_add_polys_cells_unchanged(self):
        p = two_sections()
        new, _ = insert.add_polys(p, 1, [new_quad(), gt.Poly(0, synth.poly0(TRI))])
        self.assertEqual([s.cells for s in spatial.sections(new)], [s.cells for s in spatial.sections(p)])

    def test_add_polys_groups_by_kind_offsets_in_input_order(self):
        p = two_sections()
        tri = gt.Poly(0, synth.poly0(TRI))
        new, offs = insert.add_polys(p, 0, [new_quad(), tri, new_quad()])
        at = polys_at(new)
        self.assertEqual([at[o].kind for o in offs], [4, 0, 4])

    def test_add_polys_last_section_size_zero_stays_zero(self):
        p = two_sections(last_size_zero=True)
        off1 = spatial.sections(p)[1].offset
        new, offs = insert.add_polys(p, 1, [new_quad()])
        self.assertEqual(u32(new, off1), 0)
        self.assertEqual(polys_at(new)[offs[0]].vertices, SQ)
        self.assertEqual(len(objects.read(new)), 4)

    def test_add_polys_index_overflow_rejected(self):
        p = two_sections()
        with self.assertRaises(gt.FormatError):
            insert.add_polys(p, 0, [new_quad() for _ in range(6600)])     # > 0xFFFF * 4 bytes

    def test_add_polys_section_without_lists_rejected(self):
        p = synth.section((0, 0, 0), {}, objects=[synth.plane(-50)])
        with self.assertRaises(gt.FormatError):
            insert.add_polys(p, 0, [new_quad()])


if __name__ == "__main__":
    unittest.main()
