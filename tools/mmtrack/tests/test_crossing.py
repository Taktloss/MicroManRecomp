import os
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

from mmtrack import bridge, crossing, gt, sections  # noqa: E402
from mmtrack.bridge import Face  # noqa: E402
from mmtrack.crossing import CELL, Way  # noqa: E402
import synth  # noqa: E402
from test_bridge import down_ramp, flat, plate, ring_line, track, up_ramp  # noqa: E402
from test_drive import GROUND, TOP, _section  # noqa: E402

SIDE = 13312                # of the ground, from -512: 26 cells


def closed(*corners, step=1000):
    """A racing line through the corners (x, y) or (x, y, z), a node every step units; every side runs along an axis."""
    out, corners = [], [(*c, GROUND)[:3] for c in corners]
    for a, b in zip(corners, corners[1:] + corners[:1]):
        n = max(1, max(abs(b[k] - a[k]) for k in (0, 1)) // step)
        out += [tuple(a[k] + (b[k] - a[k]) * i // n for k in range(3)) for i in range(n)]
    return ring_line(len(out), lambda i: out[i])


def two_roads():
    """Out on y 1000 (nodes 0..12), over x 12000 and back on y 11000 (22..34) and x 0."""
    return closed((0, 1000), (12000, 1000), (12000, 11000), (0, 11000))


def ground(nodes, flags=0x20):
    """A level section whose cells name the end of the nearest stretch, with bit 5."""
    cells = {}
    for k in range(26 * 26):
        x, y = (CELL * v - 512 + 256 for v in (k % 26, k // 26))
        near = min((crossing._onto((a.x, a.y), (nodes[a.next].x, nodes[a.next].y), (x, y))[0], a.next) for a in nodes)
        cells[k] = flags, near[1], 0
    return _section(0, planes=[synth.plane(GROUND, (-512, -512, SIDE, SIDE))], cells2=cells,
                    grid2=(-512, -512, CELL, CELL, 26, 26))


def lane(x0, x1, *profile):
    """Faces from x0 to x1 along y through the profile [(y, z)]."""
    return [Face("Befahrbar a", [(x0, a, za), (x1, a, za), (x1, b, zb), (x0, b, zb)], True, False, 1)
            for (a, za), (b, zb) in zip(profile, profile[1:])]


def lattice(faces):
    """(x0, y0, columns, rows) with 300 around the faces."""
    lo, hi = ([f(v[k] for face in faces for v in face.ring) for k in (0, 1)] for f in (min, max))
    return (lo[0] - 300, lo[1] - 300, *(-(-(hi[k] - lo[k] + 600) // CELL) for k in (0, 1)))


def scene(nodes, faces):
    """(track, ride, group) of one bridge over the ground."""
    t = track(ground(nodes), nodes=nodes)
    ride = bridge._Ride(t, faces)
    assert len(ride.groups) == 1, ride.groups
    return t, ride, ride.groups[0]


def cells(ride, group, grid=None):
    """Rows of the labels."""
    grid = grid or lattice(ride.faces)
    got = crossing.labels(ride, group, grid)
    return [got[k:k + grid[2]] for k in range(0, len(got), grid[2])]


def verdict(nodes, faces):
    """bridge.verdict of the faces in a section of their own with the cells of labels."""
    _, ride, group = scene(nodes, faces)
    grid = lattice(faces)
    own = _section(0, planes=(), grid2=(*grid[:2], CELL, CELL, *grid[2:]),
                   cells2={k: (0, n, 0) for k, n in enumerate(crossing.labels(ride, group, grid))})
    return bridge.verdict(track(ground(nodes), own, nodes=nodes), faces, [1] * len(faces))


def cross(x=6000, width=600):
    """A bridge from the first road to the second one."""
    return lane(x, x + width, (1000, GROUND), (2200, GROUND - 600), (6000, GROUND - 600), (9800, GROUND - 600),
                (11000, GROUND))


def around():
    """A bridge from the first road over the second one and back."""
    top = GROUND - 600
    return lane(4000, 4600, (1000, GROUND), (2200, top), (11700, top)) + \
        lane(5400, 6000, (1000, GROUND), (2200, top), (11700, top)) + lane(4000, 6000, (11700, top), (12200, top))


def over_it():
    """The line over cross()."""
    return closed((0, 1000), (6300, 1000), (6300, 2200, GROUND - 600), (6300, 9800, GROUND - 600), (6300, 11000),
                  (0, 11000))


def short_ramps(x):
    """(nodes, faces) of a bridge with ramps 800 long around x and the line over it, whose stretches are at least
    1000 long. Where it leaves the bridge the ground names its last node and, beside it, the one after."""
    top = GROUND - 600
    points = [(x - 5000 + 1000 * i, 1000, GROUND) for i in range(6)]
    points += [(x, y, top) for y in (*range(1800, 8801, 1000), 10200)]
    points += [(x - 1000 * i, 11000, GROUND) for i in range(6)]
    points += [(x - 5000, y, GROUND) for y in range(10000, 1000, -1000)]
    return ring_line(len(points), lambda i: points[i]), \
        lane(x - 300, x + 300, (1000, GROUND), (1800, top), (6000, top), (10200, top), (11000, GROUND))


def shortcut(ride, group):
    """The numbers of the points that the message about a shortcut names (trackdir._shortcut), or None."""
    found = crossing.forbidden(ride, group)
    return found and crossing.numbers(ride.track.nodes, *found)


class LengthTest(unittest.TestCase):
    def test_is_shortcut(self):
        for line, over, want in ((8000, 6000, False), (8000, 5999, True), (1000, 500, False), (1000, 499, True),
                                 (5000, 7000, False)):
            self.assertEqual(crossing.is_shortcut(line, over), want, (line, over))
        for line, over, want in ((5000, 3500, False), (5000, 3499, True), (7000, 5400, False)):
            self.assertEqual(crossing.is_shortcut(line, over, 1500), want, (line, over))

    def test_along(self):
        corners = [(0, 0, 0), (10000, 0, 0), (10000, 10000, 0), (0, 10000, 0)]
        nodes = ring_line(4, lambda i: corners[i])

        def along(p, m, q, n):
            got = {crossing.along(nodes, *v) for v in ((Way(0, p, 0, m), Way(0, q, 0, n)),
                                                       (Way(0, q, 0, n), Way(0, p, 0, m)))}
            self.assertEqual(len(got), 1)
            return got.pop()
        self.assertEqual(along((5000, 0), 1, (5000, 10000), 3), 20000)
        self.assertEqual(along((1000, 0), 1, (0, 1000), 0), 2000)
        self.assertEqual(along((1000, 0), 1, (3500, 300), 1), 2500)
        nodes[0].b = 2                                          # the diagonal, 14142 long
        self.assertEqual(along((1000, 0), 1, (9000, 10000), 3), 1000 + 14142 + 1000)

    def test_along_from_the_stretch_behind_the_neighbour(self):
        # the ground may name a neighbour of the ends of the nearest stretch: here 3 on the stretch 4-5
        nodes = closed((0, 0), (10000, 0), (10000, 10000), (0, 10000))
        self.assertEqual(crossing.along(nodes, Way(0, (4500, 0), GROUND, 3), Way(0, (1000, 0), GROUND, 1)), 3500)

    def test_along_stays_on_its_road(self):
        # the way up lies nearer to a stretch far on along the line than to that of its node
        nodes = closed((0, 0), (10000, 0), (10000, 1000), (0, 1000))
        self.assertEqual(crossing.along(nodes, Way(0, (2000, 600), GROUND, 3), Way(0, (4000, 0), GROUND, 4)), 2000)

    def test_over(self):
        def over(faces, p, q):
            ride = bridge._Ride(track(_section(0)), faces)
            a, b = Way(0, p, 0, 0), Way(len(faces) - 1, q, 0, 0)
            got = crossing.over(ride, range(len(faces)), a, b)
            self.assertEqual(crossing.over(ride, range(len(faces)), b, a), got)
            return got
        self.assertEqual(over([plate()], (1000, 1200), (3000, 1200)), 2000)
        want = 2 * (900 ** 2 + 400 ** 2) ** .5 + 2000
        self.assertAlmostEqual(over([up_ramp(), plate(), down_ramp()], (100, 1250), (3900, 1250)), want, delta=2)
        self.assertIsNone(over([up_ramp(), down_ramp()], (100, 1250), (3900, 1250)))


class WaysTest(unittest.TestCase):
    def test_ways(self):
        a, b = (0, 4, 0), (0, 7, 0)
        t = track(_section(0, cells2={k: a if k % 8 < 4 else b for k in range(48)}))
        faces = [up_ramp(), plate(), down_ramp()]
        ride = bridge._Ride(t, faces)
        got = crossing.ways(ride, [0, 1, 2])
        self.assertEqual([(w.face, w.node) for w in got], [(0, 4), (2, 7)])
        for w in got:
            self.assertEqual(ride.starts[w.face][w.point], w.node)
            self.assertEqual(w.point[1], 1250)
            self.assertLessEqual(abs(w.z - GROUND), 75)

    def test_one_for_every_node_of_a_place(self):
        # the ground names 4 up to y 1250 and 5 beyond it: one foot, two ways, each in the middle of its points
        cells2 = {0: (0, 5, 0), 1: (0, 4, 0)}
        t = track(_section(0, cells2=cells2, grid2=(-1000, 251, 8192, 1000, 1, 2)))
        for faces in ([up_ramp(), plate()], [flat(100, y, 1000, y + 250, GROUND, TOP) for y in (1000, 1250)]):
            ride = bridge._Ride(t, faces)
            self.assertEqual(len(ride.places([0, 1])), 1)
            got = crossing.ways(ride, [0, 1])
            self.assertEqual([w.node for w in got], [4, 5])     # by number, not by place
            self.assertTrue(got[1].point[1] < 1251 <= got[0].point[1], got)

    def test_place_without_a_node(self):
        nodes = two_roads()
        t, ride, group = scene(nodes, cross())
        self.assertEqual({w.face for w in crossing.ways(ride, group)}, {0, 3})
        ride.starts[3] = {}
        self.assertEqual({w.face for w in crossing.ways(ride, group)}, {0})
        self.assertIsNone(shortcut(ride, group))

    def test_look(self):
        sec = bytearray(_section(0, cells2=(0, 7, 0)))
        at = int.from_bytes(sec[0xB8:0xBC], "little")
        for k in range(48):
            sec[at + 8 * k + 4], sec[at + 8 * k + 7] = k, 100 + k
        t = track(bytes(sec))
        ride = bridge._Ride(t, [up_ramp(), plate()])
        way = crossing.ways(ride, [0, 1])[0]
        k = 8 * ((way.point[1] + 1000) // 1024) + (way.point[0] + 1000) // 1024
        self.assertEqual(crossing.look(t, way), (k, 100 + k))


class ShortcutTest(unittest.TestCase):
    def of(self, nodes, faces):
        _, ride, group = scene(nodes, faces)
        return shortcut(ride, group)

    def test_detour(self):
        self.assertIsNone(self.of(two_roads(), around()))

    def test_connection_without_line(self):
        nodes = two_roads()
        _, ride, group = scene(nodes, cross())
        found = crossing.ways(ride, group)
        a, b = found[0].node, next(w.node for w in found if w.face == 3)
        self.assertIn(a, (6, 7))
        self.assertIn(b, (28, 29))
        self.assertEqual(shortcut(ride, group), (a + 1, b + 1))

    def test_forbidden(self):
        """The two ways up themselves, the pair that shortcut names."""
        _, ride, group = scene(two_roads(), cross())
        a, b = crossing.forbidden(ride, group)
        found = crossing.ways(ride, group)
        self.assertEqual((a, b), (found[0], next(w for w in found if w.face == 3)))
        self.assertEqual(shortcut(ride, group), (a.node + 1, b.node + 1))
        _, ride, group = scene(two_roads(), around())
        self.assertIsNone(crossing.forbidden(ride, group))

    def test_numbers_as_in_the_list(self):
        # the same line, its nodes numbered otherwise: 0 stays, the others run the other way round
        old = two_roads()
        n = len(old)
        nodes = [gt.RacingNode(**vars(old[-i % n])) for i in range(n)]
        for i, v in enumerate(nodes):
            v.next = (i - 1) % n
        _, ride, group = scene(nodes, cross())
        found = crossing.ways(ride, group)
        a, b = found[0].node, next(w.node for w in found if w.face == 3)
        self.assertEqual(shortcut(ride, group), (-a % n + 1, -b % n + 1))
        nodes[20].b = 18                                        # with a fork they are listed by number
        _, ride, group = scene(nodes, cross())
        self.assertEqual(shortcut(ride, group), (a + 1, b + 1))

    def test_two_roads_at_one_place(self):
        # a plate 40 high: its long sides lie on the ground all the way from one road to the other
        nodes = ring_line(8, lambda i: (*((0, 1000), (4000, 1000), (4000, 3000), (0, 3000), (0, 12000), (12000, 12000),
                                          (12000, 0), (0, 0))[i], GROUND))
        _, ride, group = scene(nodes, lane(1500, 2100, (1300, GROUND - 40), (3000, GROUND - 40)))
        self.assertEqual(len(ride.places(group)), 1)
        self.assertEqual([w.node for w in crossing.ways(ride, group)], [1, 3])
        self.assertEqual(shortcut(ride, group), (2, 4))

    def test_low_plate_along_its_road(self):
        # many nodes at one place, over the middle of the road and beside it, also round its corner
        nodes = two_roads()
        profile = [(y, GROUND - 40) for y in range(1500, 9501, 1000)]
        for x, skip in ((11200, 1), (11400, 0), (11700, 0), (12000, 0)):
            _, ride, group = scene(nodes, lane(x, x + 600, *profile[skip:]))
            self.assertEqual(len(ride.places(group)), 1)
            self.assertGreater(len(crossing.ways(ride, group)), 6)
            self.assertIsNone(shortcut(ride, group), x)
        faces = lane(11700, 12300, (700, GROUND - 40), (1300, GROUND - 40), *profile[1:])
        faces += [flat(x, 700, x + 900, 1300, GROUND - 40) for x in range(9000, 11700, 900)]
        self.assertIsNone(self.of(nodes, faces))

    def test_foot_inside_a_corner(self):
        # the line turns at (12000, 1000); the foot beside it lies on cells of two nodes, on the same ground
        nodes, top, seen = two_roads(), GROUND - 600, set()
        for width in (600, 900):
            for y in range(1300, 2001, 100):
                for x in (11400, 11600):
                    faces = [flat(a, y - width // 2, b, y - width // 2 + width, z0, z1)
                             for a, b, z0, z1 in ((8000, x - 1200, top, top), (x - 1200, x, top, GROUND))]
                    _, ride, group = scene(nodes, faces)
                    seen.add(tuple(w.node for w in crossing.ways(ride, group)))
                    self.assertIsNone(shortcut(ride, group), (width, x, y))
        self.assertIn((12, 13), seen)

    def test_low_plate_inside_a_corner(self):
        _, ride, group = scene(two_roads(), lane(11200, 11800, *[(y, GROUND - 40) for y in range(1500, 9501, 1000)]))
        self.assertIsNone(shortcut(ride, group))

    def test_least_saving(self):
        """More at one place than between two."""
        nodes = ring_line(8, lambda i: (*((0, 1000), (4000, 1000), (4000, 3000), (0, 3000), (0, 12000), (12000, 12000),
                                          (12000, 0), (0, 0))[i], GROUND))
        one = scene(nodes, lane(1500, 2100, (1300, GROUND - 40), (3000, GROUND - 40)))[1:]
        a, b = (0, 4, 0), (0, 7, 0)
        t = track(_section(0, cells2={k: a if k % 8 < 2 else b for k in range(48)}))
        top = GROUND - 100
        two = bridge._Ride(t, [flat(100, 1000, 600, 1500, GROUND, top), flat(600, 1000, 900, 1500, top),
                               flat(900, 1000, 1400, 1500, top, GROUND)]), [0, 1, 2]
        for (ride, group), places, least in ((one, [0, 0], 1500), (two, [0, 1], 500)):
            found = crossing.ways(ride, group)
            self.assertEqual([w.place for w in found], places)
            over = crossing.over(ride, group, *found)
            for more, want in ((0, False), (1, True)):
                with mock.patch.object(crossing, "along", return_value=over + least + more):
                    self.assertEqual(shortcut(ride, group) is not None, want, (least, more))

    def test_wide_foot_on_two_nodes(self):
        nodes, seen = two_roads(), set()
        for x in range(4000, 5000, 100):
            _, ride, group = scene(nodes, lane(x, x + 900, (1000, GROUND), (2200, TOP), (4000, TOP)))
            seen.add(len(crossing.ways(ride, group)))
            self.assertIsNone(shortcut(ride, group), x)
        self.assertIn(2, seen)

    def test_only_the_second_and_third_way(self):
        # A lies in the turn between B and C, half as far from both along the line, and its branch is long
        top = GROUND - 600
        nodes = closed((0, 1000), (8000, 1000), (8000, 5000), (0, 5000), (0, 12000), (12000, 12000), (12000, 0), (0, 0))
        faces = [flat(7000, 2700, 8000, 3300, top, GROUND), flat(4300, 2700, 7000, 3300, top)]
        faces += lane(3700, 4300, (1000, GROUND), (2200, top), (3800, top), (5000, GROUND))
        _, ride, group = scene(nodes, faces)
        a, b, c = ([w for w in crossing.ways(ride, group) if w.face == i] for i in (0, 2, 4))
        for far in b + c:
            for near in a:
                self.assertFalse(crossing.is_shortcut(crossing.along(nodes, near, far),
                                                      crossing.over(ride, group, near, far)))
        self.assertEqual(shortcut(ride, group), (b[0].node + 1, c[0].node + 1))

    def test_connection_with_line(self):
        self.assertIsNone(self.of(over_it(), cross()))

    def test_third_way(self):
        # three roads, the line over the bridge from the first to the second one. The third branch goes on to the
        # third road and leaves out the turn between the second and the third
        top = GROUND - 600
        nodes = closed((0, 1000), (9300, 1000), (9300, 2200, top), (9300, 3800, top), (9300, 5000), (1000, 5000),
                       (1000, 11000), (12000, 11000), (12000, 12000), (0, 12000))
        faces = lane(9000, 9600, (1000, GROUND), (2200, top), (3800, top), (5000, GROUND))
        self.assertIsNone(self.of(nodes, faces))
        faces += [flat(9600, 2800, 10400, 3400, top)] + lane(10400, 11000, (2800, top), (9800, top), (11000, GROUND))
        _, ride, group = scene(nodes, faces)
        found = crossing.ways(ride, group)
        self.assertEqual(sorted({w.face for w in found}), [0, 2, 5])
        far = next(w for w in found if w.face == 5)
        self.assertEqual(shortcut(ride, group), (found[0].node + 1, far.node + 1))


class LabelsTest(unittest.TestCase):
    """Straight bridges along x, with the nodes given that the ground names at their ends."""

    def straight(self, a, b, length=10240, count=44):
        """The labels along a bridge of the length with a at its near end and b at its far one; no line there."""
        nodes = ring_line(count, lambda i: (0, 30000, GROUND))
        t = track(_section(0, planes=[synth.plane(GROUND, (-512, -512, 32000, SIDE))],
                           cells2={0: (0, a, 0), 1: (0, b, 0)}, grid2=(-512, -512, 512 + length // 2, SIDE, 2, 1)),
                  nodes=nodes)
        faces = [flat(0, 1000, 1000, 1500, GROUND, TOP), flat(1000, 1000, length - 1000, 1500),
                 flat(length - 1000, 1000, length, 1500, TOP, GROUND)]
        ride = bridge._Ride(t, faces)
        self.assertEqual([w.node for w in crossing.ways(ride, [0, 1, 2])], [a, b])
        return crossing.labels(ride, [0, 1, 2], (0, 1000, length // CELL, 1))

    def near(self, got, n=44):
        for a, b in zip(got, got[1:]):
            self.assertIn((b - a) % n, (0, 1, n - 1), got)

    def test_labels_detour(self):
        self.assertEqual(set(self.straight(7, 7)), {7})
        got = self.straight(7, 8)
        self.assertEqual((set(got), got[0], got[-1], got), ({7, 8}, 7, 8, sorted(got)))

    def test_labels_count_through(self):
        got = self.straight(7, 11)
        self.assertEqual((len(got), got[0], got[-1], got), (20, 7, 11, sorted(got)))
        self.assertEqual(set(got), {7, 8, 9, 10, 11})
        self.near(got)
        self.assertEqual(self.straight(11, 7), got[::-1])

    def test_labels_over_the_start(self):
        got = self.straight(43, 1)
        self.assertEqual([v for k, v in enumerate(got) if k == 0 or got[k - 1] != v], [43, 0, 1])
        got = self.straight(1, 43)
        self.assertEqual([v for k, v in enumerate(got) if k == 0 or got[k - 1] != v], [1, 0, 43])

    def test_half_a_ring_goes_forward(self):
        got = self.straight(1, 5, count=8)
        self.assertEqual([v for k, v in enumerate(got) if k == 0 or got[k - 1] != v], [1, 2, 3, 4, 5])

    def test_labels_follow_the_line(self):
        # scene v2 of the trials: nodes 7 to 10 on the bridge, from the road of 6 to that of 11
        z = GROUND
        points = [(2750 + 1000 * i, 13950, z) for i in range(7)]
        points += [(9750, 13950, z), (9850, 15500, z - 1000), (9850, 17800, z - 1000), (9900, 18700, z)]
        points += [(10900 + 1000 * i, 18700, z) for i in range(3)] + [(12900, 25000, z), (2750, 25000, z)]
        nodes = ring_line(len(points), lambda i: points[i])
        faces = lane(9400, 10300, (13900, z), (15500, z - 1000), (17800, z - 1000), (18800, z))
        wide = _section(0, planes=[synth.plane(z, (0, 13000, 20000, 7000))],
                        cells2={0: (0, 7, 0), 1: (0, 11, 0)}, grid2=(0, 13000, 20000, 3500, 1, 2))
        ride = bridge._Ride(track(wide, nodes=nodes), faces)
        got = [row[1] for row in cells(ride, ride.groups[0])]
        self.assertEqual(got[1:-1], sorted(got[1:-1]))
        self.assertLessEqual({8, 9, 10}, set(got))
        for k, node in enumerate(got):
            y = 13600 + CELL * k + 256
            if min(abs(y - v) for v in (13950, 15500, 17800, 18700)) > 256 and 13900 < y < 18700:
                self.assertEqual(node, 8 if y < 15500 else 9 if y < 17800 else 10, y)

    def test_labels_fixed_cells_disagree(self):
        # 14 and 16 are due in cells that touch at a corner: no more than one apart all the same
        for x in range(6000, 6512, 64):
            nodes, faces = short_ramps(x)
            _, ride, group = scene(nodes, faces)
            grid = lattice(faces)
            rows = cells(ride, group, grid)
            held = {((p[1] - grid[1]) // CELL, (p[0] - grid[0]) // CELL) for ps in ride.points for p in ps}
            for r, c in held:
                for to in held & {(r + a, c + b) for a in (-1, 0, 1) for b in (-1, 0, 1)}:
                    self.assertIn((rows[r][c] - rows[to[0]][to[1]]) % len(nodes), (0, 1, len(nodes) - 1), (x, r, c))
            self.assertEqual(verdict(nodes, faces), (set(), set(), {}, set()), x)

    def test_labels_fixed_cells_agree(self):
        # they keep what the line and the ground name there
        _, ride, group = scene(over_it(), cross())
        x0, y0, nx, _ = grid = lattice(ride.faces)
        got = crossing.labels(ride, group, grid)
        for y in range(1200, 10900, 100):                       # the line runs along x 6300 in the second column
            r = (y - y0) // CELL
            middle = y0 + CELL * r + CELL // 2
            ends = [n.next for n in ride.track.nodes if n.x == 6300 == ride.track.nodes[n.next].x
                    and n.y <= middle <= ride.track.nodes[n.next].y]
            if ends:
                self.assertEqual(got[nx * r + (6300 - x0) // CELL], ends[0], y)
        self.assertEqual(self.straight(7, 11)[::19], [7, 11])

    def test_labels_without_a_way_up(self):
        _, ride, group = scene(two_roads(), cross())
        ride.starts = [{} for _ in ride.starts]
        with self.assertRaisesRegex(ValueError, "way up"):
            crossing.labels(ride, group, lattice(ride.faces))

    def test_the_line_below_names_nothing(self):
        _, ride, group = scene(two_roads(), around())           # crosses 27 to 30, comes from 4 to 7
        self.assertLessEqual({n for row in cells(ride, group) for n in row}, {4, 5, 6, 7})

    def test_where_the_line_passes(self):
        a, b = (0, 0, 0), (1000, 0, 200)
        for p, want in (((500, 50, 100), True), ((500, 51, 100), False), ((500, -51, 100), False),
                        ((1050, 0, 200), True), ((1051, 0, 200), False), ((1040, 40, 200), False),
                        ((500, 0, 345), True), ((500, 0, 346), False), ((500, 0, -145), True), ((500, 0, -146), False)):
            self.assertEqual(crossing._passes(a, b, p), want, p)

    def test_labels_over_a_gap(self):
        # the plates join over a gap of 6, in which the cells change: no two neighbouring points lie in both
        nodes = ring_line(44, lambda i: (0, 30000, GROUND))
        t = track(_section(0, planes=[synth.plane(GROUND, (-512, -512, 32000, SIDE))],
                           cells2={0: (0, 7, 0), 1: (0, 11, 0)}, grid2=(-512, -512, 5632, SIDE, 2, 1)), nodes=nodes)
        faces = [flat(0, 1000, 1000, 1500, GROUND, TOP), flat(1000, 1000, 5117, 1500), flat(5123, 1000, 9240, 1500),
                 flat(9240, 1000, 10240, 1500, TOP, GROUND)]
        ride = bridge._Ride(t, faces)
        got = crossing.labels(ride, [0, 1, 2, 3], (0, 1000, 20, 1))
        self.assertEqual((got[0], got[-1], got, set(got)), (7, 11, sorted(got), {7, 8, 9, 10, 11}))

    def test_labels_lowest_start_of_a_cell(self):
        # one cell of the bridge on two of the ground: 8 at its lower points, 7 at the upper ones
        t = track(_section(0, cells2={0: (0, 8, 0), 1: (0, 7, 0)}, grid2=(-1000, 251, 8192, 1000, 1, 2)))
        ride = bridge._Ride(t, [up_ramp(), plate()])
        self.assertEqual({w.node for w in crossing.ways(ride, [0, 1])}, {7, 8})
        self.assertEqual(set(crossing.labels(ride, [0, 1], (100, 1000, 6, 1))), {8})

    def test_labels_margin(self):
        _, ride, group = scene(two_roads(), cross())
        inner = cells(ride, group, (5700, 700, 2, 21))          # all of these hold points of the bridge
        wide = cells(ride, group, (5700 - 2 * CELL, 700 - CELL, 6, 23))
        for r, row in enumerate(wide, -1):
            for c, node in enumerate(row, -2):
                far = max(-r, r - 20, -c, c - 1, 0)
                self.assertEqual(node, inner[max(r - far, 0)][max(c - far, 0)], (r, c))

    def test_labels_with_solid_ramps(self):
        _, ride, group = scene(two_roads(), cross())
        x0, y0, nx, ny = lattice(ride.faces)
        self.assertEqual(cells(ride, group, (x0, y0 + 3 * CELL, nx, ny - 6)), cells(ride, group)[3:-3])

    def test_labels_with_a_fork(self):
        nodes = two_roads()
        nodes[8].b = 10
        _, ride, group = scene(nodes, cross(8700))
        rows = cells(ride, group)
        self.near([row[1] for row in rows])

    def test_same_in_every_run(self):
        code = ("import test_crossing as c; _, r, g = c.scene(c.over_it(), c.cross()); "
                "print(c.crossing.ways(r, g), c.cells(r, g), c.shortcut(r, g), r.places(g)); "
                "_, r, g = c.scene(c.two_roads(), c.cross()); print(c.cells(r, g), c.shortcut(r, g))")
        runs = {subprocess.run([sys.executable, "-c", code], cwd=HERE, check=True, capture_output=True,
                               env=dict(os.environ, PYTHONHASHSEED=seed)).stdout for seed in ("1", "2")}
        self.assertEqual(len(runs), 1)


class VerdictTest(unittest.TestCase):
    """Nobody is eliminated on a bridge in a section with these cells."""

    def test_verdict_agrees(self):
        nobody = set(), set(), {}, set()
        self.assertEqual(verdict(two_roads(), around()), nobody)
        self.assertEqual(verdict(over_it(), cross()), nobody)
        # the ends 5 nodes apart along a road that turns
        nodes = closed((0, 1000), (6000, 1000), (6000, 4000), (0, 4000))
        faces = lane(4700, 5300, (1000, GROUND), (2000, TOP), (3000, TOP), (4000, GROUND))
        self.assertEqual(verdict(nodes, faces), nobody)

    def test_without_the_cells_somebody_is(self):
        nodes = two_roads()
        faces = around()
        t = track(ground(nodes), nodes=nodes)
        self.assertTrue(bridge.verdict(t, faces, [0] * len(faces))[0])


if __name__ == "__main__":
    unittest.main()
