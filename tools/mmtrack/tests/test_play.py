"""Driving a track in a game folder of its own."""
import hashlib
import json
import os
import sys
import tempfile
import time
import tomllib
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

from mmtrack import base, disc, menu, play, store  # noqa: E402
from test_job import FEATURE, package  # noqa: E402

STATE = """format_version = 2

[quick_mods]
"mmr.cheats" = true

[[package]]
id = "mmr.cheats"
version = "1.0.0"

[[package]]
id = "mmtrack.oval"
version = "2.0.0"

[[package]]
id = "test.v5"

[[feature]]
package_id = "mmr.cheats"
id = "secret-options"
enabled = true
[feature.values]
art = "[[feature]]"

[[feature]]
package_id = "test.v5"
id = "circuit-ratmaze1"
enabled = true

[[feature]]
package_id = "test.v5"
id = "circuit-diy"
"""
RAM8 = FEATURE + '[[requirement]]\nfeature = "circuit-ratmaze1"\npackage = "mmr.ram8"\nrequires_feature = "heap8"\n'
GAME = """#!%s
import json, os, sys, time
json.dump([sys.argv[1:], os.getcwd()], open("aufruf.json.neu", "w")); os.rename("aufruf.json.neu", "aufruf.json")
print("hallo", flush=True)
while not os.path.exists("ende"): time.sleep(0.02)
""" % sys.executable


def on(text):
    return {(f["package_id"], f["id"]): f["enabled"] for f in tomllib.loads(text)["feature"]}


def options(text):
    return {(f["package_id"], f["id"]): f.get("values") for f in tomllib.loads(text)["feature"]}


class StateTest(unittest.TestCase):
    def test_only_the_own_circuit(self):
        text = play.state_for(STATE, "mmtrack.oval", "circuit-ratmaze1", False)
        self.assertEqual(on(text), {("mmr.cheats", "secret-options"): True, ("test.v5", "circuit-ratmaze1"): False,
                                    ("test.v5", "circuit-diy"): False, ("mmtrack.oval", "circuit-ratmaze1"): True})
        j = tomllib.loads(text)
        self.assertEqual(j["feature"][0], tomllib.loads(STATE)["feature"][0])
        self.assertEqual(j["quick_mods"], {"mmr.cheats": True})
        self.assertEqual({p["id"]: p.get("version") for p in j["package"]},
                         {"mmr.cheats": "1.0.0", "mmtrack.oval": "1.0.0", "test.v5": None})
        self.assertEqual(play.state_for(text, "mmtrack.oval", "circuit-ratmaze1", False), text)

    def test_more_memory(self):
        off = STATE + '\n[[feature]]\npackage_id = "mmr.ram8"\nid = "heap8"\nenabled = false\n'
        for text in ("", off):
            got = on(play.state_for(text, "mmtrack.oval", "circuit-diy", True))
            self.assertTrue(got["mmr.ram8", "heap8"] and got["psx.enhancement.8mb-ram", "8mb-ram"])

    def test_nothing_or_broken(self):
        for text in ("", "kaputt [", "[[feature]]\nid = 5\n", "feature = 5", "[[package]]\nenabled = maybe"):
            got = tomllib.loads(play.state_for(text, "mmtrack.oval", "circuit-diy", False))
            self.assertEqual((got["format_version"], got["feature"][-1]["enabled"]), (2, True), text)

    def test_direct_start(self):
        text = play.state_for(STATE, "a.b", "circuit-slicdice", False, track="SLICDICE")
        self.assertTrue(on(text)["mmr.direct", "direct"])
        self.assertEqual(options(text)["mmr.direct", "direct"], {"track": "8"})
        self.assertEqual(options(text)["psx.enhancement.cd-speed", "cd-speed"], {"multiplier": "8"})
        self.assertEqual(options(text)["mmr.cheats", "secret-options"], {"art": "[[feature]]"})
        self.assertEqual(play.state_for(text, "a.b", "circuit-slicdice", False, track="SLICDICE"), text)
        # another circuit after it, and what stood there of the own language stays
        text = text.replace('track = "8"', 'andere = "1"\ntrack = "8"')
        self.assertEqual(options(play.state_for(text, "a.b", "circuit-diy", False, track="DIY"))["mmr.direct", "direct"],
                         {"andere": "1", "track": "11"})
        for text in ("", "kaputt ["):
            self.assertEqual(options(play.state_for(text, "a.b", "circuit-diy", False, track="DIY"))[
                "mmr.direct", "direct"], {"track": "11"})
        self.assertNotIn("mmr.direct", play.state_for("", "a.b", "circuit-slicdice", False))

    def test_the_language_of_the_player_stays(self):
        mine = ('[[feature]]\npackage_id = "mmr.direct"\nid = "skip-intro"\nenabled = true\n'
                '[feature.values]\nlanguage = "german"\n')
        text = play.state_for(mine, "a.b", "circuit-diy", False, track="DIY")
        self.assertEqual(options(text)["mmr.direct", "skip-intro"], {"language": "german"})
        self.assertTrue(on(text)["mmr.direct", "skip-intro"])

    @unittest.skipUnless(os.environ.get("CUE"), "needs the disc")
    def test_the_numbers_of_the_circuits(self):
        cue = os.environ["CUE"]
        self.assertEqual(play.TRACKS, tuple(n[3] for n in menu._names(disc.read_file(cue, disc.find(cue, menu.EXE)))))

    def test_a_way_for_every_template(self):
        self.assertEqual(set(play.WAYS) | {"FLYONBEE", "JETSKI"}, set(base.TEMPLATES))      # there the name alone has to do
        self.assertEqual(play.way("DIY", "X"), play.WAYS["DIY"])
        self.assertTrue(play.way("BATH", "SOAP DODGERS").endswith("dann SOAP DODGERS."))
        self.assertTrue(play.way("DIY", "KEKSE", True).endswith("dann KEKSE auf der zweiten Seite (L1 oder R1)."))


@unittest.skipIf(sys.platform == "win32", "needs a program without an ending")
class PlayTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.game, self.run = os.path.join(tmp.name, "Spiel ü"), os.path.join(tmp.name, "config", "testspiel")
        for path, text in ((store.PROGRAM, GAME), ("game.toml", ""), ("settings.toml", "a = 1"), ("input.ini", "i"),
                           ("disc.cfg", "d"), ("psx_last_run_report.json", "{}"), ("saves/card1.mcd", "karte"),
                           ("overlay_captures.json", "{}"), ("cache/x/y", "cache"), ("mods/state.toml", STATE),
                           ("mods/bundled/mmr.cheats/1.0.0/manifest.toml", "b"),
                           ("mods/installed/test.v5/1.0.0/manifest.toml", "v5"),
                           ("mods/installed/mmtrack.oval/2.0.0/manifest.toml", "alt")):
            path = os.path.join(self.game, path)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        os.chmod(os.path.join(self.game, store.PROGRAM), 0o755)
        self.package = package(os.path.join(tmp.name, "paket"), "mmtrack.oval")
        self.tmp = tmp.name

    def sums(self):
        out = {}
        for d, _, files in os.walk(self.game):
            for n in files:
                with open(os.path.join(d, n), "rb") as fh:
                    out[os.path.join(d, n)] = hashlib.sha256(fh.read()).hexdigest()
        return out

    def there(self, *path):
        with open(os.path.join(self.run, *path), encoding="utf-8") as fh:
            return fh.read()

    def test_folder(self):
        before = self.sums()
        play.prepare(self.game, self.package, self.run)
        self.assertEqual(set(os.listdir(self.run)), {store.PROGRAM, "game.toml", "settings.toml", "input.ini", "disc.cfg",
                                                     "cache", "mods", "karten"})
        for name, linked in ((store.PROGRAM, True), ("cache", True), ("settings.toml", False), ("input.ini", False),
                             ("disc.cfg", False), ("mods", False), ("mods/state.toml", False)):
            self.assertEqual(os.path.islink(os.path.join(self.run, name)), linked, name)
        self.assertEqual(self.there("mods", "bundled", "mmr.cheats", "1.0.0", "manifest.toml"), "b")
        self.assertEqual(self.there("mods", "installed", "test.v5", "1.0.0", "manifest.toml"), "v5")
        self.assertEqual(os.listdir(os.path.join(self.run, "mods", "installed", "mmtrack.oval")), ["1.0.0"])
        self.assertTrue(on(self.there("mods", "state.toml"))["mmtrack.oval", "circuit-ratmaze1"])
        # again: the cards stay, what else lies there goes, and links are not followed
        foreign = os.path.join(self.tmp, "fremd")
        os.makedirs(foreign)
        open(os.path.join(foreign, "wichtig"), "w").close()
        os.symlink(foreign, os.path.join(self.run, "verweis"))
        os.symlink(foreign, os.path.join(self.run, "mods", "verweis"))
        for name in ("settings.toml", "rest", os.path.join("karten", "card1.mcd")):
            with open(os.path.join(self.run, name), "w") as fh:
                fh.write("neu")
        play.prepare(self.game, self.package, self.run)
        self.assertEqual((self.there("karten", "card1.mcd"), self.there("settings.toml")), ("neu", "a = 1"))
        self.assertFalse(os.path.lexists(os.path.join(self.run, "rest")) or
                         os.path.lexists(os.path.join(self.run, "verweis")))
        self.assertEqual(os.listdir(foreign), ["wichtig"])
        self.assertEqual(self.sums(), before)

    def test_more_memory_from_the_package(self):
        play.prepare(self.game, package(os.path.join(self.tmp, "gross"), "mmtrack.gross", RAM8), self.run)
        self.assertTrue(on(self.there("mods", "state.toml"))["mmr.ram8", "heap8"])

    def test_beside_the_originals_needs_a_game_that_can(self):
        extra = 'id = "mmtrack.dazu"\n\n[[feature]]\nid = "extra-circuit"\n\n[[plugin]]\nfeature = "extra-circuit"\nid = "mmr.extra.01"\n'
        built = package(os.path.join(self.tmp, "dazu"), "mmtrack.dazu", extra)
        with self.assertRaisesRegex(play.PlayError, "neuere Fassung"):
            play.prepare(self.game, built, self.run)
        os.makedirs(os.path.join(self.game, "mods", "bundled", "mmr.extra"))
        play.prepare(self.game, built, self.run)

    def test_a_game_with_the_direct_start(self):
        self.assertFalse(play.direct(self.game))
        play.prepare(self.game, self.package, self.run, "RATMAZE1")
        self.assertNotIn("mmr.direct", self.there("mods", "state.toml"))
        os.makedirs(os.path.join(self.game, "mods", "bundled", "mmr.direct", "1.0.0"))
        before = self.sums()
        self.assertTrue(play.direct(self.game))
        play.prepare(self.game, self.package, self.run, "RATMAZE1")
        self.assertEqual(options(self.there("mods", "state.toml"))["mmr.direct", "direct"], {"track": "32"})
        self.assertEqual(self.sums(), before)

    def test_textures(self):
        """The large pictures of the track beside those of the player, whose folder stays as it is."""
        real = os.path.join(self.game, "mods", "texture-packs", "SLES-01921")
        for path in ("replacements/tief/texupload-x.png", "replacements/mmtrack/texupload-a.png", "replacements/texupload-b.png", "config.yaml", "dumps/d.png", "fremd/gross.bin"):
            os.makedirs(os.path.dirname(os.path.join(real, path)), exist_ok=True)
            with open(os.path.join(real, path), "w") as fh:
                fh.write("echt")
        hd = os.path.join(self.tmp, "hd")
        os.mkdir(hd)
        for name in ("texupload-a.png", "texupload-b.png", "LIESMICH.txt"):
            with open(os.path.join(hd, name), "w") as fh:
                fh.write("neu")
        state = os.path.join(self.game, "mods", "state.toml")
        with open(state, "a") as fh:
            fh.write('\n[[feature]]\npackage_id = "psx.enhancement.hd-textures"\nid = "hd-textures"\nenabled = true\n'
                     '[feature.values]\nenlarge = "2x"\n[feature.resources]\npack = "%s"\n' % real)
        before = self.sums(), {d: os.stat(d).st_mtime_ns for d, _, _ in os.walk(real)}
        for own, want in ((hd, {"tief/texupload-x.png": "echt", "mmtrack/texupload-a.png": "neu", "mmtrack/texupload-b.png": "neu"}),
                          (None, {"tief/texupload-x.png": "echt", "texupload-b.png": "echt"})):
            play.prepare(self.game, self.package, self.run, hd=own)
            there, got = os.path.join(self.run, "mods", "texture-packs", "SLES-01921"), {}
            for d, _, names in os.walk(os.path.join(there, "replacements")):        # as the game does: not into linked folders
                for n in names:
                    with open(os.path.join(d, n)) as fh:
                        got[os.path.relpath(os.path.join(d, n), os.path.join(there, "replacements"))] = fh.read()
            self.assertEqual(got, want)
            self.assertTrue(os.path.exists(os.path.join(there, "config.yaml")))
            self.assertFalse(os.path.exists(os.path.join(there, "fremd")))          # not everything beside it
            text = self.there("mods", "state.toml")
            self.assertEqual(options(text)["psx.enhancement.hd-textures", "hd-textures"], {"enlarge": "2x"})
            self.assertNotIn("feature.resources", text)
        self.assertEqual((self.sums(), {d: os.stat(d).st_mtime_ns for d, _, _ in os.walk(real)}), before)

    def test_beside_the_originals(self):
        with open(os.path.join(self.package, "manifest.toml"), "w") as fh:
            fh.write('[[feature]]\nid = "extra-circuit"\n[[plugin]]\nid = "mmr.extra.04"\n')
        with open(os.path.join(self.game, "mods", "state.toml"), "a") as fh:
            fh.write('\n[[feature]]\npackage_id = "x.other"\nid = "extra-circuit"\nenabled = true\n')
        os.makedirs(os.path.join(self.game, "mods", "bundled", "mmr.extra"))
        for direct, start in (False, "0"), (True, "4"):
            if direct:
                os.makedirs(os.path.join(self.game, "mods", "bundled", "mmr.direct"))
            play.prepare(self.game, self.package, self.run, "RATMAZE1")
            text = self.there("mods", "state.toml")
            state = on(text)
            self.assertEqual((state["mmtrack.oval", "extra-circuit"], state["x.other", "extra-circuit"],
                              state["test.v5", "circuit-ratmaze1"], state["mmr.extra", "page"]), (True, False, False, True))
            values = next(f for f in tomllib.loads(text)["feature"] if f["package_id"] == "mmr.extra")["values"]
            self.assertEqual(values, {"start": start})

    def test_without_state(self):
        os.remove(os.path.join(self.game, "mods", "state.toml"))
        play.prepare(self.game, self.package, self.run)
        self.assertEqual(on(self.there("mods", "state.toml")), {("mmtrack.oval", "circuit-ratmaze1"): True})

    def test_never_in_the_game_itself(self):
        before = self.sums()
        for run in (self.game, os.path.join(self.game, "test"), self.tmp):
            with self.assertRaises(play.PlayError):
                play.prepare(self.game, self.package, run)
        self.assertEqual(self.sums(), before)

    def wait(self, ok):
        for _ in range(300):
            if ok():
                return
            time.sleep(0.02)
        self.fail("does not happen")

    def test_start(self):
        self.assertFalse(play.running(self.run))
        cue = os.path.join(self.tmp, "a b.cue")
        p = play.start(self.game, cue, self.package, self.run)
        try:
            self.wait(lambda: os.path.exists(os.path.join(self.run, "aufruf.json")))
            args, cwd = json.loads(self.there("aufruf.json"))
            self.assertEqual(args, ["--no-launcher", "--game", "game.toml", "--disc", cue, "--memcard-dir",
                                    os.path.join(self.run, "karten")])
            self.assertEqual(os.path.realpath(cwd), os.path.realpath(self.run))
            self.assertTrue(play.running(self.run))
            with self.assertRaises(play.PlayError):
                play.start(self.game, cue, self.package, self.run)
            kept, play._games[:] = play._games[:], []       # as after a new start of the editor
            if sys.platform == "linux":
                self.assertTrue(play.running(self.run))
            play._games[:] = kept
        finally:
            open(os.path.join(self.run, "ende"), "w").close()
            p.wait(10)
        self.wait(lambda: not play.running(self.run))
        self.assertEqual(self.there("spiel.log"), "hallo\n")


if __name__ == "__main__":
    unittest.main()
