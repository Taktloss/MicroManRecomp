import functools
import hashlib
import itertools
import json
import math
import os
import random
import struct
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

import synth  # noqa: E402
import test_course  # noqa: E402
import test_decor  # noqa: E402
from mmtrack import base, blocks, decor, gt, images, laps, objects, road, room, sections, spatial, visual  # noqa: E402
from mmtrack.ground import Ground  # noqa: E402
from test_road import loop, strasse  # noqa: E402

PATTERNS = b"\x05" * 64 + bytes(64)


def face(x, z, size=100):
    """One face of chunk 10: level, 4000 x 2000."""
    out = bytearray(size)
    struct.pack_into("<I", out, 0, size)
    for k, (a, b) in enumerate(((0, 0), (4000, 0), (0, 2000), (4000, 2000))):
        struct.pack_into("<3h", out, 12 + 8 * k, x + a, b, z)
    struct.pack_into("<3i", out, 44, x, 0, z)
    struct.pack_into("<3i", out, 80, -x, 0, -z)
    return bytes(out)


CHUNKS = {
    13: (1, b".\\ratmaze1..wed v1\0"), 18: (44, bytes(176)), 4: (1, bytes(range(64))), 20: (2, PATTERNS),
    21: (2, bytes(64) + b"\x01" * 64), 6: (14, test_course.PARTS), 11: (11, test_course.STOCK), 5: (2, base.CAMERA * 2),
    10: (2, face(100, -40) + face(9000, -4000, 120)), 12: (1, b"mode"), 15: (1, b"path"), 19: (1, b"fly!"),
    14: (3, bytes(48)),
    1: (3, struct.pack("<2H4x", 21, 8) + struct.pack("<2H8x", 13, 12) + struct.pack("<2H4x", 21, 8)),
}


def stock(**changed):
    """A small template; c20=(count, payload) changes a chunk, None leaves it out."""
    all_ = {**CHUNKS, **{int(k[1:]): v for k, v in changed.items()}}
    return synth.make_gt([synth.chunk(k, *v) for k, v in all_.items() if v], test_decor.payload(),
                         vram=bytes(range(256)) * 8, tiles=[5])


HILLS = strasse(loop([(2000, 2000), (26000, 2000), (26000, 14000), (2000, 14000)], 1000,
                     lambda x, y: -9000 + x // 5, 1400))
OVAL = road.oval()


def track(j, **changed):
    return gt.read(base.build(stock(**changed), j))


@functools.lru_cache(None)
def _payload(j):
    return track(json.loads(j)).chunk(0, 0).payload


def ground_payload(j):
    return _payload(json.dumps(j))


def chunk(t, kind, entry=0):
    return next((c for c in t.entries[entry] if c.type == kind), None)


def road_sections(payload):
    return list(range(1, len(spatial.sections(payload))))


class BuildTest(unittest.TestCase):
    def messages(self, j, images=None, **changed):
        with self.assertRaises(road.RoadError) as e:
            base.build(stock(**changed), j, images)
        return e.exception.messages

    def test_chunks(self):
        t, old = track(OVAL), gt.read(stock())
        for e in range(2):
            for kind in (13, 18, 4, 5, 21, 14):
                self.assertEqual(chunk(t, kind, e), chunk(old, kind, e), kind)
            self.assertIsNone(chunk(t, 12, e))
            self.assertIsNone(chunk(t, 15, e))
            self.assertEqual((chunk(t, 1, e).count, chunk(t, 1, e).payload), (1, struct.pack("<2H8x", 13, 12)))
            self.assertEqual((chunk(t, 10, e).count, chunk(t, 19, e).count, chunk(t, 6, e).count), (1, 1, 10))
        self.assertEqual(t.entries[0], t.entries[1])
        self.assertTrue(all(c.count for c in t.entries[0]))
        self.assertEqual(chunk(t, 0).count, len(spatial.sections(chunk(t, 0).payload)))
        self.assertEqual(t.container["tiles"], old.container["tiles"])
        self.assertEqual([b[:2] for b in t.container["blocks"]], [b[:2] for b in old.container["blocks"]])

    def test_same_bytes_again(self):
        for j in (OVAL, HILLS):
            built = base.build(stock(), j)
            self.assertEqual(built, base.build(stock(), j))
            t = gt.read(built)
            self.assertEqual(gt.write(t), built)
            self.assertEqual(spatial.build(t.geometry(0)), t.chunk(0, 0).payload)

    def test_left_out(self):
        t = track(dict(OVAL, hintergrund=False, teile=[]))
        self.assertIsNone(chunk(t, 10))
        self.assertIsNone(chunk(t, 6))
        self.assertIsNone(chunk(track(OVAL, c10=None), 10))
        self.assertIsNone(chunk(track(OVAL, c6=None), 6))

    def test_room_of_its_own(self):
        j = dict(OVAL, raum={"boden": "bild:a", "wand": [["bild:a"]]}, hintergrund=False)
        got = gt.read(base.build(stock(), j, {"a": images.Slot("a", 64, 64, 5, 1, 0, 0)}))
        chunk = next(c for c in got.entries[0] if c.type == 10)
        self.assertEqual((chunk.payload, chunk.count), room.build(road.read(j).points, j["raum"], {"a": images.Slot("a", 64, 64, 5, 1, 0, 0)}))

    def test_room_with_faults_is_a_message(self):
        for raum in ({"boden": "bild:weg", "wand": [["bild:weg"]]}, {}, None, 7):
            with self.assertRaises(road.RoadError) as e:
                base.build(stock(), dict(OVAL, raum=raum))
            self.assertIn("Raum", e.exception.messages[0])

    def test_background_lies_under_the_road(self):
        raw = chunk(track(OVAL), 10).payload
        self.assertEqual(len(raw), 100)
        corners = [struct.unpack_from("<3h", raw, 12 + 8 * k) for k in range(4)]
        self.assertEqual({p[2] for p in corners}, {-4194 + base.UNDER})
        self.assertGreater(base.UNDER, base.DEPTH)
        xs, ys = ({p[k] for p in corners} for k in (0, 1))
        self.assertEqual((sum(xs) // 2, sum(ys) // 2), (10486, 22000))
        self.assertEqual(struct.unpack_from("<3i", raw, 44), corners[0])
        self.assertEqual(struct.unpack_from("<3i", raw, 80), tuple(-v for v in corners[0]))

    def test_deadly_pattern_and_camera_are_added_when_missing(self):
        t = track(OVAL, c5=(1, b"camera!!"))
        self.assertEqual((chunk(t, 20).count, chunk(t, 20).payload), (3, PATTERNS + b"\x2c" * 64))
        self.assertEqual((chunk(t, 5).count, chunk(t, 5).payload), (2, b"camera!!" + base.CAMERA))
        here = PATTERNS + b"\x2c" * 64
        self.assertEqual(chunk(track(OVAL, c20=(3, here)), 20).payload, here)
        payload = chunk(t, 0).payload
        for i, s in enumerate(spatial.sections(payload)):
            nx, ny, grid = struct.unpack_from("<2HI", payload, s.offset + 0xB4)
            cells = [payload[s.offset + grid + 8 * k:][:8] for k in range(nx * ny)]
            self.assertEqual({(c[3], c[4], c[7]) for c in cells}, {(2 if i == 0 else 1, 1, 1)})
            self.assertTrue(all(c[2] < len(t.racing_line(0)) for c in cells))

    def test_messages(self):
        self.assertIn("RATMAZE1, SLICDICE", self.messages(OVAL, c13=(1, b".\\flume..wed\0"))[0])
        self.assertIn("RATMAZE1", self.messages(OVAL, c13=None)[0])
        got = self.messages(dict(OVAL, material=3, hintergrund=1, wand=None))
        self.assertEqual(len(got), 3, got)
        for bad in (True, "1", -1, None):
            self.assertIn("0 bis 2", self.messages(dict(OVAL, material=bad))[0])
        self.assertTrue(self.messages([]))
        for look, text in (([], "Objekt"), ({"boden": []}, "boden"), ({"wand": "farbe:ffffff"}, "wand"),
                           ({"boden": ["farbe:xyz"]}, "RRGGBB"), ({"boden": ["1234_5678"]}, "0015_7fc0"),
                           ({"wand": ["bild:a"]}, "Bild a gibt es nicht")):
            self.assertIn(text, " ".join(self.messages(dict(OVAL, aussehen=look))), look)

    def test_every_template_has_a_name_of_its_own(self):
        self.assertEqual(len({v.source for v in base.TEMPLATES.values()}), len(base.TEMPLATES))


class RoadTest(unittest.TestCase):
    """The floor, the walls and the net as the figures find them."""

    def test_floor(self):
        """The road alone lies over the net, 50 places a piece."""
        for j in (OVAL, HILLS):
            r, ground = road.read(j), Ground(ground_payload(j))
            rnd = random.Random(17)
            sections = set()
            for i, ring in r.floors():
                z = sorted(p[2] for p in ring)
                for _ in range(50 * len(ring) // 4):
                    share = [rnd.random() + .01 for _ in ring]
                    x, y = (round(sum(s * p[k] for s, p in zip(share, ring)) / sum(share)) for k in (0, 1))
                    *found, net = ground.column(x, y)
                    self.assertEqual({len({g[0] for g in found}), net[1]}, {1, 0}, (i, x, y))
                    self.assertTrue(z[0] - 1 <= found[0][0] <= z[-1] + 1)
                    self.assertEqual(net[0], max(p[2] for p in r.points) + base.DEPTH)
                    sections.add(found[0][1])
            self.assertEqual(sections, set(road_sections(ground_payload(j))))

    def test_floors_lie_in_the_grid_of_their_section(self):
        for j in (OVAL, HILLS):
            payload = ground_payload(j)
            at = objects._poly_at(gt.Geometry(payload))
            secs = spatial.sections(payload)
            for o in objects.read(payload)[1:]:
                s = secs[o.section]
                w, h, nx, ny = struct.unpack_from("<4H", payload, s.offset + 0xB0)
                shift = struct.unpack_from("<3h", payload, s.offset + 0xBC)
                for x, y, z in (v for ref in o.refs for v in at[ref].vertices):
                    x, y, z = (a + b for a, b in zip(s.to_local((x, y, z)), shift))
                    self.assertTrue(0 <= x < w * nx and 0 <= y < h * ny)
                    if 0x3C in o.trees:         # over the level, or a figure in the air would find the net
                        self.assertLessEqual(z, 0)

    def test_net_goes_on_around_the_road(self):
        far = strasse(loop([(500, 500), (32000, 500), (32000, 32000), (500, 32000)], 1000,
                           lambda x, y: -20000 + x // 4))
        payload = ground_payload(far)
        s = spatial.sections(payload)[0]
        w, h, nx, ny = struct.unpack_from("<4H", payload, s.offset + 0xB0)
        x0, y0, _ = struct.unpack_from("<3i", payload, s.offset + 0x30)
        self.assertLessEqual(max(x0, y0), 500 - 400 - base.AROUND)
        self.assertGreaterEqual(min(x0 + w * nx, y0 + h * ny), 32400 + base.AROUND)

    def test_walls_hold(self):
        payload = ground_payload(OVAL)
        walls = [o for o in objects.read(payload) if 0x40 in o.trees]
        self.assertEqual(len(walls), 2 * len(OVAL["punkte"]))
        at = objects._poly_at(gt.Geometry(payload))
        for o in walls:
            v = at[o.refs[0]].vertices
            self.assertLess(blocks._area2([v[0], v[1], v[3], v[2]]), 0)     # turns like the game's own
            self.assertEqual((o.bbox[2], o.bbox[5]), (-4694, -4194))
        self.assertFalse([o for o in objects.read(ground_payload(
            dict(OVAL, wand={"hoehe": 500, "links": False, "rechts": False}))) if 0x40 in o.trees])

    def test_laps_count(self):
        """No node is missed on the line, nor up to 100 from the edges."""
        bends = [strasse([(p["x"], 22000 + (p["y"] - 22000) * 3 // 4, -4000, width) for p in OVAL["punkte"][::way]])
                 for width in (1600, 2400) for way in (1, -1)]
        for j in (OVAL, HILLS, *bends):
            t = track(j)
            lap = laps._Lap(t.chunk(0, 0).payload, t.racing_line(0))
            half = min(p["breite"] for p in j["punkte"]) // 2 - 100
            for beside in (0, -100, 100, -half, half):
                for ride in lap.rides(1, len(lap.order), beside):
                    self.assertEqual(lap.missing(ride), {}, beside)

    def test_sections(self):
        r = road.read(HILLS)
        parts = base._parts(r)
        self.assertEqual([i for p in parts for i in p], list(range(len(r.points))))
        for p in parts:
            self.assertLessEqual(r._sums[p[-1] + 1] - r._sums[p[0]], base.LENGTH * road.UNIT)
        with mock.patch.object(base, "CROWD", 12):
            self.assertGreater(len(base._parts(r)), len(parts))
        with mock.patch.object(base, "CROWD", 1), self.assertRaises(road.RoadError):
            base._parts(r)


OPEN = dict(OVAL, wand={"hoehe": 500, "links": False, "rechts": False})
BEES = {"c13": (1, b".\\bee2..wed v1\0"), "c14": (4, bytes(64))}


class FlightTest(unittest.TestCase):
    """A track on the circuit of the bees."""

    @classmethod
    def setUpClass(cls):
        cls.bee = track(OPEN, **BEES)
        cls.payload, cls.road = cls.bee.chunk(0, 0).payload, road.read(OPEN)

    def test_whoever_is_far_from_the_road_is_eliminated(self):
        patterns = chunk(self.bee, 20).payload
        kind = {k: patterns[64 * k] for k in range(len(patterns) // 64)}
        r, seen, plain = self.road, set(), ground_payload(OPEN)
        secs = spatial.sections(self.payload)
        for s, g in list(zip(secs, sections._grids(self.payload, secs)))[1:]:
            x0, y0 = (-(row[3] >> 12) for row in g.rows[:2])
            w, h, nx, ny, grid = struct.unpack_from("<4HI", self.payload, s.offset + 0xB0)
            for c in range(nx * ny):
                x, y = x0 + c % nx * w + w // 2, y0 + c // nx * h + h // 2
                off = min(math.dist((x, y), p[:2]) for p in r.points)
                got = kind[self.payload[s.offset + grid + 8 * c + 3]]
                if off < 400 + base.LEASH - 100:
                    self.assertEqual(got, 0, (x, y))
                if off > 400 + base.LEASH + 500:
                    self.assertEqual(got, base.DEADLY, (x, y))
                seen.add(got)
        self.assertEqual(seen, {0, base.DEADLY})
        west = min(p[0] for p in r.right + r.left)                      # the same room at the outermost place
        self.assertLessEqual(min(-(g.rows[0][3] >> 12) for g in sections._grids(self.payload, secs)[1:]), west - base.LEASH)
        self.assertEqual({len(plain)} & {len(self.payload)}, set())     # the lines are drawn on it alone

    def test_lines_on_the_ground_take_turns_like_the_walls(self):
        rims = [(i, side, ring) for i, side, ring in self.road.lines()]
        self.assertEqual(len(rims), 2 * len(OPEN["punkte"]))
        for i, side, ring in rims:
            self.assertEqual({p[2] for p in ring}, {-4194})
            self.assertAlmostEqual(math.dist(ring[0], ring[3]), road.LINE, delta=8)
        half = dict(OPEN, wand={"hoehe": 500, "links": True, "rechts": False})
        self.assertEqual({side for _, side, _ in road.read(half).lines()}, {"rechts"})
        self.assertEqual(road.read(OVAL).lines(), [])

    def test_ground_beside_the_road_carries(self):
        floors = Ground(self.payload)
        for i, ((x, y, z, w), u) in enumerate(zip(self.road.points, self.road._units)):
            for side in 1, -1:
                for off in w // 2 - 50, w // 2 + base.LEASH - 60:
                    at = round(x + side * u[1] * off), round(y - side * u[0] * off)
                    self.assertIn(z, [found[0] for found in floors.column(*at)], (i, side, off))

    def test_ground_beside_a_tight_bend(self):
        sharp = road.read(dict(synth.tight_loop(), wand=OPEN["wand"]))
        for _, ring in sharp.aprons(base.LEASH):
            self.assertGreater(blocks._area2([p[:2] for p in ring]), 0)

    def test_no_way_over_itself(self):
        with self.assertRaises(road.RoadError) as e:
            track(synth.eight(), **BEES)
        self.assertIn("Beim Fliegen", str(e.exception))


class JetskiTest(unittest.TestCase):
    """The circuit of the jet skis has no coloured face: the build brings its own."""

    def test_colours_without_a_coloured_face(self):
        found = visual.color_template
        with mock.patch.object(visual, "color_template", lambda geo: None):
            new = track(OPEN, c13=(1, b".\\jetski4..wed v1\0")).geometry(0)
        self.assertIsNotNone(found(new))                                    # so decor and obstacles find it as well
        self.assertEqual(len(base.PLAIN), gt.Poly(20, base.PLAIN).size)
        self.assertTrue(any(p.kind == 20 and bytes(p.raw[40:43]) == b"\xff" * 3 for p in new.polys()))      # the start line


class StoreyTest(unittest.TestCase):
    """The road leads over itself."""
    CASES = {"eight": synth.eight(), "sharp": synth.eight(angle=30, flat=4500, size=11000), "tilted": synth.tilted_eight(),
             "loop": synth.tight_loop(), "low": synth.eight(lift=710)}

    def test_no_section_lies_over_itself(self):
        for name, j in self.CASES.items():
            r = road.read(j)
            parts = base._parts(r)
            self.assertEqual([i for p in parts for i in p], list(range(len(r.points))))
            self.assertLess(len(parts), 15, name)
            self.assertTrue(r.crossings)
            for up, low in (p for c in r.crossings for p in c.pairs):
                self.assertFalse(any(up in p and low in p for p in parts), name)

    def test_lower_walls_end_below_the_bridge_and_above_a_jump(self):
        for name, j in self.CASES.items():
            r, seen = road.read(j), 0
            over = {low: [up for u in r.crossings for up, d in u.pairs if d == low] for c in r.crossings for low in c.lower}
            for i, ring, low, high, limit in base._walls(r):
                a, b, c, d = ring
                for s in range(0, 21):
                    for t in (0, .5, 1):
                        x, y = ((a[k] + (b[k] - a[k]) * s / 20) * (1 - t) + (d[k] + (c[k] - d[k]) * s / 20) * t for k in (0, 1))
                        roof = [road.Road._ring_z(q, x, y) for up in over.get(i, ()) for q in base._roofs(r, up)
                                if road.Road._in(q, x, y)]
                        if not roof:
                            continue
                        self.assertIsNotNone(limit, (name, i))
                        seen += 1
                        k = (i + 1) % len(r.points)
                        p, q = r.points[i][:3], r.points[k][:3]
                        share = ((x - p[0]) * (q[0] - p[0]) + (y - p[1]) * (q[1] - p[1])) / ((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2)
                        self.assertGreaterEqual(p[2] + (q[2] - p[2]) * share - limit, 600, (name, i))
                        self.assertGreaterEqual(limit - max(roof), 15, (name, i))
                if limit is None:                       # beside the bridge as everywhere
                    self.assertFalse(any(base._under([(*p, 0) for p in ring], base._roofs(r, up)) for up in over.get(i, ())))
            self.assertGreater(seen, 20, name)

    def test_walls_have_no_gaps(self):
        r = road.read(synth.tilted_eight())
        got = {}
        for i, ring, *_ in base._walls(r):
            got[i] = got.get(i, 0) + abs(blocks._area2(ring))
        for i in got:
            whole = sum(abs(blocks._area2(ring)) for k, _, ring, _, _ in r.walls() if k == i)
            self.assertLess(abs(got[i] - whole), 5000, i)

    def test_upper_floors_are_slabs(self):
        for name, j in self.CASES.items():
            r, payload = road.read(j), ground_payload(j)
            at, slabs = objects._poly_at(gt.Geometry(payload)), 0
            for o in objects.read(payload):
                if 0x3C in o.trees and 0x40 in o.trees:
                    slabs += 1
                    rings = [set(p[:2] for p in at[ref].vertices) for ref in dict.fromkeys(o.refs)]
                    self.assertEqual(len(rings), 2)
                    self.assertEqual(*rings)
                    low = max(v[2] for ref in o.refs for v in at[ref].vertices)
                    self.assertEqual(o.bbox[5], low)
                    self.assertLessEqual(low - o.bbox[2], 250)
            self.assertEqual(slabs, sum(slab for _, _, slab in base._floors(r)), name)
            self.assertGreaterEqual(slabs, sum(len(c.upper) for c in r.crossings), name)

    def test_the_slab_is_seen(self):
        r = road.read(synth.eight())
        t = gt.read(stock())
        looks = base._looks(t.geometry(0), road.oval(), {}, [], True)
        faces = base._rims(r, set(range(len(r.points))), looks)
        self.assertTrue(faces)
        upper = {p[2] for c in r.crossings for i in c.upper for p in (r.points[i], r.points[(i + 1) % len(r.points)])}
        for p in faces:
            z = [v[2] for v in p.vertices]
            self.assertEqual(max(z) - min(z), road.THICK)
            self.assertLessEqual({min(z)}, upper)


class LookTest(unittest.TestCase):
    def drawn(self, j, images=None, rings=(), tile=base.TILE):
        """Polygons that a cell names, but for those without an area."""
        payload = gt.read(base.build(stock(), j, images, rings, tile)).chunk(0, 0).payload
        starts = {q for s in spatial.sections(payload) for q in s.list_starts()}
        return [p for pl in gt.Geometry(payload).lists() if pl.start in starts
                for _, g in pl.groups for p in g if len(set(p.vertices)) > 1]

    def test_coarse_faces_are_the_ones_of_before(self):
        self.assertEqual(hashlib.sha256(base.build(stock(), OVAL, tile=base.COARSE)).hexdigest(),
                         "c0af5977e4edb1645f3d18c35dbb715e58b986f875ff9ae0fadb98ace80efb68")

    def test_no_face_of_the_road_is_long(self):
        def longest(tile):
            wide = dict(OVAL, punkte=[dict(p, breite=1600) for p in OVAL["punkte"]])
            floor = road.read(wide).floor_left[0][2]            # where the walls stand nothing else is level
            polys = [p for p in self.drawn(wide, tile=tile) if {v[2] for v in p.vertices} == {floor}]
            sides = [[math.dist(a, b) for a, b in itertools.combinations(p.vertices, 2)] for p in polys]
            return max(max(s) for s in sides if min(s) > 2 * base.STRIP)     # the strips at the walls may be long
        self.assertLessEqual(longest(base.TILE), base.TILE * 1.5)
        self.assertGreater(longest(base.COARSE), base.TILE * 1.5)

    def test_colours_in_turn(self):
        polys = self.drawn(OVAL)
        self.assertEqual({p.kind for p in polys}, {20})
        level = [p for p in polys if p.normal == (0, 0, -4096)]
        self.assertEqual({p.colors[0] for p in level},
                         {(0x78, 0x60, 0x3F), (0x96, 0x78, 0x50), (0xC8, 0x3C, 0x32), (0xDC,) * 3, (255,) * 3})
        for p in polys:                                                     # the side it shows is that of its normal
            v = p.vertices
            n = road._normal(*v[:3])
            self.assertLess(sum(a * b for a, b in zip(n, p.normal)), 0)

    def test_a_figure_at_a_wall_is_in_front_of_it(self):
        """The middle of a figure comes up to the wall. The game paints by the middle depth of a face, so that of all
        that lies behind the figure for the camera must be greater than hers."""
        def depth(x, y, z):
            return .3911 * x - .3911 * y + .8331 * z

        def seen(x, y, z):                      # across the way the camera looks
            return (x + y) * .7071, .5891 * (x - y) - .5531 * z
        def behind(quad, at):                   # on the ray from the camera through the place
            n = road._normal(*quad[:3])
            slope = n[0] * .3911 - n[1] * .3911 + n[2] * .8331
            return abs(slope) > 1 and sum(a * (b - c) for a, b, c in zip(n, quad[0], at)) / slope > 1
        for strasse in (OVAL, dict(OVAL, wand=dict(OVAL["wand"], hoehe=200)), dict(OVAL, wand=dict(OVAL["wand"], hoehe=900))):
            r, count = road.read(strasse), 0
            faces = [([seen(*v) for v in quad], sum(depth(*v) for v in quad) / len(quad), quad) for quad in (
                [p.vertices[k] for k in ((0, 1, 3, 2) if p.nv == 4 else (0, 1, 2))] for p in self.drawn(strasse))]
            for i, side, _, _, _ in r.walls():
                k = (i + 1) % len(r.points)
                edge, other = (r.left, r.right) if side == "links" else (r.right, r.left)
                (ax, ay, az), (bx, by, bz) = edge[i], edge[k]
                far = math.dist(edge[i], other[i])
                u, v = ((other[i][n] - edge[i][n]) / far for n in (0, 1))
                if u - v > -.3:                 # the camera sees the other side of this one
                    continue
                for t in (.1, .5, .9):
                    x, y, z = ax + (bx - ax) * t + 10 * u, ay + (by - ay) * t + 10 * v, az + (bz - az) * t
                    for high in (60, 120, 240):
                        place = x, y, z - high
                        at, own = seen(*place), depth(*place)
                        for flat, middle, quad in faces:
                            if test_course.line._in_ring(flat, at) and behind(quad, place):
                                self.assertGreater(middle, own, (i, side, t, high, quad))
                                count += 1
            self.assertGreater(count, 100)

    def test_walls_are_drawn_behind_the_line_that_holds(self):
        r = road.read(OVAL)
        for (i, side, body, *_), (k, _, shown, *_) in zip(r.walls(), r.seen_walls()):
            inner, outer = ((0, 1), (2, 3)) if side == "links" else ((2, 3), (0, 1))
            self.assertEqual(([body[n] for n in outer], i), ([shown[n] for n in outer], k))
            for n in inner:
                self.assertAlmostEqual(math.dist(body[n], shown[n]), road.BEHIND, delta=6)
        bare = road.read(dict(OVAL, wand={"hoehe": 500, "links": False, "rechts": False}))
        self.assertEqual((bare.floor_left, bare.floor_right), (bare.left, bare.right))

    def test_walls_are_drawn_as_high_as_the_road_says(self):
        """Their tops meet at the cross-sections, and nothing stands out over them."""
        for strasse in (OVAL, HILLS):
            r, polys = road.read(strasse), self.drawn(strasse)
            seen, corners = r.seen_heights(), {v for p in polys for v in p.vertices}
            for side, edge, outer in (("links", r.seen_left, r._outer["links"]), ("rechts", r.seen_right, r._outer["rechts"])):
                for i, h in enumerate(seen[side]):
                    for x, y, z in (edge[i], outer[i]):
                        self.assertIn((x, y, z - h), corners)
                        self.assertEqual([v for v in corners if v[:2] == (x, y) and v[2] < z - h], [])

    def test_sides_of_the_walls_show_away_from_them(self):
        r = road.read(OVAL)
        sides = [p for p in self.drawn(OVAL) if p.normal[2] == 0]
        self.assertGreaterEqual(len(sides), 3 * len(r.points))
        for p in sides:
            x, y = (sum(v[k] for v in p.vertices) / 4 for k in (0, 1))
            near = [(x + s * p.normal[0] / 200, y + s * p.normal[1] / 200) for s in (1, -1)]
            inside = [any(test_course.line._in_ring([v[:2] for v in ring], at) for _, _, ring, _, _ in r.seen_walls())
                      for at in near]
            self.assertEqual(inside, [False, True])

    def test_slopes_are_drawn_where_the_floor_is(self):
        j = strasse([(p["x"], p["y"], -4000 - (p["y"] - 19400) // 4, 1200) for p in OVAL["punkte"]])
        ground = Ground(ground_payload(j))
        for p in self.drawn(j):
            if p.normal[2] < -2048 and p.colors[0] != (255,) * 3:
                for x, y, z in p.vertices:
                    near = [g[0] for g in ground.column(x, y) if g[1]]
                    if near and min(near) - z < 400:                        # not the top of a wall
                        self.assertLessEqual(abs(min(near) - z), 2)

    def test_start_line_is_cut_into_the_road(self):
        """The game paints by depth: a line on top of the floor vanishes under it, depending on the direction."""
        back = [dict(p) for p in reversed(OVAL["punkte"])]
        for points in OVAL["punkte"], back, back[3:] + back[:3]:
            j = dict(OVAL, punkte=points)
            r = road.read(j)
            level = [[v[:2] for v in p.vertices] for p in self.drawn(j) if p.normal == (0, 0, -4096)
                     and p.vertices[0][2] == OVAL["punkte"][0]["z"] and p.colors[0] != (255,) * 3]
            white = [p for p in self.drawn(j) if p.colors[0] == (255,) * 3]
            self.assertEqual({v[2] for p in white for v in p.vertices}, {OVAL["punkte"][0]["z"]})
            for s, line in (-20, False), (20, True), (100, True), (140, False):
                (x, y, _), (u, v) = r.at(s), r.way(s)
                for beside in range(-384, 390, 31):          # never on the seam of two tiles
                    at = x + v * beside / 4096, y - u * beside / 4096
                    found = [any(test_course.line._in_ring(ring[:2] + ring[:1:-1], at) for ring in rings)
                             for rings in ([[v[:2] for v in p.vertices] for p in white], level)]
                    self.assertEqual(found, [line, not line], (s, beside))

    def test_road_around_obstacles(self):
        """None below them, where nobody sees it: the game would paint it over their sides. Around them small pieces
        that lie a little over each other."""
        x0, x1, y0, y1 = 9000, 9300, 19300, 19500
        slot = {"holz": images.Slot("holz", 64, 64, 0, 0, 0, 0)}

        def inside(quad, p):
            return any(blocks._inside_or_on(p, *t) or blocks._inside_or_on(p, *t[::-1]) for t in (quad[:3], quad[1:])
                       if len(set(t)) == 3)
        for look, ring in itertools.product((["farbe:102030"], ["bild:holz"]), (
                [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], [(x0, y0), (x1, y0), (x1, y0 + 80), (x0 + 80, y0 + 80), (x0 + 80, y1), (x0, y1)])):
            j = dict(OVAL, aussehen=dict(OVAL["aussehen"], boden=look))
            level = [[v[:2] for v in p.vertices] for p in self.drawn(j, slot, ((ring, set(range(99))),)) if p.normal == (0, 0, -4096)]
            near = [q for q in level if min(x for x, _ in q) < x1 + 100 and max(x for x, _ in q) > x0 - 100
                    and min(y for _, y in q) < y1 + 100 and max(y for _, y in q) > y0 - 100]
            self.assertLessEqual(max(max(p) - min(p) for q in near for p in zip(*q)), base.NEAR + 2 * base.LIP + 2)
            for x in range(x0 - 95, x1 + 100, 10):
                for y in range(y0 - 95, y1 + 100, 10):
                    hidden = test_course.line._in_ring(ring, (x, y))
                    self.assertEqual(any(inside(q, (x, y)) for q in near), not hidden, (x, y))

    def test_road_beside_a_hole_overlaps(self):
        """The parts around a hole lie a little over each other: with edges that only meet, slits show."""
        ring = [(0, 0), (400, 0), (400, 400), (0, 400)]
        hole = base._hole([(100, 100), (300, 100), (300, 300), (100, 300)])
        parts = base._outside(ring, hole[0])
        self.assertEqual(len(parts), 4)
        side = 200 - 2 * base.TUCK                                 # of the hole
        area = sum(abs(blocks._area2([p[:2] for p in part])) / 2 for part in parts)
        self.assertAlmostEqual(area, 400 ** 2 - side ** 2 + 4 * base.LIP * (400 - side) / 2, delta=1)
        for x, y in ((200, 200), (100 + base.TUCK + 1, 200), (200, 300 - base.TUCK - 1)):
            self.assertFalse(any(test_course.line._in_ring([p[:2] for p in part], (x, y)) for part in parts), (x, y))

    def test_texture_and_picture(self):
        slot = images.Slot("a", 64, 32, page=0x19, clut=0x4036, u0=8, v0=32)
        polys = self.drawn(dict(OVAL, aussehen={"boden": ["bild:a"], "wand": ["0015_7fc0", "0016_7fc0"]}), {"a": slot}, tile=base.COARSE)
        own = [p for p in polys if p.clut == 0x4036]
        self.assertEqual(len(own), 4 * len(OVAL["punkte"]))
        self.assertEqual(images.vram.rect_for([p.uv for p in own]), (8, 32, 64, 32))
        self.assertEqual({p.tpage for p in polys if p.textured} - {own[0].tpage}, {0x15, 0x16})
        r = road.read(OVAL)                                                 # left and far is the picture's upper left
        corner = {(p.vertices[k], p.uv[k]) for p in own for k in range(4)}
        self.assertIn((r.floor_left[1], (8, 32)), corner)
        self.assertIn((r.floor_right[0], (71, 63)), corner)

    def test_templates_stay_for_obstacles_and_decor(self):
        old = gt.read(stock()).geometry(0)
        new = track(dict(OVAL, aussehen={"boden": ["0015_7fc0"], "wand": ["0015_7fc0"]})).geometry(0)
        self.assertEqual(set(decor.texture_templates(new)), set(decor.texture_templates(old)))
        self.assertEqual(set(visual.wall_styles(new)), set(visual.wall_styles(old)))
        self.assertIsNotNone(visual.color_template(new))
        self.assertEqual(images.poly_template(new).kind, 12)
        self.assertEqual({p.kind for p in new.polys()} & {0, 4}, {0, 4})
        self.assertEqual(base._rect(new, "0016_7fc0"), base._rect(old, "0016_7fc0"))


if __name__ == "__main__":
    unittest.main()
