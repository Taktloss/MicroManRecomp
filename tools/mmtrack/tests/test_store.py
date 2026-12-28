"""Folders, settings and backups of the editor on the disk."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

from mmtrack import pack, project, png, road, store  # noqa: E402
from test_schmuck import entry  # noqa: E402
from test_project import track  # noqa: E402


class StoreTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = os.path.join(tmp.name, 'Meine "Strecken" für ü')
        self.folder = os.path.join(self.root, "oval")
        os.makedirs(self.folder)
        self.path = os.path.join(self.folder, "track.json")
        self.write(track(road.oval()))
        env = mock.patch.dict(os.environ, {"MMTRACK_CONFIG": os.path.join(tmp.name, "config")})
        env.start()
        self.addCleanup(env.stop)

    def write(self, j):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(j, fh, indent=3)                          # as somebody formatted it by hand

    def read(self):
        with open(self.path, "rb") as fh:
            return fh.read()

    def moved(self, p):
        state = p.state()
        state["stuetzen"][2]["ort"][0] += 1.5
        state["stuetzen"] = p.shape(state)["stuetzen"]
        return state

    def test_nothing_changed_nothing_written(self):
        before = self.read(), os.stat(self.path).st_mtime_ns
        p, stamp = store.load(self.folder)
        self.assertEqual(store.save(self.folder, p, p.state(), stamp), stamp)
        self.assertEqual((self.read(), os.stat(self.path).st_mtime_ns), before)
        self.assertEqual(os.listdir(self.folder), ["track.json"])

    def test_save_and_load(self):
        p, stamp = store.load(self.folder)
        state = self.moved(p)
        new = store.save(self.folder, p, state, stamp)
        self.assertNotEqual(new, stamp)
        self.assertEqual(sorted(os.listdir(self.folder)), ["editor.json", "track.json"])
        again, stamp = store.load(self.folder)
        self.assertEqual((again.state(), stamp, again.notes), (state, new, []))
        before = self.read()
        self.assertEqual(store.save(self.folder, again, again.state(), stamp), stamp)
        self.assertEqual(self.read(), before)

    def test_name_alone_is_kept(self):
        p, stamp = store.load(self.folder)
        p.name, p.mod_id = "Mein Oval", "mmtrack.meinoval"
        self.assertEqual(store.save(self.folder, p, p.state(), stamp), stamp)
        p, _ = store.load(self.folder)
        self.assertEqual((p.name, p.mod_id), ("Mein Oval", "mmtrack.meinoval"))

    def test_changed_on_the_disk(self):
        p, stamp = store.load(self.folder)
        state = self.moved(p)
        block = {"polygon": [[1000, 2000], [3000, 2000], [3000, 4000]], "height": 300}
        self.write(track(dict(road.oval(), zielzeit=2000), blocks=[block]))
        before = self.read()
        with self.assertRaises(store.Conflict):
            store.save(self.folder, p, state, stamp)
        self.assertEqual(self.read(), before)
        stamp = store.save(self.folder, p, state, stamp, force=True)
        p, now = store.load(self.folder)
        state["einstellungen"]["zielzeit"] = 2000               # only what was changed here replaces what is there
        self.assertEqual((dict(p.state(), hindernisse=[]), now), (state, stamp))
        self.assertEqual(json.loads(self.read())["blocks"], [block])        # what Blender built meanwhile stays

    def test_a_circuit_changed_here_and_there(self):
        import test_umbau
        orig = test_umbau.circuit()
        j = test_umbau.exported(orig, blocks=[test_umbau.old(3000, 900)])
        self.write(j)

        def load():
            return store.load(self.folder, lambda track: orig)
        p, stamp = load()
        before = self.read()
        self.assertEqual((store.save(self.folder, p, p.state(), stamp), self.read()), (stamp, before))
        state = p.state()
        state["hindernisse"].append(test_umbau.box(4000, 1000))
        state["deko"].append(entry("kiste", mitte=(3.0, -2.0)))
        state["einstellungen"].update(linie="auto", menuname="NEU")
        state.update(tausch={"0008_0000": "bild:a"}, bilder={"a": test_umbau.PICTURE})
        built = test_umbau.old(2000, 900, boden="deck")
        self.write(dict(j, blocks=[test_umbau.old(3000, 900), built], tausch={"0009_0000": "bild:b"}, neues=1,
                        images={"b": test_umbau.PICTURE}, decor=[{"name": "turm", "faces": []}]))
        with self.assertRaises(store.Conflict):
            store.save(self.folder, p, state, stamp)
        stamp = store.save(self.folder, p, state, stamp, force=True)
        got = json.loads(self.read())
        self.assertEqual([b["polygon"][0][0] // 1000 for b in got["blocks"]], [3, 2, 3])
        self.assertEqual((got["blocks"][1], got["blocks"][2]["bodenhoehe"]), (built, -300))
        self.assertEqual((got["linie"], got["neues"], got["menue"], [d["name"] for d in got["decor"]]),
                         ("auto", 1, {"name": "NEU"}, ["turm", "kiste_1"]))
        self.assertEqual(got["tausch"], {"0008_0000": "bild:a", "0009_0000": "bild:b"})
        self.assertEqual(sorted(got["images"]), ["a", "b"])
        self.assertEqual(got["racing_line"], j["racing_line"])
        self.write(track(road.oval()))                          # another kind of track altogether: mine as it is
        store.save(self.folder, p, state, stamp, force=True)
        self.assertNotIn("strasse", json.loads(self.read()))

    def test_mine_or_theirs(self):
        def box(x, **more):
            return dict({"polygon": [[x, 24500], [x + 200, 24500], [x + 200, 24700], [x, 24700]], "height": 200}, **more)
        self.write(track(road.oval(), blocks=[box(12000), box(8000, boden="alt")]))
        p, stamp = store.load(self.folder)
        state = p.state()
        state["hindernisse"][0]["hoehe"] = 150
        self.write(track(road.oval(), blocks=[box(12000), box(9000), box(7000, boden="neu")]))
        store.save(self.folder, p, state, stamp, force=True)
        self.assertEqual(json.loads(self.read())["blocks"], [dict(box(12000), height=150), box(7000, boden="neu")])

    def test_what_blender_made_meanwhile(self):
        line = [{"id": i, "x": x, "y": y, "z": -4194} for i, (x, y) in enumerate(((11000, 24600), (15700, 23000), (11000, 19400)))]
        begin, items = {"x": 10086, "y": 24600, "z": -4194, "angle": 0}, [{"x": 11000, "y": 24500, "z": -4194, "art": 3}]
        theirs = track(dict(road.oval(), teile=items, aussehen={"boden": ["bild:holz"], "wand": ["farbe:111111"]}, neues=1),
                       racing_line=line, start=begin)
        for own in ({}, {"wand": ["farbe:222222"], "teile": "aus"}):
            self.write(track(road.oval()))
            p, stamp = store.load(self.folder)
            state = self.moved(p)
            state["einstellungen"].update(own)
            points = p.result(state)[0]["strasse"]["punkte"]
            self.write(theirs)
            store.save(self.folder, p, state, stamp, force=True)
            j = json.loads(self.read())
            self.assertEqual((j["racing_line"], j["start"], j["strasse"]["neues"]), (line, begin, 1))
            self.assertEqual(j["strasse"]["punkte"], points)
            self.assertEqual(j["strasse"]["aussehen"]["boden"], ["bild:holz"])
            self.assertEqual(j["strasse"]["aussehen"]["wand"], own.get("wand", ["farbe:111111"]))
            self.assertEqual(j["strasse"]["teile"], [] if own else items)

    def test_changed_here_and_there(self):
        line = [{"id": i, "x": x, "y": y, "z": -4194} for i, (x, y) in enumerate(((11000, 24600), (15700, 23000), (11000, 19400)))]
        self.write(track(road.oval(), racing_line=line))
        p, stamp = store.load(self.folder)
        state = p.state()
        state["einstellungen"]["linie"] = "auto"
        self.write(track(road.oval(), racing_line=line[::-1], blocks=[{"height": 5}]))
        store.save(self.folder, p, state, stamp, force=True)
        self.assertNotIn("racing_line", json.loads(self.read()))
        self.assertEqual(json.loads(self.read())["blocks"], [{"height": 5}])

    def test_track_selection_changed_here_and_there(self):
        for there, wanted in (({"bild": "b.png", "x": 1}, {"name": "HIER", "bild": "b.png", "x": 1}), (None, {"name": "HIER"}),
                              (7, {"name": "HIER"})):
            self.write(track(road.oval(), menue={"name": "ALT"}))
            p, stamp = store.load(self.folder)
            state = p.state()
            state["einstellungen"]["menuname"] = "HIER"
            self.write(track(road.oval(), blocks=[], **({} if there is None else {"menue": there}), neu=1))
            store.save(self.folder, p, state, stamp, force=True)
            got = json.loads(self.read())
            self.assertEqual((got["menue"], got["neu"]), (wanted, 1))
        p, stamp = store.load(self.folder)
        self.write(dict(json.loads(self.read()), menue={"name": "DORT"}))
        store.save(self.folder, p, self.moved(p), stamp, force=True)
        self.assertEqual(json.loads(self.read())["menue"], {"name": "DORT"})

    def test_add_picture(self):
        def data(c):
            path = os.path.join(self.folder, "quelle")
            png.write(path, 2, 2, [[(c, 0, 0, 255)] * 2] * 2)
            with open(path, "rb") as fh:
                return fh.read()
        self.assertEqual([store.add_picture(self.folder, data(c)) for c in (1, 2, 1, 2, 3)],
                         ["menue.png", "menue-2.png", "menue.png", "menue-2.png", "menue-3.png"])
        with self.assertRaises(store.ProjectError):
            store.add_picture(self.folder, b"kein Bild")
        self.assertFalse(os.path.exists(os.path.join(self.folder, "menue-4.png")))

    def test_decor_from_both_sides(self):
        turm = {"name": "turm", "faces": [{"v": [[9000, 21000, -4194], [9500, 21000, -4194], [9500, 21000, -5000]]}]}
        self.write(track(road.oval(), decor=[turm]))
        p, stamp = store.load(self.folder)
        first = dict(p.state(), deko=[entry("kiste", mitte=(k, -20.0)) for k in (7.0, 8.0)])
        store.save(self.folder, p, first, stamp)
        p, stamp = store.load(self.folder)
        state = p.state()
        state["deko"][0]["masse"]["hoehe"] = 777
        state["deko"].append(entry("busch"))
        state["bilder"]["hier"] = {"file": "h.png", "size": [4, 4]}
        state["deko"][0]["stile"]["oben"] = "bild:hier"
        j = json.loads(self.read())                                 # Blender: another tower, and the second box moved
        j["decor"].append(dict(turm, name="turm2"))
        j["decor"][2]["faces"][0]["v"][0][0] += 5
        moved = j["decor"][2]["faces"]
        j["images"] = {"dort": {"file": "d.png", "size": [4, 4]}}
        self.write(j)
        with self.assertRaises(store.Conflict):
            store.save(self.folder, p, state, stamp)
        store.save(self.folder, p, state, stamp, force=True)
        j = json.loads(self.read())
        self.assertEqual([d["name"] for d in j["decor"]], ["turm", "kiste_1", "kiste_2_b2", "turm2", "kiste_2", "busch_1"])
        self.assertEqual(j["decor"][2]["faces"], moved)
        self.assertEqual(set(j["images"]), {"hier", "dort"})
        p, stamp = store.load(self.folder)
        self.assertEqual([e["art"] for e in p.state()["deko"]], ["kiste", "kiste", "busch"])
        self.assertFalse(p.changed(p.state()))

    def png(self, w, h, c=9):
        path = os.path.join(self.folder, "quelle")
        png.write(path, w, h, [[(c, 0, 0, 255)] * w] * h)
        with open(path, "rb") as fh:
            return fh.read()

    def test_add_image(self):
        def add(name, data=self.png(4, 4), **more):
            return store.add_image(self.folder, name, data, **more)
        self.assertEqual(add("Müllers Ziegel!.png"), ("muellers_ziegel", {
            "file": "textures/eigene/muellers_ziegel.png", "size": [4, 4]}))
        self.assertEqual([add(n)[0] for n in ("ä ö", "!!!", "", "x" * 40, "Foto.JPG", "../../etc")],
                         ["ae_oe", "bild", "bild", "x" * 32, "foto", "etc"])
        other = self.png(5, 5)
        self.assertEqual([add("bild", other)[0], add("bild", other)[0], add("bild")[0], add("x" * 32, other)[0]],
                         ["bild_2", "bild_2", "bild", "x" * 30 + "_2"])
        self.assertEqual(add("lang", self.png(300, 10))[1]["size"], [256, 9])
        self.assertEqual(add("mauer", taken={"mauer": {"file": "textures/mauer.png", "size": [4, 4]}})[0], "mauer_2")

    def test_add_image_small_in_the_game(self):
        path = os.path.join(self.folder, "gross.png")
        png.write_raw(path, 512, 256, [bytes(512 * 4)] * 256, 9)
        with open(path, "rb") as fh:
            name, entry = store.add_image(self.folder, "Gross", fh.read(), side=64)
        self.assertEqual(entry, {"file": "textures/eigene/gross.png", "size": [64, 32], "seite": 64})
        self.assertEqual(png.size(os.path.join(self.folder, entry["file"])), (512, 256))

    def test_add_image_that_is_none(self):
        good = self.png(4, 4)
        for data in (b"", b"\xff\xd8\xff\xe0" + bytes(100), good[:40], good[:16] + b"\0\0\x13\x88" * 2 + good[24:]):
            with self.assertRaises(store.ProjectError):
                store.add_image(self.folder, "bild", data)
        self.assertFalse(os.path.exists(os.path.join(self.folder, "textures", "eigene", "bild.png")))

    def test_add_pattern(self):
        got = store.add_pattern(self.folder, "karo")
        self.assertEqual(got, ("muster_karo", {"file": "textures/eigene/muster_karo.png", "size": [128, 32]}))
        self.assertEqual(store.add_pattern(self.folder, "karo"), got)
        self.assertEqual(os.listdir(os.path.join(self.folder, "textures", "eigene")), ["muster_karo.png"])

    def test_deleted_or_broken_on_the_disk(self):
        p, stamp = store.load(self.folder)
        for text in (None, b"{"):
            os.remove(self.path)
            if text:
                with open(self.path, "wb") as fh:
                    fh.write(text)
            with self.assertRaises(store.Conflict):
                store.save(self.folder, p, self.moved(p), stamp)
            store.save(self.folder, p, self.moved(p), stamp, force=True)
            self.assertEqual(store.load(self.folder)[0].state(), self.moved(p))

    def test_files_that_cannot_be_read(self):
        for text in (b"{", b"\xff\xfe", b"[]"):
            with open(self.path, "wb") as fh:
                fh.write(text)
            with self.assertRaises(project.ProjectError):
                store.load(self.folder)
        os.remove(self.path)
        with self.assertRaises(project.ProjectError):
            store.load(self.folder)

    def test_broken_side_file(self):
        with open(os.path.join(self.folder, "editor.json"), "wb") as fh:
            fh.write(b"\xff{")
        self.assertEqual(len(store.load(self.folder)[0].notes), 1)

    def test_tracks(self):
        os.makedirs(os.path.join(self.root, "umbau"))
        with open(os.path.join(self.root, "umbau", "track.json"), "w") as fh:
            json.dump({"track": "DIY", "lists": []}, fh)
        os.makedirs(os.path.join(self.root, "kaputt"))
        with open(os.path.join(self.root, "kaputt", "track.json"), "w") as fh:
            fh.write("{")
        os.makedirs(os.path.join(self.root, "leer"))
        p, stamp = store.load(self.folder)
        p.name = "Mein Oval"
        store.save(self.folder, p, p.state(), stamp)
        self.assertEqual(store.tracks(self.root), [
            {"ordner": self.folder, "name": "Mein Oval", "vorlage": "RATMAZE1", "art": "neu"},
            {"ordner": os.path.join(self.root, "umbau"), "name": "umbau", "vorlage": "DIY", "art": "umbau"}])
        self.assertEqual(store.tracks(os.path.join(self.root, "gibt es nicht")), [])

    def test_names(self):
        self.assertEqual(store.mod_id("Über Stock & Stein"), "mmtrack.ueberstockstein")
        self.assertEqual(store.mod_id("Straße 2"), "mmtrack.strasse2")
        for bad in ("", "!!", "日本"):
            with self.assertRaises(project.ProjectError):
                store.mod_id(bad)
        self.assertEqual(store.folder_name(" Über Stock & Stein "), "Über Stock & Stein")
        for name in ("../x", "a/b", "C:\\x", "..x", "a\nb", "x" * 99, "a. "):
            got = store.folder_name(name)
            self.assertEqual(os.path.basename(got), got)
            self.assertNotRegex(got, r'[/\\:*?"<>|\x00-\x1f]|^\.|[. ]$')
            self.assertLessEqual(len(got), 60)
        for bad in ("", "..", "/", " . "):
            with self.assertRaises(project.ProjectError):
                store.folder_name(bad)

    def test_backup(self):
        p, stamp = store.load(self.folder)
        self.assertIsNone(store.backup_of(self.folder))
        store.backup(self.folder, self.moved(p), stamp)
        self.assertEqual(store.backup_of(self.folder), {"zustand": self.moved(p), "stand": stamp, "vonhand": {}})
        self.assertEqual(os.listdir(self.folder), ["track.json"])
        store.drop_backup(self.folder)
        store.drop_backup(self.folder)
        self.assertIsNone(store.backup_of(self.folder))

    def test_settings(self):
        self.assertEqual(store.settings(), {})
        store.save_settings({"cue": "a", "spiel": "b", "strecken": "ü"})
        self.assertEqual(store.settings(), {"cue": "a", "spiel": "b", "strecken": "ü"})
        with open(os.path.join(store.config_dir(), "editor.json"), "w") as fh:
            fh.write("[")
        self.assertEqual(store.settings(), {})

    def test_check_settings(self):
        game, cue = os.path.join(self.root, "spiel"), os.path.join(self.root, "a.cue")
        got = store.check_settings(cue, game, self.root)
        self.assertEqual(len(got), 2)
        os.makedirs(os.path.join(game, "mods"))
        self.assertEqual(len(store.check_settings(cue, game, self.root)), 2)            # no program
        for name in (store.PROGRAM, "game.toml"):
            open(os.path.join(game, name), "w").close()
        open(cue, "w").close()
        with mock.patch.object(store.disc, "image_sha256", return_value="00"):
            got = store.check_settings(cue, game, self.root)
            self.assertEqual(len(got), 1)
            self.assertIn("Disc", got[0])
        with mock.patch.object(store.disc, "image_sha256", return_value=pack.PAL_DISC_SHA256):
            self.assertEqual(store.check_settings(cue, game, self.root), [])
            self.assertEqual(store.check_settings(cue, game, os.path.join(self.root, "neu")), [])
            self.assertEqual(len(store.check_settings(cue, game, "strecken")), 1)       # no full path
            self.assertEqual(len(store.check_settings(cue, game, self.path)), 1)        # a file


if __name__ == "__main__":
    unittest.main()
