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
            {"id": "dach", "art": "wand", "foto": True, "name": NAME, "bild": "/sammlung/dach.webp"}], "raeume": [], "moebel": []})
        status, headers, body = self.ask("GET", "/sammlung/dach.webp", X_MMTrack=None)
        self.assertEqual((status, headers["Content-Type"].split(";")[0], body), (200, "image/webp", b"RIFF....WEBP"))

    def test_only_what_the_list_names(self):
        self.fill()
        for path in ("fremd.webp", "texturen.json", "../oval/track.json", "dach.webp/..", "nein.webp"):
            self.assertEqual(self.ask("GET", "/sammlung/" + path)[0], 404, path)

    def test_none(self):
        self.assertEqual(self.api("sammlung"), {"sammlung": [], "raeume": [], "moebel": []})
        self.assertEqual(self.ask("GET", "/sammlung/dach.webp")[0], 404)


class ShippedTest(unittest.TestCase):
    def test_every_picture(self):
        there = server.collection()
        self.assertGreater(len(there), 200)
        self.assertEqual({t["id"] + ".webp" for t in there} | {"texturen.json", "raeume.json", "moebel.json"}, set(os.listdir(server.COLLECTION)))
        self.assertEqual({t["art"] for t in there}, {"strasse", "boden", "wand", "pflanze", "haus", "ding", "moebel"})
        for language in LANGUAGES:
            names = [t["name"][language].strip() for t in there]
            self.assertEqual(len(set(names)), len(names), language)
            self.assertNotIn("", names)
        size = 0
        for t in there:
            self.assertRegex(t["id"], r"^[a-z0-9_]{2,32}$")         # it becomes the name of the picture in the track
            self.assertEqual(set(t) - {"seite"}, {"id", "art", "foto", "name", "bild"})
            self.assertIn(t.get("seite", 128), (64, 128))
            self.assertEqual(set(t["name"]), set(LANGUAGES))
            with open(os.path.join(server.COLLECTION, t["id"] + ".webp"), "rb") as fh:
                data = fh.read()
            self.assertEqual((data[:4], data[8:12]), (b"RIFF", b"WEBP"))
            self.assertIsNone(re.search(rb"EXIF|XMP ", data[:64]), t["id"])
            size += len(data)
        self.assertLess(size, 10 << 20)

    def test_every_piece_of_furniture(self):
        pieces, there = server.stock("moebel.json"), {t["id"] for t in server.collection()}
        self.assertEqual(len({p["id"] for p in pieces}), len(pieces))
        for p in pieces:
            self.assertEqual(set(p) - {"wand", "unter"}, {"id", "name", "form", "masse", "stile"})
            self.assertEqual((set(p["name"]), "" in p["name"].values()), (set(LANGUAGES), False))
            self.assertLessEqual(set(p["stile"].values()), there)
            piece = {**p, "ort": [0, 0], "hoehe": 0, "drehung": 0, "stile": {k: "bild:" + n for k, n in p["stile"].items()}}
            raum = {"boden": "bild:gruene_wiese", "wand": [["bild:gruene_wiese"]], "moebel": [piece]}
            self.assertEqual(room.check(raum, None, {n: (64, 64, False) for n in there}), [], p["id"])

    def test_every_room(self):
        there, pieces = {t["id"]: t for t in server.collection()}, {p["id"]: p for p in server.stock("moebel.json")}
        self.assertEqual([r["id"] for r in server.stock("raeume.json")], ROOMS)
        for r in server.stock("raeume.json"):
            self.assertEqual(set(r), {"id", "name", "boden", "wand", "masse", "licht", "moebel"})
            self.assertEqual((set(r["name"]), "" in r["name"].values()), (set(LANGUAGES), False))
            self.assertEqual(there[r["boden"]]["art"], "boden")
            put = [n for row in r["moebel"]["reihen"].values() for n in row] + [p["id"] for p in r["moebel"]["frei"]]
            self.assertLessEqual(set(put), set(pieces))
            self.assertTrue(all(pieces[n].get("wand") for row in r["moebel"]["reihen"].values() for n in row))
            names = {r["boden"], *(n for row in r["wand"] for n in row), *(n for p in put for n in pieces[p]["stile"].values())}
            self.assertLessEqual(names, set(there))
            tiles = sum(4 if there[n].get("seite") == 64 else 16 for n in names)
            self.assertLessEqual(tiles, 176 - 48, r["id"])          # there has to be room for the road and what stands beside it
            raum = {"boden": "bild:" + r["boden"], "wand": [["bild:" + n for n in row] for row in r["wand"]], **r["masse"]}
            self.assertEqual(room.check(raum, None, {n: (128, 128, False) for n in names}), [])


if __name__ == "__main__":
    unittest.main()
