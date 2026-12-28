"""Obstacles where the road leads over itself: they stand above or below ("ebene")."""
import copy
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

import synth  # noqa: E402
from mmtrack import base, blocks, course, gt, line, project, road, spatial, stand, trackdir  # noqa: E402
from test_newtrack import STOCK, FolderTest  # noqa: E402

EIGHT = synth.eight(width=1400, size=9000, angle=80)          # the start is not on the bridge
WAY = road.read(EIGHT)
CROSSING, = WAY.crossings
X, Y = map(round, CROSSING.place)
UPPER, LOWER = WAY.height(X, Y, -9000), WAY.height(X, Y, 0)


def box(x=X, y=Y, size=200, height=200, below=False, **more):
    h = size // 2
    return {"polygon": [[x - h, y - h], [x + h, y - h], [x + h, y + h], [x - h, y + h]], "height": height,
            **({"ebene": "unten"} if below else {}), **more}


def at(way, s, aside=0):
    (x, y, _), (u, v) = way.at(s), way.way(s)
    return round(x - v * aside / 4096), round(y + u * aside / 4096)


def around(x, y, far=600):
    """The rings of the road near a place: farther off its two ways hang together."""
    return [r for _, r in WAY.floors() if all(min(p[k] for p in r) <= v + far and max(p[k] for p in r) >= v - far
                                              for k, v in enumerate((x, y)))]


class StandTest(unittest.TestCase):
    def test_storeys(self):
        rings = around(X, Y)
        seen = [tuple(p) for p in box()["polygon"]]
        above, below = stand.storeys(seen, rings)
        self.assertEqual({WAY._ring_z(rings[i], X, Y) for i in above if WAY._in(rings[i], X, Y)}, {UPPER})
        self.assertFalse(set(above) & set(below))
        self.assertEqual((stand.storey(seen, rings, False), stand.storey(seen, rings, True)), (above, below))
        x, y = at(WAY, WAY.length / 4)
        seen, rings = [tuple(p) for p in box(x, y)["polygon"]], around(x, y)
        self.assertEqual(len(stand.storeys(seen, rings)), 1)
        self.assertEqual(stand.storey(seen, rings, True), stand.storey(seen, rings, False))
        self.assertIsNone(stand.storey([(0, 0), (100, 0), (100, 100)], rings, False))

    def test_pieces(self):
        """Every piece belongs to the storey that is nearer along the road."""
        for below, own, other in (False, CROSSING.upper, CROSSING.lower), (True, CROSSING.lower, CROSSING.upper):
            got = stand.pieces(WAY, [tuple(p) for p in box()["polygon"]], below)
            self.assertLessEqual(set(own), got)
            self.assertFalse(set(other) & got)
        flat = road.read(road.oval())
        self.assertEqual(stand.pieces(flat, [(0, 0), (100, 0), (100, 100)], True), frozenset(range(len(flat.points))))


class BuildTest(FolderTest):
    def eight(self, *entries, **more):
        return self.track(EIGHT, blocks=list(entries), **more)

    def read(self, *entries):
        j = trackdir.complete(orig := trackdir.original(STOCK, {"strasse": EIGHT}), self.eight(*entries), detour=False)
        return stand.read(orig, j)

    def test_it_stands_above_or_below(self):
        parts = base._parts(WAY)
        for below, z, pieces in (False, UPPER, CROSSING.upper), (True, LOWER, CROSSING.lower):
            s, = self.read(box(below=below))
            self.assertEqual((s.low, s.top), (z, z - 200))
            self.assertIn(s.section, [k for k, part in enumerate(parts, 1) if set(part) & set(pieces)])
        above, below = self.read(box(), box(below=True, height=454))
        self.assertGreater(below.reach, above.low)              # who drives above it is not held

    def test_height_below(self):
        self.build(self.eight(box(below=True, height=454)))
        self.assertIn(stand.ROOF % (1, 454), self.messages(self.eight(box(below=True, height=455))))
        self.build(self.eight(box(height=2000)))                # above there is room

    def test_half_under_the_edge(self):
        """Only the lower road carries it: there it stands without the field, and has to fit below the bridge."""
        u, v = WAY.way(0)
        for s in range(0, int(WAY.length), 50):
            if WAY._locate(s)[0] in CROSSING.lower and WAY.hidden(s) and not all(
                    WAY.height(*p, -9000) == WAY.height(*p, 0) for p in box(*at(WAY, s))["polygon"]):
                x, y = at(WAY, s)
                got = stand.storeys([tuple(p) for p in box(x, y)["polygon"]], around(x, y))
                if len(got) == 1:
                    break
        else:
            self.fail("no such place")
        one, = self.read(box(x, y))
        self.assertEqual(one.low, LOWER)
        self.assertIn("Hindernis 1: Unter der Brücke ist es zu hoch", self.messages(self.eight(box(x, y, height=700))))
        self.build(self.eight(box(x, y, height=400)))

    def way(self, *entries):
        j = trackdir.complete(trackdir.original(STOCK, {"strasse": EIGHT}), self.eight(*entries))
        return [(e["x"], e["y"], e["z"]) for e in j["racing_line"]]

    def test_line_goes_round_on_its_storey(self):
        plain = self.way()
        middle = (UPPER + LOWER) / 2

        def near(points, above):
            return [p for p in points if (p[2] < middle) == above and math.dist(p[:2], (X, Y)) < 2500]
        for entries, above, below in ([box()], True, False), ([box(below=True)], False, True), (
                [box(), box(below=True)], True, True):
            got = self.way(*entries)
            self.assertEqual(near(got, True) != near(plain, True), above, entries)
            self.assertEqual(near(got, False) != near(plain, False), below, entries)

    def test_hole_only_on_its_storey(self):
        parts = base._parts(WAY)

        def sections(*entries):
            t = gt.read(trackdir.original(STOCK, self.eight(*entries), {}))
            payload = t.chunk(0, 0).payload
            at_ = [s.offset for s in spatial.sections(payload)] + [len(payload)]
            return [len(payload[a:b]) for a, b in zip(at_, at_[1:])]
        plain = sections()
        for below, pieces in (False, CROSSING.upper), (True, CROSSING.lower):
            changed = {k for k, (a, b) in enumerate(zip(plain, sections(box(below=below)))) if a != b}
            self.assertTrue(changed)
            self.assertLessEqual(changed, {k for k, part in enumerate(parts, 1) if set(part) & set(pieces)})

    def test_items_only_beside_those_of_their_storey(self):
        stock = next(c.payload for c in gt.read(STOCK).entries[0] if c.type == 6) if any(
            c.type == 6 for c in gt.read(STOCK).entries[0]) else synth_items()
        plain = course.default_items(WAY, stock)
        e = min((e for e in plain if abs(e["z"] - UPPER) < 50), key=lambda e: math.dist((e["x"], e["y"]), (X, Y)))
        outline = [(e["x"] + a, e["y"] + b) for a, b in ((-100, -100), (100, -100), (100, 100), (-100, 100))]
        here = WAY._locate((spot(e) - WAY._start) / road.UNIT)[0]
        self.assertEqual(course.default_items(WAY, stock, [(outline, frozenset(range(len(WAY.points))) - {
            here - 1, here, here + 1})]), plain)
        self.assertNotEqual(course.default_items(WAY, stock, [(outline, frozenset({here}))]), plain)

    def test_a_wrong_value(self):
        for wrong in 3, "oben", None, ["unten"]:
            got = self.messages(self.eight(box(ebene=wrong)))
            self.assertIn('Hindernis 1: ebene kann nur "unten" sein', got)
        self.build(self.track(blocks=[box(12000, 24600, 100, ebene="unten")]))      # no bridge there: no harm


def synth_items():
    from test_course import PARTS
    return PARTS


def spot(e):
    from fractions import Fraction
    from mmtrack import cells
    return Fraction(cells.along(WAY, e["x"], e["y"], e["z"])) * road.UNIT


class ProjectTest(unittest.TestCase):
    def project(self, *entries):
        return project.Project({"format": 1, "track": "RATMAZE1", "disc_sha256": "x", "lists": [], "floors": [],
                                "textures": {}, "blocks": list(entries), "decor": [], "strasse": copy.deepcopy(EIGHT)}, None)

    def test_unchanged(self):
        for entry in box(below=True), box(), box(*at(WAY, WAY.length / 4), below=True):
            p = self.project(entry)
            state = p.state()
            self.assertEqual([h["unten"] for h in state["hindernisse"]], ["ebene" in entry])
            self.assertFalse(p.changed(state))
            self.assertEqual(p.result(state)[0]["blocks"], [entry])

    def test_change_the_storey(self):
        p = self.project(box())
        state = p.state()
        state["hindernisse"][0]["unten"] = True
        self.assertTrue(p.changed(state))
        self.assertEqual(p.result(state)[0]["blocks"], [box(below=True)])
        p = self.project(box(below=True))
        state = p.state()
        state["hindernisse"][0]["unten"] = False
        self.assertEqual(p.result(state)[0]["blocks"], [box()])

    def test_the_bridge_goes_elsewhere(self):
        """Then nothing is left to choose from: the field goes, and nobody has to hear of it."""
        p = self.project(box(below=True))
        state = p.state()
        x, y = at(WAY, WAY.length / 4)
        state["hindernisse"][0]["mitte"] = [x / 1000, -y / 1000]
        self.assertNotIn("ebene", p.result(state)[0]["blocks"][0])
        self.assertEqual([f for f in p.shape(state)["fehler"] if f.get("hindernisse")], [])

    def test_bad_state(self):
        p = self.project(box())
        state = p.state()
        state["hindernisse"][0]["unten"] = 1
        with self.assertRaises(project.ProjectError):
            p.shape(state)

    def test_heights_in_the_picture(self):
        for below, z in (False, UPPER), (True, LOWER):
            p = self.project(box(below=below))
            h, = p.shape(p.state())["hindernisse"]
            self.assertEqual((h["unten"], h["oben"], h["fehler"]), (-z / 1000, (200 - z) / 1000, False))
        p = self.project(box(), box(below=True), box(*at(WAY, WAY.length / 4)))
        self.assertEqual([(h["darunter"], h["ebenen"], h["hoechstens"]) for h in p.shape(p.state())["hindernisse"]],
                         [(False, 2, None), (True, 2, 454), (False, 1, None)])
        p = self.project(box(below=True, height=455))
        got = p.shape(p.state())
        self.assertIn(stand.ROOF % (1, 454), [f["text"] for f in got["fehler"]])


if __name__ == "__main__":
    unittest.main()
