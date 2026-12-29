"""The server of the editor, asked over a real connection."""
import base64
import http.client
import json
import multiprocessing
import os
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

import synth  # noqa: E402
import test_menu  # noqa: E402
import test_schmuck  # noqa: E402
import test_trackdir  # noqa: E402
import test_umbau  # noqa: E402
from mmtrack import bruecke, job, pack, play, png, road, schmuck, server, store, trackdir  # noqa: E402
from test_job import fake  # noqa: E402
from test_project import track  # noqa: E402

TOKEN = "geheim"
BUILD = ("import os,sys\nf=os.path.join(sys.argv[2],'paket',sys.argv[4],sys.argv[5])\nos.makedirs(f)\n"
         "open(os.path.join(f,'manifest.toml'),'w').write('[[feature]]\\nid = \"circuit-ratmaze1\"\\n')\n"
         "print('Der Start liegt bei (11000, 24600) neben der Straße.')")


def slow_detour(stock, j):
    time.sleep(2)
    return {"linie": [[1, 2, 3]], "teile": [], "fehler": ["%s blockiert." % ("Hindernis %d" % len(j["blocks"]))]}


class ServerCase(unittest.TestCase):
    TIMES = {}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.root = os.path.join(tmp.name, "Meine Strecken ü")
        self.folder = os.path.join(self.root, "oval")
        self.game = os.path.join(tmp.name, "spiel")
        os.makedirs(self.folder)
        os.makedirs(os.path.join(self.game, "mods"))
        for path in (os.path.join(self.game, store.PROGRAM), os.path.join(self.game, "game.toml"),
                     os.path.join(tmp.name, "a.cue")):
            open(path, "w").close()
        self.write(track(road.oval()))
        for patch in (mock.patch.dict(os.environ, {"MMTRACK_CONFIG": os.path.join(tmp.name, "config")}),
                      mock.patch.object(server.disc, "image_sha256", return_value=server.pack.PAL_DISC_SHA256),
                      mock.patch.object(server.disc, "find", return_value=None),
                      mock.patch.object(server.disc, "read_file", return_value=b""),
                      mock.patch.object(trackdir, "original", return_value=b"")):
            patch.start()
            self.addCleanup(patch.stop)
        self.paths = {"cue": os.path.join(tmp.name, "a.cue"), "spiel": self.game, "strecken": self.root}
        store.save_settings(self.paths)
        self.server = server.make(TOKEN, **self.TIMES)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.run)
        self.thread.start()
        self.addCleanup(self.thread.join)
        self.addCleanup(self.server.shutdown)

    def write(self, j):
        with open(os.path.join(self.folder, "track.json"), "w", encoding="utf-8") as fh:
            json.dump(j, fh)

    def ask(self, method, path, body=None, **headers):
        """(status, headers, body) as they came."""
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        try:
            c.putrequest(method, path, skip_host=True)
            sent = {"Host": "127.0.0.1:%d" % self.port, "X-MMTrack": TOKEN}
            if body is not None:
                sent["Content-Length"] = len(body)
            sent.update({k.replace("_", "-"): v for k, v in headers.items()})
            for k, v in sent.items():
                if v is not None:
                    c.putheader(k, v)
            c.endheaders(body)
            r = c.getresponse()
            return r.status, r.headers, r.read()
        finally:
            c.close()

    def raw(self, name, args):
        status, _, body = self.ask("POST", "/api/" + name, json.dumps(args).encode())
        return status, json.loads(body)

    def api(self, name, /, **args):
        status, got = self.raw(name, args)
        self.assertEqual(status, 200, got)
        return got

    def refused(self, name, /, **args):
        status, got = self.raw(name, args)
        self.assertEqual(status, 400, got)
        self.assertTrue(got["fehler"] and all(isinstance(m, str) for m in got["fehler"]))
        return got["fehler"]

    def moved(self, by=1.5):
        state = self.api("oeffnen", ordner=self.folder)["zustand"]
        state["stuetzen"][2]["ort"][0] += by
        state["stuetzen"] = self.api("form", ordner=self.folder, zustand=state, nr=1)["stuetzen"]
        return state

    def built(self, folder=None):
        n = self.api("bauen", ordner=folder or self.folder)["auftrag"]
        for _ in range(400):
            got = self.api("auftrag", auftrag=n)
            if got["fertig"]:
                return got
            time.sleep(0.02)
        self.fail("never ends")


class CircuitTest(ServerCase):
    """Circuits of the game."""

    def setUp(self):
        super().setUp()
        self.files = {t + ".GT": test_umbau.circuit() for t in ("SLICDICE", "CROQUET")}
        for patch in (mock.patch.object(server.disc, "find", side_effect=lambda cue, name: name),
                      mock.patch.object(server.disc, "read_file", side_effect=self.read_file)):
            patch.start()
            self.addCleanup(patch.stop)

    def read_file(self, cue, name):
        if name not in self.files:
            raise server.disc.DiscError("%s fehlt" % name)
        return self.files[name]

    def made(self, track="SLICDICE", name="Umbau"):
        return self.api("umbauen", track=track, name=name)

    def with_box(self, got, stil="bild:a"):
        state = got["zustand"]
        state["bilder"]["a"] = self.api("muster", ordner=got["ordner"], name="gras", bilder={})["eintrag"]
        state["hindernisse"].append(test_umbau.box(3000, 1000, stil=stil))
        return state

    def test_begin(self):
        got = self.made()
        self.assertEqual((got["art"], got["name"], got["mod_id"], got["vorlage"]), ("umbau", "Umbau", "mmtrack.umbau", "SLICDICE"))
        self.assertEqual((got["zustand"]["art"], got["form"]["art"], got["notizen"]), ("umbau", "umbau", []))
        listed, = [t for t in self.api("liste")["strecken"] if t["name"] == "Umbau"]
        self.assertEqual(listed["art"], "umbau")
        self.assertEqual(self.api("oeffnen", ordner=self.folder)["art"], "neu")
        self.assertIn("schon", self.refused("umbauen", track="SLICDICE", name="Umbau")[0])
        self.assertEqual(self.made(name="Um-bau")["mod_id"], "mmtrack.umbau2")
        self.refused("umbauen", track="HONEY", name="Vier")
        self.refused("umbauen", track="../X", name="Vier")
        self.files["DIY.GT"] = b"nonsense"
        for track in "DIY", "BATH":                             # broken, and not on this disc
            self.refused("umbauen", track=track, name="Vier")
        self.assertEqual(sorted(os.listdir(self.root)), ["Um-bau", "Umbau", "oval"])

    def test_names(self):
        self.refused("originale")
        self.files.update({server.menu.EXE: test_menu.exe(), server.menu.MNG: test_menu.mng()})
        with mock.patch.object(server.limits, "MEASURED_FREE", {"RATMAZE1": 1}):
            self.assertEqual(self.api("originale"), {"strecken": [{"id": "RATMAZE1", "name": "Eleven Long"}]})

    def test_the_way_names_what_the_game_shows(self):
        self.files.update({"RATMAZE1.GT": test_umbau.circuit(), server.menu.EXE: test_menu.exe(),
                           server.menu.MNG: test_menu.mng()})
        folder = self.made("RATMAZE1", "Wiese")["ordner"]
        p = self.server.editor._open[folder][0]
        with mock.patch.object(play, "WAYS", {}), mock.patch.object(server, "NAMES", {}), \
                mock.patch.object(server.limits, "MEASURED_FREE", {"RATMAZE1": 1}):
            self.assertTrue(self.server.editor._way(folder, p).endswith("dann WIESE auf der zweiten Seite (L1 oder R1)."))
            p.j["menue"] = {}
            self.assertTrue(self.server.editor._way(folder, p).endswith("dann WIESE (umgebaut: Eleven Long)."))

    def test_scenery(self):
        got = self.api("kulisse", ordner=self.made()["ordner"])
        self.assertEqual(set(got), {"stuecke", "texturen", "blicke"})
        self.assertEqual(got["blicke"], [[2.457, 3.686, 45]] * 4)
        self.assertEqual(self.api("kulisse", ordner=self.folder)["stuecke"], [])

    def test_edit_and_save(self):
        got = self.made()
        folder, state = got["ordner"], self.with_box(got)
        form = self.api("form", ordner=folder, zustand=state, nr=1)
        self.assertEqual((form["gueltig"], form["hindernisse"][0]["unten"]), (True, .3))
        more = self.api("folgen", ordner=folder, zustand=state, nr=2)
        self.assertEqual((more["umweg"], more["speicher"], more["gueltig"]), (True, None, True))
        self.assertEqual(self.api("linie", ordner=folder, zustand=state, nr=3)["nr"], 3)
        self.assertIsNone(self.api("menue", ordner=folder, zustand=state, nr=4)["bild"])
        self.assertIn("neuen Strecken", self.refused("bruecke", ordner=folder, zustand=state, nummer=1, nr=5)[0])
        self.api("sichern", ordner=folder, zustand=state)
        self.assertEqual(self.api("oeffnen", ordner=folder)["sicherung"]["zustand"], state)
        self.api("speichern", ordner=folder, zustand=state, stand=got["stand"])
        again = self.api("oeffnen", ordner=folder)
        self.assertEqual((len(again["zustand"]["hindernisse"]), again["zustand"]["einstellungen"]["linie"], again["sicherung"]),
                         (1, "auto", None))
        with fake(BUILD):
            self.assertTrue(self.built(folder)["ok"])
        with mock.patch.object(play, "start") as start:
            start.return_value.wait.side_effect = server.subprocess.TimeoutExpired("x", 1)
            self.assertIn("dann Umbau auf der zweiten Seite", self.api("fahren", ordner=folder)["strecke"])

    def test_no_room_in_the_memory(self):
        got = self.made("CROQUET")
        self.assertIsNone(self.api("folgen", ordner=got["ordner"], zustand=got["zustand"], nr=1)["speicher"])
        self.assertEqual(self.api("folgen", ordner=got["ordner"], zustand=self.with_box(got), nr=2)["speicher"], "8mb")

    def test_the_disc_goes_away(self):
        got = self.made()
        folder, state = got["ordner"], self.with_box(got)
        self.files.clear()
        self.api("speichern", ordner=folder, zustand=state, stand=got["stand"])     # it was read before
        self.server.editor._stock.clear()
        self.server.editor._tracks.clear()
        again = self.api("oeffnen", ordner=folder)
        self.assertIn("Disc", again["notizen"][0])
        self.assertIn("Disc", self.refused("kulisse", ordner=folder)[0])
        again["zustand"]["hindernisse"][0]["hoehe"] = 400
        self.api("form", ordner=folder, zustand=again["zustand"], nr=1)
        self.api("folgen", ordner=folder, zustand=again["zustand"], nr=1)
        self.api("speichern", ordner=folder, zustand=again["zustand"], stand=again["stand"])
        with open(os.path.join(folder, "track.json")) as fh:
            block, = json.load(fh)["blocks"]
        self.assertEqual((block["height"], block["bodenhoehe"]), (400, -300))


class DecorTest(ServerCase):
    """Decor, own pictures and the textures of the template."""
    KEY = "textures", "eigene"

    def png(self, w, h, colour=(200, 100, 0, 255)):
        path = os.path.join(self.tmp, "quelle.png")
        png.write(path, w, h, [[colour] * w] * h)
        with open(path, "rb") as fh:
            return base64.b64encode(fh.read()).decode()

    def files(self, *more):
        return sorted(os.path.join(d, f) for top in (self.folder, os.path.join(self.tmp, "config")) for d, _, fs in os.walk(top)
                      for f in fs)

    def stock(self):
        """The disc holds a template with one texture."""
        self.server.editor._stock.clear()               # the empty one from before
        return mock.patch.object(server.disc, "read_file", return_value=test_trackdir.original())

    def opened(self):
        return self.api("oeffnen", ordner=self.folder)["zustand"]

    def test_what_the_page_is_told(self):
        got = self.api("start")
        self.assertEqual([t["art"] for t in got["teile"]], list(schmuck.PARTS))
        self.assertEqual(got["teile"][3]["masse"]["hoehe"], [200, 4000, 900])
        self.assertEqual(got["muster"][0], {"id": "ziegel", "name": "Ziegel"})

    def test_a_pattern_and_a_part_saved(self):
        state = self.opened()
        got = self.api("muster", ordner=self.folder, name="ziegel", bilder={})
        self.assertEqual(got["stil"], "bild:muster_ziegel")
        state["bilder"]["muster_ziegel"] = got["eintrag"]
        state["einstellungen"]["wand"] = ["bild:muster_ziegel"]
        state["deko"] = [test_schmuck.entry("zaun")]
        stand = self.api("oeffnen", ordner=self.folder)["stand"]
        self.api("speichern", ordner=self.folder, zustand=state, stand=stand)
        again = self.api("oeffnen", ordner=self.folder)
        self.assertEqual([again["zustand"]["bilder"], len(again["zustand"]["deko"])], [{"muster_ziegel": got["eintrag"]}, 1])
        shown = self.api("bilder", ordner=self.folder, bilder=again["zustand"]["bilder"])["bilder"]["bild:muster_ziegel"]
        self.assertEqual((shown["b"], shown["h"], len(base64.b64decode(shown["punkte"]))), (128, 128, 128 * 128 * 4))
        self.assertRegex(shown["farbe"], "^#[0-9a-f]{6}$")
        self.assertTrue(self.api("folgen", ordner=self.folder, zustand=again["zustand"])["gueltig"])
        self.refused("muster", ordner=self.folder, name="ufo")
        self.assertEqual(len(self.api("musterbilder")["muster"]), len(server.muster.NAMES))

    def test_own_pictures(self):
        self.opened()
        got = self.api("bild", ordner=self.folder, name="Mein Bild.jpg", png=self.png(4, 4))
        self.assertEqual(got, {"stil": "bild:mein_bild", "eintrag": {"file": "textures/eigene/mein_bild.png", "size": [4, 4]}})
        other = self.api("bild", ordner=self.folder, name="mein bild", png=self.png(4, 5))
        self.assertEqual(other["stil"], "bild:mein_bild_2")
        # not saved yet, and its file is elsewhere
        third = self.api("bild", ordner=self.folder, name="neu", png=self.png(4, 4), bilder={"neu": {"file": "x.png", "size": [1, 1]}})
        self.assertEqual(third["stil"], "bild:neu_2")
        before = self.files()
        for bad in ("%%%", base64.b64encode(b"\xff\xd8\xff\xe0" + bytes(99)).decode(), ""):
            self.refused("bild", ordner=self.folder, name="kaputt", png=bad)
        head = base64.b64decode(self.png(4, 4))
        large = base64.b64encode(head[:16] + b"\0\0\x13\x88" * 2 + head[24:]).decode()
        self.assertIn("5000 × 5000", self.refused("bild", ordner=self.folder, name="kaputt", png=large)[0])
        self.assertEqual(self.files(), before)

    def test_a_picture_that_is_gone_or_broken(self):
        entries = {n: {"file": "textures/%s.png" % n, "size": [4, 4]} for n in ("weg", "kaputt", "ungenutzt")}
        self.write(dict(track(dict(road.oval(), aussehen={"boden": ["bild:weg"], "wand": ["bild:kaputt"]})), images=entries))
        os.makedirs(os.path.join(self.folder, "textures"))
        with open(os.path.join(self.folder, "textures", "kaputt.png"), "wb") as fh:
            fh.write(b"\x89PNG")
        state = self.opened()
        self.assertEqual(self.api("bilder", ordner=self.folder, bilder=state["bilder"])["bilder"],
                         {"bild:" + n: None for n in entries})
        got = self.api("folgen", ordner=self.folder, zustand=state)
        self.assertFalse(got["gueltig"])
        self.assertEqual([m["text"].split("“")[0] for m in got["fehler"]], ["Das Bild „kaputt", "Das Bild „weg"])
        self.assertIn("weg", " ".join(self.refused("bauen", ordner=self.folder)))

    def test_no_file_outside_the_folder(self):
        self.opened()
        with open(os.path.join(self.root, "geheim.png"), "wb") as fh:
            fh.write(base64.b64decode(self.png(2, 2)))
        for file in ("../geheim.png", os.path.join(self.root, "geheim.png")):
            self.refused("bilder", ordner=self.folder, bilder={"a": {"file": file, "size": [2, 2]}})

    def test_room(self):
        state = self.opened()
        entry = self.api("bild", ordner=self.folder, name="a", png=self.png(128, 128))["eintrag"]
        state["bilder"] = {"a%d" % i: entry for i in range(60)}
        state["deko"] = [test_schmuck.entry("kiste", mitte=(3 + i * .2, -20.0)) for i in range(30)]
        for i, e in enumerate(state["deko"]):
            e["stile"] = {"seiten": "bild:a%d" % (2 * i), "oben": "bild:a%d" % (2 * i + 1)}
        self.assertIsNone(self.api("folgen", ordner=self.folder, zustand=state)["platz"])       # no disc
        with self.stock():
            got = self.api("folgen", ordner=self.folder, zustand=state)
            self.assertFalse(got["gueltig"])
            self.assertIn("Kacheln fehlen", got["fehler"][0]["text"])
            self.api("speichern", ordner=self.folder, zustand=state, stand=self.api("oeffnen", ordner=self.folder)["stand"])
            self.assertIn("Kacheln fehlen", self.refused("bauen", ordner=self.folder)[0])
            state["deko"] = state["deko"][:2]
            got = self.api("folgen", ordner=self.folder, zustand=state)
            self.assertEqual((got["platz"]["belegt"], got["gueltig"]), (17, True))

    def test_textures_of_the_template_are_written_nowhere(self):
        self.opened()
        self.refused("texturen", ordner=self.folder)
        with self.stock():
            before = self.files()
            got = self.api("texturen", ordner=self.folder)["texturen"]
            self.assertEqual(len(base64.b64decode(got[0]["punkte"])), 4 * got[0]["b"] * got[0]["h"])
            self.assertEqual(self.api("texturen", ordner=self.folder)["texturen"], got)
            self.assertEqual([t["kachel"] for t in got if t["kachel"]], [])          # no wall with a picture
            state = self.opened()
            state["deko"] = [test_schmuck.entry("schild")]
            state["deko"][0]["stile"]["bild"] = got[0]["stil"]
            self.assertTrue(self.api("form", ordner=self.folder, zustand=state)["deko"][0]["flaechen"])
            self.assertEqual(self.files(), before)
            self.api("sichern", ordner=self.folder, zustand=state)
            self.api("speichern", ordner=self.folder, zustand=state, stand=self.api("oeffnen", ordner=self.folder)["stand"])
        for path in self.files():
            with open(path, "rb") as fh:
                self.assertNotIn(got[0]["punkte"][:40].encode(), fh.read())
            self.assertFalse(path.endswith(".png"))

    def test_a_backup_from_part_22(self):
        state = self.opened()
        state["deko"] = [test_schmuck.entry("zaun")]
        self.api("speichern", ordner=self.folder, zustand=state, stand=self.api("oeffnen", ordner=self.folder)["stand"])
        o = self.api("oeffnen", ordner=self.folder)
        old = {k: v for k, v in o["zustand"].items() if k not in ("deko", "bilder")}
        old["einstellungen"] = dict(old["einstellungen"], zielzeit=3000)
        store.backup(self.folder, old, o["stand"])
        kept = self.api("oeffnen", ordner=self.folder)["sicherung"]["zustand"]
        self.assertEqual((kept["deko"], kept["bilder"]), (o["zustand"]["deko"], {}))


class ServerTest(ServerCase):
    def test_track_selection(self):
        o = self.api("oeffnen", ordner=self.folder)
        state, ask = o["zustand"], {"ordner": self.folder, "nr": 4}
        a = self.api("menue", zustand=state, **ask)
        self.assertEqual((a["nr"], a["name"], a["laenge"], a["hoechstens"], a["meldungen"]), (4, "OVAL", 4, None, []))
        self.assertEqual(len(base64.b64decode(a["bild"])), 128 * 64 * 3)
        with mock.patch.object(server.disc, "find", side_effect=lambda cue, name: name), \
                mock.patch.object(server.disc, "read_file", side_effect=lambda cue, name: (
                    test_menu.exe() if name == server.menu.EXE else test_menu.mng(room=1800))):
            a = self.api("menue", zustand=state, **ask)
        self.assertEqual((a["hoechstens"], a["meldungen"]), (14, []))
        state["einstellungen"]["menuname"] = "Viel zu lang für den Platz"
        a = self.api("menue", zustand=state, **ask)
        self.assertEqual((a["name"], a["laenge"], len(a["meldungen"])), ("VIEL ZU LANG FUER DEN PLATZ", 27, 1))
        state["einstellungen"]["menubild"] = "fehlt.png"
        a = self.api("menue", zustand=state, **ask)
        self.assertEqual((a["bild"], len(a["meldungen"])), (None, 2))
        for p in state["stuetzen"]:
            p["ort"][0] = p["links"][0] = p["rechts"][0] = 0
        state["einstellungen"]["menubild"] = None
        self.assertIsNone(self.api("menue", zustand=state, **ask)["bild"])

    def test_own_picture(self):
        self.api("oeffnen", ordner=self.folder)
        path = os.path.join(self.tmp, "a.png")
        png.write(path, 4, 2, [[(9, 8, 7, 255)] * 4] * 2)
        with open(path, "rb") as fh:
            good = base64.b64encode(fh.read()).decode()
        self.assertEqual(self.api("menuebild", ordner=self.folder, png=good), {"bild": "menue.png"})
        for bad in "", "%%%", "ABCD":
            self.refused("menuebild", ordner=self.folder, png=bad)
        self.refused("menuebild", ordner=self.tmp, png=good)
        self.assertEqual(sorted(os.listdir(self.folder)), ["menue.png", "track.json"])

    def test_the_menu_of_the_game_names_disc_and_folder(self):
        with mock.patch.dict(os.environ, MMTRACK_CUE=__file__, MMTRACK_GAME=self.game):
            got = self.api("start")["vorschlag"]
        self.assertEqual((got["cue"], got["spiel"]), (__file__, self.game))
        with mock.patch.dict(os.environ, MMTRACK_CUE=__file__ + ".gone"):
            self.assertEqual(self.api("start")["vorschlag"]["cue"], "")

    def test_begin(self):
        got = self.api("start")
        self.assertEqual((got["einstellungen"], got["fehler"]), (self.paths, []))
        self.assertEqual([v["id"] for v in got["vorlagen"]], ["RATMAZE1", "SLICDICE", "TOYSWEEP", "DIY", "SK8BOARD", "FLYONBEE", "JETSKI"])
        self.assertEqual([v["id"] for v in got["vorlagen"] if v["text"]], ["JETSKI"])
        self.assertEqual(got["vorlagen"][0]["name"], "Mice N Easy")
        self.assertEqual(got["grenzen"], {"xy": [500, 32000], "z": [-20000, 0], "breite": [400, 3000], "zielzeit": [1, 9600], "hindernis": [1, 3000], "ueber": [-5000, 5000],
                                          "deko": 500, "halfpipe": {"winkel": [20, 55], "hoehe": [100, 600]}, "raum": {"rand": [800, 6000, 2600], "tiefe": [0, 3000, 60], "moebel": 100, "masse": [40, 20000], "hoehe": [0, 20000]},
                                          "kacheln": {"boden": 256, "wand": 1024, "hinten": 400, "hintenhoch": 90},
                                          "kamera": [2.457, 3.686, 45.0]})

    def test_view_is_remembered(self):
        self.assertEqual(self.api("start")["ansicht"], "beides")
        self.assertEqual(self.api("ansicht", ansicht="3d"), {})
        self.assertEqual(self.api("start")["ansicht"], "3d")
        self.assertEqual(self.api("start")["einstellungen"], self.paths)
        self.api("einrichten", **self.paths)
        self.assertEqual(self.api("start")["ansicht"], "3d")
        for bad in "x", None, 5, ["2d"]:
            self.refused("ansicht", ansicht=bad)
        store.save_settings(dict(self.paths, ansicht=["?"]))
        self.assertEqual(self.api("start")["ansicht"], "beides")

    def test_mode_is_remembered(self):
        self.assertEqual(self.api("start")["modus"], "experte")         # set up before there were modes
        self.assertEqual(self.api("modus", modus="normal"), {})
        self.assertEqual((self.api("start")["modus"], self.api("start")["einstellungen"]), ("normal", self.paths))
        self.api("einrichten", **self.paths)
        self.assertEqual(self.api("start")["modus"], "normal")
        for bad in "x", None, 5, ["einfach"]:
            self.refused("modus", modus=bad)
        for bad in "profi", ["?"], None, {}:
            store.save_settings(dict(self.paths, modus=bad))
            self.assertEqual(self.api("start")["modus"], "experte")
            self.assertEqual(self.api("start")["einstellungen"], self.paths)

    def test_mode_of_who_begins(self):
        store.save_settings({"sprache": "fr", "ansicht": "2d"})         # chosen before anything is set up
        self.assertEqual(self.api("start")["modus"], "einfach")
        self.api("einrichten", **self.paths)
        self.assertEqual(self.api("start")["modus"], "einfach")
        store.save_settings({})
        self.api("modus", modus="normal")
        self.api("einrichten", **self.paths)
        self.assertEqual(self.api("start")["modus"], "normal")

    def test_what_is_usual_is_what_a_new_track_has(self):
        self.assertEqual(self.api("start")["ueblich"], {"breite": 800, "hoehe": 500})

    def test_colours_of_own_pictures(self):
        self.assertEqual(self.api("oeffnen", ordner=self.folder)["farben"], {})
        png.write(os.path.join(self.folder, "rot.png"), 4, 4, [[(200, 40, 20, 255)] * 4] * 4)
        strasse = dict(road.oval(), aussehen={"boden": ["bild:rot", "bild:weg"], "wand": ["farbe:112233", "bild:nix"]})
        self.write(track(strasse, images={"rot": {"file": "rot.png"}, "weg": {"file": "weg.png"}, "a": 5}))
        self.server.editor._open.clear()
        self.assertEqual(self.api("oeffnen", ordner=self.folder)["farben"],
                         {"bild:rot": "#c82814", "bild:weg": "#808080", "bild:nix": "#808080"})

    def test_set_up(self):
        store.save_settings({})
        self.assertIsNone(self.api("start")["einstellungen"])
        self.refused("liste")
        self.assertEqual(len(self.refused("einrichten", cue="x", spiel="y", strecken="z")), 3)
        self.assertEqual(store.settings(), {})
        self.api("einrichten", **dict(self.paths, strecken=os.path.join(self.tmp, "neu")))
        self.assertEqual(self.api("liste"), {"strecken": []})

    def test_folders(self):
        os.makedirs(os.path.join(self.tmp, ".versteckt"))
        got = self.api("ordner", pfad=self.tmp)
        self.assertEqual(got, {"pfad": self.tmp, "eltern": os.path.dirname(self.tmp),
                               "ordner": ["config", os.path.basename(self.root), "spiel"], "cue": ["a.cue"]})
        self.assertEqual(self.api("ordner", pfad="")["pfad"], os.path.expanduser("~"))
        self.assertIsNone(self.api("ordner", pfad="/")["eltern"])
        self.refused("ordner", pfad=os.path.join(self.tmp, "nein"))

    def test_new(self):
        got = self.api("neu", name="Über Stock", vorlage="DIY")
        self.assertEqual((got["name"], got["mod_id"], got["vorlage"]), ("Über Stock", "mmtrack.ueberstock", "DIY"))
        self.assertEqual(got["ordner"], os.path.join(self.root, "Über Stock"))
        self.assertEqual([t["name"] for t in self.api("liste")["strecken"]], ["oval", "Über Stock"])
        self.refused("neu", name="Über Stock", vorlage="DIY")
        self.assertEqual(self.api("neu", name="Über-Stock", vorlage="DIY")["mod_id"], "mmtrack.ueberstock2")
        self.assertEqual(self.api("neu", name="Drei", vorlage="DIY", mod_id="mein.drei")["mod_id"], "mein.drei")
        self.refused("neu", name="Vier", vorlage="DIY", mod_id="mein.drei")
        self.refused("neu", name="Vier", vorlage="DIY", mod_id="../x")
        self.refused("neu", name="Vier", vorlage="HONEY")
        self.refused("neu", name="..", vorlage="DIY")
        self.assertEqual(len(os.listdir(self.root)), 4)

    def test_open_and_draw(self):
        got = self.api("oeffnen", ordner=self.folder)
        self.assertEqual(set(got), {"ordner", "art", "name", "vorlage", "nur_ersatz", "strecke", "mod_id", "stand", "zustand", "notizen", "fremd", "farben",
                                    "form", "sicherung"})
        self.assertEqual((got["name"], got["mod_id"], got["sicherung"]), ("oval", "mmtrack.oval", None))
        self.assertTrue(got["form"]["gueltig"])
        form = self.api("form", ordner=self.folder, zustand=got["zustand"], nr=7)
        self.assertEqual(form.pop("nr"), 7)
        self.assertEqual(form, got["form"])
        more = self.api("folgen", ordner=self.folder, zustand=got["zustand"], nr=8)
        self.assertEqual((more["nr"], len(more["linie"]) > 10, more["teile"]), (8, True, []))
        self.refused("form", ordner=self.folder, zustand={"stuetzen": 5}, nr=1)

    def test_way_round_obstacles(self):
        """Other questions are answered while it is computed."""
        block = {"polygon": [[12000, 24500], [12200, 24500], [12200, 24700], [12000, 24700]], "height": 200}
        self.write(track(road.oval(), blocks=[block]))
        state = self.api("oeffnen", ordner=self.folder)["zustand"]
        self.assertEqual(self.api("folgen", ordner=self.folder, zustand=state, nr=1)["linie"], [])
        self.server.editor.aside.close()
        self.server.editor.aside, got = server.Aside(slow_detour), []
        t = threading.Thread(target=lambda: got.append(self.api("linie", ordner=self.folder, zustand=state, nr=5)))
        t.start()
        time.sleep(.5)
        for _ in range(5):
            before = time.monotonic()
            self.api("form", ordner=self.folder, zustand=state, nr=2)
            self.assertLess(time.monotonic() - before, .1)
        self.assertEqual(got, [])
        t.join()
        self.assertEqual(got, [{"nr": 5, "linie": [[1, 2, 3]], "teile": [], "fehler": [
            {"text": "Hindernis 1 blockiert.", "orte": [[12.1, -24.6]], "stuetzen": [], "hindernisse": [0]}]}])
        self.server.shutdown()
        self.thread.join()
        self.assertEqual(multiprocessing.active_children(), [])

    def test_save(self):
        state = self.moved()
        stand = self.api("oeffnen", ordner=self.folder)["stand"]
        new = self.api("speichern", ordner=self.folder, zustand=state, stand=stand)["stand"]
        self.assertNotEqual(new, stand)
        self.assertEqual(self.api("oeffnen", ordner=self.folder)["zustand"], state)
        self.assertEqual(self.api("speichern", ordner=self.folder, zustand=state, stand=new), {"stand": new})
        self.write(track(dict(road.oval(), zielzeit=2000), blocks=[{"height": 5}]))
        self.assertEqual(self.api("speichern", ordner=self.folder, zustand=state, stand=new), {"konflikt": True})
        self.api("speichern", ordner=self.folder, zustand=state, stand=new, trotzdem=True)
        state["einstellungen"]["zielzeit"] = 2000
        self.assertEqual(self.api("oeffnen", ordner=self.folder)["zustand"], state)
        # what came from outside stays at the next saving too
        state = self.moved(-1)
        self.api("speichern", ordner=self.folder, zustand=state, stand=self.api("oeffnen", ordner=self.folder)["stand"])
        with open(os.path.join(self.folder, "track.json")) as fh:
            self.assertEqual(json.load(fh)["blocks"], [{"height": 5}])

    def test_backup(self):
        state = self.moved()
        self.api("sichern", ordner=self.folder, zustand=state)
        got = self.api("oeffnen", ordner=self.folder)
        self.assertEqual(got["sicherung"], {"zustand": state, "stand": got["stand"]})
        self.api("sicherung_weg", ordner=self.folder)
        self.assertIsNone(self.api("oeffnen", ordner=self.folder)["sicherung"])
        self.api("sichern", ordner=self.folder, zustand=state)
        self.api("speichern", ordner=self.folder, zustand=state, stand=got["stand"])
        self.assertIsNone(self.api("oeffnen", ordner=self.folder)["sicherung"])
        store.backup(self.folder, {"stuetzen": 5}, "x")
        self.assertIsNone(self.api("oeffnen", ordner=self.folder)["sicherung"])

    def test_backup_from_before_there_were_obstacles(self):
        self.write(track(road.oval(), blocks=[{"polygon": [[12000, 24500], [12300, 24500], [12300, 24700], [12000, 24700]], "height": 200}]))
        state = self.moved()
        there = state.pop("hindernisse")
        self.api("sichern", ordner=self.folder, zustand=state)
        got = self.api("oeffnen", ordner=self.folder)
        self.assertEqual(len(there), 1)
        self.assertEqual(got["sicherung"]["zustand"], dict(state, hindernisse=there))

    def test_undo_after_saving(self):
        line = [{"id": i, "x": x, "y": y, "z": -4194} for i, (x, y) in enumerate(((11000, 24600), (15700, 23000), (11000, 19400)))]
        self.write(track(road.oval(), racing_line=line))
        got = self.api("oeffnen", ordner=self.folder)
        before, state = got["zustand"], json.loads(json.dumps(got["zustand"]))
        state["einstellungen"]["linie"] = "auto"
        stand = self.api("speichern", ordner=self.folder, zustand=state, stand=got["stand"])["stand"]
        with fake(BUILD):
            self.built()
        self.api("sichern", ordner=self.folder, zustand=before)
        self.server.editor._open.clear()                    # as after a new start: the backup has it too
        self.assertEqual(self.api("oeffnen", ordner=self.folder)["sicherung"]["zustand"], before)
        self.api("speichern", ordner=self.folder, zustand=before, stand=stand)
        with open(os.path.join(self.folder, "track.json")) as fh:
            self.assertEqual(json.load(fh)["racing_line"], line)

    def test_folder_from_a_stranger(self):
        victim = os.path.join(self.tmp, "opfer", job.VERSION)
        os.makedirs(victim)
        for bad in (os.path.dirname(victim), "../../../opfer"):
            with open(os.path.join(self.folder, "editor.json"), "w") as fh:
                json.dump({"format": 1, "mod_id": bad}, fh)
            self.assertEqual(self.api("oeffnen", ordner=self.folder)["mod_id"], "mmtrack.oval")
            with fake(BUILD):
                self.assertTrue(self.built()["ok"])
            self.assertTrue(os.path.isdir(victim))

    def test_limits(self):
        most = self.api("start")["grenzen"]["zielzeit"][1]
        state = self.api("oeffnen", ordner=self.folder)["zustand"]
        for time_, ask in ((most, self.api), (most + 1, self.refused)):
            state["einstellungen"]["zielzeit"] = time_
            ask("form", ordner=self.folder, zustand=state, nr=1)

    def test_build_and_install(self):
        self.refused("installieren", ordner=self.folder)
        with fake(BUILD):
            got = self.built()
        self.assertTrue(got["ok"])
        self.assertEqual(got["zeilen"][0]["orte"], [[11.0, -24.6]])
        self.assertEqual(self.api("installieren", ordner=self.folder), {
            "ordner": os.path.join(self.game, "mods", "installed", "mmtrack.oval", job.VERSION), "ersetzt_strecke": []})
        self.assertEqual(self.api("installieren", ordner=self.folder), {"vorhanden": True})
        self.api("installieren", ordner=self.folder, ersetzen=True)
        state = self.moved()
        self.api("speichern", ordner=self.folder, zustand=state, stand=self.api("oeffnen", ordner=self.folder)["stand"])
        self.assertIn("bauen", self.refused("installieren", ordner=self.folder, ersetzen=True)[0].lower())
        self.refused("auftrag", auftrag="99")

    def test_as_a_file(self):
        """One file with the package and its pictures in HD, the same bytes every time; the game is not touched."""
        self.assertIn("bauen", self.refused("datei", ordner=self.folder)[0].lower())
        build = BUILD + ("\nhd=os.path.join(sys.argv[2],'paket',sys.argv[4]+'-hd');os.makedirs(hd)\n"
                         "[open(os.path.join(hd,n),'w').close() for n in ('texupload-a.png','notiz.txt')]\n")
        with fake(build):
            self.assertTrue(self.built()["ok"])
        package = os.path.join(self.folder, "paket", "mmtrack.oval", job.VERSION)
        with open(os.path.join(package, "manifest.toml"), "a") as fh:
            fh.write('\n[[requirement]]\nid = "%s"\n' % pack.extra_id(1))
        with open(os.path.join(package, "manifest.toml")) as fh:
            text = fh.read()
        there = os.path.join(self.game, "mods", "installed", "anderes", "1.0.0")
        os.makedirs(there)
        with open(os.path.join(there, "manifest.toml"), "w") as fh:
            fh.write('id = "%s"\n' % pack.extra_id(1))
        got = self.api("datei", ordner=self.folder)["datei"]
        self.assertEqual(os.path.dirname(got), os.path.join(self.folder, "paket"))
        self.assertTrue(got.endswith(".psxmod"))
        with zipfile.ZipFile(got) as z:
            names = z.namelist()
            self.assertIsNone(z.testzip())
            self.assertEqual(z.read("manifest.toml").decode(), text.replace(pack.extra_id(1), pack.extra_id(2)))
        self.assertIn("hd/texupload-a.png", names)
        self.assertFalse([n for n in names if "notiz" in n or n.startswith("/") or ".." in n])
        with open(got, "rb") as fh:
            first = fh.read()
        self.api("datei", ordner=self.folder)
        with open(got, "rb") as fh:
            self.assertEqual(fh.read(), first)
        with open(os.path.join(package, "manifest.toml")) as fh:
            self.assertEqual(fh.read(), text)
        self.assertEqual(os.listdir(os.path.join(self.game, "mods", "installed")), ["anderes"])

    def test_several_in_a_file(self):
        """Every one has to be built as it is saved; the file lies beside the folders of the tracks."""
        other = self.api("neu", name="Zweite", vorlage="RATMAZE1", mod_id="")["ordner"]
        both = [self.folder, other]
        build = ("import os,sys\nf=os.path.join(sys.argv[2],'paket',sys.argv[4],sys.argv[5])\nos.makedirs(f+'/assets')\n"
                 "open(os.path.join(f,'manifest.toml'),'w').write('id = \"x\"\\nname = \"x\"\\n\\n[[target]]\\ngame_id = \"g\"\\n\\n"
                 "[[feature]]\\nid = \"extra-circuit\"\\nname = \"x\"\\n')\n")
        with fake(build):
            self.assertTrue(self.built()["ok"])
            self.assertEqual([self.api("gebaut", ordner=f)["gebaut"] for f in both], [True, False])
            self.assertIn("bauen", self.refused("paket", ordner=both, name="Alle")[0].lower())
            number = self.api("bauen", ordner=other)["auftrag"]
            while not self.api("auftrag", auftrag=number)["fertig"]:
                time.sleep(0.02)
        got = self.api("paket", ordner=both, name=" Alle  Neune ")["datei"]
        self.assertEqual(got, os.path.join(os.path.dirname(self.folder), "Alle Neune.psxmod"))
        with zipfile.ZipFile(got) as z:
            text = z.read("manifest.toml").decode()
        self.assertIn('id = "mmtrack.paket.alleneune"', text)
        self.assertEqual(text.count("[[feature]]"), 2)
        for bad, name in (([self.folder], "A"), ([self.folder] * 2, "A"), (both, "!"), ("x", "A"), ([self.folder, "/etc"], "A")):
            self.refused("paket", ordner=bad, name=name)

    def test_name_of_the_file(self):
        for name, wanted in (("Küstenstraße", "Küstenstraße"), ("a/b\\c: d?", "a b c d"), ("../x", "x"), ("...", "m.y"), ("CON", "m.y"),
                             ("ü" * 200, "ü" * 60)):
            self.assertEqual(job.file_name(name, "m.y"), wanted + ".psxmod")

    def test_large_pictures(self):
        """Those of the build go along with driving and installing; the page says it when the player cannot see them."""
        build = BUILD + ("\nhd=os.path.join(sys.argv[2],'paket',sys.argv[4]+'-hd');os.makedirs(hd)\n"
                         "open(os.path.join(hd,'texupload-a.png'),'w').close()\n")
        with fake(build):
            self.assertTrue(self.built()["hd_aus"])
        self.api("installieren", ordner=self.folder)
        root = os.path.join(self.game, "mods", "texture-packs", "SLES-01921")
        self.assertEqual(os.listdir(os.path.join(root, "replacements", "mmtrack")), ["texupload-a.png"])
        with mock.patch.object(play, "start") as start:
            start.return_value.wait.return_value = 0
            self.api("fahren", ordner=self.folder)
            self.assertEqual(start.call_args.args[-1], os.path.join(self.folder, "paket", "mmtrack.oval-hd"))
        with open(os.path.join(self.game, "mods", "state.toml"), "w") as fh:
            fh.write('[[feature]]\npackage_id = "psx.enhancement.hd-textures"\nid = "hd-textures"\nenabled = true\n')
        with fake(build):
            self.assertFalse(self.built()["hd_aus"])
        with fake(BUILD):
            self.assertFalse(self.built()["hd_aus"])
        self.api("installieren", ordner=self.folder, ersetzen=True)
        self.assertEqual(os.listdir(os.path.join(root, "replacements", "mmtrack")), [])

    def test_drive(self):
        self.refused("fahren", ordner=self.folder)
        with fake(BUILD):
            self.built()
        run = os.path.join(self.tmp, "config", "testspiel")
        with mock.patch.object(play, "start") as start:
            start.return_value.wait.side_effect = server.subprocess.TimeoutExpired("x", 1)
            got = self.api("fahren", ordner=self.folder)
            self.assertEqual(got, {"laeuft": True, "strecke": play.WAYS["RATMAZE1"], "direkt": False})
            start.assert_called_once_with(self.game, self.paths["cue"], os.path.join(
                self.folder, "paket", "mmtrack.oval", job.VERSION), run, "RATMAZE1", None)
            os.makedirs(os.path.join(self.game, "mods", "bundled", "mmr.direct"))
            self.assertTrue(self.api("fahren", ordner=self.folder)["direkt"])
            start.return_value.wait.side_effect = None
            start.return_value.wait.return_value = 1
            self.assertIn("spiel.log", self.refused("fahren", ordner=self.folder)[0])
            start.side_effect = play.PlayError("läuft noch")
            self.assertEqual(self.refused("fahren", ordner=self.folder), ["läuft noch"])

    def test_one_build_at_a_time(self):
        with fake("import time; time.sleep(60)"):
            n = self.api("bauen", ordner=self.folder)["auftrag"]
            self.assertFalse(self.api("auftrag", auftrag=n)["fertig"])
            self.refused("bauen", ordner=self.folder)

    def test_bridge(self):
        self.write(track(synth.eight(lift=0)))
        got = self.api("oeffnen", ordner=self.folder)
        self.assertEqual([(m["kreuzung"], c["fehlt"]) for m, c in zip(got["form"]["fehler"], got["form"]["kreuzungen"])], [(1, 710)])
        asked = {"ordner": self.folder, "stand": got["stand"], "zustand": got["zustand"], "nummer": 1}
        made = self.api("bruecke", nr=4, tauschen=False, **asked)
        self.assertEqual(set(made), {"nr", "zustand"})
        self.assertEqual(made["nr"], 4)
        form = self.api("form", ordner=self.folder, zustand=made["zustand"], nr=5)
        self.assertEqual((form["gueltig"], form["kreuzungen"][0]["fehlt"]), (True, 0))
        swapped = self.api("bruecke", nr=6, tauschen=True, **dict(asked, zustand=made["zustand"]))
        self.assertTrue(self.api("form", ordner=self.folder, zustand=swapped["zustand"], nr=7)["gueltig"])
        for number in 0, 2, "1", None, True, 1.0:
            self.assertEqual(self.api("bruecke", nr=8, tauschen=False, **dict(asked, nummer=number)),
                             {"nr": 8, "fehler": [bruecke.GONE]})
        self.refused("bruecke", ordner=self.folder, zustand={"stuetzen": 5}, nummer=1, nr=9)
        self.api("speichern", ordner=self.folder, zustand=made["zustand"], stand=got["stand"])
        with fake(BUILD):
            self.assertTrue(self.built()["ok"])

    def test_backup_from_before_there_were_storeys(self):
        self.write(track(synth.eight(), blocks=[{"polygon": [[15900, 21900], [16100, 21900], [16100, 22100], [15900, 22100]],
                                                 "height": 200}]))
        state = self.moved(.1)
        for h in state["hindernisse"]:
            del h["unten"]
        self.api("sichern", ordner=self.folder, zustand=state)
        kept = self.api("oeffnen", ordner=self.folder)["sicherung"]["zustand"]
        self.assertEqual([h["darunter"] for h in self.api("form", ordner=self.folder, zustand=kept, nr=1)["hindernisse"]], [False])

    def test_no_build_with_faults(self):
        state = self.moved(60)
        self.api("speichern", ordner=self.folder, zustand=state, stand=self.api("oeffnen", ordner=self.folder)["stand"])
        with mock.patch.object(job, "command", side_effect=AssertionError):
            self.refused("bauen", ordner=self.folder)

    # ---- what is refused

    def test_strangers(self):
        body = json.dumps(dict(name="Fremd", vorlage="DIY")).encode()
        for headers in ({"X_MMTrack": None}, {"X_MMTrack": "falsch"}, {"X_MMTrack": "ü"}, {"Host": "evil.example"},
                        {"Host": "evil.example:%d" % self.port}, {"Host": None}, {"Origin": "http://evil.example"},
                        {"Origin": "null"}, {"Origin": "http://127.0.0.1:1"}):
            self.assertEqual(self.ask("POST", "/api/neu", body, **headers)[0], 403, headers)
            if "Origin" not in headers:
                self.assertEqual(self.ask("GET", "/api/lebt", **headers)[0], 403, headers)
        self.assertEqual(self.ask("GET", "/", Host="evil.example")[0], 403)
        self.assertEqual(os.listdir(self.root), ["oval"])
        self.assertEqual(self.ask("POST", "/api/liste", b"{}", Origin="http://127.0.0.1:%d" % self.port)[0], 200)

    def test_files_of_the_page(self):
        for path in ("/../road.py", "/editor/../road.py", "/road.py", "/api/liste", "/%2e%2e/road.py", "/x"):
            self.assertEqual(self.ask("GET", path)[0], 404, path)
        page = os.path.join(self.tmp, "seite")
        os.makedirs(page)
        with open(os.path.join(page, "index.html"), "w") as fh:
            fh.write("<p>da")
        with mock.patch.object(server, "PAGE", page):
            status, headers, body = self.ask("GET", "/", X_MMTrack=None)
        self.assertEqual((status, body), (200, b"<p>da"))
        self.assertIn("default-src 'self'", headers["Content-Security-Policy"])
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(headers["Content-Type"], "text/html; charset=utf-8")

    def test_other_folders(self):
        outside = os.path.join(self.tmp, "fremd")
        os.makedirs(outside)
        with open(os.path.join(outside, "track.json"), "w") as fh:
            json.dump(track(road.oval()), fh)
        for name in ("oeffnen", "form", "folgen", "linie", "speichern", "sichern", "sicherung_weg", "bauen", "installieren"):
            for folder in (outside, os.path.join(self.root, "..", "fremd"), self.root, "oval", "", None, 5, ["x"]):
                self.refused(name, ordner=folder, zustand={}, nr=1, stand="")

    def test_nonsense(self):
        for body in (b"{", b"\xff", b"[]", b"5", b""):
            self.assertEqual(self.ask("POST", "/api/liste", body)[0], 400, body)
        for size in ("-1", "x", None):
            self.assertEqual(self.ask("POST", "/api/liste", b"{}", Content_Length=size)[0], 400, size)
        self.assertEqual(self.ask("POST", "/api/liste", b" " * server.LARGEST + b"{}")[0], 413)
        self.assertEqual(self.raw("gibtesnicht", {})[0], 404)
        self.assertEqual(self.raw("__init__", {})[0], 404)
        self.refused("neu")
        self.refused("oeffnen")

    def test_own_mistake(self):
        """A fault of the program: a message, and the server goes on."""
        with mock.patch.object(store, "tracks", side_effect=RuntimeError("bumm")), \
                mock.patch.object(server.traceback, "print_exc"):
            status, got = self.raw("liste", {})
        self.assertEqual(status, 500)
        self.assertIn("bumm", got["fehler"][0])
        self.api("liste")


class LifeTest(ServerCase):
    TIMES = {"beat": 0.05, "leave": 0.4, "grace": 0.4}

    def open(self):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        c.request("GET", "/api/lebt", headers={"X-MMTrack": TOKEN})
        r = c.getresponse()
        self.assertEqual((r.status, r.read(1)), (200, b"\n"))
        return c, r

    def ends(self):
        self.thread.join(5)
        self.assertFalse(self.thread.is_alive())

    def test_nobody_comes(self):
        self.ends()

    def test_open_page_keeps_it(self):
        c, r = self.open()
        time.sleep(1.2)
        self.assertTrue(self.thread.is_alive())
        r.close()
        c.close()
        self.ends()

    def test_a_build_keeps_it(self):
        with fake("import time; time.sleep(1.5)"):
            self.api("bauen", ordner=self.folder)
            time.sleep(1)
            self.assertTrue(self.thread.is_alive())
            self.ends()


if __name__ == "__main__":
    unittest.main()
