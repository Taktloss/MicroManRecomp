import os
import struct
import subprocess
import sys
import unittest
from fractions import Fraction
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

from mmtrack import bridge, gt, sections  # noqa: E402
from mmtrack.bridge import Face  # noqa: E402
import synth  # noqa: E402
from test_drive import GROUND, PATTERNS, TOP, _section, entry, run, up  # noqa: E402


def ring_line(n, at=lambda i: (0, 0, 0)):
    """A closed racing line of n nodes; all on one point (the default) every stretch is the nearest."""
    return [gt.RacingNode(*at(i), 0, (i + 1) % n, -1, 0, 0, 0) for i in range(n)]


def straight_line():
    """Nodes 1000 apart along y 1250 from x -1000, without the way back from the last to the first."""
    nodes = ring_line(12, lambda i: (-1000 + 1000 * i, 1250, GROUND))
    nodes[-1].next = -1
    return nodes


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


def verdict(t, faces, chosen=None):
    """(killed, lonely); the sections are those of the faces when not given."""
    return bridge.verdict(t, faces, chosen or [f.section for f in faces])[:2]


def missed(t, faces):
    return bridge.verdict(t, faces, [f.section for f in faces])[2]


def blind(t, faces):
    return bridge.verdict(t, faces, [f.section for f in faces])[3]


class BlindTest(unittest.TestCase):
    """Ways up whose ground names a node far from the line there: nobody starts there, that side is not driven."""
    def on(self, near, far, faces=None):
        """(lonely, blind) of a bridge along straight_line; near, far: the nodes named at its feet."""
        a, b = (0, near, 0), (0, far, 0)
        t = track(_section(0, cells2=columns(a, a, a, a, b, b, b, b)), over((0, 2, 0)), nodes=straight_line())
        faces = faces or [up_ramp(), plate(), down_ramp()]
        self.assertEqual(verdict(t, faces)[0], set())
        return verdict(t, faces)[1], blind(t, faces)

    def test_one_side_or_both(self):
        both = {0, 1, 2}
        self.assertEqual(self.on(2, 5), (set(), set()))
        self.assertEqual(self.on(2, 9), (set(), both))
        self.assertEqual(self.on(9, 5), (set(), both))
        self.assertEqual(self.on(2, 255), (set(), both))                    # no node at all
        self.assertEqual(self.on(9, 11), (both, set()))                     # lonely says it already

    def test_only_its_group(self):
        faces = [up_ramp(), flat(1000, 1000, 2000, 1500), flat(2050, 1000, 3000, 1500), down_ramp()]
        self.assertEqual(self.on(2, 9, faces), ({2, 3}, set()))
        faces = [up_ramp(), plate(), down_ramp(), flat(100, 2000, 1000, 2500, GROUND, TOP)]
        self.assertEqual(self.on(2, 9, faces), (set(), {0, 1, 2}))

    def test_both_at_one_face(self):
        def on(far, x1=500):
            planes = [synth.plane(GROUND, (0, 0, x1, 4096)), synth.plane(GROUND, (3500, 0, 500, 4096))]
            a, b = (0, 2, 0), (0, far, 0)
            ground = _section(0, planes=planes, cells2=columns(a, a, a, a, b, b, b, b))
            t = track(ground, over(a), nodes=straight_line())
            return blind(t, [flat(100, 1000, 3900, 1500, GROUND)])
        self.assertEqual([on(5), on(9)], [set(), {0}])
        self.assertEqual(on(9, 3500), set())                                # ground all along: one way up

    def test_one_foot_of_two_faces(self):
        # the cells change at y 1048: only a part of the foot names a node to start with, but it is one way up
        cells = {k: (0, 2 if k < 16 else 9, 0) for k in range(48)}
        t = track(_section(0, cells2=cells), over((0, 2, 0)), nodes=straight_line())
        for y in (1050, 1070):
            faces = [flat(100, y0, 1000, y1, GROUND, TOP) for y0, y1 in ((800, y), (y, 1300))]
            self.assertEqual(blind(t, faces), set(), y)
        apart = [flat(100, y0, 1000, y1, GROUND, TOP) for y0, y1 in ((700, 900), (1200, 1400))]
        top = [Face("Befahrbar a", [(1000, 700, TOP), (1300, 700, TOP), (1300, 1400, TOP), (1000, 1400, TOP)], True,
                    False, 1)]
        self.assertEqual(blind(t, apart + top), {0, 1, 2})

    def test_high_ground_beside_the_common_edge(self):
        # the plate starts at ground of its own height, far from the foot of the ramp: two ways up
        high = _section(0, planes=[synth.plane(TOP, (1000, 0, 3000, 4096))], cells2=(0, 9, 0), low=TOP)
        t = track(_section(0, cells2=(0, 2, 0)), high, over((0, 2, 0)), nodes=straight_line())
        faces = [up_ramp(section=2), plate(section=2)]
        for order in (faces, faces[::-1]):
            self.assertEqual(blind(t, order), {0, 1})

    def test_deadly_ground_is_none(self):
        a, b = (0, 2, 0), (0, 9, 1)
        t = track(_section(0, cells2=columns(a, a, a, a, b, b, b, b)), over(a), nodes=straight_line())
        self.assertEqual(blind(t, [up_ramp(), plate(), down_ramp()]), set())


class PlacesTest(unittest.TestCase):
    def places(self, *faces):
        ride = bridge._Ride(track(_section(0, cells2=(0, 7, 0))), list(faces))
        got = ride.places(range(len(faces)))
        self.assertEqual(got, sorted(sorted(run) for run in got))
        self.assertEqual({v for run in got for v in run}, {(i, p) for i, e in enumerate(ride.exits) for p in e})
        return [{i for i, _ in run} for run in got]

    def test_places(self):
        self.assertEqual(self.places(up_ramp(), plate(), down_ramp()), [{0}, {2}])
        halves = [flat(100, y, 1000, y + 250, GROUND, TOP) for y in (1000, 1250)]
        self.assertEqual(self.places(*halves), [{0, 1}])                    # over the common edge
        self.assertEqual(self.places(plate()), [])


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

    def test_from_cell_to_cell_of_one_face(self):
        # the plate is only reached at its near end; what kills lies in a cell further on
        def on(*cells):
            t = track(_section(0, cells2=(0, cells[0][1], 0)), over((0, cells[0][1], 0)),
                      over(columns(cells[0], cells[0], *cells[1:], *[cells[-1]] * (7 - len(cells)))))
            return verdict(t, [up_ramp(), plate(section=2)])
        self.assertEqual(on((0, 7, 0), (0x20, 9, 0)), ({1}, set()))
        self.assertEqual(on((0x20, 5, 0), (0x20, 6, 0), (0x20, 7, 0)), (set(), set()))
        self.assertEqual(on((0x20, 5, 0), (0x20, 7, 0), (0x20, 8, 0)), ({1}, set()))

    def test_exit_kills(self):
        # the line runs along the bridge: the far foot lies on the stretch 4-5, so nobody starts there with 9
        nodes = straight_line()

        def on(flags):
            c = (0, 2, 0)
            t = track(_section(0, cells2=columns(c, c, c, c, (flags, 9, 0), (flags, 9, 0), c, c)), over(c),
                      nodes=nodes)
            self.assertEqual(bridge._Ride(t, [down_ramp()]).starts, [{}])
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

    def storeys(self, face, *nodes, step, flags=0, last=0):
        """verdict of a face at the ground whose cells name 8 with bit 5; there and every step higher lies a plane of
        a section of its own, whose cells name the nodes. last: the surface type of the highest."""
        secs = [_section(0, planes=[synth.plane(GROUND - k * step, (0, 0, 4096, 4096))], low=GROUND - k * step,
                         cells2=(flags, n, last if k == len(nodes) - 1 else 0)) for k, n in enumerate(nodes)]
        return verdict(track(*secs, over((0x20, 8, 0))), [face(section=len(nodes))])

    def test_hidden_ground_is_no_entry(self):
        """Less than CLEAR under other ground nobody stands: that one is the ground of the way up."""
        def low(**kw):
            return flat(100, 1000, 1000, 1500, GROUND, **kw)
        for step, bad in ((1, False), (76, False), (245, False), (246, True)):      # 1 is hidden, or it kills
            self.assertEqual(self.storeys(low, 1, 8, step=step), ({0} if bad else set(), set()), step)
            self.assertEqual(self.storeys(low, 8, 1, step=step), (set() if bad else {0}, set()), step)
        self.assertEqual(self.storeys(up_ramp, 1, 8, step=245), (set(), set()))
        self.assertEqual(self.storeys(up_ramp, 1, 8, step=246), ({0}, set()))

    def test_hidden_ground_again_and_again(self):
        def low(**kw):
            return flat(100, 1000, 1000, 1500, GROUND, **kw)
        self.assertEqual(self.storeys(low, 1, 1, 1, 8, step=245), (set(), set()))
        self.assertEqual(self.storeys(low, 8, 8, 8, 1, step=245), ({0}, set()))

    def test_hidden_ground_is_no_way_down(self):
        # the way up with 8 is at the far end; the cells of the ground at the near one name 1 with bit 5
        def on(step):
            near = _section(0, planes=[synth.plane(GROUND, (0, 0, 500, 4096))], cells2=(0x20, 1, 0))
            top = _section(0, planes=[synth.plane(GROUND - step, (0, 0, 500, 4096)),
                                      synth.plane(GROUND, (900, 0, 1000, 4096))], cells2=(0, 8, 0))
            return verdict(track(near, top, over((0x20, 8, 0))), [flat(100, 1000, 1000, 1500, GROUND, section=2)])
        self.assertEqual(on(245), (set(), set()))
        self.assertEqual(on(246), ({0}, set()))

    def test_deadly_ground_over_the_hidden_one(self):
        def low(**kw):
            return flat(100, 1000, 1000, 1500, GROUND, **kw)
        self.assertEqual(self.storeys(low, 1, 1, step=245, last=1), (set(), {0}))       # no way up is left
        self.assertEqual(self.storeys(low, 1, 1, step=246, last=1), ({0}, set()))

    def test_deadly_ground_is_no_entry(self):
        t = track(_section(0, cells2=(0, 7, 1)), over((0x20, 9, 0)))
        self.assertEqual(verdict(t, [up_ramp(), plate()]), (set(), {0, 1}))

    def test_start_node_of_nearest_stretch(self):
        # the ramp's foot lies on the stretch 1-2. Its ends and their neighbours count
        nodes = straight_line()
        for named, want in ((0, {0}), (1, {0}), (2, {0}), (3, {0}), (4, set()), (6, set()), (11, set()), (255, set())):
            t = track(_section(0, cells2=(0, named, 0)), over((0x20, 8, 0)), nodes=nodes)
            self.assertEqual(verdict(t, [up_ramp(), plate()]), (want, set() if want else {0, 1}), named)

    def test_nearest_stretch_counts_the_height(self):
        # stretch 0-1 right above the foot, 5-6 beside it on the ground, the others far away
        far = (30000, 30000, GROUND)
        nodes = ring_line(10, lambda i: {0: (0, 1250, -3000), 1: (4000, 1250, -3000), 5: (0, 2500, GROUND),
                                         6: (4000, 2500, GROUND)}.get(i, far))
        nodes[1].next = nodes[4].next = nodes[6].next = nodes[9].next = -1
        for named, want in ((6, ({0}, set())), (1, (set(), {0, 1}))):
            t = track(_section(0, cells2=(0, named, 0)), over((0x20, 3, 0)), nodes=nodes)
            self.assertEqual(verdict(t, [up_ramp(), plate()]), want, named)

    def test_deadly_ground_polygon_is_no_entry(self):
        # a floor polygon under the ramp's foot, as the game has them; the cell itself is harmless
        foot = up([(50, 950, GROUND - 10), (600, 950, GROUND - 10), (600, 1550, GROUND - 10), (50, 1550, GROUND - 10)])
        for kind, want in (("normal", ({0}, set())), ("toedlich", (set(), {0}))):
            _, ground, errors = run(entry("a", foot, spezial=kind), pay=_section(0, cells2=(0, 7, 0)))
            self.assertEqual(errors, [])
            self.assertEqual(verdict(track(ground, over((0x20, 9, 0))), [up_ramp()]), want)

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
        self.assertEqual(verdict(t, [up_ramp(), plate()], [None, 1]), (set(), set()))


class MissedTest(unittest.TestCase):
    """Faces that nobody reaches, because the figure is eliminated on the way."""

    def setUp(self):
        self.t = track(_section(0, cells2=(0, 7, 0)), over((0, 7, 0)), over((0x20, 9, 0)))

    def test_behind_a_deadly_drive(self):
        faces = [up_ramp(section=2, open=False), flat(1000, 1000, 2000, 1500), flat(2000, 1000, 3000, 1500)]
        self.assertEqual(verdict(self.t, faces), ({0}, set()))
        self.assertEqual(missed(self.t, faces), {1: [0], 2: [0]})
        self.assertEqual(missed(self.t, [up_ramp()] + faces[1:]), {})

    def test_reached_from_the_other_side(self):
        faces = [up_ramp(section=2, open=False), plate(), down_ramp()]
        self.assertEqual(verdict(self.t, faces), ({0}, set()))
        self.assertEqual(missed(self.t, faces), {})

    def test_all_that_stop_it(self):
        faces = [down_ramp(section=2, open=False), plate(), up_ramp(section=2, open=False)]
        self.assertEqual(missed(self.t, faces), {1: [0, 2]})
        # only the ones next to the faces that are not reached
        faces = [up_ramp(section=2, open=False), flat(1000, 1000, 2000, 1500, section=2), flat(2000, 1000, 3000, 1500)]
        self.assertEqual(missed(self.t, faces), {1: [0], 2: [0]})
        faces = [up_ramp(section=2, open=False), plate(), flat(100, 1500, 1000, 2000, GROUND, TOP, section=2)]
        self.assertEqual(verdict(self.t, faces), ({0, 2}, set()))
        self.assertEqual(missed(self.t, faces), {1: [0]})

    def test_lonely_deadly_and_without_section(self):
        self.assertEqual(missed(self.t, [plate(), up_ramp(deadly=True)]), {})
        self.assertEqual(bridge.verdict(self.t, [up_ramp(), plate()], [2, None])[2], {})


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

    def test_common_without_reach(self):
        # as the hint about edges takes it: on one line in x/y, and near enough in height all along
        a, b = (0, 0, 0), (900, 300, 0)

        def whole(c, d):
            return bridge.common(a, b, c, d, 0, True)
        self.assertEqual(whole((600, 200, 75), (300, 100, -75))[:2], (Fraction(1, 3), Fraction(2, 3)))
        self.assertIsNone(whole((600, 200, 76), (300, 100, 0)))
        self.assertIsNotNone(bridge.common(a, b, (600, 200, 76), (300, 100, 0), 0))
        self.assertIsNotNone(whole((1800, 600, 175), (0, 0, -25)))              # 75 where the first one ends
        self.assertIsNone(whole((1800, 600, 177), (0, 0, -25)))
        self.assertIsNone(whole((600, 201, 0), (300, 100, 0)))
        self.assertIsNone(whole((600, 100, 0), (300, 200, 0)))                  # they cross
        self.assertIsNone(whole((1800, 600, 0), (900, 300, 0)))                 # only the ends touch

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
            self.assertEqual(verdict(t, faces, [1, 2, 4]), ({2}, set()))
            self.assertEqual(bridge.choose(t, faces), [1, 3, 4])

    def test_search_leaves_what_lies_behind(self):
        # four more faces to choose for behind the place that needs the search
        t, faces = self.needs_search()
        faces += [flat(3000 + 100 * k, 1000, 3100 + 100 * k, 1500, section=None) for k in range(4)]
        for tries in (2, bridge.TRIES):
            with mock.patch.object(bridge, "TRIES", tries):
                got = bridge.choose(t, faces)
            self.assertEqual(got, [1, 3, 4, 3, 3, 3, 3])        # 6 goes on to 5; the nearest, 2, does not carry it
            self.assertEqual(verdict(t, faces, got), (set(), set()))
        self.assertEqual(verdict(t, faces, [1, 3, 4, 4, 4, 4, 4]), (set(), set()))

    def test_search_includes_the_place_itself(self):
        # from the left section 2 is good for the plate; 8, which comes from the right later on, ends there
        ground = columns(*[(0, 4, 0)] * 4, *[(0, 8, 0)] * 4)
        t = track(_section(0, cells2=ground, low=GROUND + 1000), over((0, 4, 0), GROUND + 900),
                  over((0x20, 4, 0), GROUND + 100), over((0, 4, 0), GROUND + 200), over((0, 8, 0), GROUND + 1100))
        faces = [up_ramp(open=False), flat(1000, 1000, 2000, 1500, section=None),
                 flat(2000, 1000, 2500, 1500, section=4),
                 flat(2500, 1000, 3000, 1500, section=4), down_ramp(section=4)]
        self.assertEqual(verdict(t, faces, [1, 2, 4, 4, 4]), ({1}, set()))
        self.assertEqual(bridge.choose(t, faces), [1, 3, 4, 4, 4])

    def test_cause_behind_the_place(self):
        # FROZENPO 21-22: 6 from the right crosses the plate back to the first ramp and ends there; only a
        # section of the plate (3) that leads it to 5 helps, though the plate comes later in the order
        t = track(_section(0, cells2=columns(*[(0, 4, 0)] * 4, *[(0, 6, 0)] * 4), low=GROUND + 1000),
                  over((0x20, 4, 0), GROUND + 900), over((0, 10, 0), GROUND + 100),
                  over(columns(*[(0, 5, 0)] * 3, *[(0, 10, 0)] * 5), GROUND + 200), over((0, 6, 0), GROUND + 1100))
        faces = [up_ramp(open=False), plate(section=None), down_ramp(section=4, open=False)]
        self.assertEqual(bridge._Ride(t, faces).order([0, 1, 2]), [0, 2, 1])
        self.assertEqual(verdict(t, faces, [1, 2, 4]), ({0}, set()))
        self.assertEqual(bridge.choose(t, faces), [1, 3, 4])

    def test_search_goes_on_behind(self):
        # section 2 (names 3) ends on face 2; 3 (names 5) leads past it. Behind it 3 looks best again, but ends on
        # face 4 (names 7): the search aims at the faces up to 2 first and then has to include face 3
        t = track(_section(0, cells2=(0, 4, 0), low=GROUND + 1000), over((0, 4, 0), GROUND + 900),
                  over((0, 3, 0), GROUND + 100), over((0, 5, 0), GROUND + 200), over((0x20, 6, 0), GROUND + 1100),
                  over((0x20, 7, 0), GROUND + 1200))
        faces = [up_ramp(open=False), flat(1000, 1000, 2000, 1500, section=None),
                 flat(2000, 1000, 2500, 1500, section=4),
                 flat(2500, 1000, 3000, 1500, section=None), flat(3000, 1000, 3500, 1500, section=5)]
        got = bridge.choose(t, faces)
        self.assertEqual(verdict(t, faces, got), (set(), set()), got)
        self.assertEqual(got[1], 3)

    def test_tries(self):
        t, faces = self.needs_search()
        for tries, want in ((0, 2), (1, 2), (2, 3)):                    # the first combination is the greedy one
            with mock.patch.object(bridge, "TRIES", tries):
                self.assertEqual(bridge.choose(t, faces), [1, want, 4])
        # nothing helps: every combination of 9 faces with 2 sections each would be 512
        t = track(_section(0, cells2=(0, 7, 0), low=GROUND + 1000), over((0, 7, 0), GROUND + 9), over((0x20, 11, 0)))
        faces = [flat(100, 1000, 1000, 1500, GROUND, TOP, section=1, open=False)]
        faces += [flat(1000 + 100 * k, 1000, 1100 + 100 * k, 1500, section=None) for k in range(9)]
        faces.append(flat(1900, 1000, 2900, 1500, section=2))
        with mock.patch.object(bridge, "TRIES", 20), \
                mock.patch.object(bridge._Ride, "drive", autospec=True, side_effect=bridge._Ride.drive) as drive:
            bridge.choose(t, faces)
        self.assertEqual(drive.call_count, 21)                          # and the greedy one

    def test_open_faces_before_the_others(self):
        # section 2 ends on the open plate; 3 leads on to 8, which ends on both faces beside it that are not open
        t = track(_section(0, cells2=(0, 7, 0), low=GROUND + 1000), over((0, 7, 0), GROUND + 900),
                  over((0x20, 9, 0), GROUND + 100), over((0, 8, 0), GROUND + 200), over((0x20, 10, 0), GROUND + 1100))
        faces = [up_ramp(open=False), plate(section=None)]
        faces += [flat(2000, y, 3000, y + 500, section=4, open=False) for y in (500, 1500)]
        with mock.patch.object(bridge, "usable", return_value=[2, 3]):
            self.assertEqual(bridge.choose(t, faces), [1, 3, 4, 4])
        with mock.patch.object(bridge, "usable", return_value=[3, 2]):          # the best try, not the last one
            self.assertEqual(bridge.choose(t, faces), [1, 3, 4, 4])
        self.assertEqual(verdict(t, faces, [1, 2, 4, 4])[0], {1})
        self.assertEqual(verdict(t, faces, [1, 3, 4, 4])[0], {2, 3})

    def test_from_the_ways_up_inwards(self):
        t = track(_section(0, cells2=(0, 7, 0)))
        faces = [flat(2000, 1000, 3000, 1500), flat(1000, 1500, 2000, 1900), flat(1000, 1000, 2000, 1500), up_ramp(),
                 flat(3000, 1000, 3500, 1500)]
        ride = bridge._Ride(t, faces)
        self.assertEqual(ride.groups, [[0, 1, 2, 3, 4]])
        self.assertEqual(ride.order(ride.groups[0]), [3, 2, 0, 1, 4])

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
