import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.dirname(__file__))
from mmtrack import gt, line, objects, ownsection, sections, spatial  # noqa: E402
import synth  # noqa: E402
import test_drive  # noqa: E402

IDENTITY = (4096, 0, 0, 0, 4096, 0, 0, 0, 4096)
EMPTY = bytes([0, 0x10, 0xFF, 0, 0, 0, 1, 0])


def ring(x0, y0, x1, y1, z=-500, z1=None):
    """Counter-clockwise in the game's x/y, as drive.drivable_faces returns them; z1: height at x1."""
    z1 = z if z1 is None else z1
    return [(x0, y0, z), (x1, y0, z1), (x1, y1, z1), (x0, y1, z)]


TEMPLATE = test_drive._flagged(synth.poly0([(1, 2, 3), (400, 5, 6), (7, 800, 9)]), 0x5041)


def append(pay, *rings):
    return ownsection.append(pay, list(rings), TEMPLATE)


def header(pay, section):
    s = spatial.sections(pay)[section]
    return lambda fmt, field: struct.unpack_from("<" + fmt, pay, s.offset + field)


def cells(pay, section):
    """The 8 bytes of every cell of the second grid, row by row."""
    s, h = spatial.sections(pay)[section], header(pay, section)
    (nx, ny), at = h("2H", 0xB4), s.offset + h("I", 0xB8)[0]
    return [pay[at + 8 * k:at + 8 * k + 8] for k in range(nx * ny)]


class OwnSectionTest(unittest.TestCase):
    def test_header(self):
        pay, n = append(test_drive.payload(), ring(1000, 0, 1500, 5000, -400, -700), ring(1500, 0, 2000, 5000, -700))
        h = header(pay, n)
        self.assertEqual(n, 2)
        self.assertEqual(h("I", 0xC4), (0,))            # a group over 1 would be taken out of the game's chain
        self.assertEqual(h("H", 0xC2), (1,))
        self.assertEqual(h("3I", 0x08), (1, 3, 1))
        self.assertEqual(h("I", 0x14), (3,))            # nx * ny, else parts are not drawn
        self.assertEqual(h("9h", 0x1C), IDENTITY)
        self.assertEqual(h("9h", 0x3C), IDENTITY)
        self.assertEqual((h("2B", 0x2E), h("2B", 0x4E)), ((0x97, 0), (0x10, 0x20)))
        self.assertEqual(h("3i", 0x30), (1000, 0, -700))
        self.assertEqual(h("3i", 0x50), (-1000, 0, 700))
        self.assertEqual([h("3h", 0x5C + 8 * k) for k in range(8)],
                         [(x, y, z) for z in (-700, -400) for y in (0, 5000) for x in (1000, 2000)])
        self.assertEqual(h("2H", 0x9C), (2048, 0))
        self.assertEqual(h("I2HI", 0xA4), (0x7FFFFFFC, 0x1000, 0, 0))
        self.assertEqual(h("4H", 0xB0), (512, 512, 4, 11))
        self.assertEqual(h("3h", 0xBC), (300, 300, 0))  # the level of the grid is the highest face

    def test_previous_last_section_gets_its_size(self):
        whole = test_drive.payload()
        last = spatial.sections(whole)[-1]
        old = bytearray(whole)
        struct.pack_into("<I", old, last.offset, 0)
        for before in (bytes(old), whole):
            pay, n = append(before, ring(1000, 1000, 2000, 2000))
            self.assertEqual(len(spatial.sections(pay)), 3)
            self.assertEqual(n, 2)
            self.assertEqual(struct.unpack_from("<I", pay, last.offset)[0], last.end - last.offset)
            self.assertEqual(pay[:len(whole)], whole)
            self.assertEqual(header(pay, n)("I", 0)[0], len(pay) - len(whole))

    def test_first_list_shows_nothing(self):
        template, r = bytearray(TEMPLATE), ring(1000, 1000, 2000, 5000, -400, -700)
        for rings in ([r], [r[:3], r]):
            pay, n = ownsection.append(test_drive.payload(), rings, template)
            self.assertEqual(template, TEMPLATE)
            s = spatial.sections(pay)[n]
            start, = s.list_starts()
            found, = [pl for pl in gt.Geometry(pay).lists() if pl.start >= s.offset]
            self.assertEqual(found.start, start)
            (kind, (p,)), = found.groups
            self.assertEqual((kind, p.vertices), (0, [(2000, 5000, -700)] * 3))      # no area, a corner of the hull
            self.assertEqual((p.normal, p.surface_flags), ((0, 0, 4096), 0x5041))
            self.assertEqual(s.table + s.cells[s.cell_of(p.vertices[0])], start)
            self.assertEqual(spatial.build(gt.Geometry(pay)), pay)

    def test_lattice(self):
        self.assertEqual(ownsection.lattice([ring(1000, 1000, 2000, 1500), ring(2000, 1200, 3000, 1500)]),
                         (700, 700, 6, 3))

    def test_cells_wait_for_label(self):
        rings = [ring(1000, 1000, 3000, 1500)]
        pay, n = append(test_drive.payload(cells2=(0, 3, 0)), *rings)
        self.assertEqual(cells(pay, n), [EMPTY] * 18)
        old = test_drive.NODES
        ids = [0, 2, 3, 4, 5, 6, 7]                     # node 1 is gone
        new = [gt.RacingNode(0, 0, 0, 0, (i + 1) % 7, -1, 0, 0, 0) for i in range(7)]
        pay = line.retag(pay, old, new, ids)
        self.assertEqual({c[2] for c in cells(pay, 0)}, {2})
        self.assertEqual(cells(pay, n), [EMPTY] * 18)
        out = ownsection.label(pay, n, list(range(18)), 5, 2)
        self.assertEqual(cells(out, n), [bytes([0, 0x10, k, 0, 5, 0, 1, 2]) for k in range(18)])
        self.assertEqual(len(out), len(pay))
        at = spatial.sections(pay)[n].offset
        self.assertEqual(out[:at], pay[:at])

    def test_label_wants_every_cell(self):
        pay, n = append(test_drive.payload(), ring(1000, 1000, 3000, 1500))
        with self.assertRaises(ValueError):
            ownsection.label(pay, n, [1] * 17, 0, 0)

    def test_takes_a_floor(self):
        r = ring(1000, 1000, 2000, 2000)
        pay, n = append(test_drive.payload(), r)
        _, out, errors = test_drive.run(test_drive.entry("b", test_drive.up(r), offen=True, section=n), pay=pay)
        self.assertEqual(errors, [])
        o, = test_drive.new_objects(pay, out)
        self.assertEqual(o.section, n)
        self.assertEqual(sorted(test_drive.carrier(out, o).vertices), sorted(r))
        self.assertEqual(gt.Geometry(out).encode(), out)
        labelled = ownsection.label(out, n, [4] * len(cells(out, n)), 0, 0)
        self.assertEqual({c[2] for c in cells(labelled, n)}, {4})   # found behind what drive.apply put in
        self.assertEqual(len(objects.read(labelled)), len(objects.read(out)))

    def test_cell_found_by_the_build(self):
        r = ring(10000, 1000, 12000, 1500)              # beside the grids of the other sections
        pay, n = append(test_drive.payload(), r)
        x0, y0, nx, ny = ownsection.lattice([r])
        pay = ownsection.label(pay, n, list(range(nx * ny)), 0, 0)
        track = sections._Track(pay, test_drive.PATTERNS, test_drive.NODES)
        # on the face and in the cells at the rim
        for x, y in ((10000, 1000), (11100, 1300), (12000, 1500), (9700, 700), (12299, 1799)):
            node = (y - y0) // ownsection.CELL * nx + (x - x0) // ownsection.CELL
            self.assertEqual(sections._cell(track, n, (x, y, -500)), (0, node, 0))
        # whole cells: on this side the grid ends up to CELL - 1 further out
        for x, y, node in ((x0 + nx * 512 - 1, y0, nx - 1), (x0, y0 + ny * 512 - 1, (ny - 1) * nx)):
            self.assertEqual(sections._cell(track, n, (x, y, -500)), (0, node, 0))
        self.assertIsNone(sections._cell(track, n, (x0 + nx * 512, y0, -500)))
        self.assertIsNone(sections._cell(track, n, (x0, y0 + ny * 512, -500)))
        self.assertIsNone(sections._cell(track, n, (9699, 1000, -500)))
        self.assertIsNone(sections._cell(track, n, (10000, 699, -500)))

    def test_most(self):
        one, r = test_drive._section(0), ring(1000, 1000, 2000, 2000)
        pay, n = append(one * 55, r)
        self.assertEqual((n, len(spatial.sections(pay))), (55, 56))
        with self.assertRaisesRegex(gt.FormatError, "mehr als 56 Abschnitte"):
            append(one * 56, r)


if __name__ == "__main__":
    unittest.main()
