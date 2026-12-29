import copy
import hashlib
import struct
import unittest

from tools.mmtrack import images, room

SLOTS = {"gras": images.Slot("gras", 64, 64, 5, 0x1234, 0, 64), "zaun": images.Slot("zaun", 128, 128, 6, 0x2345, 128, 0, 1)}
RAUM = {"boden": "bild:gras", "wand": [["bild:zaun"]]}
ROAD = [(0, 0, -4000), (9000, 0, -3500), (9000, 7000, -4000)]


def faces(payload):
    at = 0
    while at < len(payload):
        size = struct.unpack_from("<I", payload, at)[0]
        yield payload[at:at + size]
        at += size


class RoomTest(unittest.TestCase):
    def test_face_as_the_game_has_it(self):         # numbers: a wall of the kitchen, SLICDICE (NOTES.md)
        f = room.face((14680, -1049, -5767), (0, 524, 0), (0, 0, 524), 40, 11, lambda i, j: None)
        self.assertEqual(len(f), 6032)
        self.assertEqual(struct.unpack_from("<3I", f), (6032, 0, 524))
        self.assertEqual(struct.unpack_from("<4h", f, 12), (14680, -1049, -5767, 0))
        self.assertEqual(struct.unpack_from("<3iI", f, 44), (14680, -1049, -5767, 17))
        self.assertEqual(struct.unpack_from("<9h", f, 60), (0, 4096, 0, 0, 0, 4096, 4096, 0, 0))
        self.assertEqual(struct.unpack_from("<3i", f, 80), (1049, 5767, -14680))
        self.assertEqual(struct.unpack_from("<3iI3iI", f, 92), (0, 524, 0, 41, 0, 0, 524, 12))

    def test_room_holds_the_road(self):
        payload, count = room.build(ROAD, RAUM, SLOTS)
        got = list(faces(payload))
        self.assertEqual(len(got), count)
        corners = [struct.unpack_from("<3h", f, 12 + 8 * k) for f in got for k in range(4)]
        for k in (0, 1):
            self.assertLessEqual(min(c[k] for c in corners), min(p[k] for p in ROAD) - room.MARGIN)
            self.assertGreaterEqual(max(c[k] for c in corners), max(p[k] for p in ROAD) + room.MARGIN)
        self.assertEqual(max(c[2] for c in corners), -3500 + room.UNDER)
        self.assertEqual(min(c[2] for c in corners), -3500 + room.UNDER - room.WALL * room.CELL)

    def test_pictures_go_over_several_cells(self):
        floor = next(faces(room.build(ROAD, RAUM, SLOTS)[0]))
        self.assertEqual([floor[128 + 12 * i:140 + 12 * i][3:10] for i in range(2)],
                         [struct.pack("<3BH2B", 0x3C, u, 64, 0x1234, 31, 31) for u in (0, 32)])

    def test_patch_and_large_faces(self):
        far = [(0, 0, 0), (28000, 0, 0), (28000, 20000, 0)]
        raum = {"boden": "bild:gras", "flecken": [[-99999, -99999, 99999, 99999, "bild:zaun"]]}
        payload, count = room.build(far, raum, SLOTS)
        self.assertGreater(count, 1)
        for f in faces(payload):
            n, m = (struct.unpack_from("<I", f, at)[0] for at in (104, 120))
            self.assertLessEqual(max(n, m), room.MOST + 1)
            self.assertEqual(struct.unpack_from("<H", f, 134)[0], 0x2345)

    def test_styles(self):
        self.assertEqual(set(room.styles({"raum": RAUM})), {"bild:gras", "bild:zaun"})
        self.assertEqual(room.styles({}), [])

    def test_same_bytes_as_the_first_room(self):    # as it was seen in the game, 2026-12-29
        raum = {"boden": "bild:gras", "wand": [["bild:zaun"], ["bild:zaun", "bild:gras", "bild:gras"]], "rand": 1900, "tiefe": 500,
                "flecken": [[0, 0, 3000, 3000, "bild:zaun"]]}
        payload, count = room.build([(0, 0, 0), (28000, 0, 0), (28000, 20000, 0)], raum, SLOTS)
        self.assertEqual((count, hashlib.sha256(payload).hexdigest()),
                         (12, "87e777dfc521db38d0efb0effa5887417097664cd326ec53008a82d44454a9ea"))

    def test_grids_say_which_piece_of_which_picture(self):
        floor, *walls = room.grids(ROAD, RAUM)
        self.assertEqual([floor.cell(i, 0) for i in range(3)], [("bild:gras", i, 0, room.TILE) for i in (0, 1, 0)])
        self.assertEqual(len(walls), 4)
        self.assertEqual(walls[0].cell(5, 3), ("bild:zaun", 1, 3, room.WALL))


SIZES = {"gras": (64, 64, False), "zaun": (128, 128, False), "krumm": (63, 64, False), "bunt": (64, 64, True)}


class CheckTest(unittest.TestCase):
    def check(self, points=ROAD, **changed):
        raum = {k: v for k, v in {**copy.deepcopy(RAUM), **changed}.items() if v is not None}
        return room.check(raum, points, SIZES)

    def test_good(self):
        self.assertEqual(self.check(), [])
        self.assertEqual(self.check(points=None), [])
        self.assertEqual(self.check(rand=800, tiefe=0, flecken=[[0, 0.5, 9, 9, "bild:zaun"]], wand=[["bild:gras"] * 12] * 2), [])
        self.assertEqual(self.check(rand=6000, tiefe=3000), [])

    def test_no_object(self):
        for raum in (None, [], "bild:gras", True):
            self.assertEqual(len(room.check(raum, ROAD, SIZES)), 1, raum)

    def test_each_fault_is_one_message(self):
        wrong = [{"boden": None}, {"boden": 5}, {"boden": "farbe:00ff00"}, {"boden": "bild:weg"}, {"boden": "bild:krumm"},
                 {"boden": "bild:bunt"}, {"wand": "bild:zaun"}, {"wand": []}, {"wand": [[]]}, {"wand": [["bild:zaun"] * 13]},
                 {"wand": [["bild:zaun"]] * 3}, {"wand": [["bild:krumm"]]}, {"wand": [["bild:weg", "bild:weg"]]},
                 {"rand": 799}, {"rand": 6001}, {"rand": True}, {"tiefe": -1}, {"tiefe": 3001}, {"tiefe": 1.5}, {"flecken": {}},
                 {"flecken": [[0, 0, 9, "bild:zaun"]]}, {"flecken": [[0, 0, float("nan"), 9, "bild:zaun"]]},
                 {"flecken": [[0, 0, 9, 9, "bild:weg"]]}]
        for changed in wrong:
            with self.subTest(changed):
                self.assertEqual(len(self.check(**changed)), 1, self.check(**changed))

    def test_names_the_picture(self):
        self.assertIn("weg", self.check(boden="bild:weg")[0])

    def test_must_fit_the_numbers_of_the_game(self):
        self.assertEqual(self.check(points=[(-30000, 0, 0), (0, 9000, 0)], rand=2768), [])
        self.assertEqual(len(self.check(points=[(-30000, 0, 0), (0, 9000, 0)], rand=2769)), 1)
        self.assertEqual(len(self.check(points=[(0, 0, 32000), (0, 9000, 0)], tiefe=768)), 1)
        self.assertEqual(len(self.check(points=[(0, 0, -31000), (0, 9000, -31000)])), 1)

    def piece(self, **changed):
        return {"form": "kasten", "ort": [500, 300], "hoehe": 0, "masse": [1000, 600, 900], "drehung": 0,
                "stile": {"vorn": "bild:gras", "seite": "bild:zaun", "oben": "bild:zaun"}, **changed}

    def test_furniture_is_made_of_boxes(self):
        wide = self.piece(ort=[5500, 400], hoehe=700, masse=[5000, 600, 200])
        raum = dict(RAUM, moebel=[self.piece(), wide])
        self.assertEqual(self.check(moebel=raum["moebel"]), [])
        plain, _ = room.build(ROAD, RAUM, SLOTS)
        payload, count = room.build(ROAD, raum, SLOTS)
        self.assertTrue(payload.startswith(plain))
        got = list(faces(payload[len(plain):]))
        self.assertEqual((len(got), count), (10, len(list(faces(plain))) + 10))
        low = max(p[2] for p in ROAD) + room.UNDER
        corners = [[struct.unpack_from("<3h", f, 12 + 8 * k) for k in range(4)] for f in got]
        # the farther box first, of each the sides that no race shows, the top at last
        self.assertEqual([{c[0] for c in f} <= {0, 1000} for f in corners], [False] * 5 + [True] * 5)
        self.assertEqual({c[2] for c in corners[-1]}, {low - 900})
        self.assertEqual({c[1] for c in corners[5]}, {0})
        self.assertEqual({c[1] for c in corners[7]}, {600})
        self.assertEqual(room.styles({"raum": {"moebel": [None, {}, {"stile": 3}, self.piece()]}}), ["bild:gras", "bild:zaun", "bild:zaun"])

    def test_turned_against_a_wall_and_kept_inside(self):
        x0, y0, x1, y1 = room.bounds(ROAD, RAUM)
        for turn, spot, front in ((0, (0, y0, 1000, y0 + 600), 0), (1, (x1 - 600, -200, x1, 800), 1), (2, (0, y1 - 600, 1000, y1), 2),
                                  (3, (x0, -200, x0 + 600, 800), 3)):
            raum = dict(RAUM, moebel=[self.piece(drehung=turn, wand=True)])
            self.assertEqual(room.places(ROAD, raum), [(*spot, 0, 900)])
            self.assertEqual(room.bodies(ROAD, raum)[0][0][6].index("bild:gras"), front)
        self.assertEqual(room.places(ROAD, dict(RAUM, moebel=[self.piece(ort=[32000, -32000])]))[0][:4], (x1 - 1000, y0, x1, y0 + 600))

    def test_table(self):
        table = self.piece(form="tisch", masse=[3000, 1200, 800], stile={"seite": "bild:zaun", "oben": "bild:gras"})
        plate, *legs = room.bodies(ROAD, dict(RAUM, moebel=[table]))[0]
        self.assertEqual((plate[4:6], len(legs), {b[4:6] for b in legs}, {b[6][4] for b in legs}), ((640, 800), 4, {(0, 640)}, {None}))
        below = dict(RAUM, tiefe=2200, moebel=[dict(table, unter=True)])
        self.assertEqual(self.check(tiefe=2200, moebel=below["moebel"]), [])
        self.assertEqual(room.places(ROAD, below), [(-1100, -1100, 10100, 8100, 0, 2160)])
        self.assertEqual(room.in_road([(*p, 800) for p in ROAD], below), [])
        self.assertTrue(all(g.n <= room.MOST and g.m <= room.MOST for g in room.grids([(0, 0, 0), (28000, 0, 0), (28000, 28000, 0)], dict(below, rand=800))))

    def test_one_picture_over_a_tall_piece(self):
        for size, cells in ((300, (1, 1)), (900, (2, 2)), (2900, (8, 8)), (4096, (8, 8)), (4097, (12, 4))):
            self.assertEqual(room._cells(size), cells)

    def test_furniture_in_the_road(self):
        road = [(*p, 800) for p in ROAD]
        for piece, there in ((self.piece(), True), (self.piece(ort=[4500, 5500]), False), (self.piece(hoehe=1000), False), (self.piece(masse=[1000, 600, 50]), False)):
            self.assertEqual([i for i, _ in room.in_road(road, dict(RAUM, moebel=[piece]))], [0] * there, piece)

    def test_small_furniture_between_two_points_of_a_narrow_road(self):
        road = [(*p, 400) for p in ROAD]
        self.assertEqual([i for i, _ in room.in_road(road, dict(RAUM, moebel=[self.piece(ort=[4500, 0], masse=[360, 360, 800])]))], [0])

    def test_furniture_that_is_too_high(self):
        self.assertEqual(self.check(moebel=[self.piece(), self.piece(hoehe=20000, masse=[600, 600, 20000])]), [room.NO_PIECE % (2, "hoehe", 20000)])

    def test_wrong_furniture(self):
        for wrong in ({}, [3], [self.piece()] * 101):
            self.assertEqual(self.check(moebel=wrong), [room.NO_PIECES % 100])
        for field, value in (("form", "ball"), ("form", []), ("ort", [1]), ("ort", [1.5, 2]), ("ort", [40000, 0]), ("hoehe", -1), ("masse", [30, 50, 50]),
                             ("masse", [50, 50, True]), ("drehung", 4), ("drehung", None), ("stile", {"vorn": "bild:gras"}), ("wand", "ja"), ("unter", 1)):
            self.assertEqual(self.check(moebel=[self.piece(**{field: value})]), [room.NO_PIECE % (1, field, value)])
        self.assertIn("weg", self.check(moebel=[self.piece(stile={"vorn": "bild:weg", "seite": "bild:zaun", "oben": "bild:zaun"})])[0])
        self.assertEqual(self.check(moebel=[self.piece()] * 100), [])

    def test_light(self):
        self.assertIsNone(room.light(ROAD, RAUM))
        at = room.light(ROAD, dict(RAUM, licht=True, moebel=[self.piece(ort=[4500, 3500], masse=[1000, 1000, 900])]))
        x0, y0, x1, y1 = room.bounds(ROAD, RAUM)
        low = max(p[2] for p in ROAD) + room.UNDER
        self.assertLess(at(x0, y0, low), at(x0 + 3000, y0 + 3000, low))
        self.assertLess(at(4500, 3500, low), at(7500, 3500, low))
