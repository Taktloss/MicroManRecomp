import math
import os
import sys
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

from mmtrack import derive, drive, gt, limit, respawn, sections, stand  # noqa: E402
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
    {number: (flags, node, pattern)} instead of that; blocks: (ring, floor) or (ring, floor, height); faces: entries
    of "befahrbar"."""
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
    return respawn.Places(sections._Track(pay, PATTERNS, line), [standing(*b) for b in blocks])


def standing(ring, level, height=754):
    """An obstacle on level ground without any floor above, on no clear one when level is None."""
    if level is None:
        return stand.Stand(1, ring, None, None, None, None, None)
    return stand.Stand(1, ring, 0, None, level, level - height, limit.highest(level - height, None))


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


    def test_the_piece_that_lies_as_before(self):
        # RAMPSTEP, entry 3: far beside the line and a bit nearer to the piece before its own (808 against 900)
        step = [(500, 650), (3000, 650), (3000, 500), (7500, 500), (7500, 3500), (500, 3500)]
        chunk = CHUNK[:20] + entry(3300, 1400, EAST, 2950) + CHUNK[160:]
        got = adapt([*step[:3], (7502, 500), *step[4:]], chunk, old=step)[1]
        self.assertEqual(spot(got), (3300, 1400, GROUND, *EAST))
        self.assertLessEqual(abs(got.distance - 2950), 4)


    def test_the_line_comes_nearer(self):
        # RATMAZE1, entry 4: a changed line passes 9 beside the entry instead of 104. It is still the same place;
        # the piece before it, as far away as the old one was, is another one.
        old = [(500, 500), (3000, 500), (3000, 1000), (7500, 1000), (7500, 3500), (500, 3500)]
        new = [(500, 500), (2800, 500), (3300, 900), (7500, 900), (7500, 3500), (500, 3500)]
        e = entry(3400, 890, EAST, 3400)
        was = respawn._Line(nodes(old)).near((3400, 890, GROUND), EAST)
        self.assertEqual(round(min(was)[0]), 110)
        got = adapt(new, CHUNK[:20] + e + CHUNK[160:], old=old)[1]
        self.assertEqual(spot(got), (3400, 890, GROUND, *EAST))
        self.assertLessEqual(abs(got.distance - (2300 + math.hypot(500, 400) + 100)), 4)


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
        # the way went on for 1900, but the next entry came after 1000. An obstacle drives that one away from its
        # place beside the line: it comes later now, and the way still ends where it did
        chunk = CHUNK[:20] + entry(2500, 520, EAST, 2000, 1900) + entry(3500, 1100, EAST, 3000) + CHUNK[60:]
        ring = [(3400, 1000), (3600, 1000), (3600, 1200), (3400, 1200)]
        e, nxt = adapt([*RING[:3], (4000, 3600), RING[3]], chunk, blocks=[(ring, GROUND)])[1:3]
        self.assertGreater(nxt.distance - e.distance, 1900)
        self.assertEqual(e.reach, 1000)
        chunk = CHUNK[:20] + entry(2500, 520, EAST, 2000, 900) + entry(3500, 500, EAST, 3000) + CHUNK[60:]
        self.assertEqual(adapt([*RING[:3], (4000, 3600), RING[3]], chunk)[1].reach, 900)

    def test_way_straight_on_ends_before_what_lies_there_now(self):
        ring = [(2790, 200), (3000, 200), (3000, 900), (2790, 900)]
        got = adapt(SHORT, blocks=[(ring, GROUND)])[1]
        self.assertEqual(spot(got), (2500, 520, GROUND, *EAST))
        self.assertTrue(150 <= got.reach <= 290, got.reach)

    def test_start_loses_its_way_only(self):
        chunk = entry(300, 500, EAST, 0, 3000) + CHUNK[160:]                    # no entry comes before the turn
        turn = [(500, 500), (1500, 500), (1500, 3500), (500, 3500)]
        got = adapt(turn, chunk)[0]
        self.assertEqual((*spot(got), got.distance, got.word >> 24), (300, 500, GROUND, *EAST, 0, 3))
        self.assertTrue(1000 <= got.reach <= 1450, got.reach)

    def test_two_entries_of_the_file(self):
        good, bad = places(nodes(SHORT)), places(nodes(SHORT), holes=[cell(4000, y) for y in range(600, 2400, 512)])
        got = [read(respawn.adapt(CHUNK, places(nodes(RING)), a, None)) for a in ([good, bad], [bad, good])]
        self.assertEqual(got[0], got[1])
        self.assertFalse([e for e in got[0][2:6] if e.x == 4000 and 512 <= e.y < 2560])

    def test_time_trial_without_a_place(self):
        hints = []
        new = [(500, 500), (7500, 500), (7500, 3500), (3500, 3500)]
        got = adapt(new, hints=hints, holes=range(COLUMNS * ROWS))[-1]
        self.assertEqual(spot(got), spot(read(CHUNK)[-1]))
        self.assertEqual(got.distance, nodes(new)[0].distance - 1000)          # never more than the lap
        self.assertIn(respawn.NO_TRIAL, hints)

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
        self.assertIsNotNone(places(far).look(4000, 2000, GROUND, 2)[0])
        self.assertIsNone(places(far, cells={cell(4000, 2000): (0, 5, 0)}).look(4000, 2000, GROUND, 2)[0])
        self.assertIsNone(places(far, cells={cell(4000, 2000): (0, 255, 0)}).look(4000, 2000, GROUND, 2)[0])

    def test_not_in_a_solid_ramp_or_over_a_gap(self):
        # the game lifts a figure in a solid body onto its top (seen on FIGEIGHT); under an open one is room
        for low, open_, want in ((300, False, None), (700, False, None), (700, True, GROUND)):
            t = places(nodes(SHORT), faces=[face("a", sq(3500, 1000, GROUND - low), offen=open_)])
            self.assertEqual(t.look(4000, 1500, GROUND, 2)[0], want, (low, open_))
        self.assertEqual(t.look(4000, 1500, GROUND - 700, 2)[0], GROUND - 700)       # on it
        self.assertEqual(t.look(4000, 2500, GROUND, 2)[0], GROUND)
        self.assertIsNone(t.look(4000, 2500, GROUND - sections.ABYSS - 1, 2)[0])
        self.assertIsNone(t.look(9000, 2500, GROUND, 2)[0])

    def test_no_place(self):
        # the way across is deadly all along: those there share place and distance of the entry before
        got, hints = self.across(holes=[cell(x, y) for x in range(3000, 5000, 512) for y in range(0, 4096, 512)])
        lost = [h for h in hints if h.startswith("Hinweis: Rücksetzort")]
        self.assertTrue(lost)
        for h in lost:
            i = int(h.split()[2].rstrip(":")) - 2
            before = got[i - 1] if i else read(CHUNK)[1]
            self.assertEqual((spot(got[i]), got[i].word), (spot(before), before.word))
            self.assertEqual(got[i].reach, 0)
        order = [e.distance for e in got]
        self.assertEqual(order, sorted(order))
        self.assertFalse([e for e in got if 3000 <= e.x < 4600])

    def place(self, want, spread=600, **kw):
        t = places(nodes(SHORT), **kw)
        return respawn._Change(places(nodes(RING)), [t]).place(want - spread, want, want + spread)

    def test_nearest_to_the_place_wanted(self):
        self.assertEqual(self.place(5000)[0], 5000)
        self.assertEqual(self.place(5000)[3], 3)

    def test_rows_stand_behind_the_place(self):
        # the rows reach 240 back, against the direction (0, 4096): free ground is wanted there, not ahead
        ahead, back = ([cell(x, y) for x in (3600, 4000, 4300)] for y in (2100, 1500))
        at = 3500 + 1800 - 500                                                  # (4000, 1800), cell row 1536-2048
        self.assertEqual(self.place(at, 0, holes=ahead)[0], at)
        near = 3500 + 1600 - 500                                                # rows at 1360, row 1024-1536
        self.assertNotEqual((self.place(near, 0, holes=back) or [0] * 4)[3], 3)

    def test_smaller_formations_where_there_is_less_room(self):
        # 3 is 240 wide to both sides, 1 goes 722 back, the last way out are the first two figures of 1
        wall = [([(x0, 0), (x1, 0), (x1, 4000), (x0, 4000)], GROUND) for x0, x1 in ((3700, 3850), (4150, 4300))]
        got = self.place(5000, 0, blocks=wall)
        self.assertEqual(got[3], 1)
        behind = wall + [([(3900, 1500), (4100, 1500), (4100, 1550), (3900, 1550)], GROUND)]
        self.assertIsNone(places(nodes(SHORT), blocks=behind).slots((4000, 2000, GROUND), NORTH, respawn.FORMATIONS[1][1]))
        self.assertEqual(self.place(5000, 0, blocks=behind)[0::3], (5000, 1))
        self.assertEqual(self.place(5000, blocks=behind)[0], 4900)          # rather a bit off with room for eight
        self.assertIsNone(self.place(5000, 0, blocks=[([(3000, 0), (5000, 0), (5000, 4000), (3000, 4000)], GROUND)]))

    def test_height_is_that_of_the_highest_figure(self):
        step = [face("a", sq(4100, 1500, GROUND - 60))]
        self.assertEqual(self.place(5000, 0, faces=step)[1][2], GROUND - 60)
        # beside a high face: the game would drop some of them from it
        up = nodes(SHORT)
        for n in up:
            n.z = GROUND - 300
        t = places(up, faces=[face("a", sq(3900, 1500, GROUND - 300))])
        self.assertIsNotNone(t.slots((4000, 2000, GROUND - 300), NORTH, respawn.FORMATIONS[0][1]))
        self.assertNotEqual((respawn._Change(t, [t]).place(5000, 5000, 5000) or [0] * 4)[3], 3)

    def test_deadly_by_the_face_and_by_the_cell(self):
        for kw in ({"faces": [face("a", sq(3500, 1000, GROUND - 40), spezial="toedlich")]},
                   {"holes": [cell(4000, 1500)]}):
            self.assertEqual(places(nodes(SHORT), **kw).look(4000, 1500, GROUND, 2), (None, "deadly"))

    def test_too_little_room(self):
        # ground that lies less than CLEAR over the one found, as under a low plate
        t = places(nodes(SHORT))
        for low, want in ((respawn.CLEAR - 1, (None, "low")), (respawn.CLEAR, (GROUND, None))):
            with unittest.mock.patch.object(t.track.ground, "column",
                                            lambda x, y: [(GROUND - low, 0, 0), (GROUND, 0, 0)]):
                self.assertEqual(t.look(4000, 1500, GROUND, 2), want)

    def test_original_flaws_are_no_reason_to_move(self):
        # an entry on ground that was deadly before stays, one on ground that is deadly now moves
        hole = [cell(x, 3480) for x in (2560, 2900, 3072, 3600)]
        old, new = places(nodes(RING), holes=hole), places(nodes(SHORT), holes=hole)
        self.assertEqual(spot(read(respawn.adapt(CHUNK, old, [new]))[6]), spot(read(CHUNK)[6]))
        self.assertNotEqual(spot(read(respawn.adapt(CHUNK, places(nodes(RING)), [new]))[6]), spot(read(CHUNK)[6]))


class OwnThingsTest(unittest.TestCase):
    """What the track of the user puts on an entry that is no good place on the original track either (29 of 753)."""
    RING = [(2200, 200), (2800, 200), (2800, 900), (2200, 900)]
    DEADLY = face("a", sq(2200, 200, GROUND - 40, 600), spezial="toedlich")

    def hints(self, new, holes=(), **kw):
        out = []
        got = respawn.adapt(CHUNK, places(nodes(RING), holes=holes), [places(nodes(new), holes=holes, **kw)], out)
        return read(got), out

    def test_flawed_before(self):
        holes = [cell(2500, 440)]                                               # under a slot of entry 1
        self.assertIsNone(places(nodes(RING), holes=holes).slots((2500, 520, GROUND), EAST, respawn.PAIR))
        self.assertEqual(spot(self.hints(SHORT, holes=holes)[0][1]), spot(read(CHUNK)[1]))      # no news
        for kw in ({"blocks": [(self.RING, GROUND)]}, {"faces": [self.DEADLY]}):
            got = self.hints(SHORT, holes=holes, **kw)[0][1]
            self.assertFalse(2200 <= got.x <= 2800, (kw, got))

    def test_line_unchanged(self):
        t = places(nodes(RING))
        self.assertEqual(respawn.check(CHUNK, t, [places(nodes(RING))]), [])
        for kw in ({"blocks": [(self.RING, GROUND)]}, {"faces": [self.DEADLY]}):
            said = respawn.check(CHUNK, t, [t, places(nodes(RING), **kw)])
            self.assertEqual([m.split(":")[1] for m in said], [" Rücksetzort 1 (2500, 520)"], kw)
        # on the way straight on, but not behind the next entry
        on = [(2700, 200), (2800, 200), (2800, 900), (2700, 900)]
        self.assertEqual(len(respawn.check(CHUNK, t, [places(nodes(RING), blocks=[(on, GROUND)])])), 1)
        chunk = CHUNK[:20] + entry(2500, 520, EAST, 2000, 4500) + entry(4500, 500, EAST, 4000) + CHUNK[60:]
        far = [(5400, 200), (5500, 200), (5500, 900), (5400, 900)]
        self.assertEqual(respawn.check(chunk, t, [places(nodes(RING), blocks=[(far, GROUND)])]), [])

    def test_entry_high_over_the_ground(self):
        # FROZENPO: 13 of 15 entries hang 507 over the ground, the game drops the figures there
        chunk = CHUNK[:20] + entry(2500, 520, EAST, 2000, 400, z=GROUND - 507) + CHUNK[40:]
        t, bad = places(nodes(RING)), places(nodes(RING), blocks=[(self.RING, GROUND)])
        self.assertEqual(respawn.check(chunk, t, [t]), [])
        self.assertEqual(len(respawn.check(chunk, t, [bad])), 1)
        got = read(respawn.adapt(chunk, t, [places(nodes(SHORT), blocks=[(self.RING, GROUND)])], []))[1]
        self.assertFalse(2200 <= got.x <= 2800, got)

    def test_heights_at_which_an_obstacle_is_a_wall(self):
        # the game tests feet from 245 under its floor to 1960 over its top (0x8008A1FC)
        for floor, height, want in ((GROUND - 245, 754, True), (GROUND - 246, 754, False), (GROUND + 512, 754, True),
                                    (GROUND + 754 + 1960, 754, True), (GROUND + 754 + 1961, 754, False),
                                    (GROUND + 4261, 754, False), (GROUND + 4261, 2301, True), (None, 754, True)):
            for z in (GROUND, GROUND - 507)[:1 if floor == GROUND - 246 else 2]:      # from 507 it falls past that
                got = places(nodes(RING), blocks=[(self.RING, floor, height)]).look(2500, 520, z, 1)
                self.assertEqual(got[1] == "obstacle", want, (floor, height, z, got))

    def test_deadly_far_below(self):
        # RUNONCAR, entries 4 and 5: 2000 over the ground, a fault of their own that hid the new one
        chunk = CHUNK[:20] + entry(2500, 520, EAST, 2000, z=GROUND - 2000) + CHUNK[40:]
        t = places(nodes(RING))
        self.assertEqual(t.look(2500, 520, GROUND - 2000, 1), (None, "gap"))
        self.assertEqual(respawn.check(chunk, t, [t]), [])
        self.assertEqual(len(respawn.check(chunk, t, [places(nodes(RING), faces=[self.DEADLY])])), 1)

    def test_hint_names_the_other_road(self):
        t, n = places(nodes(RING)), cell(2500, 520)
        said = respawn.check(CHUNK, t, [places(nodes(RING), cells={n: (0, 4, 0)})])
        self.assertEqual(len(said), 1)
        self.assertIn("Boden einer anderen Straße", said[0])

    def test_line_unchanged_switched_off(self):
        chunk = CHUNK[:140] + entry(500, 2500, SOUTH, 0x180000, 100) + CHUNK[160:]
        ring = [(200, 2300), (800, 2300), (800, 2700), (200, 2700)]
        for payload, count in ((CHUNK, 1), (chunk, 0)):
            said = respawn.check(payload, places(nodes(RING)), [places(nodes(RING), blocks=[(ring, GROUND)])])
            self.assertEqual(len(said), count, said)

    def test_line_unchanged_time_trial(self):
        ring = [(200, 1300), (800, 1300), (800, 1700), (200, 1700)]
        said = respawn.check(CHUNK, places(nodes(RING)), [places(nodes(RING), blocks=[(ring, GROUND)])])
        self.assertEqual([m.split(":")[1] for m in said], [" Rücksetzort 8 (500, 1500)"])


class BridgeTest(unittest.TestCase):
    """Obstacles below and on own floors, and two of these above each other, at the road across (x 4000)."""
    BOX = [[3700, 1500], [4300, 1500], [4300, 2100], [3700, 2100]]
    LOW, HIGH = GROUND - 700, GROUND - 1400

    def places(self, *blocks, z=GROUND, floors=(LOW,)):
        line = nodes(SHORT, z)
        out = places(line, faces=[face("f%d" % i, sq(3500, 1000, h, 1300), offen=True) for i, h in enumerate(floors)])
        entries = [face("f%d" % i, sq(3500, 1000, h, 1300), offen=True) for i, h in enumerate(floors)]
        stands = [s for s, _ in stand.on_track(out.track.payload, list(blocks), entries)]
        self.assertFalse([s for s in stands if s.low is None])
        return respawn.Places(out.track, stands)

    def look(self, places_, z):
        return places_.look(4000, 1800, z, 2)

    def test_obstacle_below_a_bridge(self):
        t = self.places({"polygon": self.BOX, "height": 300})
        self.assertEqual(self.look(t, self.LOW), (self.LOW, None))
        self.assertEqual(self.look(t, GROUND), (None, "obstacle"))

    def test_obstacle_on_a_bridge(self):
        t = self.places({"polygon": self.BOX, "height": 300, "boden": "f0"})
        self.assertEqual(self.look(t, self.LOW), (None, "obstacle"))
        self.assertEqual(self.look(t, GROUND), (GROUND, None))

    def test_entries_move_only_on_the_level_of_the_obstacle(self):
        chunk = [entry(300, 500, EAST, 0), entry(4000, 1800, NORTH, 4800), entry(500, 1500, SOUTH, 12000)]
        for z, boden, moved in ((self.LOW, {}, False), (GROUND, {}, True), (self.LOW, {"boden": "f0"}, True),
                                (GROUND, {"boden": "f0"}, False)):
            chunk[1] = entry(4000, 1800, NORTH, 4800, z=z)
            free, t = self.places(z=z), self.places({"polygon": self.BOX, "height": 300, **boden}, z=z)
            got = read(respawn.adapt(b"".join(chunk), free, [t]))[1]
            self.assertEqual(spot(got) != (4000, 1800, z, *NORTH), moved, (z, boden, got))
            self.assertEqual(len(respawn.check(b"".join(chunk), free, [t])), moved, (z, boden))

    def test_two_storeys(self):
        t = self.places(floors=(self.LOW, self.HIGH))
        for z in (GROUND, self.LOW, self.HIGH):
            self.assertEqual(self.look(t, z), (z, None))
        self.assertEqual(self.look(t, self.HIGH - 500), (self.HIGH, None))              # it falls onto the upper one
        self.assertEqual(self.look(t, self.LOW + 76), (GROUND, None))                   # below the lower one

    def test_obstacle_on_one_of_two_storeys(self):
        for boden, blocked in ((None, GROUND), ("f0", self.LOW), ("f1", self.HIGH)):
            t = self.places({"polygon": self.BOX, "height": 300, "boden": boden}, floors=(self.LOW, self.HIGH))
            for z in (GROUND, self.LOW, self.HIGH):
                self.assertEqual(self.look(t, z), (None, "obstacle") if z == blocked else (z, None), (boden, z))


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

    def test_line_turned_round_at_the_place(self):
        # the new line passes entry 2 the other way: not the same stretch, although it lies on it
        back = [(500, 500), (500, 1500), (7500, 1500), (7500, 500), (3000, 500), (3000, 3500), (500, 3500)]
        change = respawn._Change(places(nodes(RING)), [places(nodes(back))])
        e = read(CHUNK)[2]
        self.assertTrue([t for d, _, t, _ in change.new.near((e.x, e.y, e.z), EAST) if d < 1 and t > 170])
        self.assertEqual([round(c) for _, c in change.options(e)], [])

    def test_passes_the_place_twice(self):
        # both passes over one point: the distance says which one is meant
        twice = [(500, 500), (7500, 500), (7500, 2000), (500, 2000), (500, 600), (7400, 600), (7400, 3500), (400, 3500)]
        line = nodes(twice)
        change = respawn._Change(places(line), [places(line)])
        first, second = 3500, line[4].distance + 3500
        for d in (first, second):
            self.assertEqual(round(change.was(read(entry(4000, 555, EAST, d))[0])[1]), d)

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


if __name__ == "__main__":
    unittest.main()
