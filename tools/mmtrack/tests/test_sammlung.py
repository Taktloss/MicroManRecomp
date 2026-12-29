"""The collection of pictures that comes with the editor: the list, the pictures, and what is in the repository."""
import json
import os
import re
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

from mmtrack import room, server  # noqa: E402
from mmtrack.sprache import LANGUAGES  # noqa: E402
from test_server import ServerCase  # noqa: E402

ROOMS = ["garten", "kueche", "kinderzimmer"]
NAME = {s: "Dach " + s for s in LANGUAGES}


class CollectionTest(ServerCase):
    def setUp(self):
        super().setUp()
        self.place = os.path.join(self.tmp, "sammlung")
        os.makedirs(self.place)
        patch = mock.patch.object(server, "COLLECTION", self.place)
        patch.start()
        self.addCleanup(patch.stop)

    def fill(self):
        with open(os.path.join(self.place, "texturen.json"), "w", encoding="utf-8") as fh:
            json.dump([{"id": "dach", "art": "wand", "foto": True, "name": NAME}], fh)
        for name in ("dach.webp", "fremd.webp"):
            with open(os.path.join(self.place, name), "wb") as fh:
                fh.write(b"RIFF....WEBP")

    def test_the_list_and_a_picture(self):
        self.fill()
        self.assertEqual(self.api("sammlung"), {"sammlung": [
            {"id": "dach", "art": "wand", "foto": True, "name": NAME, "bild": "/sammlung/dach.webp"}], "raeume": []})
        status, headers, body = self.ask("GET", "/sammlung/dach.webp", X_MMTrack=None)
        self.assertEqual((status, headers["Content-Type"].split(";")[0], body), (200, "image/webp", b"RIFF....WEBP"))

    def test_only_what_the_list_names(self):
        self.fill()
        for path in ("fremd.webp", "texturen.json", "../oval/track.json", "dach.webp/..", "nein.webp"):
            self.assertEqual(self.ask("GET", "/sammlung/" + path)[0], 404, path)

    def test_none(self):
        self.assertEqual(self.api("sammlung"), {"sammlung": [], "raeume": []})
        self.assertEqual(self.ask("GET", "/sammlung/dach.webp")[0], 404)


class ShippedTest(unittest.TestCase):
    def test_every_picture(self):
        there = server.collection()
        self.assertGreater(len(there), 200)
        self.assertEqual({t["id"] + ".webp" for t in there} | {"texturen.json", "raeume.json"}, set(os.listdir(server.COLLECTION)))
        self.assertEqual({t["art"] for t in there}, {"strasse", "boden", "wand", "pflanze", "haus", "ding"})
        for language in LANGUAGES:
            names = [t["name"][language].strip() for t in there]
            self.assertEqual(len(set(names)), len(names), language)
            self.assertNotIn("", names)
        size = 0
        for t in there:
            self.assertRegex(t["id"], r"^[a-z0-9_]{2,32}$")         # it becomes the name of the picture in the track
            self.assertEqual(set(t), {"id", "art", "foto", "name", "bild"})
            self.assertEqual(set(t["name"]), set(LANGUAGES))
            with open(os.path.join(server.COLLECTION, t["id"] + ".webp"), "rb") as fh:
                data = fh.read()
            self.assertEqual((data[:4], data[8:12]), (b"RIFF", b"WEBP"))
            self.assertIsNone(re.search(rb"EXIF|XMP ", data[:64]), t["id"])
            size += len(data)
        self.assertLess(size, 10 << 20)

    def test_every_room(self):
        there, sizes = {t["id"]: t for t in server.collection()}, {}
        self.assertEqual([r["id"] for r in server.rooms()], ROOMS)
        for r in server.rooms():
            self.assertEqual(set(r), {"id", "name", "boden", "wand", "masse"})
            self.assertEqual((set(r["name"]), "" in r["name"].values()), (set(LANGUAGES), False))
            self.assertEqual(there[r["boden"]]["art"], "boden")
            names = {r["boden"], *(n for row in r["wand"] for n in row)}
            self.assertLessEqual(names, set(there))
            self.assertLessEqual(len(names), 8)                     # there has to be room for the road and what stands beside it
            raum = {"boden": "bild:" + r["boden"], "wand": [["bild:" + n for n in row] for row in r["wand"]], **r["masse"]}
            self.assertEqual(room.check(raum, None, {n: (128, 128, False) for n in names}), [])


if __name__ == "__main__":
    unittest.main()
