import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import blocks  # noqa: E402

SQ = [(0, 0), (100, 0), (100, 100), (0, 100)]
L = [(0, 0), (300, 0), (300, 100), (100, 100), (100, 300), (0, 300)]
CIRCLE64 = [(round(5000 + 3000 * math.cos(2 * math.pi * i / 64)), round(5000 + 3000 * math.sin(2 * math.pi * i / 64)))
            for i in range(64)]
OCT = [(round(1000 * math.cos(2 * math.pi * i / 8)), round(1000 * math.sin(2 * math.pi * i / 8))) for i in range(8)]
STAR = [(round((1000 if i % 2 == 0 else 400) * math.cos(math.pi * i / 5)),
         round((1000 if i % 2 == 0 else 400) * math.sin(math.pi * i / 5))) for i in range(10)]
TEMPLATE_SIGN = -1          # NOTES.md "Teil 4: Spike": template footprints turn this way (game coordinates)


def area2(r):
    return sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r)))


def cross_signs(r):
    n = len(r)
    out = []
    for i in range(n):
        a, b, c = r[i], r[(i + 1) % n], r[(i + 2) % n]
        out.append((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]))
    return out


def convex(r):
    s = cross_signs(r)
    return all(x < 0 for x in s) or all(x > 0 for x in s)


class BlocksTest(unittest.TestCase):
    def test_square_one_piece(self):
        self.assertEqual(len(blocks.decompose(SQ)), 1)

    def test_convex_circle_one_piece(self):
        parts = blocks.decompose(CIRCLE64)
        self.assertEqual(len(parts), 1)
        self.assertEqual(len(parts[0]), 64)

    def test_carriers_octagon(self):
        polys, edges = blocks.carriers(blocks.decompose(OCT)[0])
        self.assertEqual([len(q) for q in polys], [4, 4, 4])
        self.assertEqual(edges, [(0, 0), (0, 1), (0, 2), (1, 1), (1, 2), (2, 1), (2, 2), (2, 3)])

    def test_carriers_pentagon_ends_with_triangle(self):
        polys, edges = blocks.carriers([(0, 0), (0, 10), (5, 15), (10, 10), (10, 0)])
        self.assertEqual([len(q) for q in polys], [4, 3])
        self.assertEqual(edges, [(0, 0), (0, 1), (0, 2), (1, 1), (1, 2)])

    def test_carriers_edges_lie_on_the_piece(self):
        piece = blocks.decompose(OCT)[0]
        polys, edges = blocks.carriers(piece)
        ring = [(piece[i], piece[(i + 1) % len(piece)]) for i in range(len(piece))]
        got = [(polys[j][k], polys[j][(k + 1) % len(polys[j])]) for j, k in edges]
        self.assertEqual(got, ring)

    def test_both_windings_same_result(self):
        self.assertEqual(blocks.decompose(SQ), blocks.decompose(SQ[::-1]))
        self.assertEqual(blocks.decompose(L), blocks.decompose(L[::-1]))

    def test_l_shape_two_pieces_cover_area(self):
        parts = blocks.decompose(L)
        self.assertEqual(len(parts), 2)
        self.assertEqual(sum(abs(area2(p)) for p in parts), abs(area2(L)))
        self.assertTrue(all(convex(p) for p in parts))

    def test_star_concave(self):
        parts = blocks.decompose(STAR)
        self.assertEqual(sum(abs(area2(p)) for p in parts), abs(area2(STAR)))
        self.assertTrue(all(convex(p) for p in parts))
        self.assertLessEqual(len(parts), 6)

    def test_deterministic(self):
        self.assertEqual(blocks.decompose(STAR), blocks.decompose(list(STAR)))

    def test_duplicate_and_collinear_points_removed(self):
        self.assertEqual(blocks.clean([(0, 0), (0, 0), (50, 0), (100, 0), (100, 100), (0, 100), (0, 0)]),
                         [(0, 0), (100, 0), (100, 100), (0, 100)])

    def test_too_few_points_reported(self):
        self.assertIn("Ecken", " ".join(blocks.problems([(0, 0), (10, 0), (20, 0)])))

    def test_self_intersection_reported(self):
        self.assertIn("schneidet", " ".join(blocks.problems([(0, 0), (100, 100), (100, 0), (0, 100)])))

    def test_out_of_range_reported(self):
        self.assertIn("32767", " ".join(blocks.problems([(0, 0), (40000, 0), (0, 100)])))

    def test_valid_has_no_problems(self):
        self.assertEqual(blocks.problems(L), [])
        self.assertEqual(blocks.problems(CIRCLE64), [])

    def test_winding_matches_template(self):
        for ring in (SQ, SQ[::-1], L, STAR):
            self.assertTrue(all(s * TEMPLATE_SIGN > 0 for p in blocks.decompose(ring) for s in cross_signs(p)))


if __name__ == "__main__":
    unittest.main()


sys.path.insert(0, os.path.dirname(__file__))
import struct  # noqa: E402
import synth  # noqa: E402
from mmtrack import gt, objects, spatial  # noqa: E402

FLOOR_Z = -50
QUAD = [(0, 0, FLOOR_Z), (0, 10, FLOOR_Z), (10, 0, FLOOR_Z), (10, 10, FLOOR_Z)]


def sec(rect, x0=0, wall=None):
    """One section: a list in cell 0 (the base), a floor plane over rect, optional wall box."""
    objs = [synth.plane(FLOOR_Z, rect)]
    if wall:
        objs.append(synth.box(wall, {0x40: synth.quad_tree(1)}))
    q = [(x + x0, y, z) for x, y, z in QUAD]
    return synth.section((2, 1, 1), {0: [synth.poly4(q)]}, objects=objs, grid2=bytes(8))


def two():
    return sec((0, 0, 4000, 4000)) + sec((4000, 0, 4000, 4000), x0=4000)


def boxes(p, section=None):
    return [o for o in objects.read(p) if o.type == 1 and (section is None or o.section == section)]


def apply(p, blks):
    errors = []
    out = blocks.apply(p, blks, errors)
    return out, errors


class ApplyTest(unittest.TestCase):
    def test_square_adds_one_box_with_invisible_carrier(self):
        out, errors = apply(two(), [{"polygon": [[100, 100], [600, 100], [600, 400], [100, 400]]}])
        self.assertEqual(errors, [])
        b = boxes(out)
        self.assertEqual(len(b), 1)
        self.assertEqual(b[0].section, 0)
        self.assertEqual(b[0].bbox, (100, 100, FLOOR_Z - blocks.DEFAULT_HEIGHT, 600, 400, FLOOR_Z))
        at = objects._poly_at(gt.Geometry(out))
        self.assertEqual({at[r].kind for r in b[0].refs}, {4})
        self.assertEqual({v[2] for r in b[0].refs for v in at[r].vertices}, {FLOOR_Z})
        self.assertEqual([n[1] for n in b[0].trees[0x40]], [0x48, 0x49, 0x4A, 0xDF])

    def test_height_and_second_section(self):
        out, errors = apply(two(), [{"polygon": [[5000, 100], [5600, 100], [5300, 400]], "height": 300}])
        self.assertEqual(errors, [])
        b = boxes(out)
        self.assertEqual((b[0].section, b[0].bbox[2]), (1, FLOOR_Z - 300))
        self.assertEqual([n[1] for n in b[0].trees[0x40]], [0x08, 0x09, 0x1E])

    def test_cells_unchanged(self):
        p = two()
        out, _ = apply(p, [{"polygon": [[100, 100], [600, 100], [600, 400], [100, 400]]}])
        self.assertEqual([s.cells for s in spatial.sections(out)], [s.cells for s in spatial.sections(p)])

    def test_l_shape_gives_two_boxes(self):
        L2 = [[100, 100], [700, 100], [700, 300], [300, 300], [300, 900], [100, 900]]
        out, errors = apply(two(), [{"polygon": L2}])
        self.assertEqual(errors, [])
        self.assertEqual(len(boxes(out)), 2)

    def test_circle_one_box(self):
        ring = [[round(2000 + 900 * math.cos(2 * math.pi * i / 64)), round(2000 + 900 * math.sin(2 * math.pi * i / 64))]
                for i in range(64)]
        out, errors = apply(two(), [{"polygon": ring}])
        self.assertEqual(errors, [])
        self.assertEqual(len(boxes(out)), 1)
        self.assertEqual(len(boxes(out)[0].trees[0x40]), 64)

    def test_block_outside_floor_rejected(self):
        _, errors = apply(two(), [{"polygon": [[100, 5000], [600, 5000], [600, 5400]]}])
        msg = " ".join(errors)
        self.assertIn("Hindernis 1", msg)
        self.assertIn("Boden", msg)

    def test_block_across_two_sections_rejected(self):
        _, errors = apply(two(), [{"polygon": [[3800, 100], [4200, 100], [4200, 400], [3800, 400]]}])
        msg = " ".join(errors)
        self.assertIn("Hindernis 1", msg)
        self.assertIn("0, 1", msg)

    def test_section_field_restricts(self):
        _, errors = apply(two(), [{"polygon": [[100, 100], [600, 100], [600, 400]], "section": 1}])
        self.assertIn("Sektion 1", " ".join(errors))

    def test_problems_prefixed(self):
        _, errors = apply(two(), [{"polygon": [[0, 0], [100, 100], [100, 0], [0, 100]]}, {"polygon": [[1, 1]]}])
        self.assertTrue(errors[0].startswith("Hindernis 1:"))
        self.assertTrue(any(e.startswith("Hindernis 2:") for e in errors))

    def test_bad_height_rejected(self):
        _, errors = apply(two(), [{"polygon": [[100, 100], [600, 100], [600, 400]], "height": 0}])
        self.assertIn("height", " ".join(errors))

    def test_block_overlapping_old_wall_builds(self):
        p = sec((0, 0, 4000, 4000), wall=(100, 100, -800, 600, 400, FLOOR_Z))
        out, errors = apply(p, [{"polygon": [[300, 200], [900, 200], [900, 500], [300, 500]]}])
        self.assertEqual(errors, [])
        self.assertEqual(len(boxes(out)), 2)

    def test_overlap_over_16_rejected(self):
        pillars = [{"polygon": [[1000 + 10 * i, 1000], [1040 + 10 * i, 1000], [1040 + 10 * i, 1040], [1000 + 10 * i, 1040]]}
                   for i in range(17)]
        _, errors = apply(two(), pillars)
        msg = " ".join(errors)
        self.assertIn("17", msg)
        self.assertIn("16", msg)
        _, errors = apply(two(), pillars[:16])
        self.assertEqual(errors, [])

    def test_too_many_objects_rejected(self):
        old = objects.MAX_OBJECTS
        objects.MAX_OBJECTS = 2                                      # section 0 holds the floor plane
        try:
            _, errors = apply(two(), [{"polygon": [[100, 100], [600, 100], [600, 400]]},
                                      {"polygon": [[1100, 100], [1600, 100], [1600, 400]]}])
        finally:
            objects.MAX_OBJECTS = old
        msg = " ".join(errors)
        self.assertIn("Hindernis 2", msg)
        self.assertIn("Grenze 2", msg)

    def test_deterministic(self):
        b = [{"polygon": [[100, 100], [700, 100], [700, 300], [300, 300], [300, 900], [100, 900]]}]
        self.assertEqual(apply(two(), b), apply(two(), b))
