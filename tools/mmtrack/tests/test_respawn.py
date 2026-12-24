import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

from mmtrack import derive, drive, gt, line, respawn, sections  # noqa: E402
import synth  # noqa: E402
from test_drive import GROUND, PATTERNS, _section, entry as face, sq  # noqa: E402

SIZE, COLUMNS, ROWS = 512, 16, 8            # of the cells
RING = [(500, 500), (7500, 500), (7500, 3500), (500, 3500)]
SHORT = [(500, 500), (4000, 500), (4000, 3500), (500, 3500)]


def nodes(points, z=GROUND):
    out = [gt.RacingNode(x, y, z, 0, (i + 1) % len(points), -1, 0, 0, 0) for i, (x, y) in enumerate(points)]
    for n, d in zip(out, derive.racing_distances(out)):
        n.distance = d
    return out


def places(line, holes=(), cells=None, blocks=(), faces=()):
    """A floor 8192 x 4096 whose cells name the node ahead on the line. holes: numbers of deadly cells; cells:
    {number: (flags, node, pattern)} instead of that; faces: entries of "befahrbar"."""
    way = respawn._Line(line)
    named = {k: (0, min(way.near(((k % COLUMNS + 0.5) * SIZE, (k // COLUMNS + 0.5) * SIZE, GROUND)))[3],
                 1 if k in holes else 0) for k in range(COLUMNS * ROWS)}
    named.update(cells or {})
    pay = _section(0, planes=[synth.plane(GROUND, (0, 0, SIZE * COLUMNS, SIZE * ROWS))],
                   grid2=(0, 0, SIZE, SIZE, COLUMNS, ROWS), cells2=named)
    if faces:
        errors = []
        pay = drive.apply(pay, list(faces), 3, errors, PATTERNS, line)
        assert not errors, errors
    return respawn.Places(sections._Track(pay, PATTERNS, line), blocks)


def cell(x, y):
    return y // SIZE * COLUMNS + x // SIZE


def entry(x, y, way, distance, reach=0, formation=3, z=GROUND):
    return respawn.ENTRY.pack(x, y, z, *way, 0, formation << 24 | distance, reach, 0xCDCD)


EAST, NORTH, WEST, SOUTH = (4096, 0), (0, 4096), (-4096, 0), (0, -4096)
# lap 20000. 0 start, 1 before the way across, 2-5 on the part cut off, 6 and 7 behind it, 8 the time trial
CHUNK = b"".join([
    entry(300, 500, EAST, 0), entry(2500, 520, EAST, 2000, 400), entry(5500, 500, EAST, 5000, 500),
    entry(7500, 1500, NORTH, 8000, 0, 1), entry(7480, 3000, NORTH, 9500), entry(6000, 3500, WEST, 11500, 900),
    entry(3000, 3480, WEST, 14500, 800), entry(500, 2500, SOUTH, 18000, 100), entry(500, 1500, SOUTH, 19000)])


def read(payload):
    return [respawn._Entry(*v) for v in respawn.ENTRY.iter_unpack(payload)]


def adapt(new, chunk=CHUNK, old=RING, hints=None, **kw):
    return read(respawn.adapt(chunk, places(nodes(old)), [places(nodes(new), **kw)], hints))


def spot(e):
    return e.x, e.y, e.z, e.dx, e.dy


class StayTest(unittest.TestCase):
    def test_same_line(self):
        self.assertEqual(b"".join(respawn.ENTRY.pack(*vars(e).values()) for e in adapt(RING)), CHUNK)

    def test_only_the_distances_behind_a_longer_piece(self):
        got = adapt([(500, 500), (7500, 500), (7500, 3500), (4000, 3600), (500, 3500)])
        for a, b in zip(read(CHUNK), got):
            self.assertEqual(spot(a), spot(b))
        more = nodes([(500, 500), (7500, 500), (7500, 3500), (4000, 3600), (500, 3500)])[0].distance - 20000
        self.assertGreater(more, 0)
        self.assertEqual([b.distance - a.distance for a, b in zip(read(CHUNK), got)][:5], [0] * 5)
        self.assertEqual([b.distance - a.distance for a, b in zip(read(CHUNK), got)][-2:], [more] * 2)

    def test_what_a_distance_has_more_than_its_place_stays(self):
        chunk = CHUNK[:20] + entry(2500, 520, EAST, 1700, 400) + CHUNK[40:]
        self.assertEqual(adapt(SHORT, chunk)[1].distance, 1700)

    def test_line_moved_a_little(self):
        got = adapt([(500, 500), (7500, 500), (7600, 3500), (500, 3500)])
        self.assertEqual([spot(e) for e in got], [spot(e) for e in read(CHUNK)])


class CutTest(unittest.TestCase):
    def setUp(self):
        self.got = adapt(SHORT)

    def test_which_ones_move(self):
        self.assertEqual([i for i, (a, b) in enumerate(zip(read(CHUNK), self.got)) if spot(a) != spot(b)], [2, 3, 4, 5])

    def test_start_is_the_same(self):
        self.assertEqual(vars(self.got[0]), vars(read(CHUNK)[0]))

    def test_distances(self):
        self.assertEqual(self.got[1].distance, 2000)
        self.assertEqual([e.distance for e in self.got[6:]], [7500, 11000, 12000])      # 7000 less
        between = [e.distance for e in self.got[1:7]]
        self.assertEqual(between, sorted(set(between)))

    def test_moved_ones_lie_on_the_line_and_look_along_it(self):
        way = respawn._Line(nodes(SHORT))
        for e in self.got[2:6]:
            p, d = way.at(e.distance)
            self.assertEqual((e.x, e.y, e.z, e.dx, e.dy, e.dz), (*(round(v) for v in p), *d))
            self.assertEqual((e.reach, e.fill), (0, 0xCDCD))

    def test_way_straight_on_ends_where_the_line_turns_off(self):
        chunk = CHUNK[:20] + entry(3300, 520, EAST, 2800, 2000) + CHUNK[40:]
        self.assertEqual(adapt(RING, chunk)[1].reach, 2000)
        got = adapt(SHORT, chunk)[1]
        self.assertEqual(spot(got), (3300, 520, GROUND, *EAST))
        self.assertTrue(700 <= got.reach <= 950, got.reach)                 # the line leaves it at 4000

    def test_way_straight_on_still_ends_at_the_next_entry(self):
        # the next one came after 3000 and the original reach went on; the next one is further away now
        chunk = CHUNK[:20] + entry(2500, 520, EAST, 2000, 4500) + entry(5500, 500, EAST, 5000) + CHUNK[60:]
        far = [(500, 500), (3500, 500), (4500, 900), (5500, 500), (7500, 500), (7500, 3500), (500, 3500)]
        self.assertLessEqual(adapt(far, chunk)[1].reach, 3000)

    def test_two_entries_of_the_file(self):
        good, bad = places(nodes(SHORT)), places(nodes(SHORT), holes=[cell(4000, y) for y in range(600, 2400, 512)])
        got = [read(respawn.adapt(CHUNK, places(nodes(RING)), a, None)) for a in ([good, bad], [bad, good])]
        self.assertEqual(got[0], got[1])
        self.assertFalse([e for e in got[0][2:6] if e.x == 4000 and 512 <= e.y < 2560])

    def test_time_trial(self):
        # as far before the start as it was, wherever the line comes from now
        got = adapt([(500, 500), (7500, 500), (7500, 3500), (3500, 3500)])[-1]
        way = respawn._Line(nodes([(500, 500), (7500, 500), (7500, 3500), (3500, 3500)]))
        self.assertEqual(got.distance, way.lap - 1000)
        self.assertLess(min(way.near((got.x, got.y, got.z)))[0], 1)


class PlaceTest(unittest.TestCase):
    def across(self, **kw):
        hints = []
        got = adapt(SHORT, hints=hints, **kw)
        return got[2:6], hints

    def test_not_on_deadly_ground(self):
        rows = range(1024, 2048, 512)
        got, hints = self.across(holes=[cell(x, y) for x in (3600, 4000, 4300) for y in rows])
        self.assertFalse([e for e in got if 1024 <= e.y < 2048 and abs(e.x - 4000) < 300], got)
        self.assertEqual(hints, [])

    def test_not_in_an_obstacle(self):
        ring = [(3500, 1000), (4500, 1000), (4500, 2200), (3500, 2200)]
        got, _ = self.across(blocks=[(ring, GROUND)])
        self.assertFalse([e for e in got if 1000 <= e.y <= 2200])
        self.assertTrue([e for e in self.across(blocks=[(ring, GROUND - 3000)])[0] if 1000 <= e.y <= 2200])
        self.assertFalse([e for e in self.across(blocks=[(ring, None)])[0] if 1000 <= e.y <= 2200])

    def test_not_where_the_cell_names_another_road(self):
        far = nodes(SHORT + [(400, 3000), (400, 2000), (400, 1000)])
        self.assertIsNotNone(places(far).ground(4000, 2000, GROUND, 2))
        self.assertIsNone(places(far, cells={cell(4000, 2000): (0, 5, 0)}).ground(4000, 2000, GROUND, 2))
        self.assertIsNone(places(far, cells={cell(4000, 2000): (0, 255, 0)}).ground(4000, 2000, GROUND, 2))

    def test_not_in_a_solid_ramp_or_over_a_gap(self):
        # the game lifts a figure in a solid body onto its top (seen on FIGEIGHT); under an open one is room
        for low, open_, want in ((300, False, None), (700, False, None), (700, True, GROUND)):
            t = places(nodes(SHORT), faces=[face("a", sq(3500, 1000, GROUND - low), offen=open_)])
            self.assertEqual(t.ground(4000, 1500, GROUND, 2), want, (low, open_))
        self.assertEqual(t.ground(4000, 1500, GROUND - 700, 2), GROUND - 700)       # on it
        self.assertEqual(t.ground(4000, 2500, GROUND, 2), GROUND)
        self.assertIsNone(t.ground(4000, 2500, GROUND - sections.ABYSS - 1, 2))
        self.assertIsNone(t.ground(9000, 2500, GROUND, 2))

    def test_no_place(self):
        # the way across is deadly all along: those there share the entry before
        got, hints = self.across(holes=[cell(x, y) for x in range(3000, 5000, 512) for y in range(0, 4096, 512)])
        lost = [h for h in hints if h.startswith("Hinweis: Rücksetzort")]
        self.assertTrue(lost)
        order = [e.distance for e in got]
        self.assertEqual(order, sorted(order))
        self.assertFalse([e for e in got if 3000 <= e.x < 4600])

    def test_original_flaws_are_no_reason_to_move(self):
        # an entry on ground that was deadly before stays, one on ground that is deadly now moves
        hole = [cell(x, 3480) for x in (2560, 2900, 3072, 3600)]
        old, new = places(nodes(RING), holes=hole), places(nodes(SHORT), holes=hole)
        self.assertEqual(spot(read(respawn.adapt(CHUNK, old, [new]))[6]), spot(read(CHUNK)[6]))
        self.assertNotEqual(spot(read(respawn.adapt(CHUNK, places(nodes(RING)), [new]))[6]), spot(read(CHUNK)[6]))


class OrderTest(unittest.TestCase):
    def test_switched_off_entries(self):
        # further than the lap: the game never gets to it nor to those behind (LASER, FROZENPO)
        chunk = CHUNK[:140] + entry(500, 2500, SOUTH, 0x180000, 100) + CHUNK[160:]
        got = adapt(SHORT, chunk)
        self.assertEqual(vars(got[7]), vars(read(chunk)[7]))
        self.assertEqual(got[8].distance, 12000)

    def test_line_the_other_way_round(self):
        got = adapt([RING[0], *RING[:0:-1]])
        order = [e.distance for e in got[1:-1]]
        self.assertEqual(order, sorted(order))
        way = respawn._Line(nodes([RING[0], *RING[:0:-1]]))
        for e in got[1:-1]:
            self.assertLessEqual(min(way.near((e.x, e.y, e.z), (e.dx, e.dy)))[0], respawn.NEAR)

    def test_over_and_under(self):
        # an entry on the lower road stays with it although the line crosses above
        eight = [(500, 500), (7500, 500), (7500, 3500), (4000, 3500), (4000, 400), (3000, 400), (500, 3500)]
        up = nodes(eight)
        for k in (3, 4):
            up[k].z = GROUND - 700
        for n, d in zip(up, derive.racing_distances(up)):
            n.distance = d
        near = respawn._Change(places(nodes(RING)), [places(up)])
        e = read(entry(4000, 500, EAST, 3500))[0]
        self.assertEqual([round(d) for d, _ in near.options(e)], [3500])

    def test_two_entries_only(self):
        chunk = CHUNK[:20] + CHUNK[160:]
        got = adapt(SHORT, chunk)
        self.assertEqual([e.distance for e in got], [0, 12000])


class FormatTest(unittest.TestCase):
    def test_all_fields_come_back(self):
        e = read(entry(1, -2, (3, -4), 0x123456, 7, 5, z=-9))[0]
        self.assertEqual((e.distance, e.word >> 24, e.reach), (0x123456, 5, 7))
        e.distance = 5
        self.assertEqual(e.word, 5 << 24 | 5)

    def test_distance_as_the_game_measures_it(self):
        way = respawn._Line(nodes(RING))
        self.assertEqual(way.lap, 20000)
        off, at, turn, node = min(way.near((7300, 2000, GROUND), NORTH))
        self.assertEqual((off, at, turn, node), (200, 8500, 0, 2))
        self.assertTrue(math.isclose(way.at(8500)[0][1], 2000))

    def test_line_module_for_obstacles(self):
        self.assertTrue(line._in_ring([(0, 0), (10, 0), (10, 10), (0, 10)], (5, 5)))


if __name__ == "__main__":
    unittest.main()
