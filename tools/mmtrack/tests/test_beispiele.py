"""Tracks that come with the editor: opening one makes a copy."""
import json
import os
import re
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

from mmtrack import png, project, road, server, store  # noqa: E402
from mmtrack.sprache import LANGUAGES  # noqa: E402
from test_project import track  # noqa: E402
from test_server import ServerCase  # noqa: E402

TEXTS = {s: "Text " + s for s in LANGUAGES}


class ExampleTest(ServerCase):
    def setUp(self):
        super().setUp()
        self.place = os.path.join(self.tmp, "beispiele")
        patch = mock.patch.object(server, "EXAMPLES", self.place)
        patch.start()
        self.addCleanup(patch.stop)
        self.add("torte", {"name": "Torte", "platz": 2, "text": TEXTS})
        self.add("ring", {"name": "Ring", "platz": 1, "text": TEXTS})

    def add(self, key, about):
        folder = os.path.join(self.place, key)
        os.makedirs(os.path.join(folder, "textures", "eigene"))
        for name, j in (("beispiel.json", about), ("track.json", track(road.oval()))):
            with open(os.path.join(folder, name), "w", encoding="utf-8") as fh:
                json.dump(j, fh)
        for name in ("vorschau.png", os.path.join("textures", "eigene", "a.png")):
            png.write_raw(os.path.join(folder, name), 1, 1, [b"\1\2\3\xff"], 9)

    def test_the_list(self):
        self.assertEqual(self.api("beispiele")["beispiele"],
                         [{"id": "ring", "name": "Ring", "text": TEXTS, "bild": "/beispiele/ring.png"},
                          {"id": "torte", "name": "Torte", "text": TEXTS, "bild": "/beispiele/torte.png"}])

    def test_none(self):
        with mock.patch.object(server, "EXAMPLES", os.path.join(self.tmp, "nichts")):
            self.assertEqual(self.api("beispiele"), {"beispiele": []})

    def test_the_picture(self):
        status, headers, body = self.ask("GET", "/beispiele/torte.png", X_MMTrack=None)
        self.assertEqual((status, headers["Content-Type"].split(";")[0], body[:4]), (200, "image/png", b"\x89PNG"))
        for path in ("/beispiele/gibtsnicht.png", "/beispiele/../oval.png", "/beispiele/torte.json", "/beispiele/torte%2f..png"):
            self.assertEqual(self.ask("GET", path)[0], 404, path)

    def test_a_copy_to_change(self):
        o = self.api("beispiel", beispiel="torte")
        folder = os.path.join(self.root, "Torte")
        self.assertEqual((o["ordner"], o["name"]), (folder, "Torte"))
        self.assertTrue(os.path.isfile(os.path.join(folder, "textures", "eigene", "a.png")))
        self.assertFalse(os.path.exists(os.path.join(folder, "beispiel.json")))
        self.assertFalse(os.path.exists(os.path.join(folder, "vorschau.png")))
        self.assertIn(folder, [t["ordner"] for t in self.api("liste")["strecken"]])
        self.assertEqual(sorted(os.listdir(os.path.join(self.place, "torte"))),
                         ["beispiel.json", "textures", "track.json", "vorschau.png"])

    def test_once_more_is_another_track(self):
        first, second = (self.api("beispiel", beispiel="torte") for _ in range(2))
        self.assertEqual(second["name"], "Torte 2")
        self.assertNotEqual(first["ordner"], second["ordner"])
        self.assertEqual(len({store.stored_id(o["ordner"]) for o in (first, second)}), 2)

    def test_an_unknown_one(self):
        for key in ("nein", "../oval", "", "."):
            self.refused("beispiel", beispiel=key)
        self.assertEqual(os.listdir(self.root), ["oval"])

    def test_nothing_is_left_of_a_failed_one(self):
        with open(os.path.join(self.place, "ring", "track.json"), "w") as fh:
            fh.write("{")
        self.refused("beispiel", beispiel="ring")
        self.assertEqual(os.listdir(self.root), ["oval"])


class ShippedTest(unittest.TestCase):
    """What is in the repository: complete, small, and nothing in it but what the track needs."""

    def test_every_example(self):
        for about in server.examples():
            folder = os.path.join(server.EXAMPLES, about["id"])
            with self.subTest(about["id"]):
                self.assertEqual(set(about["text"]), set(LANGUAGES))
                p, _ = store.load(folder)
                self.assertIsInstance(p, project.Project)
                files = {os.path.relpath(os.path.join(at, n), folder) for at, _, names in os.walk(folder) for n in names}
                own = {e["file"] for e in p.j.get("images", {}).values()}
                allowed = {"beispiel.json", "track.json", "editor.json", "vorschau.png"} | own | ({p.j["menue"]["bild"]} if p.j.get("menue") else set())
                self.assertEqual(files, allowed)
                self.assertEqual(p.j.get("textures", {}), {})                       # the game's are no pictures of ours
                self.assertLess(sum(os.path.getsize(os.path.join(folder, f)) for f in files), 12 << 20)
                for name in ("track.json", "editor.json"):
                    with open(os.path.join(folder, name), encoding="utf-8") as fh:
                        self.assertIsNone(re.search(r"/home/|/tmp/|[A-Z]:\\\\", fh.read()))


if __name__ == "__main__":
    unittest.main()
