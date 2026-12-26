import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

from mmtrack import cells, gt, line, ownsection, road  # noqa: E402


def nodes(points):
    out = [gt.RacingNode(x, y, z, 1, (i + 1) % len(points), -1, 0, 4096, 4096) for i, (x, y, z) in enumerate(points)]
    line._distances(out)
    return out


def oval(backwards=False, count=26):
    r = road.read(road.oval())
    points = [r.at(r.length * k / count) for k in range(count)]
    return r, nodes(points[::-1] if backwards else points)


def labelled(r, line_):
    """{(column, row): node} of a section around the road, and its corner."""
    rings = [ring for _, ring in r.floors()]
    x0, y0, nx, ny = ownsection.lattice(rings)
    raw = cells.label(ownsection.alone(rings, bytes(32)), line_)
    grid = raw[-8 * nx * ny:]
    return {(k % nx, k // nx): grid[8 * k + 2] for k in range(nx * ny)}, x0, y0


class LabelTest(unittest.TestCase):
    def test_a_node_names_a_later_one(self):
        """Also backwards. AHEAD before a node the cells name the next one, so the cell of a node does too."""
        for backwards in (False, True):
            r, line_ = oval(backwards)
            grid, x0, y0 = labelled(r, line_)
            for i, n in enumerate(line_):
                got = grid[(n.x - x0) // 512, (n.y - y0) // 512]
                self.assertIn((got - i) % len(line_), (1, 2), (backwards, i))

    def test_rule(self):
        square = nodes([(1000, 1000, 0), (5000, 1000, 0), (5000, 5000, 0), (1000, 5000, 0)])
        ring = [(1000, 1000, 0), (5000, 1000, 0), (5000, 5000, 0), (1000, 5000, 0)]
        raw = cells.label(ownsection.alone([ring], bytes(32)), square)
        x0, y0, nx, ny = ownsection.lattice([ring])
        grid = raw[-8 * nx * ny:]
        row = (1000 - y0) // 512
        for column in range(nx):
            x = x0 + 512 * column + 256
            if 1500 < x < 4900:
                self.assertEqual(grid[8 * (row * nx + column) + 2], 1 if 5000 - x >= cells.AHEAD else 2, x)

    def test_cells_side_by_side_on_the_road(self):
        for backwards in (False, True):
            r, line_ = oval(backwards)
            grid, x0, y0 = labelled(r, line_)
            last = None
            for k in range(int(r.length) // 50):
                x, y, _ = r.at((-50 if backwards else 50) * k)
                now = grid[(x - x0) // 512, (y - y0) // 512]
                if last is not None:
                    self.assertIn((now - last) % len(line_), (0, 1), (backwards, k))
                last = now

    def test_only_the_node_changes(self):
        r, line_ = oval()
        before = ownsection.alone([ring for _, ring in r.floors()], bytes(32))
        after = cells.label(before, line_)
        diff = [i for i in range(len(before)) if before[i] != after[i]]
        start = len(before) - 8 * math.prod(ownsection.lattice([ring for _, ring in r.floors()])[2:])
        self.assertTrue(diff and all((i - start) % 8 == 2 and i >= start for i in diff))


if __name__ == "__main__":
    unittest.main()
