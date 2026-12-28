import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.dirname(__file__))
from mmtrack import blocks, drive, gt, limit, insert, objects, spatial, stand, trackdir  # noqa: E402
import synth  # noqa: E402
import test_trackdir  # noqa: E402


def face(x0, y0, x1, y1, z0, z1=None):
    """Seen from above, as Blender exports it; z0 at y0, z1 at y1."""
    z1 = z0 if z1 is None else z1
    return {"v": [[x0, y0, z0], [x0, y1, z1], [x1, y1, z1], [x1, y0, z0]]}


def entry(name, *faces, **kw):
    return dict({"name": name, "faces": list(faces)}, **kw)


def block(x0, y0, x1, y1, boden="deck"):
    return {"polygon": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], "boden": boden}


OTHER = entry("davor", face(5000, 0, 5500, 500, -50), face(5000, 500, 5500, 900, -50))
WALL = {"v": [[0, 0, 0], [0, 0, -400], [1000, 0, -400], [1000, 0, 0]]}

# a steep ramp in any direction, evenly cut; the corners rounded as in Blender's export
RAMP = [[[3000, 3000, 0], [3263, 3150, 0], [3505, 2724, -474], [3242, 2574, -474]],
        [[3242, 2574, -474], [3505, 2724, -474], [3747, 2299, -948], [3483, 2149, -948]],
        [[3483, 2149, -948], [3747, 2299, -948], [3989, 1873, -1422], [3725, 1723, -1422]],
        [[3725, 1723, -1422], [3989, 1873, -1422], [4230, 1448, -1896], [3967, 1298, -1896]],
        [[3967, 1298, -1896], [4230, 1448, -1896], [4472, 1022, -2369], [4208, 872, -2369]],
        [[4208, 872, -2369], [4472, 1022, -2369], [4714, 596, -2843], [4450, 447, -2843]],
        [[4450, 447, -2843], [4714, 596, -2843], [4955, 171, -3317], [4692, 21, -3317]],
        [[4692, 21, -3317], [4955, 171, -3317], [5197, -255, -3791], [4933, -404, -3791]]]
RAMP_OUTLINE = [[3220, 2675], [4766, -49], [4977, 71], [3430, 2794]]


class OnFloorTest(unittest.TestCase):
    def on(self, b, *entries):
        on, problem = stand.on_floor(b, list(entries))
        self.assertIsNone(problem)
        return on

    def problem(self, b, *entries):
        on, problem = stand.on_floor(b, list(entries))
        self.assertIsNone(on)
        return problem

    def test_flat(self):
        on = self.on(block(100, 100, 400, 300), OTHER, entry("deck", WALL, face(0, 0, 1000, 1000, -400)))
        self.assertEqual((on.name, on.faces, on.plane, on.low, on.high), ("deck", [2], (0, 0, -400), -400, -400))
        self.assertEqual(on.at(-9000, 70), -400)

    def test_ramp(self):
        deck = entry("deck", face(0, 0, 1000, 1200, 0, -600))
        on = self.on(block(100, 300, 400, 600), deck)
        self.assertEqual((on.low, on.high, on.low - on.high), (-150, -300, 150))
        self.assertEqual((on.at(0, 300), on.at(0, 301), on.at(0, 302)), (-150, -151, -151))      # rounded down

    def test_two_faces_one_plane(self):
        deck = entry("deck", face(0, 0, 1000, 500, 0, -250), face(0, 500, 1000, 1200, -250, -600),
                     face(0, 1200, 1000, 1500, -600, -750))
        on = self.on(block(100, 300, 400, 600), OTHER, deck)
        self.assertEqual((on.faces, on.low, on.high), ([2, 3], -150, -300))

    def test_rounded_corners_are_one_plane(self):
        # -1000 over 1700 in three parts, their corners rounded
        deck = entry("deck", face(0, 0, 1000, 567, 0, -334), face(0, 567, 1000, 1133, -334, -666),
                     face(0, 1133, 1000, 1700, -666, -1000))
        self.assertEqual(self.on(block(0, 0, 1000, 1700), deck).faces, [0, 1, 2])

    def test_whole_face_and_edge_beside_a_bend(self):
        # up to the edges and to the bend: the face behind it is only touched
        deck = entry("deck", face(0, 0, 1000, 1200, 0, -600), face(0, 1200, 1000, 2000, -600))
        self.assertEqual(self.on(block(0, 0, 1000, 1200), deck).faces, [0])
        self.assertEqual(self.on(block(0, 1200, 1000, 2000), deck).faces, [1])

    def test_concave_outline_around_a_hole(self):
        deck = entry("deck", face(0, 0, 1000, 500, -400), face(0, 500, 500, 1000, -400))
        ell = {"polygon": [[0, 0], [1000, 0], [1000, 500], [500, 500], [500, 1000], [0, 1000]], "boden": "deck"}
        self.assertEqual(self.on(ell, deck).faces, [0, 1])
        self.assertIn("liegt nicht ganz auf deck", self.problem(block(0, 0, 1000, 1000), deck))

    def test_unknown_name(self):
        for boden in ("Deck", "1", 1, "davor "):
            self.assertEqual(self.problem(block(100, 100, 400, 300, boden), OTHER),
                             "Den Boden %s gibt es nicht." % boden)
        self.assertEqual(stand.on_floor(block(0, 0, 9, 9), None), (None, "Den Boden deck gibt es nicht."))

    def test_number_of_an_unnamed_entry_is_no_name(self):
        nameless = {"faces": [face(0, 0, 1000, 1000, -400)]}
        self.assertEqual(self.problem(block(100, 100, 400, 300, "1"), nameless), "Den Boden 1 gibt es nicht.")
        named = entry("1", face(0, 0, 1000, 1000, -90))
        self.assertEqual(self.on(block(100, 100, 400, 300, "1"), nameless, named).faces, [1])

    def test_name_twice(self):
        self.assertEqual(self.problem(block(100, 100, 400, 300), entry("deck", face(0, 0, 1000, 1000, -400)),
                                      entry("deck", face(2000, 0, 3000, 1000, -400))),
                         "Der Name deck kommt mehrmals vor; Boden umbenennen.")

    def test_not_wholly_on_it(self):
        text = "liegt nicht ganz auf deck; verschieben oder kleiner machen."
        one = entry("deck", face(0, 0, 1000, 500, -400))
        self.assertEqual(self.on(block(100, 100, 400, 502), one).faces, [0])                # rounded corners
        for wrong in (block(100, 100, 400, 503), block(-3, 100, 400, 400), block(100, 2100, 400, 2500),
                      block(100, 500, 400, 502)):                                           # only beside it
            self.assertEqual(self.problem(wrong, one), text)
        # all four corners on it, a gap between the faces
        for y, good in ((501, True), (502, True), (503, False), (504, False)):
            gap = entry("deck", face(0, 0, 1000, 500, -400), face(0, y, 1000, 1000, -400))
            on, problem = stand.on_floor(block(100, 100, 400, 900), [gap])
            self.assertEqual((on and on.faces, problem), ([0, 1], None) if good else (None, text), y)

    def test_flush_with_a_slanting_edge(self):
        # a deck turned by 3 on 10: the rounded corners lie a fraction outside
        deck = entry("deck", {"v": [[0, 0, -400], [-300, 1000, -400], [1616, 1575, -400], [1916, 575, -400]]})
        turned = {"polygon": [[575, 172], [1149, 344], [1063, 632], [489, 460]], "boden": "deck"}
        self.assertEqual(self.on(turned, deck).faces, [0])

    def test_corner_of_a_face_on_the_edge_of_another(self):
        # its rounded corner lies 1 beside the long edge: a sliver of the outline is on no face
        parts = [{"v": [list(p) + [-400] for p in ring]} for ring in (
            ((0, 0), (0, 500), (1000, 803), (1000, 0)), ((0, 500), (0, 1000), (500, 1000), (500, 652)),
            ((500, 652), (500, 1000), (1000, 1000), (1000, 803)))]
        self.assertEqual(self.on(block(100, 100, 900, 900), entry("deck", *parts)).faces, [0, 1, 2])

    def test_steep_slanting_ramp_in_parts(self):
        # flat before its corners were rounded, in x and y as well
        deck = entry("deck", *({"v": v} for v in RAMP))
        middle = {"polygon": RAMP_OUTLINE, "boden": "deck"}
        self.assertEqual(self.on(middle, deck).faces, list(range(len(RAMP))))

    def test_up_to_a_bend(self):
        # the slab at y 0..1000, the ramp behind it: 2 into the ramp is still beside it
        deck = entry("deck", face(0, 1000, 1000, 2000, -400, 0), face(0, 0, 1000, 1000, -400))
        for y in (1000, 1001, 1002):
            on = self.on(block(100, 700, 400, y), deck)
            self.assertEqual((on.faces, on.plane, on.low, on.high), ([1], (0, 0, -400), -400, -400), y)
        self.assertEqual(self.problem(block(100, 700, 400, 1003), deck),
                         "liegt über einem Knick von deck; dort teilen.")
        self.assertEqual(self.on(block(100, 998, 400, 1300), deck).faces, [0])              # from the other side

    def test_flush_with_a_slanting_bend(self):
        # turned by 3 on 10; the rounded corners lie a fraction inside the ramp
        ramp = {"v": [[0, 0, -400], [1000, 300, -400], [1300, -700, 0], [300, -1000, 0]]}
        slab = {"v": [[0, 0, -400], [-300, 1000, -400], [700, 1300, -400], [1000, 300, -400]]}
        on = self.on({"polygon": [[202, 60], [799, 239], [711, 531], [114, 352]], "boden": "deck"},
                     entry("deck", ramp, slab))
        self.assertEqual((on.faces, on.plane), ([1], (0, 0, -400)))

    def test_thin_outline(self):
        # nowhere more than 2 inside a face: then those count that it shares an area with
        slab, ramp = face(0, 0, 1000, 1000, -400), face(0, 1000, 1000, 2000, -400, 0)
        deck = entry("deck", slab, ramp)
        self.assertEqual(self.on(block(998, 100, 1000, 400), deck).faces, [0])
        self.assertEqual(self.on(block(100, 998, 400, 1000), deck).faces, [0])
        self.assertIn("Knick", self.problem(block(100, 998, 400, 1002), deck))
        self.assertEqual(self.on(block(500, 100, 501, 400), deck).faces, [0])

    def test_strips_beside_a_slab(self):
        # a curved ramp of strips 3 wide: the outline reaches more than 2 into none of them, but the slab alone does
        # not carry it
        slab, strips, z = face(0, 0, 1000, 1000, -400), [], -400
        for k in range(10):
            strips.append(face(0, 1000 + 3 * k, 1000, 1003 + 3 * k, z, z - k // 2))
            z -= k // 2
        self.assertEqual(self.problem(block(100, 700, 400, 1030), entry("deck", slab, *strips)),
                         "liegt über einem Knick von deck; dort teilen.")
        self.assertEqual(self.on(block(100, 700, 400, 1002), entry("deck", slab, *strips)).faces, [0])
        level = [face(0, 1000 + 3 * k, 1000, 1003 + 3 * k, -400) for k in range(3)]
        self.assertEqual(self.on(block(100, 700, 400, 1009), entry("deck", slab, *level)).faces, [0, 1, 2, 3])

    def test_bend(self):
        deck = entry("deck", face(0, 0, 1000, 1200, 0, -600), face(0, 1200, 1000, 2000, -600))
        self.assertEqual(self.problem(block(100, 1000, 400, 1400), deck),
                         "liegt über einem Knick von deck; dort teilen.")
        step = entry("deck", face(0, 0, 1000, 500, -400), face(0, 500, 1000, 1000, -403))
        self.assertIn("Knick", self.problem(block(100, 100, 400, 900), step))
        step["faces"][1] = face(0, 500, 1000, 1000, -401)
        self.assertEqual(self.on(block(100, 100, 400, 900), step).low, -400)


def track():
    """test_trackdir's floored(): level floor at z -50 over x/y 0..6000."""
    return test_trackdir.floored()


class ReadTest(unittest.TestCase):
    DECK = entry("deck", face(1000, 1000, 2000, 2000, -650))
    RAMP = entry("rampe", face(3000, 1000, 4000, 2200, -650, -1250))

    def read(self, blocks, *entries, **kw):
        with tempfile.TemporaryDirectory() as d:
            trackdir.export(gt.read(track()), "RATMAZE1", "0" * 64, d)
            j = trackdir.read_json(d)
        return stand.read(track(), dict(j, blocks=blocks, befahrbar=list(entries), **kw))

    @staticmethod
    def on_ground(x0, y0, x1, y1, height=300, **kw):
        return dict({"polygon": block(x0, y0, x1, y1)["polygon"], "height": height}, **kw)

    def test_on_the_ground(self):
        s, = self.read([self.on_ground(3000, 3000, 3200, 3200)])
        self.assertEqual(s, (1, [(3000, 3000), (3200, 3000), (3200, 3200), (3000, 3200)], 0, None, -50, -350, -2310))
        self.assertEqual([s.touches(z) for z in (-2311, -2310, 195, 196)], [False, True, True, False])

    def test_below_and_on_a_floor(self):
        under, on, ramp = self.read([self.on_ground(1100, 1100, 1300, 1300),
                                     self.on_ground(1100, 1100, 1300, 1300, boden="deck"),
                                     self.on_ground(3100, 1200, 3300, 1400, boden="rampe")], self.DECK, self.RAMP)
        self.assertEqual((under.section, under.on, under.low, under.top, under.reach), (0, None, -50, -350, -550))
        self.assertEqual([under.touches(z) for z in (-650, -551, -550, 195)], [False, False, True, True])
        self.assertEqual((on.section, on.on.name, on.low, on.top, on.reach), (None, "deck", -650, -950, -2910))
        self.assertEqual((ramp.low, ramp.on.high, ramp.top, ramp.reach), (-750, -850, -1150, -3110))
        self.assertEqual([on.touches(z) for z in (-650, -405, -404)], [True, True, False])

    def test_unclear_floor_counts_everywhere(self):
        for b in (self.on_ground(5900, 0, 6100, 100), self.on_ground(0, 0, 100, 100, boden="deck"),
                  self.on_ground(0, 0, 100, 100, boden="weg")):
            s, = self.read([b], self.DECK)
            self.assertEqual((s.number, s.section, s.on, s.low, s.top, s.reach), (1, None, None, None, None, None))
            self.assertTrue(s.touches(-30000) and s.touches(30000))

    def test_broken_ones_are_left_out(self):
        good = self.on_ground(3000, 3000, 3200, 3200)
        self.assertEqual([s.number for s in self.read([5, dict(good, height=0), good, {"polygon": [[0, 0]]}])], [3])
        self.assertEqual([self.read(b) for b in (None, 5, [])], [[], [], []])

    def test_floor_height_of_the_project(self):
        floors = [{"section": 0, "index": 0, "z": -80}]
        s, = self.read([self.on_ground(3000, 3000, 3200, 3200)], floors=floors)
        self.assertEqual((s.low, s.top), (-80, -380))

    def test_moved_road_of_the_project(self):
        # a road of the track over the obstacle, moved up in the folder; the build reads its height from there too
        orig = gt.read(test_trackdir.drivable())
        for e in range(2):
            pay = orig.chunk(e, 0).payload
            road = drive._carrier([(2200, 2200, -600), (3200, 2200, -600), (3200, 3200, -600), (2200, 3200, -600)],
                                  drive._templates(pay)[4], 0xC000)
            pay, (off,) = insert.add_polys(pay, 0, [road])
            head = bytearray(objects.BOX_HEAD)
            struct.pack_into("<hhhHhhh", head, 0, 2200, 2200, -600, 1, 3200, 3200, -500)
            struct.pack_into("<I", head, 0x3C, len(head))
            base = objects._base(spatial.sections(pay)[0])
            orig.chunk(e, 0).payload = objects.add_object(pay, 0, head, drive.cap_chain((off - base) // 4, 4))
        orig = gt.write(orig)
        with tempfile.TemporaryDirectory() as d:
            trackdir.export(gt.read(orig), "RATMAZE1", "0" * 64, d)
            j = trackdir.read_json(d)
            j["blocks"] = [self.on_ground(2400, 2400, 2600, 2600, visible=False)]
            self.assertEqual(stand.read(orig, j)[0].reach, -500)
            for pl in j["lists"]:
                for p in pl["polys"]:
                    p["v"] = [[x, y, -800 if z == -600 else z] for x, y, z in p["v"]]
            self.assertEqual(stand.read(orig, j)[0].reach, -700)
            trackdir.write_json(os.path.join(d, "track.json"), j)
            built = gt.read(trackdir.build(orig, d)).chunk(0, 0).payload
            self.assertEqual(objects.read(built)[-1].bbox[2], -700 + 1960)


class ReachedTest(unittest.TestCase):
    """The heights of the floor under an obstacle, also where on_floor refuses it."""
    DECK = entry("deck", face(0, 0, 1000, 500, -400), face(0, 500, 1000, 1000, -400, -700))

    def test_heights_in_the_shared_part(self):
        self.assertEqual(stand.reached(block(100, 100, 400, 300), self.DECK), (-400, -400))
        self.assertEqual(stand.reached(block(100, 500, 400, 600), self.DECK), (-400, -460))
        self.assertEqual(stand.reached(block(100, 300, 400, 600), self.DECK), (-400, -460))       # over the bend
        self.assertEqual(stand.reached(block(900, 600, 1400, 1100), self.DECK), (-460, -700))     # over the edge

    def test_beside(self):
        self.assertIsNone(stand.reached(block(1000, 0, 1400, 300), self.DECK))
        self.assertIsNone(stand.reached(block(998, 0, 1400, 300), self.DECK))
        self.assertEqual(stand.reached(block(997, 0, 1400, 300), self.DECK), (-400, -400))
        self.assertEqual(stand.reached(block(999, 0, 1001, 2), self.DECK), (-400, -400))          # on_floor takes it
        self.assertIsNone(stand.reached(block(0, 0, 100, 100), {"name": "deck", "faces": [WALL]}))
        self.assertIsNone(stand.reached(block(0, 0, 100, 100), {"name": "deck"}))


def floor_poly(ring):
    """A floor polygon of a circuit (kind 4) over the ring [(x, y, z)] of four corners, going round."""
    a, b, c, d = ring
    return b"".join(struct.pack("<hhhH", *v, 0) for v in (a, b, d, c)) + struct.pack("<hhhH", 0, 0, -4096, 0)


def ground(polys=(), planes=(), endless=None):
    """One section over 0..6000 with floor polygons, horizontal planes and an endless one, as circuits have them."""
    objs = [synth.plane(z, (0, 0, 6000, 6000)) for z in planes]
    for k in range(len(polys)):
        xs, ys, zs = ([v[i] for v in polys[k]] for i in range(3))
        objs.append(synth.box((min(xs), min(ys), min(zs), max(xs), max(ys), max(zs) + 100), {0x3C: synth.quad_tree(1 + 10 * k)}))
    if endless is not None:
        o = bytearray(12)
        struct.pack_into("<hhhHi", o, 0, 0, 0, -4096, 2, -endless)
        objs.append(bytes(o))
    first = floor_poly([(0, 0, 9000), (0, 9, 9000), (9, 9, 9000), (9, 0, 9000)])
    out = bytearray(synth.section((1, 1, 1), {0: [floor_poly(r) for r in polys] or [first]}, objects=objs, grid2=bytes(8)))
    struct.pack_into("<hhh", out, 0x5C, 0, 0, -8000)
    struct.pack_into("<hhh", out, 0x94, 6000, 6000, 0)
    return bytes(out)


def flat(z, x0=0, x1=6000, z1=None):
    z1 = z if z1 is None else z1
    return [(x0, 0, z), (x0, 6000, z), (x1, 6000, z1), (x1, 0, z1)]


class CircuitGroundTest(unittest.TestCase):
    """Obstacles with "bodenhoehe" on the ground of a circuit of the game."""

    @staticmethod
    def block(z, x=3000, **kw):
        return dict({"polygon": [[x, 3000], [x + 300, 3000], [x + 300, 3300], [x, 3300]], "height": 300, "visible": False,
                     "bodenhoehe": z}, **kw)

    def build(self, payload, b):
        errors = []
        out = blocks.apply(payload, [b], errors)
        return out, errors

    def test_every_kind_of_ground_carries_an_obstacle(self):
        for name, payload, z, low in (("polygon", ground([flat(-300)]), -300, -300), ("plane", ground(planes=[-300]), -300, -300),
                                      ("endless", ground(endless=-300), -300, -300),
                                      ("slope", ground([flat(-300, z1=-1500)]), -915, -900)):
            out, errors = self.build(payload, self.block(z))
            self.assertEqual(errors, [], name)
            self.assertEqual(objects.read(out)[-1].bbox[5], low, name)
            (s, _), = stand.on_track(payload, [self.block(z)], None)
            self.assertEqual(s.low, low, name)
            self.assertEqual(s.top, objects.read(out)[-1].bbox[2], name)
            limit.apply(out, [self.block(z)], None, [0])

    def test_the_nearer_of_two_floors(self):
        for payload in (ground([flat(-300), flat(-2000)]), ground([flat(-2000)], planes=[-300]), ground(planes=[-300, -2000])):
            for z in (-300, -2000, -420, -1800):
                out, errors = self.build(payload, self.block(z))
                self.assertEqual((errors, objects.read(out)[-1].bbox[5]), ([], -300 if z > -1000 else -2000))
                self.assertEqual(stand.on_track(payload, [self.block(z)], None)[0][0].low, -300 if z > -1000 else -2000)

    def test_a_floor_above_does_not_limit_it(self):
        self.assertEqual(self.build(ground([flat(-300)], planes=[-500]), self.block(-300))[1], [])

    def test_without_the_field_as_ever(self):
        old = self.block(0)
        del old["bodenhoehe"]
        self.assertIn("auf keiner waagrechten Bodenebene", self.build(ground([flat(-300)]), old)[1][0])
        self.assertIn("auf mehreren Bodenebenen", self.build(ground(planes=[-300, -2000]), old)[1][0])
        out, errors = self.build(ground([flat(-2000)], planes=[-300]), old)
        self.assertEqual((errors, objects.read(out)[-1].bbox[5]), ([], -300))

    def test_beside_the_ground(self):
        self.assertIn("nicht ganz auf der Straße", self.build(ground([flat(-300, x1=3100)]), self.block(-300))[1][0])

    def test_what_does_not_go_together(self):
        for more in ({"boden": "deck"}, {"section": 0}, {"ebene": "unten"}, {"bodenhoehe": 1.5}, {"bodenhoehe": True}, {"bodenhoehe": 40000}):
            errors = []
            self.assertIsNone(blocks._read(self.block(-300, **more), "Hindernis 1", errors), more)
            self.assertIn("bodenhoehe", errors[0])

    def test_ground_at(self):
        g = stand.Ground(ground([flat(-300, z1=-1500)], planes=[-2500]))
        self.assertEqual([stand.ground_at(g, 3000, 3000, z) for z in (0, -1000, -2400)], [-900, -900, -2500])
        self.assertIsNone(stand.ground_at(g, 9000, 9000, 0))


if __name__ == "__main__":
    unittest.main()
