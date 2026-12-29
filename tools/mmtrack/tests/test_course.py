import math
import os
import random
import struct
import sys
import unittest
from fractions import Fraction
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

import synth  # noqa: E402
from mmtrack import cells, course, derive, gt, line, respawn, road, start  # noqa: E402
from mmtrack.sections import CLEAR, STEP_WARN  # noqa: E402
from test_road import loop, strasse  # noqa: E402

STOCK = respawn.ENTRY.pack(1, 2, -3, 4096, 0, 0, 3 << 24, 819, 0xCDCD) * 11
KINDS = 0x1001, 0x9001, 0x1003
PARTS = b"".join(struct.pack("<3hH8x", 100 * i, 0, -5, KINDS[i % 3]) for i in range(14))


def hills(x, y):
    return -8000 + (abs(x - 12000) + abs(y - 22000)) // 3


ROADS = {
    "oval": road.oval(),
    "backwards": dict(road.oval(), punkte=road.oval()["punkte"][::-1]),
    "short": strasse(loop([(5000, 5000), (8000, 5000), (8000, 8000), (5000, 8000)], 750)),
    "long": strasse(loop([(500, 32000), (500, 1000), (4000, 1000), (4000, 18500), (8000, 18500), (8000, 1000),
                          (12000, 1000), (12000, 6000), (32000, 6000), (32000, 32000)], 1000)),
    "narrow": strasse([(x, y, z, 700 if abs(y - 24600) < 9 else 400) for x, y, z, _ in
                       (p.values() for p in road.oval()["punkte"])]),
    "hills": strasse([(x, y, hills(x, y), 900) for x, y, _, _ in (p.values() for p in road.oval()["punkte"])]),
}


class StoreyTest(unittest.TestCase):
    """The road leads over itself: nothing is put where the bridge hides it."""
    def setUp(self):
        from test_base import StoreyTest as storeys                             # which imports this file
        self.cases = storeys.CASES

    def test_respawns(self):
        for name, j in self.cases.items():
            r = road.read(j)
            found = entries(r)
            self.assertGreater(len(found), r.length / 4000, name)
            for e in found:
                s = (Fraction(cells.along(r, e.x, e.y, e.z)) * road.UNIT - r._start) / road.UNIT
                # only in the middle of a long tunnel, where there is no other place
                self.assertFalse(r.hidden(s) and not all(r.hidden(s + d) for d in (-500, 500)), (name, e))
                ground = r.height(e.x, e.y, e.z)
                self.assertTrue(e.z - STEP_WARN <= ground < e.z + CLEAR, (name, ground, e))

    def test_items(self):
        for name, j in self.cases.items():
            r = road.read(j)
            got = course.default_items(r, PARTS)
            self.assertEqual(len(got), course.ITEMS)
            for e in got:
                s = (Fraction(cells.along(r, e["x"], e["y"], e["z"])) * road.UNIT - r._start) / road.UNIT
                self.assertFalse(r.hidden(s), (name, e))
                self.assertLessEqual(abs(r.height(e["x"], e["y"], e["z"]) - e["z"]), 1, name)
        self.assertTrue(any(road.read(j).hidden(1500 + (road.read(j).length - 3000) * i / (course.ITEMS - 1))
                            for j in self.cases.values() for i in range(course.ITEMS)))


def off(r, p):
    """Distance in x/y of p from the middle line."""
    n = len(r.points)
    return math.sqrt(min(line._segment_d2(p, r.points[i], r.points[(i + 1) % n]) for i in range(n)))


def on_road(r, p, margin=0):
    """True when p lies on the road, margin from its edges."""
    n = len(r.points)
    return any(line._in_ring([v[:2] for v in ring], p) or p in [v[:2] for v in ring] or
               min(line._segment_d2(p, a, b) for a, b in zip(ring, ring[1:] + ring[:1])) < 1e-6
               for _, ring in r.floors()) and \
        min(line._segment_d2(p, e[i], e[(i + 1) % n]) for e in (r.left, r.right) for i in range(n)) >= margin ** 2


def entries(r):
    raw, count = course.respawns(r, STOCK)
    assert len(raw) == 20 * count
    return [respawn._Entry(*v) for v in respawn.ENTRY.iter_unpack(raw)]


def flown(raw):
    """[(eye, goal)] on the way as the game reckons it (0x8001AC6C): the cube at +0x10, the square at +0x18."""
    size, keys, _ = struct.unpack_from("<Ihh", raw)
    assert size == len(raw) == 8 + 0x44 * keys
    out = []
    for i in range(keys):
        v = struct.unpack_from("<34h", raw, 8 + 0x44 * i)
        for t in [k / 32 for k in range(32)] if i < keys - 1 else [0]:
            out.append([tuple(v[b + d] + v[b + 4 + d] * t + v[b + 8 + d] * t ** 3 + v[b + 12 + d] * t * t
                              for d in range(3)) for b in (0, 16)])
    return out


class Every(unittest.TestCase):
    """What holds for every road."""

    def check_line(self, r):
        nodes = course.line(r)
        self.assertTrue(14 <= len(nodes) <= 120, len(nodes))
        self.assertEqual((nodes[0].x, nodes[0].y, nodes[0].z), r.at(185))
        self.assertEqual(line.walk(nodes), list(range(len(nodes))))
        p = [(n.x, n.y, n.z) for n in nodes]
        for a, b in zip(p, p[1:] + p[:1]):
            self.assertLessEqual(off(r, a), 2)
            self.assertGreaterEqual(math.dist(a, b), 500)
            for k in range(1, 8):
                self.assertTrue(on_road(r, tuple(u + (v - u) * k / 8 for u, v in zip(a[:2], b[:2])), 30))
        self.assertEqual([n.distance for n in nodes], derive.racing_distances(nodes))
        self.assertAlmostEqual(nodes[0].distance, float(r.length), delta=.1 * float(r.length))
        return nodes

    def check_respawns(self, r, nodes):
        es = entries(r)
        lap = nodes[0].distance
        self.assertTrue(5 <= len(es) <= 255)
        self.assertEqual((es[0].x, es[0].y), r.at(0)[:2])
        self.assertEqual((es[0].word, es[0].fill), (3 << 24, 0xCDCD))
        self.assertEqual((es[-1].x, es[-1].y), r.at(-1560)[:2])
        self.assertAlmostEqual(es[-1].distance, lap - 1745, delta=60)
        ds = [e.distance for e in es]
        self.assertEqual(ds, sorted(set(ds)))
        self.assertLess(ds[-1], lap)
        self.assertLess(max(b - a for a, b in zip(ds[:-1], ds[1:-1] + [lap])), 4500)
        track = respawn._Line(nodes)
        for i, e in enumerate(es):
            self.assertLessEqual(off(r, (e.x, e.y)), 2)
            self.assertAlmostEqual(math.sqrt(e.dx ** 2 + e.dy ** 2), 4096, delta=2)
            if i:
                self.assertLess(min(abs(at - e.distance) for d, at, _, _ in track.near((e.x, e.y, e.z))), 120)
            slots = dict(respawn.FORMATIONS)[e.word >> 24] if i in (0, len(es) - 1) else respawn.PAIR
            for ahead in {0, e.reach // 100 * 50, e.reach}:
                for beside, back in slots:
                    x, y, _ = e.ahead(ahead + back)
                    p = round(x + beside * e.dy / 4096), round(y - beside * e.dx / 4096)
                    if i < len(es) - 1:
                        self.assertTrue(on_road(r, p, 38), (i, p))

    def check_flight(self, r):
        raw = course.flight(r)
        way = flown(raw)
        self.assertTrue(6 <= struct.unpack_from("<Ihh", raw)[1] <= 12)
        self.assertEqual(way[0], way[-1])
        self.assertEqual(way[0][1], r.at(0))
        for eye, _ in way:
            near = [p[2] for p in r.points if math.dist(p[:2], eye[:2]) < 2500]
            self.assertLess(eye[2], min(near, default=0) - r.wall_height - 500)
        for a, b in zip(way, way[1:]):
            for p, q in zip(a, b):
                self.assertLess(math.dist(p, q), 2500)
        return way

    def check_items(self, r):
        raw, count = course.items(r, {}, PARTS)
        self.assertEqual((count, len(raw)), (10, 160))
        for x, y, z, kind, rest in struct.iter_unpack("<3hH8s", raw):
            self.assertTrue(on_road(r, (x, y), 60))
            self.assertIn(kind, KINDS)
            self.assertEqual(rest, bytes(8))

    def check(self, r):
        self.check_respawns(r, self.check_line(r))
        self.check_flight(r)
        self.check_items(r)

    def test_roads(self):
        for name, j in ROADS.items():
            with self.subTest(name):
                self.check(road.read(j))

    def test_lengths(self):
        self.assertEqual(road.read(ROADS["short"]).length, 12000)
        self.assertEqual(road.read(ROADS["long"]).length, 160000)

    def test_random(self):
        rnd, good = random.Random(5), 0
        base = [tuple(p.values()) for p in road.oval()["punkte"]]
        for _ in range(15):
            far = rnd.choice((20, 100, 250))
            try:
                r = road.read(strasse([(x + rnd.randint(-far, far), y + rnd.randint(-far, far),
                                        z + rnd.randint(-far, far), rnd.randint(700, 1200)) for x, y, z, _ in base]))
            except road.RoadError:
                continue
            good += 1
            self.check(r)
        self.assertGreater(good, 5)


class Line(unittest.TestCase):
    def test_spacing(self):
        """About 1000 on the straight, closer in a bend."""
        r = road.read(ROADS["short"])
        nodes = course.line(road.read(road.oval()))
        gaps = [math.dist((a.x, a.y), (b.x, b.y)) for a, b in zip(nodes, nodes[1:])]
        self.assertAlmostEqual(sum(gaps) / len(gaps), 1000, delta=150)
        self.assertLessEqual(max(gaps), 1300)
        self.assertLessEqual(len(course.line(r)), 24)

    def test_the_existing_line_code_takes_it(self):
        nodes = course.line(road.read(road.oval()))
        j = line.to_json(nodes)
        self.assertIsNone(line.nodes(j, nodes))
        j[3]["x"] += 10
        moved, ids = line.nodes(j, nodes)
        self.assertEqual(ids, list(range(len(nodes))))
        self.assertAlmostEqual(moved[0].distance, nodes[0].distance, delta=10)
        self.assertEqual({(n.a, n.b, n.w1, n.w2) for n in nodes}, {(1, -1, 4096, 4096)})


class Bows(unittest.TestCase):
    """The line of figures that fly leads round obstacles in wide bows."""
    ROAD = road.read(dict(road.oval(), wand={"hoehe": 500, "links": False, "rechts": False}))

    def square(self, s, beside=0, half=130):
        (x, y, _), (u, v) = self.ROAD.at(s), (c / 4096 for c in self.ROAD.way(s))
        x, y = round(x - v * beside), round(y + u * beside)
        return (x - half, y - half), (x + half, y - half), (x + half, y + half), (x - half, y + half)

    def nearest(self, nodes, ring):
        return min(math.sqrt(course._segment_d2(p, (a.x, a.y), (b.x, b.y)))
                   for a, b in zip(nodes, nodes[1:] + nodes[:1]) for p in ring)

    def test_past_every_obstacle_without_a_sharp_corner(self):
        def turns(nodes):
            ways = [math.atan2(b.y - a.y, b.x - a.x) for a, b in zip(nodes, nodes[1:] + nodes[:1])]
            return max(abs((b - a + math.pi) % (2 * math.pi) - math.pi) for a, b in zip(ways, ways[1:] + ways[:1]))
        plain = course.line(self.ROAD)
        length = int(self.ROAD.length)
        for places in ([(3000, 0)], [(3000, 100), (6500, -100)], [(0, 0)], [(length - 60, 50)], [(4000, -150), (4100, -500)]):
            past = [self.square(*p) for p in places]
            nodes = course.line(self.ROAD, past)
            for ring in past:
                self.assertGreaterEqual(self.nearest(nodes, ring), course.IN_AIR.clear - course.HOLDS - 30, places)
            self.assertLess(turns(nodes), turns(plain) + math.radians(15), places)

    def test_the_rest_of_the_line_stays(self):
        plain = course.line(self.ROAD)
        self.assertEqual(course.line(self.ROAD, [self.square(3000, 5000)]), plain)       # far beside the road
        past = [self.square(3000)]
        _, near = course._bows(self.ROAD, *self.spots(), past, course.IN_AIR)
        self.assertTrue(0 < sum(near) * course.STEP < 2 * course.SWING + 800)

    def spots(self):
        n = round(self.ROAD.length / course.STEP)
        along = [course.BEHIND + self.ROAD.length * k / n for k in range(n + 1)]
        return along, [self.ROAD.at(s) for s in along]

    def test_no_room(self):
        with self.assertRaises(road.RoadError) as e:
            course.line(self.ROAD, [self.square(3000, 0, 900)])
        self.assertIn("beim Fliegen kein Platz", str(e.exception))


class Respawns(unittest.TestCase):
    def test_start_check_has_nothing_to_say(self):
        payload = gt.read(synth.make_gt()).chunk(0, 0).payload
        for name, angle in (("oval", 0), ("backwards", 180)):
            r = road.read(ROADS[name])
            e = entries(r)[0]
            self.assertEqual((e.dx, e.dy, e.z), (4096 if angle == 0 else -4096, 0, -4194))
            s = {"x": e.x, "y": e.y, "z": e.z, "angle": angle}
            self.assertEqual(start.check(s, s, payload, [], line.to_json(course.line(r))), ([], []))

    def test_straight_on(self):
        """A place on the straight lets figures go further than one in the bend."""
        es = entries(road.read(road.oval()))
        self.assertEqual(len(es), 12)
        self.assertEqual(max(e.reach for e in es[:-1]), 1200)
        self.assertLess(min(e.reach for e in es[:-1]), 800)
        self.assertEqual({e.word >> 24 for e in es}, {3})

    def test_narrow_road_has_the_narrow_formation(self):
        self.assertIn(1, {e.word >> 24 for e in entries(road.read(ROADS["narrow"]))})

    def test_heights(self):
        """Nobody is put more than a step below the floor or far above it."""
        r = road.read(ROADS["hills"])
        floor = course._Floor(r)
        for i, e in enumerate(entries(r)[:-1]):
            s = min(range(0, int(r.length), 20), key=lambda s: math.dist(r.at(s)[:2], (e.x, e.y)))
            for ahead in (0, e.reach):
                x, y, _ = e.ahead(ahead)
                z = floor.under(s, round(x), round(y))
                self.assertTrue(e.z - STEP_WARN <= z < e.z + CLEAR, (i, ahead, z, e.z))

    def test_no_room_at_the_start(self):
        """A start in a bend so tight that the last row stands beside the road."""
        ring = [(round(6000 + 2200 * math.cos(a)), round(6000 + 2200 * math.sin(a)), -4000, 700)
                for a in (math.tau * k / 24 for k in range(24))]
        r = road.read(strasse(ring))
        entries(r)
        r.right = [(round(x + (6000 - x) * -.09), round(y + (6000 - y) * -.09), z) for x, y, z in r.right]
        r.left = [(round(x + (6000 - x) * .09), round(y + (6000 - y) * .09), z) for x, y, z in r.left]
        with self.assertRaises(road.RoadError) as e:
            course.respawns(r, STOCK)
        self.assertRegex(e.exception.messages[0], r"^Punkt \d+ bei \(\d+, \d+\): .*Startplätze.*breiter")


class Flight(unittest.TestCase):
    def low(self, r):
        """Least height of the camera over the walls near it."""
        return min(p[2] - r.wall_height - eye[2] for eye, _ in flown(course.flight(r)) for p in r.points
                   if math.dist(p[:2], eye[:2]) < 2500)

    def test_legs_too_long_for_16_bits(self):
        r = road.read(ROADS["long"])
        whole = flown(course.flight(r))
        with mock.patch.object(course, "KEYS", (6, 6)):
            way = flown(course.flight(r))
            self.assertGreater(self.low(r), 900)
        self.assertEqual((way[0], way[-1]), (whole[0], whole[-1]))

    def test_camera_too_low_between_the_key_points(self):
        r = road.read(ROADS["hills"])
        with mock.patch.object(course, "ABOVE", 1010):
            self.assertGreater(self.low(r), 900)


class Items(unittest.TestCase):
    def setUp(self):
        self.road = road.read(road.oval())

    def messages(self, teile, stock=PARTS):
        with self.assertRaises(road.RoadError) as e:
            course.items(self.road, {"teile": teile}, stock)
        return e.exception.messages

    def test_defaults_are_what_the_build_takes(self):
        teile = course.default_items(self.road, PARTS)
        self.assertEqual(set(teile[0]), {"x", "y", "z", "art"})
        self.assertEqual(course.items(self.road, {"teile": teile}, PARTS), course.items(self.road, {}, PARTS))

    def test_none(self):
        self.assertIsNone(course.items(self.road, {"teile": []}, PARTS))
        self.assertIsNone(course.items(self.road, {}, b""))
        self.assertEqual(course.default_items(self.road, b""), [])

    def test_own(self):
        raw, count = course.items(self.road, {"teile": [{"x": 1, "y": 2, "z": -3, "art": 0x9001}]}, PARTS)
        self.assertEqual((raw, count), (struct.pack("<3hH8x", 1, 2, -3, 0x9001), 1))

    def test_messages(self):
        good = {"x": 1, "y": 2, "z": -3, "art": 0x1001}
        self.assertIn("teile muss eine Liste", self.messages({})[0])
        self.assertIn("teile muss eine Liste", self.messages(None)[0])
        got = self.messages([good, dict(good, x=1.5), dict(good, z=40000), 7, dict(good, art=5),
                             dict(good, art=True)])
        self.assertEqual([m.split(":")[0] for m in got], ["Sammelteil %d" % k for k in (2, 3, 4, 5, 6)])
        self.assertIn("4097, 4099, 36865", got[3])
        self.assertIn("30", self.messages([good] * 31)[0])
        self.assertIn("keine Sammelteile", self.messages([good], b"")[0])


class Same(unittest.TestCase):
    def test_same_bytes(self):
        """The numbers are fixed here: another computer has to come to the same ones."""
        import hashlib
        h = hashlib.sha256()
        for name in ("oval", "hills", "short"):
            r = road.read(ROADS[name])
            h.update(repr([vars(n) for n in course.line(r)]).encode())
            h.update(course.respawns(r, STOCK)[0] + course.flight(r) + course.items(r, {}, PARTS)[0])
        self.assertEqual(h.hexdigest(), "09f6e081fbaa0e99d08fc002ba61293384997801c8ae75d471fbfdf0d977b5f5")

    def test_no_functions_that_differ(self):
        with open(course.__file__, encoding="utf-8") as fh:
            self.assertNotRegex(fh.read(), r"\b(sin|cos|tan|atan2?|hypot|dist)\(")


if __name__ == "__main__":
    unittest.main()
