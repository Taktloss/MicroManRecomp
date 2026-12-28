import unittest

from tools.anzeigen import umriss

SQUARE = [(1, 1), (3, 1), (3, 3), (1, 3)]


class Fill(unittest.TestCase):
    def total(self, polygons, scale=1):
        return sum(map(sum, umriss.fill(polygons, 4, 4, scale))) / scale ** 2

    def test_edges_on_pixels_are_sharp(self):
        self.assertEqual(umriss.fill([SQUARE], 4, 4), [[0, 0, 0, 0], [0, 1, 1, 0], [0, 1, 1, 0], [0, 0, 0, 0]])

    def test_a_part_of_a_pixel(self):
        self.assertEqual(umriss.fill([[(0.25, 0), (1.5, 0), (1.5, 1), (0.25, 1)]], 2, 1), [[0.75, 0.5]])

    def test_a_hole_runs_the_other_way(self):
        hole = [(1.5, 1.5), (1.5, 2.5), (2.5, 2.5), (2.5, 1.5)]
        self.assertAlmostEqual(self.total([SQUARE, hole], 4), 3)

    def test_what_overlaps_counts_once(self):
        self.assertAlmostEqual(self.total([SQUARE, SQUARE]), 4)

    def test_beyond_the_field_it_is_cut(self):
        self.assertAlmostEqual(self.total([[(-5, -5), (9, -5), (9, 9), (-5, 9)]], 2), 16)

    def test_a_circle(self):
        self.assertAlmostEqual(self.total([umriss.circle(2, 2, 1.5)], 8), 7.07, delta=0.05)

    def test_a_curve_goes_through_the_middle(self):
        p = umriss.flat([[0, 0, 1], [2, 2, 0], [4, 0, 1]], 2)
        self.assertEqual(p, [(0, 0), (2.0, 1.0), (4, 0)])

    def test_wider(self):
        self.assertAlmostEqual(self.total(umriss.wider([SQUARE], 0.5), 8), 4 + 4 + 0.785, delta=0.05)

    def test_between(self):
        xs = [x for p in umriss.between("M", 2, 7, 10, 8) for x, _ in p]
        self.assertAlmostEqual(min(xs), 2)
        self.assertAlmostEqual(max(xs), 7)


if __name__ == "__main__":
    unittest.main()
