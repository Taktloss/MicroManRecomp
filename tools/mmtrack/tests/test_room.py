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
