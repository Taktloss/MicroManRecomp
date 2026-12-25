import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.dirname(__file__))
from mmtrack import derive, drive, gt, line, sections, stand, trackdir  # noqa: E402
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
        self.assertIn("kein Platz", self.refused(self.over(), [b], *parts[1:]))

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
        self.assertIn("kein Platz", self.refused(entries, [b], gap))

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

    def track(self, *boxes, z=0):
        plane = synth.plane(z, rect=(0, 0, 10000, 4000))
        foot = [(4000, 2000, 0), (4200, 2000, 0), (4000, 2200, 0), (4200, 2200, 0)]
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
