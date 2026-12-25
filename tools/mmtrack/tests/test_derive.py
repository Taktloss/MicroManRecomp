import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import derive, gt  # noqa: E402

TRI = [(0, 0, 0), (1000, 0, 0), (0, 1000, 0)]


class DeriveTest(unittest.TestCase):
    def test_normal_axis_aligned(self):
        self.assertEqual(derive.normal(TRI), (0, 0, -4096))

    def test_normal_quad_uses_first_three(self):
        self.assertEqual(derive.normal(TRI + [(5000, 7000, 3000)]), (0, 0, -4096))

    def test_normal_degenerate_raises(self):
        with self.assertRaises(ValueError):
            derive.normal([(1, 1, 1)] * 3)

    def test_update_normal_keeps_stored_when_only_moved(self):
        moved = [(x + 300, y - 50, z + 999) for x, y, z in TRI]
        self.assertEqual(derive.update_normal(TRI, moved, (3, -2, -4095)), (3, -2, -4095))

    def test_update_normal_recomputes_when_turned(self):
        turned = [(0, 0, 0), (1000, 0, 0), (0, 0, 1000)]
        self.assertEqual(derive.update_normal(TRI, turned, (3, -2, -4095)), (0, 4096, 0))

    def _square(self):
        pts = [(0, 0, 0), (1000, 0, 0), (1000, 1000, 0), (0, 1000, 0)]
        return [gt.RacingNode(x, y, z, 1, (i + 1) % 4, -1, 0, 4096, 4096) for i, (x, y, z) in enumerate(pts)]

    def test_racing_distances_closed_loop(self):
        self.assertEqual(derive.racing_distances(self._square()), [4000, 1000, 2000, 3000])

    def test_racing_distances_3d_floor(self):
        ns = self._square()
        ns[1].z = 100                       # 0->1 = 1004.98..., 1->2 = 1004.98...
        self.assertEqual(derive.racing_distances(ns), [4009, 1004, 2009, 3009])

    def test_racing_distances_fork_shorter_way_counts(self):
        # as NURSERY: 1 -> 2 -> 3 or straight from 1 to 3; node 2 is measured back from where the ways meet
        ns = self._square()
        ns[1].b = 3
        self.assertEqual(derive.racing_distances(ns), [3414, 1000, 1414, 2414])
        ns = self._square()
        ns[1].b = 2                         # RATMAZE2: both ways lead to the same node
        self.assertEqual(derive.racing_distances(ns), [4000, 1000, 2000, 3000])

    def test_racing_distances_fork_to_nowhere(self):
        ns = self._square()
        ns[1].b = 9
        with self.assertRaises(ValueError):
            derive.racing_distances(ns)

    def test_racing_distances_not_a_loop(self):
        ns = self._square()
        ns[3].next = 2
        with self.assertRaises(ValueError):
            derive.racing_distances(ns)


if __name__ == "__main__":
    unittest.main()
