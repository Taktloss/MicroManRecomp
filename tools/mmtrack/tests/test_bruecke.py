"""A crossing becomes a bridge, and the way above changes places with the one below."""
import copy
import math
import os
import random
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

import synth  # noqa: E402
from mmtrack import bruecke, curve, project, road  # noqa: E402
from test_project import anchors, doubled, through_json, track  # noqa: E402


def middle(p, state):
    return curve.sample_line([a[:4] for a in p._draw(state).anchors], True)


def steepest(strasse):
    ps = strasse["punkte"]
    return max(math.degrees(math.atan2(abs(b["z"] - a["z"]), math.dist((a["x"], a["y"]), (b["x"], b["y"]))))
               for a, b in zip(ps, ps[1:] + ps[:1]))


def small_loop():
    """Comes back over itself after a bend that is much too short for a ramp."""
    return [(3000, 12000), (7000, 12000), (10500, 12000), (11200, 11300), (10500, 10600), (10000, 11200), (10000, 14000),
            (10000, 18000), (6500, 21000), (3000, 18000)]


class BridgeTest(unittest.TestCase):
    def opened(self, strasse, **more):
        p = project.Project(track(strasse, **more), None)
        return p, through_json(p.state())

    def of(self, places, width=.8):
        """A project whose state has points at places."""
        p, state = self.opened(road.oval())
        state["stuetzen"] = anchors(places, width)
        return p, state

    def road(self, p, state):
        d = p._draw(state)
        return d.road, [x.text for x in d.problems], d.strasse

    def heights(self, r, c):
        """Height of the way through the piece above and of the one below in the middle of the crossing."""
        return [max(-r.points[i][2] for i in side) for side in (c.upper, c.lower)]

    def direction(self, r, pieces):
        i = pieces[len(pieces) // 2]
        a, b = r.points[i], r.points[(i + 1) % len(r.points)]
        return (b[0] - a[0], b[1] - a[1])

    def same_way(self, u, v):
        return (u[0] * v[0] + u[1] * v[1]) / math.hypot(*u) / math.hypot(*v) > .97

    def test_flat_eight(self):
        p, state = self.opened(synth.eight(lift=0))
        kept, before = copy.deepcopy(state), [a[:4] for a in p._draw(state).anchors]
        old = self.road(p, state)[0]
        new = bruecke.build(p, state, 0)
        self.assertEqual(state, kept)
        r, problems, strasse = self.road(p, through_json(new))
        self.assertEqual(problems, [])
        self.assertEqual(len(r.crossings), 1)
        self.assertTrue(795 <= r.crossings[0].room <= 805, r.crossings[0].room)
        self.assertLessEqual(steepest(strasse), 15.5)
        self.assertTrue(self.same_way(self.direction(old, old.crossings[0].upper), self.direction(r, r.crossings[0].upper)))
        fine = [q[:2] for a, b in zip(before, before[1:] + before[:1]) for q in curve._piece(a, b, 400)[1:]]
        for co, _ in middle(p, new):
            self.assertLess(min(self.off(co, *step) for step in zip(fine, fine[1:] + fine[:1])), .002)

    def off(self, p, a, b):
        """How far a place is from a straight stretch, in x/y."""
        d = b[0] - a[0], b[1] - a[1]
        t = max(0, min(1, ((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1]) / (d[0] ** 2 + d[1] ** 2)))
        return math.hypot(a[0] + d[0] * t - p[0], a[1] + d[1] * t - p[1])

    def test_only_few_new_points(self):
        p, state = self.opened(synth.eight(lift=0))
        new = bruecke.build(p, state, 0)
        self.assertLessEqual(len(new["stuetzen"]), len(state["stuetzen"]) + 4)

    def test_the_rest_stays(self):
        """Far from the ramps no point changes, and what was automatic there stays so."""
        p, state = self.of([(6000, 8000), (16000, 14000), (26000, 20000), (30000, 14000), (26000, 8000), (16000, 14100),
                            (6000, 20000), (3000, 17000), (1500, 14000), (3000, 11000)], 1.0)
        new = bruecke.build(p, state, 0)
        self.assertIn([1.5, -14, 4], [e["ort"] for e in new["stuetzen"]])
        self.assertEqual({tuple(e["art"]) for e in new["stuetzen"] if e["ort"][:2] == [1.5, -14]}, {("AUTO", "AUTO")})

    def test_the_higher_one_stays_above(self):
        j = synth.eight(lift=300, size=7000)
        for turned in False, True:
            if turned:                          # the other way is the higher one
                for q in j["punkte"]:
                    q["z"] = -4194 - (300 + 4194 + q["z"])
            p, state = self.opened(j)
            old = self.road(p, state)[0]
            r, problems, strasse = self.road(p, bruecke.build(p, state, 0))
            self.assertEqual(problems, [])
            self.assertTrue(795 <= r.crossings[0].room <= 805, r.crossings[0].room)
            self.assertLessEqual(steepest(strasse), 15.5)
            self.assertTrue(self.same_way(*(self.direction(x, x.crossings[0].upper) for x in (old, r))))

    def test_swap(self):
        for lift in 800, 1000, 0:
            p, state = self.opened(synth.eight(lift=lift, size=7000))
            old = self.road(p, state)[0]
            once = bruecke.build(p, state, 0, swap=True)
            r, problems, strasse = self.road(p, once)
            self.assertEqual(problems, [])
            self.assertTrue(795 <= r.crossings[0].room <= 805, r.crossings[0].room)
            self.assertLessEqual(steepest(strasse), 15.5)
            self.assertTrue(self.same_way(self.direction(old, old.crossings[0].upper),
                                          self.direction(r, r.crossings[0].lower)))
            twice = self.road(p, bruecke.build(p, once, 0, swap=True))[0]
            self.assertLessEqual(max(-q[2] for q in twice.points), max(max(-q[2] for q in r.points), 4194 + lift) + 20)
            self.assertTrue(self.same_way(*(self.direction(x, x.crossings[0].upper) for x in (old, twice))))

    def test_swapping_often_adds_no_points(self):
        p, state = self.opened(synth.eight(lift=0, size=7000))
        state = bruecke.build(p, state, 0)
        for _ in range(2):
            state = bruecke.build(p, state, 0, swap=True)
        many = len(state["stuetzen"])
        for _ in range(4):
            state = bruecke.build(p, state, 0, swap=True)
        self.assertLessEqual(len(state["stuetzen"]), many + 1)

    def test_obstacles_stay_on_their_road(self):
        p, state = self.opened(synth.eight(lift=800, size=7000))
        x, y = p._draw(state).road.crossings[0].place
        box = {"drehung": 0, "laenge": 100, "breite": 100, "form": None, "hoehe": 200, "stil": None, "eintrag": None}
        far = state["stuetzen"][0]["ort"][:2]
        state["hindernisse"] = [dict(box, mitte=[x / 1000, -y / 1000], unten=u) for u in (True, False)] + [
            dict(box, mitte=far, unten=False)]
        self.assertEqual([h["unten"] for h in bruecke.build(p, state, 0, swap=True)["hindernisse"]], [False, True, False])
        self.assertEqual([h["unten"] for h in bruecke.build(p, state, 0)["hindernisse"]], [True, False, False])

    def test_too_short(self):
        p, state = self.of(small_loop(), .5)
        self.assertEqual(len(self.road(p, state)[0].crossings), 1)
        kept = copy.deepcopy(state)
        for swap in False, True:
            with self.assertRaises(bruecke.BridgeError) as e:
                bruecke.build(p, state, 0, swap)
            self.assertRegex(e.exception.messages[0], r"^Für die Rampen fehlen [1-9]\d* Länge\. Die Straße")
        self.assertEqual(state, kept)

    def test_too_high(self):
        j = synth.eight(lift=0)
        for q in j["punkte"]:
            q["z"] = -19500
        p, state = self.opened(j)
        with self.assertRaises(bruecke.BridgeError) as e:
            bruecke.build(p, state, 0)
        self.assertEqual(e.exception.messages, [bruecke.HIGH])

    def test_two_crossings_close_together(self):
        """A road that leads twice over the same other one, 2000 apart: the bridge at one must not spoil the other."""
        places = [(2500, 20000), (8000, 20000), (15000, 20000), (17000, 20000), (24000, 20000), (28500, 17000),
                  (29000, 10000), (23000, 6000), (17000, 10000), (17000, 20100), (17000, 27000), (16000, 29000),
                  (15000, 27000), (15000, 19900), (15000, 10000), (9000, 6000), (3000, 10000), (1000, 16000)]
        p, state = self.of(places, .5)
        self.assertEqual(len(self.road(p, state)[0].crossings), 2)
        results = []
        for first in 0, 1:
            for swap in False, True:
                now = state
                for number in (first, 1 - first, first):
                    good = {c.place for c in self.road(p, now)[0].crossings if c.room >= road.ROOM}
                    try:
                        now = bruecke.build(p, now, number, swap)
                    except bruecke.BridgeError as e:
                        results.append(e.messages[0])
                        continue
                    results.append("ok")
                    rooms = [c.room for c in self.road(p, now)[0].crossings]
                    self.assertGreaterEqual(rooms[number], road.ROOM)
                    self.assertGreaterEqual(sum(v >= road.ROOM for v in rooms), len(good))
        self.assertIn("ok", results)

    def test_a_finished_bridge_beside_it_stays(self):
        """Two roads side by side under one, no point on the crossings: a bridge stands at one of them already."""
        places = [(2500, 20000), (11050, 20000), (22500, 20000), (28500, 17000), (29000, 10000), (23000, 6000),
                  (18300, 10000), (17100, 15300), (17100, 25300), (18600, 28500), (16050, 30500), (13500, 28500),
                  (15000, 25450), (15000, 15450), (13800, 10000), (9000, 6000), (3000, 10000), (1000, 16000)]
        for width in .9, 1:
            for lifted in (6, 7, 8, 9), (11, 12, 13, 14):
                p, state = self.of(places, width)
                for i in lifted:
                    state["stuetzen"][i]["ort"][2] += .8
                before = self.road(p, state)[0].crossings
                flat, = [k for k, c in enumerate(before) if c.room < road.ROOM]
                with self.subTest(width=width, lifted=lifted):
                    try:
                        new = bruecke.build(p, state, flat)
                    except bruecke.BridgeError as e:
                        self.assertEqual(e.messages, [bruecke.OTHER])
                        continue
                    self.assertGreaterEqual(min(c.room for c in self.road(p, new)[0].crossings), road.ROOM)

    def test_no_such_crossing(self):
        for strasse, numbers in (synth.eight(lift=0), (-1, 1, 5)), (road.oval(), (0,)):
            p, state = self.opened(strasse)
            for number in numbers:
                with self.assertRaises(bruecke.BridgeError):
                    bruecke.build(p, state, number)

    def test_random_roads(self):
        rng, built = random.Random(22), 0
        for case in range(20):
            j = synth.chain(rng, rng.randint(1, 3))
            share = rng.choice((0, 0, .3, .6, 1))
            for q in j["punkte"]:
                q["z"] = round(-4200 + (q["z"] + 4200) * share)
            p, state = self.opened(j)
            r, before, _ = self.road(p, state)
            number, swap = rng.randrange(len(r.crossings)), rng.random() < .4
            with self.subTest(case=case, number=number, swap=swap):
                try:
                    new = bruecke.build(p, state, number, swap)
                except bruecke.BridgeError:
                    continue
                built += 1
                after, problems, strasse = self.road(p, new)
                spot = r.crossings[number].place
                near = min(after.crossings, key=lambda c: math.dist(c.place, spot))
                self.assertGreaterEqual(near.room, road.ROOM)
                for old in r.crossings:
                    there = min(after.crossings, key=lambda c: math.dist(c.place, old.place))
                    self.assertGreaterEqual(there.room, min(old.room, road.ROOM))
                self.assertLessEqual(len(problems), max(0, len(before) - (r.crossings[number].room < road.ROOM)))
                self.assertLessEqual(steepest(strasse), max(15.6, steepest(j) + .5))
        self.assertGreaterEqual(built, 10)

    def test_time(self):
        j = synth.eight(lift=0, size=14500)
        while len(j["punkte"]) < 350:
            j = doubled(j)
        p, state = self.opened(j)
        for swap in False, True:
            best = 9
            for _ in range(3):
                p._drawn = None
                begin = time.perf_counter()
                bruecke.build(p, state, 0, swap)
                best = min(best, time.perf_counter() - begin)
            self.assertLess(best, .3, len(p._draw(state).places))


if __name__ == "__main__":
    unittest.main()
