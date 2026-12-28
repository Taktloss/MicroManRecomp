import math
import os
import random
import struct
import sys
import tempfile
import unittest
from fractions import Fraction
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.dirname(__file__))
from mmtrack import blocks, derive, drive, ground, gt, line, sections, stand, trackdir  # noqa: E402
import synth  # noqa: E402

# driving order 0 -> 1 -> 2 -> 5 -> 3 -> 4 -> 0 (nodes 5 appended later, as on CONSOLE)
PTS = {0: (0, 0, 0), 1: (1000, 0, 0), 2: (2000, 0, 0), 5: (3000, 0, 0), 3: (3000, 1000, 0), 4: (0, 1000, 0)}
NEXT = {0: 1, 1: 2, 2: 5, 5: 3, 3: 4, 4: 0}


def line6():
    ns = []
    for i in range(6):
        x, y, z = PTS[i]
        ns.append(gt.RacingNode(x, y, z, 1 if i != 2 else 0, NEXT[i], -1, 0, 4096, 4096 + i))
    for n, d in zip(ns, derive.racing_distances(ns)):
        n.distance = d
    return ns


def err(fn, *a):
    with unittest.TestCase().assertRaises(line.LineError) as c:
        fn(*a)
    return " ".join(c.exception.messages)


class FormatTest(unittest.TestCase):
    def test_walk(self):
        self.assertEqual(line.walk(line6()), [0, 1, 2, 5, 3, 4])

    def test_to_json_follows_next(self):
        j = line.to_json(line6())
        self.assertEqual([e["id"] for e in j], [0, 1, 2, 5, 3, 4])
        self.assertEqual(j[3], {"id": 5, "x": 3000, "y": 0, "z": 0})

    def test_unchanged_is_none(self):
        self.assertIsNone(line.nodes(line.to_json(line6()), line6()))

    def test_moved_keeps_numbers(self):
        j = line.to_json(line6())
        j[3]["x"] = 3100
        ns, ids = line.nodes(j, line6())
        self.assertEqual(ns[5].x, 3100)
        self.assertEqual([n.next for n in ns], [1, 2, 5, 4, 0, 3])
        self.assertEqual(ids, [0, 1, 2, 3, 4, 5])

    def test_insert_renumbers(self):
        j = line.to_json(line6())
        j.insert(3, {"x": 2500, "y": 0, "z": 0})
        ns, ids = line.nodes(j, line6())
        self.assertEqual(len(ns), 7)
        self.assertEqual([n.next for n in ns], [1, 2, 3, 4, 5, 6, 0])
        self.assertEqual(ids, [0, 1, 2, None, 5, 3, 4])
        o2 = line6()[2]
        self.assertEqual((ns[3].a, ns[3].b, ns[3].w1, ns[3].w2), (o2.a, o2.b, o2.w1, o2.w2))
        self.assertEqual([n.distance for n in ns], derive.racing_distances(ns))
        self.assertEqual((ns[4].x, ns[4].w2), (3000, 4096 + 5))

    def test_delete(self):
        j = [e for e in line.to_json(line6()) if e["id"] != 3]
        ns, ids = line.nodes(j, line6())
        self.assertEqual(ids, [0, 1, 2, 5, 4])
        self.assertEqual([n.next for n in ns], [1, 2, 3, 4, 0])

    def test_id0_first(self):
        j = line.to_json(line6())
        j[0], j[2] = j[2], j[0]
        self.assertIn("Punkt 0", err(line.nodes, j, line6()))

    def test_id0_missing(self):
        self.assertIn("Punkt 0", err(line.nodes, line.to_json(line6())[1:], line6()))

    def test_duplicate_id(self):
        j = line.to_json(line6())
        j[4]["id"] = 2
        self.assertIn("doppelt", err(line.nodes, j, line6()))

    def test_unknown_id(self):
        j = line.to_json(line6())
        j[4]["id"] = 6
        self.assertIn("id 6", err(line.nodes, j, line6()))

    def test_too_few(self):
        self.assertIn("mindestens 3", err(line.nodes, line.to_json(line6())[:2], line6()))

    def test_too_many(self):
        j = line.to_json(line6()) + [{"x": 5, "y": 5, "z": 0} for _ in range(250)]     # 256: tag 255 = none
        self.assertIn("höchstens 255", err(line.nodes, j, line6()))

    def test_bad_coordinate(self):
        j = line.to_json(line6())
        j[1]["x"] = 1.5
        self.assertIn("Punkt 2", err(line.nodes, j, line6()))

    def test_old_format_same_count(self):
        old = [{"x": n.x, "y": n.y, "z": n.z, "next": n.next} for n in line6()]
        old[5]["x"] = 3100
        ns, ids = line.nodes(old, line6())
        self.assertEqual(ns[5].x, 3100)
        self.assertEqual([n.next for n in ns], [1, 2, 5, 4, 0, 3])

    def test_old_format_unchanged(self):
        old = [{"x": n.x, "y": n.y, "z": n.z, "next": n.next} for n in line6()]
        self.assertIsNone(line.nodes(old, line6()))

    def test_old_format_other_count(self):
        old = [{"x": n.x, "y": n.y, "z": n.z, "next": n.next} for n in line6()][:5]
        self.assertIn("neu exportieren", err(line.nodes, old, line6()))

    def test_fork_change_count(self):
        ns = line6()
        ns[4].b = 3
        j = line.to_json(ns)
        j.insert(2, {"x": 1500, "y": 0, "z": 0})
        self.assertIn("Abzweigung", err(line.nodes, j, ns))


class ForkTest(unittest.TestCase):
    """A line with a fork as Blender writes it: in driving order, moved points without id (RATMAZE2)."""

    def setUp(self):
        self.orig = line6()
        self.orig[1].b = 2
        self.driven = [{"id": i, "x": PTS[i][0], "y": PTS[i][1], "z": 0} for i in (0, 1, 2, 5, 3, 4)]

    def test_unchanged_in_either_order(self):
        self.assertIsNone(line.nodes(self.driven, self.orig))
        self.assertIsNone(line.nodes(sorted(self.driven, key=lambda e: e["id"]), self.orig))

    def test_moved_points_keep_their_numbers(self):
        for k in (3, 4):                    # nodes 5 and 3, the first two out of the order of numbers
            j = [dict(e) for e in self.driven]
            i = j[k].pop("id")
            j[k]["x"] = 3500
            ns, ids = line.nodes(j, self.orig)
            self.assertEqual(ids, [0, 1, 2, 3, 4, 5])
            self.assertEqual([n.x for n in ns], [3500 if m == i else n.x for m, n in enumerate(self.orig)])
            self.assertEqual([(n.next, n.b) for n in ns], [(n.next, n.b) for n in self.orig])
            self.assertEqual(ns[0].distance, derive.racing_distances(ns)[0])

    def test_all_points_but_the_first_moved(self):
        j = [{"x": e["x"], "y": e["y"] + 50, "z": 0} for e in self.driven]
        j[0]["id"] = 0
        self.assertEqual([n.x for n in line.nodes(j, self.orig)[0]], [n.x for n in self.orig])

    def test_other_changes_stay_refused(self):
        def without(k):
            return self.driven[:k] + self.driven[k + 1:]
        new = {"x": 1500, "y": 0, "z": 0}
        for j in (without(2), self.driven[:2] + [new] + self.driven[2:],
                  without(4) + [new],                               # one deleted, one added elsewhere
                  self.driven[:2] + [self.driven[3], self.driven[2]] + self.driven[4:]):
            self.assertIn("Abzweigung", err(line.nodes, j, self.orig))

    def test_deleted_and_added_at_the_end_is_refused(self):
        """Not the order of the numbers with a moved last point (RATMAZE2 without 35): the new point stands behind 4."""
        j = [e for e in self.driven if e["id"] != 5] + [{"x": 0, "y": 500, "z": 0}]
        self.assertEqual([e.get("id") for e in j], [0, 1, 2, 3, 4, None])
        self.assertIn("Abzweigung", err(line.nodes, j, self.orig))

    def test_deleted_and_added_in_its_place_is_a_move(self):
        j = [dict(e) for e in self.driven]
        j[3] = {"x": 2900, "y": 100, "z": 0}
        nodes, ids = line.nodes(j, self.orig)
        order = line._loop(nodes)
        self.assertEqual([(nodes[i].x, nodes[i].y) for i in order], [(e["x"], e["y"]) for e in j])

    def test_no_way_round_an_obstacle(self):
        """The button would add points, which the build refuses."""
        j = {"track": "T", "racing_line": self.driven, "blocks": []}
        t = mock.Mock(racing_line=lambda e: self.orig)
        with mock.patch.object(line.gt, "read", return_value=t), \
                mock.patch.object(line, "context", return_value=([], [])), \
                mock.patch("mmtrack.stand.read", return_value=[]), \
                mock.patch("mmtrack.trackdir.list_problems", return_value=[]), \
                mock.patch("mmtrack.trackdir.ground_payload"), mock.patch("mmtrack.ground.Ground"), \
                mock.patch.object(line, "route", side_effect=lambda entries, *a, **k: entries) as route:
            self.assertEqual(line.rerouted(b"", j), (self.driven, self.driven))
            route.side_effect = lambda entries, *a, **k: entries + [{"x": 0, "y": 500, "z": 0}]
            self.assertIn("Abzweigung", err(line.rerouted, b"", j))


def grid_section(cells, matrix=(4096, 0, 0, 0, 4096, 0, 0, 0, 4096), size=1000, nx=4, ny=1):
    """Section whose second grid (+0xB0..+0xB8) holds cells = [(flags, node)] row by row."""
    g = b"".join(bytes([f, 0x10, n, 3, 0, 0, 1, 1]) for f, n in cells)
    sec = bytearray(synth.section((1, 1, 1), {0: [synth.poly0([(0, 0, 0), (1, 0, 0), (0, 1, 0)])]}, grid2=g))
    struct.pack_into("<9h", sec, 0x3C, *matrix)
    struct.pack_into("<4H", sec, 0xB0, size, size, nx, ny)
    return bytes(sec)


def cells_of(payload):
    off = struct.unpack_from("<I", payload, 0xB8)[0]
    nx, ny = struct.unpack_from("<2H", payload, 0xB4)
    return [payload[off + 8 * k + 2] for k in range(nx * ny)]


def straight(xs, y=500):
    """Closed line along x (out at y, back at y+3000), nodes in index order."""
    pts = [(x, y, 0) for x in xs] + [(xs[-1], y + 3000, 0), (xs[0], y + 3000, 0)]
    ns = [gt.RacingNode(x, yy, z, 1, (i + 1) % len(pts), -1, 0, 4096, 4096) for i, (x, yy, z) in enumerate(pts)]
    for n, d in zip(ns, derive.racing_distances(ns)):
        n.distance = d
    return ns


class RetagTest(unittest.TestCase):
    def test_retag_insert(self):
        old = straight([0, 4000])                  # 0 (0) -> 1 (4000) -> 2 -> 3
        sec = grid_section([(0, 1)] * 4)
        j = line.to_json(old)
        j.insert(1, {"x": 2000, "y": 500, "z": 0})
        ns, ids = line.nodes(j, old)
        self.assertEqual(cells_of(line.retag(sec, old, ns, ids)), [1, 1, 2, 2])

    def test_retag_delete(self):
        old = straight([0, 2000, 4000])            # 0 -> 1 (2000) -> 2 (4000) -> 3 -> 4
        sec = grid_section([(0, 1), (0, 1), (0, 2), (0, 2)])
        j = [e for e in line.to_json(old) if e["id"] != 1]
        ns, ids = line.nodes(j, old)
        self.assertEqual(cells_of(line.retag(sec, old, ns, ids)), [1, 1, 1, 1])

    def test_retag_renumbers_untouched_sections(self):
        old = straight([0, 2000, 4000])
        sec = grid_section([(0, 3), (0, 4), (0, 0), (0, 1)])
        j = [e for e in line.to_json(old) if e["id"] != 2]
        ns, ids = line.nodes(j, old)            # 0, 1, 3->2, 4->3
        out = cells_of(line.retag(sec, old, ns, ids))
        self.assertEqual(out, [2, 3, 0, 1])

    def test_retag_skips_ff_only(self):
        old = straight([0, 4000])
        sec = grid_section([(0, 0xFF), (1, 1), (0, 1), (0, 1)])
        j = line.to_json(old)
        j.insert(1, {"x": 2000, "y": 500, "z": 0})
        ns, ids = line.nodes(j, old)
        out = line.retag(sec, old, ns, ids)
        self.assertEqual(cells_of(out)[:2], [0xFF, 1])
        self.assertEqual(out[struct.unpack_from("<I", out, 0xB8)[0] + 8], 1)     # flags kept

    def test_retag_offroad_like_the_road(self):
        # the game reads the node of a cell with bit 0 too, and eliminates there with bit 5 (0x8008FA38)
        old = straight([0, 2000, 4000])
        j = [e for e in line.to_json(old) if e["id"] != 2]
        ns, ids = line.nodes(j, old)            # 0, 1, 3->2, 4->3
        for flags in (0x01, 0x21, 0x2D):
            sec = grid_section([(flags, 3), (flags, 4), (flags, 0), (flags, 1)])
            self.assertEqual(cells_of(line.retag(sec, old, ns, ids)), [2, 3, 0, 1], flags)
        old = straight([0, 4000])
        j = line.to_json(old)
        j.insert(1, {"x": 2000, "y": 500, "z": 0})
        ns, ids = line.nodes(j, old)
        self.assertEqual(cells_of(line.retag(grid_section([(0x21, 1)] * 4), old, ns, ids)), [1, 1, 2, 2])

    def test_retag_rotated_section(self):
        # local x = -world y, local y = world z (RATMAZE1 section 3 matrix); line along world y
        m = (0, -4096, 0, 0, 0, 4096, -4096, 0, 0)
        pts = [(0, 0, 500), (0, -4000, 500), (3000, -4000, 500), (3000, 0, 500)]
        old = [gt.RacingNode(x, y, z, 1, (i + 1) % 4, -1, 0, 4096, 4096) for i, (x, y, z) in enumerate(pts)]
        for n, d in zip(old, derive.racing_distances(old)):
            n.distance = d
        sec = grid_section([(0, 1)] * 4, matrix=m)
        j = line.to_json(old)
        j.insert(1, {"x": 0, "y": -2000, "z": 500})
        ns, ids = line.nodes(j, old)
        self.assertEqual(cells_of(line.retag(sec, old, ns, ids)), [1, 1, 2, 2])

    def test_retag_unchanged_numbering_identical(self):
        old = straight([0, 4000])
        sec = grid_section([(0, 1)] * 4)
        j = line.to_json(old)
        j[1]["x"] = 3900
        ns, ids = line.nodes(j, old)
        self.assertEqual(line.retag(sec, old, ns, ids), sec)


FLOOR = [(1, 0, 0, 0, 10000, 4000)]          # (section, z, x0, y0, x1, y1)
RING = [(1000, 1000), (9000, 1000), (9000, 3000), (1000, 3000)]


def ring_entries(pts=RING):
    return [{"id": i, "x": x, "y": y, "z": 0} for i, (x, y) in enumerate(pts)]


def block(x0, y0, x1, y1):
    return {"polygon": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]}


def clear_of(e, b, margin):
    xs = [p[0] for p in b["polygon"]]
    ys = [p[1] for p in b["polygon"]]
    dx = max(min(xs) - e["x"], 0, e["x"] - max(xs))
    dy = max(min(ys) - e["y"], 0, e["y"] - max(ys))
    return max(dx, dy) >= margin - 1


class CrossingsTest(unittest.TestCase):
    def test_crossings_reports_block(self):
        msgs = line.crossings(ring_entries(), [block(4800, 800, 5200, 1200)])
        self.assertEqual(msgs, ["Hinweis: Die Fahrlinie läuft durch Hindernis 1 (zwischen Punkt 1 und 2)."])

    def test_crossings_clear(self):
        self.assertEqual(line.crossings(ring_entries(), [block(4800, 1500, 5200, 1900)]), [])

    def test_crossings_old_format_follows_next(self):
        old = [{"x": 1000, "y": 1000, "z": 0, "next": 2}, {"x": 1000, "y": 3000, "z": 0, "next": 0},
               {"x": 9000, "y": 1000, "z": 0, "next": 3}, {"x": 9000, "y": 3000, "z": 0, "next": 1}]
        self.assertEqual(len(line.crossings(old, [block(4800, 800, 5200, 1200)])), 1)


class RouteTest(unittest.TestCase):
    def route(self, blocks, walls=(), entries=None):
        return line.route(entries or ring_entries(), blocks, FLOOR, list(walls))

    def test_route_straight(self):
        b = block(4800, 800, 5200, 1200)
        out = self.route([b])
        self.assertEqual(line.crossings(out, [b]), [])
        new = [e for e in out if "id" not in e]
        self.assertTrue(new)
        self.assertTrue(all(clear_of(e, b, line.MARGIN) for e in new))
        self.assertEqual([e["id"] for e in out if "id" in e], [0, 1, 2, 3])
        self.assertTrue(all(e["z"] == 0 and isinstance(e["x"], int) for e in new))

    def test_route_takes_short_side(self):
        out = self.route([block(4800, 900, 5200, 1300)])          # more room below the line
        self.assertTrue(all(e["y"] < 1000 for e in out if "id" not in e))

    def test_route_wall_forces_other_side(self):
        out = self.route([block(4800, 900, 5200, 1300)], walls=[(4000, 450, 6000, 650)])
        self.assertTrue(all(e["y"] > 1000 for e in out if "id" not in e))

    def test_route_no_room(self):
        entries = ring_entries()
        with self.assertRaises(line.LineError) as c:
            self.route([block(4800, 0, 5200, 4000)], entries=entries)
        self.assertIn("kein Platz", " ".join(c.exception.messages))
        self.assertEqual(entries, ring_entries())

    def test_route_start_inside(self):
        with self.assertRaises(line.LineError) as c:
            self.route([block(900, 900, 1100, 1100)])
        self.assertIn("Punkt 0", " ".join(c.exception.messages))

    def test_route_removes_point_inside(self):
        b = block(4800, 800, 5200, 1200)
        pts = RING[:1] + [(5000, 1000)] + RING[1:]
        out = self.route([b], entries=ring_entries(pts))
        self.assertNotIn(1, [e.get("id") for e in out])
        self.assertEqual(line.crossings(out, [b]), [])

    def test_route_idempotent(self):
        blocks = [block(4800, 800, 5200, 1200), block(8800, 1800, 9300, 2200)]
        once = self.route(blocks)
        self.assertEqual(self.route(blocks, entries=once), once)

    def test_route_deterministic(self):
        blocks = [block(4800, 800, 5200, 1200)]
        self.assertEqual(self.route(blocks), self.route(blocks))

    def test_route_l_shape(self):
        b = {"polygon": [[4000, 700], [6000, 700], [6000, 1300], [5000, 1300], [5000, 1800], [4000, 1800]]}
        out = self.route([b])
        self.assertEqual(line.crossings(out, [b]), [])

    def test_route_two_blocks_close(self):
        blocks = [block(4800, 800, 5200, 1200), block(5400, 800, 5800, 1200)]
        try:
            out = self.route(blocks)
        except line.LineError:
            return
        self.assertEqual(line.crossings(out, blocks), [])

    def test_route_clear_line_unchanged(self):
        entries = ring_entries()
        self.assertEqual(self.route([block(4800, 1500, 5200, 1900)], entries=entries), entries)

    def test_route_block_off_floor(self):
        with self.assertRaises(line.LineError) as c:
            self.route([block(11000, 800, 11400, 1200)])
        self.assertIn("Hindernis 1", " ".join(c.exception.messages))


def deck(name, *faces):
    """An entry of "befahrbar", open below; faces: (x0, y0, x1, y1, z at x0, z at x1), seen from above."""
    return {"name": name, "offen": True, "faces": [
        {"v": [[x0, y0, z0], [x0, y1, z0], [x1, y1, z1], [x1, y0, z1]]} for x0, y0, x1, y1, z0, z1 in faces]}


def heights(entries, *z):
    return [dict(e, z=v) for e, v in zip(entries, z)]


class LevelsTest(unittest.TestCase):
    """Obstacles count for the line at the heights at which the game tests them, also on bridges."""
    GROUND = (3000, 1000)

    def stands(self, blocks, *entries, floors=FLOOR):
        """As stand.read gives them, on level floors of the track."""
        planes = [synth.plane(z, (x0, y0, x1 - x0, y1 - y0)) for _, z, x0, y0, x1, y1 in floors]
        pay = synth.section((1, 1, 1), {0: [synth.poly0([(1, 2, 0), (4, 5, 0), (7, 8, 0)])]}, objects=planes)
        return [s for s, _ in stand.on_track(pay, blocks, list(entries))]

    def route(self, line_, blocks, *entries, floors=((0, *FLOOR[0][1:]),), walls=()):
        out = line.route(line_, blocks, list(floors), list(walls), stands=self.stands(blocks, *entries),
                         faces=drive.faces(list(entries)))
        self.assertEqual(line.route(out, blocks, list(floors), list(walls), stands=self.stands(blocks, *entries),
                                    faces=drive.faces(list(entries))), out)
        self.assertEqual(line.crossings(out, blocks, self.stands(blocks, *entries)), [])
        return out

    def refused(self, *args, **kw):
        with self.assertRaises(line.LineError) as c:
            self.route(*args, **kw)
        return " ".join(c.exception.messages)

    @staticmethod
    def new(out):
        return [e for e in out if "id" not in e]

    # ramp x 2000..3000, slab to 7000 at -600, ramp down to 8000; y 300..1700
    RAMPS = ((2000, 300, 3000, 1700, 0, -600), (7000, 300, 8000, 1700, -600, 0))
    SLAB = (3000, 300, 7000, 1700, -600, -600)

    def over(self):
        """The line 0..3 with points at the ends of the ramps; it goes back over the ground."""
        pts = [(1000, 1000, 0), (2000, 1000, 0), (3000, 1000, -600), (7000, 1000, -600), (8000, 1000, 0),
               (9000, 1000, 0), (9000, 3000, 0), (1000, 3000, 0)]
        return [{"id": i, "x": x, "y": y, "z": z} for i, (x, y, z) in enumerate(pts)]

    def on(self, *rect, boden="deck", **kw):
        return dict(block(*rect), boden=boden, **kw)

    def assert_on(self, out, *entries):
        """Every new point lies on a face, at its height."""
        for e in self.new(out):
            zs = [stand._height(sections._plane(f.ring[0], sections._normal(f.ring[0], f.ring[1], f.ring[-1])),
                                e["x"], e["y"]) for f in drive.faces(list(entries))
                  if sections._inside(f.ring, e["x"], e["y"], sections.EDGE)]
            self.assertTrue(any(abs(z - e["z"]) <= 8 for z in zs), (e, zs))

    # ---- the ground ----

    def test_road_above_floor(self):
        # FROZENPO: the road and its line high over the level floor on which the obstacle stands
        b, high = dict(block(4800, 800, 5200, 1200), height=754), heights(ring_entries(), *[-610] * 4)
        self.assertEqual(len(line.crossings(high, [b], self.stands([b]))), 1)
        out = self.route(high, [b])
        self.assertTrue(self.new(out))
        self.assertEqual({e["z"] for e in out}, {-610})             # not down to the floor below the road

    def test_line_near_the_floor_goes_down_to_it(self):
        b = block(4800, 800, 5200, 1200)
        out = self.route(heights(ring_entries(), *[-500] * 4), [b])
        self.assertEqual({e["z"] for e in self.new(out)}, {0})

    def test_line_above_limit(self):
        # BATH: the road lies 1570 over the obstacle, which ends below it
        b, high = block(4800, 800, 5200, 1200), heights(ring_entries(), *[-1570] * 4)
        road = deck("deck", (0, 0, 10000, 4000, -1570, -1570))
        self.assertEqual(line.crossings(high, [b], self.stands([b], road)), [])
        self.assertEqual(self.route(high, [b], road), high)
        self.assertEqual(len(line.crossings(high, [b], self.stands([b]))), 1)       # without the road above
        self.assertEqual(len(line.crossings(high, [b])), 1)

    def test_heights_at_both_ends(self):
        b = dict(block(4800, 800, 5200, 1200), height=300)
        for z, hit in ((-2261, 0), (-2260, 1), (245, 1), (246, 0)):
            entries = heights(ring_entries(), *[z] * 4)
            self.assertEqual(len(line.crossings(entries, [b], self.stands([b]))), hit, z)
            self.assertEqual(bool(self.new(self.route(entries, [b]))), bool(hit), z)

    def test_height_inside_the_obstacle_counts(self):
        # the piece falls from -4000 to 0: over the obstacle where it passes it, at its height only behind it
        b, entries = dict(block(2000, 800, 2400, 1200), height=300), heights(ring_entries(), -4000, 0, 0, 0)
        self.assertEqual(line.crossings(entries, [b], self.stands([b])), [])
        far = dict(b, polygon=block(8000, 800, 8400, 1200)["polygon"])
        self.assertEqual(len(line.crossings(entries, [far], self.stands([far]))), 1)

    def test_unclear_floor_counts_at_every_height(self):
        b = block(9900, 800, 10100, 1200)
        entries = heights(ring_entries([(1000, 1000), (11000, 1000), (11000, 3000)]), *[-9000] * 3)
        self.assertEqual(len(line.crossings(entries, [b], self.stands([b]))), 1)

    # ---- bridges ----

    def test_detour_on_bridge(self):
        bridge_ = deck("deck", self.RAMPS[0], self.SLAB, self.RAMPS[1])
        b = self.on(4800, 1000, 5200, 1300)
        out = self.route(self.over(), [b], bridge_)
        self.assertEqual({e["z"] for e in self.new(out)}, {-600})
        self.assertTrue(all(e["y"] == 700 for e in self.new(out)), out)
        self.assert_on(out, bridge_)

    def test_detour_on_ramp(self):
        ramp = deck("deck", (2000, 300, 6000, 1700, 0, -1200))
        entries = heights(ring_entries([(1000, 1000), (2000, 1000), (6000, 1000), (6500, 3000), (1000, 3000)]),
                          0, 0, -1200, 0, 0)
        out = self.route(entries, [self.on(3800, 1000, 4100, 1300)], ramp)
        self.assertEqual([(e["x"], e["y"], e["z"]) for e in self.new(out)], [(3500, 700, -450), (4400, 700, -720)])

    def test_detour_crosses_from_ramp_to_slab(self):
        # entries of their own that make one bridge; the point at the top of the ramp gives way
        parts = [deck("auf", self.RAMPS[0]), deck("deck", self.SLAB), deck("ab", self.RAMPS[1])]
        b = self.on(3100, 1000, 3400, 1300)
        out = self.route(self.over(), [b], *parts)
        self.assertNotIn(2, [e.get("id") for e in out])
        new = self.new(out)
        self.assertTrue([e for e in new if e["x"] < 3000 and -600 < e["z"] < 0], new)
        self.assertTrue([e for e in new if e["x"] > 3000 and e["z"] == -600], new)
        self.assert_on(out, *parts)
        self.assertEqual([(e["x"], e["y"], e["z"]) for e in new], [(2800, 700, -480), (3000, 700, -600), (3700, 700, -600)])
        # without the ramp the way round would lead through the air
        self.assertIn("läuft bei (3000, 1000) durch deck", self.refused(self.over(), [b], *parts[1:]))

    def test_bend_gets_a_point(self):
        # the points at both ends of the slab give way; the line must not cut below its edge
        ramp, slab = (2000, 300, 3000, 1700, 0, -600), (3000, 300, 5000, 1700, -600, -600)
        bridge_ = deck("deck", ramp, slab, (5000, 300, 6000, 1700, -600, 0))
        pts = [(1000, 1000, 0), (2000, 1000, 0), (3600, 1000, -600), (4400, 1000, -600), (6000, 1000, 0),
               (7000, 3000, 0), (1000, 3000, 0)]
        entries = [{"id": i, "x": x, "y": y, "z": z} for i, (x, y, z) in enumerate(pts)]
        out = self.route(entries, [self.on(3800, 1000, 4200, 1300)], bridge_)
        self.assert_on(out, bridge_)
        self.assertEqual([e for e in self.new(out) if e["x"] in range(2990, 3011)][0]["z"] // 10, -60)

    def test_line_point_beside_the_bridge(self):
        # only the piece from the last point on the ground up to the foot of the ramp may lie on no face
        bridge_ = deck("deck", self.RAMPS[0], self.SLAB, self.RAMPS[1])
        entries = [e for e in self.over() if e["id"] not in (1, 4)]
        for i, e in enumerate(entries):
            e["id"] = i
        b = self.on(2700, 1000, 3000, 1300)
        self.assert_on(self.route(entries, [b], bridge_), bridge_)
        # a hole in the ramp, which hangs together beside it only
        gap = deck("deck", (2000, 300, 2300, 1700, 0, -180), (2300, 300, 2350, 400, -180, -210),
                   (2350, 300, 3000, 1700, -210, -600), self.SLAB)
        self.assertIn("über die Kante von deck", self.refused(entries, [b], gap))

    def test_no_room_on_bridge(self):
        narrow = deck("deck", (2000, 700, 3000, 1300, 0, -600), (3000, 700, 7000, 1300, -600, -600),
                      (7000, 700, 8000, 1300, -600, 0))
        self.assertEqual(self.refused(self.over(), [self.on(4800, 900, 5200, 1100)], narrow),
                         "Neben Hindernis 1 ist auf deck kein Platz für die Fahrlinie; Hindernis schmaler oder Brücke "
                         "breiter bauen.")

    def test_wall_below_bridge_does_not_block(self):
        bridge_, b = deck("deck", self.RAMPS[0], self.SLAB, self.RAMPS[1]), self.on(4800, 1000, 5200, 1300)
        rect = (4000, 600, 6000, 800)
        self.assertEqual({e["y"] for e in self.new(self.route(self.over(), [b], bridge_, walls=[(*rect, -500, 245)]))},
                         {700})
        for wall in ((*rect, -600, 245), rect):         # it holds figures on the bridge; a wall without heights does too
            self.assertEqual({e["y"] for e in self.new(self.route(self.over(), [b], bridge_, walls=[wall]))}, {1600})

    def test_no_merge_across_levels(self):
        bridge_ = deck("deck", self.RAMPS[0], self.SLAB, self.RAMPS[1])
        blocks = [dict(block(4500, 1000, 4900, 1300), height=200), self.on(5000, 1000, 5400, 1300)]
        out = self.route(self.over(), blocks, bridge_)
        self.assertEqual([(e["x"], e["y"], e["z"]) for e in self.new(out)], [(4700, 700, -600), (5700, 700, -600)])
        # the same line on the ground goes round the lower one only
        low = self.route(heights(self.over(), *[0] * 8), blocks, bridge_)
        self.assertEqual([(e["x"], e["y"], e["z"]) for e in self.new(low)], [(4200, 700, 0), (5200, 700, 0)])

    def test_two_on_one_bridge_become_one(self):
        bridge_ = deck("deck", self.RAMPS[0], self.SLAB, self.RAMPS[1])
        out = self.route(self.over(), [self.on(4500, 1000, 4900, 1300), self.on(5200, 1000, 5500, 1300)], bridge_)
        self.assertEqual([(e["x"], e["y"], e["z"]) for e in self.new(out)], [(4200, 700, -600), (5800, 700, -600)])

    def test_obstacle_beside_a_bridge(self):
        # on the ground within the margin, a wall up to 2714: nobody on the bridge gets to it, nor the other way round
        bridge_ = deck("deck", self.RAMPS[0], self.SLAB, self.RAMPS[1])
        beside = block(4800, 1800, 5200, 2000)
        entries = self.over()
        for e in entries[1:5]:
            e["y"] = 1600
        self.assertEqual(self.route(entries, [beside], bridge_), entries)
        ground = heights(entries, *[0] * 8)
        for e in ground[1:5]:
            e["y"] = 1750                                                       # beside the ramp, on the ground
        self.assertEqual(self.route(ground, [self.on(2100, 1400, 2300, 1600)], bridge_), ground)

    def test_obstacle_through_a_bridge(self):
        bridge_ = deck("deck", self.RAMPS[0], self.SLAB, self.RAMPS[1])
        text = self.refused(self.over(), [block(4800, 1000, 5200, 1300)], bridge_)
        self.assertIn("Hindernis 1 ragt durch deck und sperrt auch oben.", text)

    def test_needs_the_floor_of_the_obstacle(self):
        b = self.on(4800, 1000, 5200, 1300)
        with self.assertRaises(line.LineError) as c:
            line.route(self.over(), [b], FLOOR, [])
        self.assertIn("Hindernis 1 ist ungültig", c.exception.messages[0])


REFUSED = 13        # of the 120 seeds of DrivableTest.test_random_cases


class DrivableTest(unittest.TestCase):
    """Every piece of a detour can be driven at the height it has there (review of part 16, task 5)."""
    BRIDGE = deck("deck", *LevelsTest.RAMPS, LevelsTest.SLAB)

    def route(self, pts, blocks, *entries, closed=((9000, 1000, 0), (9000, 3500, 0), (500, 3500, 0))):
        """The new line for the points pts and then closed on level ground; checked by walked."""
        entries = list(entries) or [self.BRIDGE]
        full = [{"id": i, "x": x, "y": y, "z": z} for i, (x, y, z) in enumerate([*pts, *closed])]
        stands = LevelsTest.stands(self, blocks, *entries)
        out = line.route(full, blocks, [(0, *FLOOR[0][1:])], [], stands=stands, faces=drive.faces(entries))
        self.assertIsNone(walked(out, stands, entries))
        return full, out

    def refused(self, *args, **kw):
        with self.assertRaises(line.LineError) as c:
            self.route(*args, **kw)
        return " ".join(c.exception.messages)

    OVER = [(1000, 1000, 0), (2000, 1000, 0), (3000, 1000, -600), (7000, 1000, -600), (8000, 1000, 0)]

    def test_ground_obstacle_under_a_ramp(self):
        b = dict(block(2350, 900, 2600, 1100), height=60)
        full, out = self.route(self.OVER, [b])
        self.assertEqual(out, full)                                             # no wall for the line
        # nearer to the foot, a wall for the ground in front of it, but the ramp leads over it
        full, out = self.route(self.OVER, [dict(block(2200, 900, 2300, 1100), height=40)])
        self.assertEqual(out, full)

    def test_ground_obstacle_beside_a_narrow_ramp(self):
        narrow = deck("deck", (2000, 850, 3000, 1150, 0, -600), (3000, 850, 7000, 1150, -600, -600),
                      (7000, 850, 8000, 1150, -600, 0))
        full, out = self.route(self.OVER, [dict(block(2700, 1200, 3000, 1500), height=754)], narrow)
        self.assertEqual(out, full)
        # in front of the foot the way round would come onto the ramp from the side
        self.assertEqual(self.refused(self.OVER, [block(1700, 900, 1900, 1100)], narrow),
                         "Hindernis 1 blockiert die Fahrlinie an der Auffahrt von deck, kein Platz zum Ausweichen; "
                         "Hindernis vom Fuß der Auffahrt weg verschieben.")

    def test_obstacle_of_the_lower_storey_through_the_upper(self):
        low = deck("unten", (2000, 300, 3000, 1700, 0, -600), (3000, 300, 7000, 1700, -600, -600))
        high = deck("oben", (1000, 300, 3000, 1700, -1200, -1200), (3000, 300, 8000, 1700, -1200, -1200))
        up = [(1200, 1000, -1200), (7800, 1000, -1200)]
        entries = [{"id": i, "x": x, "y": y, "z": z} for i, (x, y, z) in enumerate(
            [*up, (7800, 1600, -1200), (1200, 1600, -1200)])]
        def go(**kw):
            blocks = [dict(block(4800, 900, 5200, 1100), boden="unten", **kw)]
            return line.route(entries, blocks, [(0, *FLOOR[0][1:])], [], faces=drive.faces([low, high]),
                              stands=LevelsTest.stands(self, blocks, low, high))
        self.assertEqual(go(height=300), entries)
        with self.assertRaises(line.LineError) as c:
            go(height=754)
        self.assertEqual(c.exception.messages, [
            "Hindernis 1 ragt durch oben und sperrt auch oben. Die Fahrlinie kann dort nicht automatisch umgelegt werden; "
            "Hindernis niedriger machen oder verschieben."])

    def test_diagonal_entry_onto_a_ramp(self):
        for pts, b in (([(1900, 1900, 0), (2100, 1590, -60), (5000, 1500, -600), (7000, 1000, -600), (8000, 1000, 0)],
                        block(2300, 1200, 2500, 1400)),
                       ([(1700, 1900, 0), (2050, 1650, -30), (2900, 1600, -540), (7000, 1000, -600), (8000, 1000, 0)],
                        block(2200, 1300, 2400, 1500))):
            try:
                self.route(pts, [dict(b, boden="deck", height=100)])            # walked by route
            except line.LineError as e:
                self.assertIn("Neben Hindernis 1 ist auf deck kein Platz", e.messages[0])
                self.assertIn("vom Fuß der Auffahrt weg", e.messages[0])

    def test_bend_when_a_point_is_removed(self):
        pts = [(1000, 1400, 0), (2000, 1400, 0), (2500, 1400, -300), (3000, 1100, -600), (3500, 1400, -600),
               (7000, 1000, -600), (8000, 1000, 0)]
        b = dict(block(3010, 700, 3300, 900), boden="deck", height=100)
        full, out = self.route(pts, [b])
        self.assertNotIn(3, [e.get("id") for e in out])
        self.assertEqual([(e["x"], e["y"], e["z"]) for e in LevelsTest.new(out)], [(3000, 1400, -600)])

    def test_other_side_when_an_obstacle_through_the_bridge_is_in_the_way(self):
        blocks = [dict(block(4800, 950, 5200, 1250), boden="deck"), block(4900, 310, 5100, 400)]
        full, out = self.route(self.OVER, blocks)
        self.assertEqual([(e["x"], e["y"], e["z"]) for e in LevelsTest.new(out)], [(4500, 1550, -600), (5500, 1550, -600)])

    def test_corner_that_leads_past_the_side_of_the_ramp(self):
        # straight from the first corner the way would meet the side; over the second one it gets to the foot
        pts = [(1800, 2600, 0), (2000, 800, 0), (3000, 1000, -600), (7000, 1000, -600), (8000, 1000, 0)]
        full, out = self.route(pts, [dict(block(1800, 500, 2200, 700), height=100)])
        self.assertEqual([(e["x"], e["y"], e["z"]) for e in LevelsTest.new(out)], [(1500, 1000, 0), (2000, 1000, 0)])

    def test_point_just_at_the_margin(self):
        pts = [(1000, 1000, 0), (2000, 1000, 0), (3000, 1000, -600), (5000, 1000, -600), (7000, 1000, -600), (8000, 1000, 0)]
        for x in (5300, 4600):                          # 300 behind the point, and before it
            full, out = self.route(pts, [dict(block(x, 900, x + 100, 1100), boden="deck", height=100)])
            self.assertEqual({(e["y"], e["z"]) for e in LevelsTest.new(out)}, {(600, -600)})
            self.assertEqual([e["id"] for e in out if "id" in e], [e["id"] for e in full])

    def test_line_that_runs_through_the_bridge(self):
        # never laid over it: the way round cannot come back to a point 185 below the ramp
        pts = [(400, 1000, 0), (2308, 1000, 0), (8500, 1000, 0)]
        self.assertEqual(self.refused(pts, [dict(block(1000, 900, 1100, 1100), height=300)]),
                         self.THROUGH % (2308, 1000))
        # a point removed next to the obstacle: the pieces that were there count
        pts.insert(1, (1050, 1000, 0))
        self.assertEqual(self.refused(pts, [dict(block(1000, 900, 1100, 1100), height=300)]), self.THROUGH % (2308, 1000))

        # from the ground below the slab to a point on it
        pts = [(4000, 2000, 0), (5000, 1000, -600), (7000, 1000, -600), (8000, 1000, 0)]
        self.assertEqual(self.refused(pts, [dict(block(5200, 900, 5300, 1100), boden="deck", height=100)]),
                         self.THROUGH % (5000, 1000))

    THROUGH = ("Hindernis 1: Die Fahrlinie läuft bei (%d, %d) durch deck; erst dort die Fahrlinie über die Brücke oder "
               "weiter an ihr vorbei legen oder die Brücke schließen, vorher gibt es keinen Umweg.")

    def test_no_point_beside_the_outer_edge(self):
        # RATMAZE1: only where another floor goes on a face reaches half a joint beyond its edge
        for y, free in ((600, True), (597, True), (596, False)):                # 3 may come from rounding
            b = [dict(block(4800, y, 5200, 1500), boden="deck", height=100)]
            if free:
                full, out = self.route(self.OVER, b)
                self.assertEqual({e["y"] for e in LevelsTest.new(out)}, {y - 300})
            else:
                self.assertIn("ist auf deck kein Platz", self.refused(self.OVER, b))

    def test_line_over_the_edge_of_the_bridge(self):
        pts = [(1000, 1000, 0), (2000, 1000, 0), (3000, 1000, -600), (5000, 2500, 0)]
        self.assertIn("Die Fahrlinie läuft bei (3937, 1703) über die Kante von deck",
                      self.refused(pts, [dict(block(3400, 1200, 3500, 1300), boden="deck", height=100)]))

    def test_random_cases(self):
        # 3521: off the side of a ramp by a step of 74, with the ground 115 below the line
        # 26812: a point 4 beside a ramp
        self.assertEqual([random_case(seed, False) for seed in (3521, 26812)], ["routed"] * 2)
        got = [random_case(seed) for seed in range(120)]
        self.assertGreater(got.count("routed"), 30)
        # more: route refuses what it laid before; fewer: it finds more ways, then this number goes down
        self.assertEqual(got.count("refused"), REFUSED)


GROUND, OWN, DEADLY = 0, 1, 2


def surfaces(entries):
    """[(edges, plane, OWN or DEADLY)] of the faces of "befahrbar", for floors_at."""
    out = []
    for ring, deadly in [(f.ring, f.deadly) for f in drive.faces(list(entries))]:
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = ring[0], ring[1], ring[-1]
        u, v = (bx - ax, by - ay, bz - az), (cx - ax, cy - ay, cz - az)
        n = u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]
        a, b = -n[0] / n[2], -n[1] / n[2]
        edges = [(p[1] - q[1], q[0] - p[0], p[0] * q[1] - p[1] * q[0], math.dist(p[:2], q[:2]))
                 for p, q in zip(ring, ring[1:] + ring[:1])]
        out.append((edges, (a, b, az - a * ax - b * ay), DEADLY if deadly else OWN))
    return out


def floors_at(x, y, own, joint=4.5):
    """[(z, GROUND, OWN or DEADLY)] at the point, the highest first. own: from surfaces. Where another floor goes on they reach half a
    joint beyond their edges, and a bit; else only as far as rounding needs. The ground is level."""
    out = [(0, GROUND, True)] if WIDE[0] <= x <= WIDE[2] and WIDE[1] <= y <= WIDE[3] else []
    for edges, (a, b, c), kind in own:
        off = min((e * x + f * y + g) / length for e, f, g, length in edges)
        if off >= -joint:
            out.append((a * x + b * y + c, kind, off >= -3.5))
    return sorted(v[:2] for i, v in enumerate(out) if v[2] or any(
        abs(v[0] - w[0]) <= 75 + SLACK for k, w in enumerate(out) if k != i))


WIDE = -6000, -8000, 20000, 16000
STEP, SLACK = 2, 8                  # the check goes in steps of 2; slopes and rounding within them


def walked(entries, stands, own):
    """What a figure meets that drives the line exactly, or None: a second, plain implementation of the rule, which
    knows nothing of line.py. own: entries of "befahrbar"."""
    rings = surfaces(own)
    pts = [(e["x"], e["y"], e["z"]) for e in entries]
    for i, (p, q) in enumerate(zip(pts, pts[1:] + pts[:1])):
        here = [z for z, _ in floors_at(*p[:2], rings)]
        z = min(here, key=lambda v: abs(v - p[2]), default=None)
        if z is None or abs(z - p[2]) > SLACK:
            return "point %d off its floor" % i
        count = max(1, int(math.dist(p[:2], q[:2]) // STEP))
        for k in range(count + 1):
            t = k / count
            x, y = p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])
            floors = floors_at(x, y, rings)
            near = [v for v, _ in floors if abs(v - z) <= 75 + SLACK]
            if not near:
                return "gap or edge in piece %d at %d, %d, %d" % (i, x, y, z)
            z = min(near)
            if any(75 + SLACK < z - v < 246 - SLACK for v, mine in floors if mine):
                return "side or underside in piece %d at %d, %d, %d" % (i, x, y, z)
            kinds = {kind for v, kind in floors_at(x, y, rings, -4.5) if abs(v - z) <= 3}       # well inside
            if kinds == {DEADLY}:
                return "deadly in piece %d at %d, %d, %d" % (i, x, y, z)
            if abs(p[2] + t * (q[2] - p[2]) - z) > 75 + SLACK:
                return "piece %d beside its floor at %d, %d, %d" % (i, x, y, z)
            for s in stands:
                if line._in_ring(s.ring, (x, y)) and s.reach + SLACK < z < s.low + 245 - SLACK:
                    return "obstacle %d in piece %d at %d, %d, %d" % (s.number, i, x, y, z)
        # just at half a joint beside an edge it may stand on either floor
        strict = min((v for v, _ in floors_at(*q[:2], rings, 3.5) if abs(v - z) <= 75 + SLACK), default=z)
        if min(abs(z - q[2]), abs(strict - q[2])) > SLACK:
            return "piece %d ends on another floor: %d, not %d" % (i, z, q[2])
    return None


def random_case(seed, more=True):
    """Lays a random line that can be driven around random obstacles near a random bridge; AssertionError when the
    result cannot. "routed", "same", "refused", or "unfit" for a line or an obstacle that is none. more: also slanting
    bridges, entries of their own for the ramps, a bridge with ramps on the bridge, and deadly faces; they have their
    own random numbers, so that a seed without them stays the case it was."""
    r, extra = random.Random(seed), random.Random("mehr %d" % seed)
    slant, split, tower, deadly = (more and extra.random() < p for p in (.5, .4, .4, .4))
    x0, up, long, high = 2500, r.randint(500, 2200), r.randint(600, 4000), r.randint(250, 1200)
    y0 = r.randint(1500, 2500)
    y1, x1 = y0 + r.randint(300, 2000), x0 + up
    x2, down = x1 + long, r.randint(500, 2200)
    own = [deck("deck", (x0, y0, x1, y1, 0, -high), (x1, y0, x2, y1, -high, -high), (x2, y0, x2 + down, y1, -high, 0))]
    if r.random() < .5:                                         # another one above it or beside its ramps
        z, a, w = -high - r.randint(250, 1300), r.randint(x0 - 600, x2), r.randint(400, 3000)
        b0 = r.randint(y0 - 500, y1 - 100)
        own.append(deck("oben", (a, b0, a + w, b0 + r.randint(300, 2000), z, z)))
    rings = surfaces(own)
    if split:
        own[:1] = [dict(own[0], name=name, faces=[f]) for name, f in zip(("auf", "deck", "ab"), own[0]["faces"])]
    over = []                                                   # the way over a second bridge on the slab
    if tower and long > 1500:
        up2, rise = extra.randint(300, 600), extra.randint(200, 600)
        a, b0 = extra.randint(x1 + 30, x2 - 2 * up2 - 200), extra.randint(y0, y1 - 200)
        xs, zs = (a, a + up2, x2 - up2 - 30, x2 - 30), (-high, -high - rise, -high - rise, -high)
        wide = extra.randint(b0 + 200, y1)
        own.append(deck("turm", *((u, b0, v, wide, zu, zv) for u, v, zu, zv in zip(xs, xs[1:], zs, zs[1:]))))
        over = [[x, extra.randint(b0 + 5, wide - 5), z] for x, z in zip(xs, zs)]
    if deadly:                                                  # along the slab, or a patch on the ground
        a, b0 = extra.randint(x0 - 1500, x2 + down), extra.randint(500, 4000)
        own.append(dict(deck("tod", (x1, y1, x2, y1 + 400, -high, -high) if extra.random() < .5 else
                             (a, b0, a + 400, b0 + 400, -20, -20)), spezial="toedlich"))

    def at(x, y, of=0):
        """The floor there: of the bridge, or the lowest."""
        zs = [z for z, mine in floors_at(x, y, rings[:3]) if mine == (of == 0)]
        return [x, y, math.floor(zs[0])] if zs else [x, y, 0]

    def y():
        return r.randint(y0 + 5, y1 - 5)
    kind = r.random()
    if kind < .65:                                              # over the bridge, sometimes onto it from the side
        side = r.random() < .3
        pts = [[r.randint(300, x0 - 5), y() if not side else r.choice((y0 - 200, y1 + 200)), 0]]
        if side or r.random() < .5:
            pts.append(at(x0 + r.randint(0, max(1, 70 * up // high)), y0 + 30 if pts[0][1] < y0 else y1 - 30 if side else y()))
        else:
            pts.append(at(x0, y()))
        if r.random() < .5:
            pts.append(at(r.randint(pts[-1][0] + 1, x1 - 1), y()))
        pts.append(at(x1, y()))
        flat = [at(x, y()) for x in sorted(r.sample(range(x1 + 20, x2 - 20), r.randint(0, 3)))]
        pts += over if over and extra.random() < .7 else flat
        pts += [at(x2, y()), at(x2 + down, y()), [r.randint(x2 + down + 5, 13500), y(), 0]]
    elif kind < .85:                                            # below or beside it
        pts = [[r.randint(300, 13500), r.randint(300, 1400), 0] for _ in range(2)]
        x = r.randint(x0, x2 + down)
        pts += [[x, y0 - 400, 0], [x + r.randint(-300, 300), y1 + 400, 0]]
    elif any(d["name"] == "oben" for d in own):                 # round on the upper one
        v = next(d for d in own if d["name"] == "oben")["faces"][0]["v"]
        a, b, c, d = v[0][0], v[0][1], v[2][0], v[2][1]
        pts = [[r.randint(a + 5, c - 5), r.randint(b + 5, d - 5), v[0][2]] for _ in range(4)]
    else:
        return "unfit"
    if pts[-1][2] == 0 and pts[0][2] == 0:
        pts += [[r.randint(9000, 13500), r.randint(6000, 7500), 0], [r.randint(300, 2000), r.randint(6000, 7500), 0]]
    turn = math.radians(extra.uniform(-40, 40)) if slant else 0

    def turned(p):
        """The point turned around a corner of the first ramp's foot."""
        x, v = p[0] - x0, p[1] - y0
        return [round(x0 + x * math.cos(turn) - v * math.sin(turn)), round(y0 + x * math.sin(turn) + v * math.cos(turn)),
                *p[2:]]
    pts = [turned(p) for p in pts]
    own = [dict(d, faces=[dict(f, v=[turned(v) for v in f["v"]]) for f in d["faces"]]) for d in own]
    names = [d["name"] for d in own if d["name"] != "tod"]
    entries = [{"id": i, "x": x, "y": v, "z": z} for i, (x, v, z) in enumerate(pts)]
    if walked(entries, [], own):
        return "unfit"
    ground, blocks = [(0, 0, *WIDE)], []
    for _ in range(12):                                         # up to three that stand somewhere
        near = r.choice(pts[1:-1])
        w, h = r.randint(40, 400), r.randint(40, 400)
        x, v = near[0] + r.randint(-700, 700), near[1] + r.randint(-700, 700)
        shape = [[x, v], [x + w, v], [x + w, v + h], [x, v + h]]
        if r.random() < .3:
            shape = [[x, v], [x + w, v + h // 3], [x + w // 3, v + h]]
        b = dict({"polygon": shape, "height": r.choice((40, 60, 100, 300, 754, r.randint(20, 1500)))},
                 **({"boden": r.choice(names)} if r.random() < .6 else {}))
        stands = LevelsTest.stands(None, blocks + [b], *own, floors=ground)
        if len(stands) > len(blocks) and stands[-1].low is not None:
            blocks.append(b)
        if len(blocks) == 1 + seed % 3:
            break
    stands = LevelsTest.stands(None, blocks, *own, floors=ground)
    given = dict(stands=stands, faces=drive.faces(own))
    try:
        out = line.route(entries, blocks, ground, [], **given)
    except line.LineError:
        return "refused"
    wrong = walked(out, stands, own)
    assert wrong is None, "seed %d: %s" % (seed, wrong)
    assert line.route(out, blocks, ground, [], **given) == out, "seed %d: the second time it changes again" % seed
    return "same" if out == entries else "routed"


class ContextTest(unittest.TestCase):
    def test_context_skips_boxes_the_line_drives_through(self):
        plane = synth.plane(0, rect=(0, 0, 10000, 4000))
        drive = synth.box((4000, 900, -200, 4200, 1100, 0), {0x40: synth.quad_tree(0)})
        wall = synth.box((4000, 2000, -800, 4200, 2200, 0), {0x40: synth.quad_tree(0)})
        geo = synth.section((3, 1, 1), {0: [synth.poly0([(1, 2, 0), (4, 5, 0), (7, 8, 0)])]},
                            objects=[plane, drive, wall])
        data = synth.make_gt(geo=geo, nodes=[(1000, 1000, 0, 1), (9000, 1000, 0, 2), (9000, 3000, 0, 3),
                                             (1000, 3000, 0, 0)])
        floors, walls = line.context(data, {})
        self.assertEqual(floors, [(0, 0, 0, 0, 10000, 4000)])
        self.assertEqual(walls, [(4000, 2000, 4200, 2200, -800 - 1960, 245)])

    def track(self, *boxes, z=0, foot=((4000, 2000, 0), (4200, 2000, 0), (4000, 2200, 0), (4200, 2200, 0))):
        plane = synth.plane(z, rect=(0, 0, 10000, 4000))
        geo = synth.section((3, 1, 1), {0: [synth.poly4(foot)]}, objects=[plane, *boxes])
        data = synth.make_gt(geo=geo, nodes=[(1000, 1000, 0, 1), (9000, 1000, 0, 2), (9000, 3000, 0, 3),
                                             (1000, 3000, 0, 0)])
        with tempfile.TemporaryDirectory() as d:
            trackdir.export(gt.read(data), "RATMAZE1", "0" * 64, d)
            return data, trackdir.read_json(d)

    WALL = (4000, 2000, -800, 4200, 2200, 0)

    def test_heights_of_the_walls(self):
        tree = synth.quad_tree(1)
        for trees, z in (({0x40: tree}, (-2760, 245)), ({0x3C: tree}, (-724, 245)), ({0x3C: tree, 0x40: tree}, (-724, 245))):
            data, j = self.track(synth.box(self.WALL, trees))
            self.assertEqual(line.context(data, j)[1], [(4000, 2000, 4200, 2200, *z)])
        data, j = self.track(synth.box(self.WALL, {}))                          # nothing in it that holds anybody
        rect = line.context(data, j)[1][0]
        self.assertGreater(rect[4], rect[5])

    def test_wall_beside_the_line_in_its_box(self):
        # DOMESTIC: the line turns inside the box of a slanted wall, which it does not touch
        corner = (8700, 600, -800, 9500, 1400, 0)
        data, j = self.track(synth.box(corner, {0x40: synth.quad_tree(1)}),
                             foot=((8700, 600, 0), (9500, 600, 0), (9460, 1400, 0), (9500, 1400, 0)))
        wall = line.context(data, j)[1][0]
        self.assertEqual(wall, (8700, 600, 9500, 1400, -2760, 245, (((8700, 600), (9500, 600), (9500, 1400), (9460, 1400)),)))
        j["blocks"] = [dict(block(8300, 900, 8500, 1250), height=300)]
        old, new = line.rerouted(data, j)                                       # the shorter way at y 600 meets the wall
        self.assertEqual({e["y"] for e in LevelsTest.new(new)}, {1550})
        # the line itself runs into it: no way round gets on there, and the message says where
        data, j = self.track(synth.box(corner, {0x40: synth.quad_tree(1)}),
                             foot=((8700, 600, 0), (9500, 600, 0), (8700, 1400, 0), (9500, 1400, 0)))
        j["blocks"] = [dict(block(8000, 900, 8200, 1250), height=300)]
        with self.assertRaises(line.LineError) as c:
            line.rerouted(data, j)
        self.assertRegex(c.exception.messages[0], r"kein Platz zum Ausweichen\. Daneben steht bei \(8700, \d+\) eine Wand\.$")

    def test_wall_ends_below_an_own_floor(self):
        data, j = self.track(synth.box(self.WALL, {0x40: synth.quad_tree(1)}))
        j["befahrbar"] = [deck("deck", (3000, 1500, 5000, 2500, -1500, -1500))]
        self.assertEqual(line.context(data, j)[1], [(4000, 2000, 4200, 2200, -1400, 245)])

    def test_floor_lowered_with_its_walls(self):
        # objects.set_floors refuses it as long as the walls are at their old place
        data, j = self.track(synth.box(self.WALL, {0x40: synth.quad_tree(1)}))
        j["floors"][0]["z"] = 300
        for v in j["lists"][0]["polys"][0]["v"]:
            v[0], v[2] = v[0] + 1000, v[2] + 300
        floors, walls = line.context(data, j)
        self.assertEqual(floors, [(0, 300, 0, 0, 10000, 4000)])
        self.assertEqual(walls, [(5000, 2000, 5200, 2200, -500 - 1960, 545)])

    def test_malformed_floors(self):
        data, j = self.track()
        for bad in (5, [5], [{"section": 0}], [{"section": [0], "index": 0, "z": 7}], [{"section": 0, "index": 0, "z": "7"}]):
            self.assertEqual(line.context(data, dict(j, floors=bad))[0], [(0, 0, 0, 0, 10000, 4000)])


class GroundTest(unittest.TestCase):
    """Without anything of the project's own: the heights come from the ground of the track."""
    LOW = (0, 0, 0, 10000, 6000)

    def route(self, pts, b, *planes, walls=(), hints=None, edge=0):
        """The line pts around the obstacle b on the first of the level planes (z, x0, y0, x1, y1), each in a section."""
        pay = b"".join(synth.section((1, 1, 1), {0: [synth.poly0([(1, 2, 0), (4, 5, 0), (7, 8, 0)])]}, objects=[
            synth.plane(z, (x0, y0, x1 - x0, y1 - y0))]) for z, x0, y0, x1, y1 in planes)
        b = dict(b, section=0)
        entries = [{"id": i, "x": x, "y": y, "z": z} for i, (x, y, z) in enumerate(pts)]
        stands = [s for s, _ in stand.on_track(pay, [b], [])]
        return entries, line.route(entries, [b], blocks.floors_xy(pay), list(walls), stands=stands,
                                   ground=ground.Ground(pay), hints=hints, edge=edge)

    ROAD = [(1000, 1000, -600), (9000, 1000, -600), (9000, 5000, 0), (1000, 5000, 0)]

    def test_way_round_stays_on_the_road(self):
        # FROZENPO: the line on a road high over the floor on which the obstacle stands
        b = dict(block(4800, 900, 5200, 1150), height=754)
        entries, out = self.route(self.ROAD, b, self.LOW, (-600, 0, 400, 10000, 2000))
        self.assertEqual({(e["y"], e["z"]) for e in LevelsTest.new(out)}, {(600, -600)})
        # the shorter side has no road any more
        entries, out = self.route(self.ROAD, dict(block(4800, 900, 5200, 1100), height=754),
                                  self.LOW, (-600, 0, 700, 10000, 2000))
        self.assertTrue(all(e["y"] >= 1400 for e in LevelsTest.new(out)), out)
        with self.assertRaises(line.LineError) as c:
            self.route(self.ROAD, b, self.LOW, (-600, 0, 700, 10000, 1300))
        self.assertRegex(c.exception.messages[0], r"^Hindernis 1 blockiert die Fahrlinie, kein Platz zum Ausweichen\. "
                                                  r"Daneben geht es bei \(\d+, \d+\) von der Straße hinunter\.$")

    def test_way_round_away_from_the_edge(self):
        # SLICDICE: the shorter way led 150 beside the edge of the table, and the drivers fell off it
        b = dict(block(4800, 900, 5200, 1150), height=754)
        table, hints = (-600, 0, 400, 10000, 3000), []
        for edge, y in ((0, 600), (line.EDGE, 1450)):
            entries, out = self.route(self.ROAD, b, self.LOW, table, hints=hints, edge=edge)
            self.assertEqual({e["y"] for e in LevelsTest.new(out)}, {y})
        self.assertEqual(hints, [])
        # only the way along the edge is left: it is taken, and said
        entries, out = self.route(self.ROAD, b, self.LOW, (-600, 0, 400, 10000, 1300), hints=hints, edge=line.EDGE)
        self.assertEqual({e["y"] for e in LevelsTest.new(out)}, {600})
        self.assertEqual(len(hints), 1)
        self.assertRegex(hints[0], r"^Hinweis: Der Umweg um Hindernis 1 führt bei \(\d+, 600\) dicht an einer Kante ")
        # a step up or a wide road is no edge, and a line that runs as near to it itself is no reason either
        for planes in ((self.LOW, table, (-800, 0, 0, 10000, 400)), (self.LOW, (-600, 0, -3000, 10000, 3000))):
            entries, out = self.route(self.ROAD, b, *planes, edge=line.EDGE)
            self.assertEqual({e["y"] for e in LevelsTest.new(out)}, {600})
        near = [(x, 1250 if y == 1000 else y, z) for x, y, z in self.ROAD]
        entries, out = self.route(near, dict(block(4800, 1150, 5200, 1500), height=754), self.LOW,
                                  (-600, 0, 1050, 10000, 3000), hints=hints, edge=line.EDGE)
        self.assertEqual({e["y"] for e in LevelsTest.new(out)}, {1800})
        self.assertEqual(len(hints), 1)

    def test_no_sharp_turn_before_an_edge(self):
        # SLICDICE: a turn of 74 degrees with 700 of table behind it, and every driver went straight on, over the edge
        pts = [(1000, 5000, -600), (5000, 5000, -600), (5000, 1000, -600), (1000, 1000, -600)]
        b = dict(block(4900, 4000, 5400, 4300), height=754)
        for x1, y1, said in ((9000, 9000, 0), (5700, 9000, 1)):
            hints = []
            entries, out = self.route(pts, b, (0, 0, 0, 10000, 10000), (-600, 0, 0, x1, y1), hints=hints, edge=line.EDGE)
            new = LevelsTest.new(out)
            self.assertEqual([(e["x"], e["y"]) for e in new], [(4600, 4600), (4600, 3700)])
            self.assertEqual(len(hints), said, hints)
        self.assertRegex(hints[0], r"^Hinweis: Der Umweg um Hindernis 1 macht bei \(\d+, \d+\) eine scharfe Kurve vor einer Kante")

    def test_no_more_than_the_line_itself(self):
        # it drops from a road to the ground right there: the way round as well, and never silently
        pts, hints = [(1000, 1000, -600), (9000, 1000, 0), (9000, 5000, 0), (1000, 5000, 0)], []
        entries, out = self.route(pts, dict(block(4800, 900, 5200, 1100), height=754), self.LOW,
                                  (-600, 0, 700, 3000, 1300), hints=hints)
        self.assertEqual({e["z"] for e in LevelsTest.new(out)}, {0})
        self.assertEqual(len(hints), 1)
        self.assertRegex(hints[0], r"^Hinweis: Der Umweg um Hindernis 1 verlässt bei \((299\d|300\d), \d+\) die Straße, ")
        # it drops into a hole of the road; the shorter side leads over the hole as well, the other one past it
        road = (-600, 0, 0, 4900, 3000), (-600, 5100, 0, 10000, 3000)
        b = dict(block(4800, 900, 5200, 1190), height=754)
        for planes, y in ((road, 600), ((*road, (-600, 4900, 1400, 5100, 3000)), 1490)):
            entries, out = self.route(self.ROAD, b, self.LOW, *planes)
            self.assertEqual({(e["y"], e["z"]) for e in LevelsTest.new(out)}, {(y, -600)})

    def test_falls_only_where_the_line_does(self):
        # behind the obstacle the road is too narrow for a way round; a curb of the line further on excuses no fall
        b = dict(block(4800, 900, 5200, 1100), height=754)
        for curb in (0, 60, 80, 150):
            with self.subTest(curb=curb), self.assertRaises(line.LineError) as c:
                pts = [(1000, 1000, -600), (9000, 1000, curb - 600), (9000, 5000, 0), (1000, 5000, 0)]
                self.route(pts, b, self.LOW, (-600, 0, 0, 5600, 2000), (-600, 5600, 900, 7000, 1100),
                           (curb - 600, 7000, 0, 10000, 2000))
            self.assertRegex(c.exception.messages[0], r"Daneben geht es bei \(5[56]\d\d, \d+\) von der Straße hinunter")
        # a narrow gap in the road under the line excuses no fall beside the road, nor one that is wider there
        first, behind = (-600, 0, 0, 5600, 2000), (-600, 5620, 900, 10000, 1100)
        for more in ((), ((-600, 5700, 0, 10000, 900), (-600, 5700, 1100, 10000, 2000))):
            with self.subTest(more=more), self.assertRaises(line.LineError):
                self.route(self.ROAD, b, self.LOW, first, behind, *more)
        # one as narrow as that of the line is crossed as well, with a hint
        hints = []
        entries, out = self.route(self.ROAD, b, self.LOW, first, (-600, 5620, 0, 10000, 2000), hints=hints)
        self.assertEqual({(e["y"], e["z"]) for e in LevelsTest.new(out)}, {(600, -600)})
        self.assertRegex(" ".join(hints), r"^Hinweis: Der Umweg um Hindernis 1 verlässt bei \(56\d\d, \d+\) die Straße")

    def test_line_that_changes_level(self):
        # between two points the line drops from one road to another: the way round stays on the first until there
        b = dict(block(4800, 900, 5200, 1100), height=754)
        for drop in (60, 150, 160, 200, 300, 400, 500, 600):
            with self.subTest(drop=drop):
                pts, hints = [(1000, 1000, -600), (9000, 1000, drop - 600), (9000, 5000, 0), (1000, 5000, 0)], []
                entries, out = self.route(pts, b, self.LOW, (-600, 0, 0, 8000, 3000), (drop - 600, 8000, 0, 10000, 3000),
                                          hints=hints)
                new = LevelsTest.new(out)
                self.assertEqual([(e["x"], e["y"]) for e in new], [(4500, 600), (5500, 600)])
                if drop > line.STEP_WARN:
                    self.assertEqual([e["z"] for e in new], [-600, -600])
                    self.assertRegex(" ".join(hints), r"^Hinweis: Der Umweg um Hindernis 1 verlässt bei \(800\d, \d+\) ")
                self.assertEqual(len(hints), drop > line.STEP_WARN)

    def test_line_that_jumps_onto_a_road(self):
        # BATHROOM 23: the point before the obstacle lies beside the road on which the line goes on
        pts = [(1000, 1000, -600), (9000, 1000, -600), (9000, 5000, 0), (1000, 5000, 0)]
        entries, out = self.route(pts, dict(block(4800, 900, 5200, 1100), height=754), self.LOW, (-600, 1100, 0, 10000, 3000))
        self.assertEqual([(e["y"], e["z"]) for e in LevelsTest.new(out)], [(600, -600)] * 2)

    def test_line_at_another_height(self):
        # nothing to go round, and the button has to say why
        road, flat = (-600, 0, 0, 10000, 3000), [(1000, 1000, 0), (9000, 1000, 0), (9000, 5000, 0), (1000, 5000, 0)]
        low, high = (dict(block(4800, 900, 5200, 1100), height=h) for h in (400, 754))
        under = "Hinweis: Die Fahrlinie führt unter Hindernis 1 durch"
        over = "Hinweis: Die Fahrlinie führt über Hindernis 1 hinweg"
        beside = [(x, 1300 if y == 1000 else y, z) for x, y, z in self.ROAD]        # within the margin
        far = [(x, 1500 if y == 1000 else y, z) for x, y, z in self.ROAD]
        for name, pts, b, planes, said in (
                ("under the road", self.ROAD, low, (self.LOW, road), over), ("beside", beside, low, (self.LOW, road), over),
                ("far", far, low, (self.LOW, road), None), ("through the road", self.ROAD, high, (self.LOW, road), None),
                ("on the road", flat, low, (road, self.LOW), under)):
            with self.subTest(name):
                hints = []
                entries, out = self.route(pts, b, *planes, hints=hints)
                self.assertEqual(out == entries, name != "through the road")
                self.assertEqual([h[:len(said)] for h in hints] if said else hints, [said] if said else [])
                again = []
                self.route([(e["x"], e["y"], e["z"]) for e in out], b, *planes, hints=again)
                self.assertEqual(again, hints)

    def test_other_pass_at_another_height(self):
        # the line goes round the obstacle on its own road, and passes over it on another one: all is well
        pts = [(1000, 1000, 0), (9000, 1000, 0), (9000, 2500, -900), (1000, 2500, -900)]
        both = pts[:2] + [(9000, 1500, -900), (5000, 1000, -900), (1000, 2500, -900)]
        hints = []
        entries, out = self.route(both, dict(block(4800, 900, 5200, 1100), height=300), self.LOW,
                                  (-900, 0, 0, 10000, 3000), hints=hints)
        self.assertNotEqual(out, entries)
        self.route([(e["x"], e["y"], e["z"]) for e in out], dict(block(4800, 900, 5200, 1100), height=300), self.LOW,
                   (-900, 0, 0, 10000, 3000), hints=hints)
        self.assertEqual(hints, [])

    def test_nobody_gets_to_the_obstacle(self):
        # KIDPARTY: between two points the line lies far below its road, down to the height of the obstacle
        b = dict(block(4800, 900, 5200, 1100), height=300)
        pts = [(1000, 1000, -900), (5000, 1000, -900), (9000, 1000, 1000), (9000, 3000, -900), (1000, 3000, -900)]
        entries, out = self.route(pts, b, self.LOW, (-900, 0, 0, 10000, 6000))
        self.assertEqual(out, entries)
        # KIDPARTY 1: behind the obstacle the road ends, and the line goes on on the floor of the obstacle
        pts = [(1000, 1000, -900), (5000, 1000, -900), (9000, 1000, 0), (9000, 5000, 0), (1000, 5000, 0)]
        entries, out = self.route(pts, b, self.LOW, (-900, 0, 700, 5350, 1300))
        self.assertEqual(out, entries)
        # but where it comes from there it runs against the wall
        with self.assertRaises(line.LineError):
            self.route(pts[2::-1] + pts[:2:-1], b, self.LOW, (-900, 0, 700, 5150, 1300))

    def test_step_in_whole_numbers(self):
        # FROZENPO: 75 and a bit are 75 for the game
        F = line._Over
        a, b, c = (F(Fraction(0), Fraction(1), Fraction(z), Fraction(z), None) for z in ("-436.8", "-512", "-512.1"))
        self.assertTrue(line._step(a, b, 0) and line._step(b, a, 0))
        self.assertFalse(line._step(a, c, 0))
        self.assertEqual(line._event(a, b, Fraction(0))[1], False)


class LengthTest(unittest.TestCase):
    def test_part_without_a_length(self):
        # DARKROOM, TRAIN1: a floor that carries the figure at one place only
        over = line._Over(Fraction(0), Fraction(1), Fraction(0), Fraction(0), None)
        q = Fraction(1, 4)
        parts = [(Fraction(0), q, over), (q, q, over), (q, Fraction(1), over)]
        self.assertEqual(float(line._wall_on(parts, (0, 0), (100, 0), [(20, -5, 30, 5, -10, 5)])), .2)
        self.assertIsNone(line._wall_on(parts, (0, 0), (100, 0), [(20, -5, 30, 5, -10, -5)]))

    def test_rounded_corners_that_coincide(self):
        ring = line._round_out([(0.2, 0.2), (10, 0), (10, 10), (0.1, 0.4)])
        self.assertEqual(len(ring), len(set(ring)))


class RouteReviewTest(unittest.TestCase):
    def test_two_blocks_one_piece(self):
        blocks = [block(3000, 800, 3400, 1200), block(6000, 800, 6400, 1200)]
        out = line.route(ring_entries(), blocks, FLOOR, [])
        self.assertEqual(line.crossings(out, blocks), [])
        self.assertEqual(line.route(out, blocks, FLOOR, []), out)

    def test_removed_point_gap_checked(self):
        # L-shaped corridor: x 0..10000 at y 0..2000 and x 8000..10000 up to y 10000
        floors = [(1, 0, 0, 0, 10000, 2000), (1, 0, 8000, 2000, 10000, 10000)]
        pts = [(1000, 1000), (9000, 1000), (9000, 9000), (8500, 9500)]
        b = block(8800, 800, 9200, 1200)
        try:
            out = line.route(ring_entries(pts), [b], floors, [])
        except line.LineError:
            return
        xy = [(e["x"], e["y"]) for e in out]
        given = set(zip(pts, pts[1:] + pts[:1]))
        for a, c in zip(xy, xy[1:] + xy[:1]):
            if (a, c) not in given:
                self.assertTrue(line._covered([f[2:] for f in floors], a, c), (a, c))

    def test_ramp_piece_counts(self):
        floors = [(1, 700, 0, 0, 10000, 4000)]
        entries = ring_entries()
        entries[0]["z"], entries[3]["z"] = 0, 0
        for e in entries[1:3]:
            e["z"] = 1400                        # 0 -> 1400 along the bottom piece: ~700 at x 5000
        b = block(4800, 800, 5200, 1200)
        out = line.route(entries, [b], floors, [])
        self.assertEqual(line.crossings(out, [b]), [])

    def test_other_level_ignored(self):
        floors = FLOOR + [(2, -3000, 0, 0, 10000, 4000)]
        b = dict(block(4800, 800, 5200, 1200), section=2)
        entries = ring_entries()
        self.assertEqual(line.route(entries, [b], floors, []), entries)


class NormalizeTest(unittest.TestCase):
    def test_old_to_new(self):
        old = [{"x": n.x, "y": n.y, "z": n.z, "next": n.next} for n in line6()]
        old[5]["x"] = 3100
        self.assertEqual([(e["id"], e["x"]) for e in line.normalize(old, line6())],
                         [(0, 0), (1, 1000), (2, 2000), (5, 3100), (3, 3000), (4, 0)])

    def test_new_passes(self):
        j = line.to_json(line6())
        self.assertEqual(line.normalize(j, line6()), j)

    def test_new_checked(self):
        with self.assertRaises(line.LineError):
            line.normalize(line.to_json(line6())[1:], line6())


if __name__ == "__main__":
    unittest.main()
