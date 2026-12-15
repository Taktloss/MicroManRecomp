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
