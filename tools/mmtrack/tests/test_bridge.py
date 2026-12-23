import os
import struct
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

from mmtrack import bridge, gt, sections  # noqa: E402
from mmtrack.bridge import Face  # noqa: E402
import synth  # noqa: E402
from test_drive import GROUND, PATTERNS, _section  # noqa: E402

TOP = GROUND - 400


def ring_line(n, at=lambda i: (0, 0, 0)):
    """A closed racing line of n nodes; all on one point (the default) every stretch is the nearest."""
    return [gt.RacingNode(*at(i), 0, (i + 1) % n, -1, 0, 0, 0) for i in range(n)]


def track(*secs, nodes=None):
    return sections._Track(b"".join(secs), PATTERNS, nodes or ring_line(12))


def over(cells2, low=GROUND):
    """A section without ground whose cells hold everything over the ground."""
    return _section(0, planes=(), cells2=cells2, low=low)


def columns(*cells, rows=6):
    """cells2 with one cell per column of 1024 from x -1000; the borders lie at x 24, 1048, 2072, 3096, 4120."""
    return {8 * r + k: c for r in range(rows) for k, c in enumerate(cells)}


def flat(x0, y0, x1, y1, z0=TOP, z1=None, section=1, open=True, deadly=False):
    """A rectangle, from height z0 at x0 to z1 at x1."""
    z1 = z0 if z1 is None else z1
    return Face("Befahrbar a", [(x0, y0, z0), (x1, y0, z1), (x1, y1, z1), (x0, y1, z0)], open, deadly, section)


def up_ramp(**kw):
    return flat(100, 1000, 1000, 1500, GROUND, TOP, **kw)


def plate(**kw):
    return flat(1000, 1000, 3000, 1500, **kw)


def down_ramp(**kw):
    return flat(3000, 1000, 3900, 1500, TOP, GROUND, **kw)


def verdict(t, faces):
    return bridge.verdict(t, faces, [f.section for f in faces])


class VerdictTest(unittest.TestCase):
    def crossing(self, flags):
        t = track(_section(0, cells2=(0, 7, 0)), over((0, 9, 0)), over((flags, 9, 0)))
        return verdict(t, [up_ramp(open=False), plate(section=2)])

    def test_crossing_kills(self):
        self.assertEqual(self.crossing(0x20), ({1}, set()))

    def test_same_without_bit5(self):
        self.assertEqual(self.crossing(0), (set(), set()))

    def test_no_node_with_bit5_kills(self):
        t = track(_section(0, cells2=(0, 7, 0)), over((0x20, 255, 0)))
        self.assertEqual(verdict(t, [up_ramp(), plate()]), ({0}, set()))

    def test_along_the_road(self):
        road = columns(*((0x20, n, 0) for n in (4, 5, 6, 7, 8, 8, 8, 8)))
        t = track(_section(0, cells2=road), over(road))
        self.assertEqual(verdict(t, [flat(100, 1000, 3000, 1500, GROUND)]), (set(), set()))
        # the same cells over ground that names another node than the ones above it
        t = track(_section(0, cells2=(0, 1, 0)), over(road))
        self.assertEqual(verdict(t, [flat(100, 1000, 3000, 1500, GROUND)]), ({0}, set()))

    def test_exit_kills(self):
        def on(flags):
            c = (0, 2, 0)
            t = track(_section(0, cells2=columns(c, c, c, c, (flags, 9, 0), (flags, 9, 0), c, c)), over(c))
            return verdict(t, [up_ramp(), plate(), down_ramp()])
        self.assertEqual(on(0x20), ({2}, set()))
        self.assertEqual(on(0), (set(), set()))

    def test_way_back_counts(self):
        # good from the left (4, 5); who comes from the right brings 8 and meets 5 with bit 5
        ground = columns((0, 4, 0), (0, 4, 0), (0, 4, 0), (0, 4, 0), *[(0, 8, 0)] * 4)
        t = track(_section(0, cells2=ground), over((0, 11, 0)), over((0x20, 5, 0)))
        faces = [up_ramp(), plate(section=2), down_ramp()]
        self.assertEqual(verdict(t, faces), ({1}, set()))
        self.assertEqual(verdict(t, faces[:2]), (set(), set()))

    def test_height_of_an_entry(self):
        t = track(_section(0, cells2=(0, 7, 0)), over((0x20, 9, 0)))
        for dz, want in ((75, ({0}, set())), (76, (set(), {0})), (-75, ({0}, set())), (-76, (set(), {0}))):
            self.assertEqual(verdict(t, [flat(1000, 1000, 3000, 1500, GROUND - dz)]), want, dz)

    def test_deadly_ground_is_no_entry(self):
        t = track(_section(0, cells2=(0, 7, 1)), over((0x20, 9, 0)))
        self.assertEqual(verdict(t, [up_ramp(), plate()]), (set(), {0, 1}))

    def test_start_node_of_nearest_stretch(self):
        # nodes 1024 apart along y 1250; the ground under the ramp's foot lies on the stretch 1-2
        nodes = ring_line(12, lambda i: (-1000 + 1000 * i, 1250, GROUND))
        for named, want in ((1, {0}), (2, {0}), (6, set())):
            t = track(_section(0, cells2=(0, named, 0)), over((0x20, 9, 0)), nodes=nodes)
            self.assertEqual(verdict(t, [up_ramp(), plate()]), (want, set() if want else {0, 1}), named)

    def test_nearest_stretch_counts_the_height(self):
        # stretch 0-1 right above, 2-3 beside on the ground
        nodes = ring_line(4, lambda i: [(0, 1250, -3000), (4000, 1250, -3000), (4000, 2500, GROUND),
                                        (0, 2500, GROUND)][i])
        t = track(_section(0, cells2=(0, 3, 0)), over((0x20, 1, 0)), nodes=nodes)
        self.assertEqual(verdict(t, [up_ramp(), plate()]), ({0}, set()))

    def test_deadly_face(self):
        t = track(_section(0, cells2=(0, 7, 0)), over((0x20, 9, 0)))
        self.assertEqual(verdict(t, [flat(100, 1000, 1000, 1500, GROUND, deadly=True)]), (set(), set()))
        # nobody drives on over it: what lies behind it has no way up
        t = track(_section(0, cells2=(0, 7, 0)), over((0, 7, 0)))
        self.assertEqual(verdict(t, [up_ramp(), flat(1000, 1000, 1200, 1500, deadly=True),
                                     flat(1200, 1000, 3000, 1500)]), (set(), {2}))

    def test_the_line_of_the_track_counts(self):
        secs = _section(0, cells2=(0, 7, 0)), over((0x20, 9, 0))
        faces = [up_ramp(), plate()]
        self.assertEqual(verdict(track(*secs), faces), ({0}, set()))
        nodes = ring_line(12)
        nodes[7].b = 9
        self.assertEqual(verdict(track(*secs, nodes=nodes), faces), (set(), set()))
        self.assertEqual(verdict(track(*secs, nodes=ring_line(9)), faces), ({0}, set()))       # no node 9

    def test_no_section(self):
        t = track(_section(0, cells2=(0, 7, 0)), over((0x20, 9, 0)))
        self.assertEqual(bridge.verdict(t, [up_ramp(), plate()], [None, 1]), (set(), set()))


class GroupsTest(unittest.TestCase):
    def test_gap(self):
        t = track(_section(0, cells2=(0, 7, 0)), over((0, 9, 0)), over((0x20, 9, 0)))
        for gap, want in ((0, ({1}, set())), (8, ({1}, set())), (9, (set(), {1}))):
            faces = [up_ramp(), flat(1000 + gap, 1000, 3000, 1500, section=2)]
            self.assertEqual(verdict(t, faces), want, gap)
            self.assertEqual(bridge.groups(faces), [[0, 1]] if gap < 9 else [[0], [1]])

    def test_height(self):
        for dz, want in ((75, 1), (76, 2), (-75, 1), (-76, 2)):
            self.assertEqual(len(bridge.groups([up_ramp(), plate(z0=TOP + dz)])), want, dz)
        # beside the ramp: only its upper end is near enough
        self.assertEqual(len(bridge.groups([up_ramp(), flat(100, 1500, 1000, 2000)])), 1)
        self.assertEqual(len(bridge.groups([up_ramp(), flat(100, 1500, 800, 2000)])), 2)

    def test_corner_and_same_side(self):
        a = flat(0, 0, 100, 100)
        self.assertEqual(len(bridge.groups([a, flat(100, 100, 200, 200)])), 2)
        self.assertEqual(len(bridge.groups([a, flat(100, 99, 200, 200)])), 1)

    def test_rounded_slanting_edge(self):
        a = Face("a", [(0, 0, TOP), (1001, 333, TOP), (900, 900, TOP), (0, 700, TOP)], True, False, 1)
        b = Face("b", [(1000, 334, TOP), (-1, -1, TOP), (500, -900, TOP)], True, False, 1)
        self.assertEqual(bridge.groups([a, b]), [[0, 1]])

    def test_order(self):
        chain = [flat(1000 * k, 0, 1000 * k + 1000, 500) for k in (3, 0, 7, 1, 2, 8)]
        self.assertEqual(bridge.groups(chain), [[0, 1, 3, 4], [2, 5]])
        self.assertEqual(bridge.groups([]), [])

    def test_deadly_face_does_not_join(self):
        faces = [up_ramp(), flat(1000, 1000, 1200, 1500, deadly=True), flat(1200, 1000, 3000, 1500)]
        self.assertEqual(bridge.groups(faces), [[0], [1], [2]])


class PassingTest(unittest.TestCase):
    """The node comes over faces and edges on which no point of the 50 grid lies."""

    def reaches(self, *between):
        t = track(_section(0, cells2=(0, 7, 0)), over((0, 7, 0)), over((0x20, 9, 0)))
        end = max(v[0] for f in between for v in f.ring)
        faces = [up_ramp(), *between, flat(end, 1000, end + 500, 1500, section=2)]
        self.assertEqual(verdict(t, faces), ({len(faces) - 1}, set()))

    def test_narrow_faces(self):
        self.reaches(flat(1000, 1310, 1700, 1311))
        self.reaches(flat(1000, 1310, 1700, 1340))
        self.reaches(flat(1000, 1000, 1001, 1500), flat(1001, 1000, 1003, 1500), flat(1003, 1000, 1040, 1500))

    def test_narrow_slanting_faces(self):
        a = [(1000, 1001, TOP), (1000, 1003, TOP), (1903, 1407, TOP), (1903, 1404, TOP)][::-1]
        self.reaches(Face("a", a, True, False, 1))
        self.reaches(Face("a", [a[0], a[1], a[2]], True, False, 1), Face("a", [a[0], a[2], a[3]], True, False, 1))

    def test_short_common_edge(self):
        self.reaches(flat(1000, 1490, 1700, 2600), flat(1700, 700, 1710, 1505))
        self.reaches(flat(1007, 1499, 1700, 2600), flat(1700, 700, 1710, 1505))

    def test_only_outer_edges_are_ways_up(self):
        t = track(_section(0, cells2=(0, 7, 0)))
        # two faces on the ground; the upper one leaves x 1010..1030 of the long edge free
        faces = [flat(1000, 1000, 1200, 1100, GROUND, section=0), flat(980, 1100, 1010, 1200, GROUND, section=0),
                 flat(1030, 1100, 1210, 1200, GROUND, section=0)]
        starts = bridge._Ride(t, faces).starts[0]
        self.assertEqual([x for x, y in starts if y == 1100], [1000, 1020, 1200])      # its ends: the free sides
        self.assertIn((1100, 1000), starts)

    def test_points_join_up(self):
        for ring in ([(3, 7, 0), (411, 95, 9), (17, 33, 5)], [(0, 0, 0), (1, 0, 0), (900, 901, 0), (899, 901, 0)],
                     [(-70, -20, 0), (-10, -20, 0), (-10, 330, 0), (-70, 330, 0)], [(1, 1, 0), (9, 2, 0), (4, 8, 0)]):
            ride = bridge._Ride(track(_section(0)), [Face("a", ring, True, False, 0)])
            near = ride.near[0]
            seen, todo = {0}, [0]
            while todo:
                for q in near[todo.pop()]:
                    if q not in seen:
                        seen.add(q)
                        todo.append(q)
            self.assertEqual(len(seen), len(ride.points[0]), ring)
            self.assertTrue(set(sections._points(ring)) <= set(ride.points[0]))


class ChooseTest(unittest.TestCase):
    def test_choice_avoids_death(self):
        ground, ramp = _section(0, cells2=(0, 7, 0)), over((0, 7, 0), GROUND + 900)
        t = track(ground, ramp, over((0x20, 9, 0), GROUND + 100), over((0, 7, 0), GROUND + 200))
        faces = [up_ramp(open=False), plate(section=None)]
        # nearest is 0, the ground's own; without it the nearest one kills
        self.assertEqual(bridge.choose(t, faces), [1, 0])
        ground = _section(0, cells2=(0, 7, 0), low=GROUND + 1000)
        t = track(ground, ramp, over((0x20, 9, 0), GROUND + 100), over((0, 7, 0), GROUND + 200))
        self.assertEqual(sections.usable(t, faces[1].ring), [2, 3, 1, 0])
        self.assertEqual(bridge.choose(t, faces), [1, 3])

    def test_order_of_the_reasons(self):
        ground = bytearray(_section(0, cells2=(0, 7, 0)))
        for k in range(8):                                              # its corners do not reach the plate
            struct.pack_into("<h", ground, 0x5C + 8 * k, 400 * (k & 1))
        steps = [(0, 7, 0), (0, 8, 3), (0, 1, 0), (0x20, 1, 0)]          # best to worst: acts, not followed, kills
        for i, good in enumerate(steps):
            for bad in steps[i + 1:]:
                for pair in ((bad, good), (good, bad)):                 # the first one is nearer
                    t = track(bytes(ground), *(over(c, GROUND + 100 * k) for k, c in enumerate(pair)))
                    faces = [flat(100, 1000, 1000, 1500, GROUND, TOP, section=0, open=False), plate(section=None)]
                    with mock.patch.object(bridge, "TRIES", 0):         # found at once, not by trying
                        self.assertEqual(bridge.choose(t, faces), [0, 1 + pair.index(good)], pair)

    def needs_search(self, **kw):
        # 4 comes up. The plate's nearest section leads it to 3, the other one to 5; only 5 goes on to 6
        t = track(_section(0, cells2=(0, 4, 0), low=GROUND + 1000), over((0, 4, 0), GROUND + 900),
                  over((0, 3, 0), GROUND + 100), over((0, 5, 0), GROUND + 200), over((0x20, 6, 0), GROUND + 1100))
        return t, [up_ramp(open=False), flat(1000, 1000, 2000, 1500, section=None),
                   flat(2000, 1000, 3000, 1500, section=4, **kw)]

    def test_choice_needs_search(self):
        for kw in ({}, {"open": False}):
            t, faces = self.needs_search(**kw)
            self.assertEqual(bridge.verdict(t, faces, [1, 2, 4]), ({2}, set()))
            self.assertEqual(bridge.choose(t, faces), [1, 3, 4])

    def test_nothing_works(self):
        t = track(_section(0, cells2=(0, 7, 0), low=GROUND + 1000), over((0x20, 9, 0)), over((0x20, 10, 0), GROUND + 9))
        faces = [flat(100, 1000, 1000, 1500, GROUND, TOP, section=0, open=False), plate(section=1)]
        self.assertEqual(bridge.choose(t, faces), [0, 1])                # by hand: kept, verdict reports it
        self.assertEqual(verdict(t, faces), ({1}, set()))

    def test_no_section_holds(self):
        t = track(_section(0, cells2=(0, 7, 0)))
        faces = [up_ramp(section=0, open=False), plate(section=None), flat(9000, 0, 9500, 500, section=None)]
        self.assertEqual(bridge.choose(t, faces), [0, 0, None])
        t = track(_section(0, cells2=columns(0, 0, 1, 1, 1, 0, 0, 0)))
        self.assertEqual(bridge.choose(t, faces), [0, None, None])

    def test_fixed_ones_stay(self):
        t = track(_section(0, cells2=(0, 7, 0)), over((0x20, 9, 0)))
        faces = [up_ramp(section=1, open=False), plate(section=1, open=False)]
        self.assertEqual(bridge.choose(t, faces), [1, 1])
        faces = [up_ramp(section=1), plate(section=1, deadly=True), down_ramp(section=None)]
        self.assertEqual(bridge.choose(t, faces), [1, 1, 0])
        self.assertEqual(bridge.choose(t, []), [])

    def test_no_way_up_as_before(self):
        # without an entry the ground below decides, as in part 13
        t = track(_section(0, cells2=(0, 7, 0), low=GROUND + 1000), over((0, 9, 0)), over((0, 7, 0), GROUND + 100))
        face = plate(section=None)
        self.assertEqual(bridge.choose(t, [face]), [sections._place(t, face.ring, None)[0]])
        self.assertEqual(bridge.choose(t, [face]), [2])

    def test_same_in_every_run(self):
        code = ("import test_bridge as b; c = b.ChooseTest(); t, f = c.needs_search(); r = b.bridge._Ride(t, f); "
                "print(b.bridge.choose(t, f), b.bridge.groups(f), r.points, r.near, r.ports)")
        runs = {subprocess.run([sys.executable, "-c", code], cwd=HERE, check=True, capture_output=True,
                               env=dict(os.environ, PYTHONHASHSEED=seed)).stdout for seed in ("1", "2")}
        self.assertEqual(len(runs), 1)


if __name__ == "__main__":
    unittest.main()
