"""Building a package in a process of its own, and installing it."""
import os
import shutil
import sys
import tempfile
import time
import tomllib
import unittest
import zipfile
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

from mmtrack import job, pack  # noqa: E402

FEATURE = '[[feature]]\nid = "circuit-ratmaze1"\nname = "Oval"\n'
STATE = """format_version = 2
[[feature]]
package_id = "%s"
id = "circuit-ratmaze1"
enabled = %s
"""


def package(root, mod_id, text=FEATURE):
    folder = os.path.join(root, mod_id, job.VERSION)
    os.makedirs(os.path.join(folder, "assets"))
    with open(os.path.join(folder, "manifest.toml"), "w", encoding="utf-8") as fh:
        fh.write(text)
    return folder


def fake(text):
    """In the place of job.command: a program that does what text says."""
    return mock.patch.object(job, "command", lambda *a: [sys.executable, "-c", text, *a])


def wait(j):
    for _ in range(400):
        if j.status()["fertig"]:
            return j.status()
        time.sleep(0.02)
    raise AssertionError("never ends")


class JobTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name

    def job(self, folder="oval"):
        folder = os.path.join(self.root, folder)
        os.makedirs(folder, exist_ok=True)
        return job.Job("a.cue", folder, "RATMAZE1", "mmtrack.oval", "1.0.0", 'Mein "Oval" ü')

    def test_command(self):
        got = job.command("/d/a b.cue", "/s/ü \"x\"", "DIY", "mmtrack.x", "1.0.0", "--version")
        self.assertEqual(got, [sys.executable, "-m", "tools.mmtrack", "pack", "/d/a b.cue", "DIY", "/s/ü \"x\"",
                               "--out=" + os.path.join("/s/ü \"x\"", "paket"), "--id=mmtrack.x", "--version=1.0.0",
                               "--name=--version"])

    def test_only_below_the_track_folder(self):
        victim = os.path.join(self.root, "opfer")
        os.makedirs(os.path.join(victim, "1.0.0"))
        os.makedirs(os.path.join(self.root, "oval", "paket"))
        os.symlink(victim, os.path.join(self.root, "oval", "paket", "mmtrack.oval"))
        with fake("pass"):
            for mod_id in (victim, "../../opfer", "mmtrack.oval"):
                with self.assertRaises(ValueError):
                    job.Job("a.cue", os.path.join(self.root, "oval"), "RATMAZE1", mod_id, "1.0.0", "x")
        self.assertTrue(os.path.isdir(os.path.join(victim, "1.0.0")))

    def test_success(self):
        text = ("import os,sys\nf=os.path.join(sys.argv[2],'paket',sys.argv[4],sys.argv[5])\nos.makedirs(f)\n"
                "open(os.path.join(f,'manifest.toml'),'w').close()\nprint('Grüße');print(sys.argv[6])")
        with fake(text):
            j = self.job('ein "Ordner" für ü')
            got = wait(j)
        self.assertEqual((got["fertig"], got["ok"], got["zeilen"]), (True, True, ["Grüße", 'Mein "Oval" ü']))
        self.assertTrue(os.path.isfile(os.path.join(got["paket"], "manifest.toml")))

    def test_failure(self):
        old = package(os.path.join(self.root, "oval", "paket"), "mmtrack.oval")
        with fake("import sys; print('Fehler: ü', file=sys.stderr); sys.exit(2)"):
            got = wait(self.job())
        self.assertEqual(got, {"fertig": True, "ok": False, "zeilen": ["Fehler: ü"], "paket": None, "hd": None})
        self.assertFalse(os.path.exists(old))           # nobody drives the package of before by mistake

    def test_large_pictures_of_the_build(self):
        text = ("import os,sys\nf=os.path.join(sys.argv[2],'paket',sys.argv[4],sys.argv[5])\nos.makedirs(f)\n"
                "open(os.path.join(f,'manifest.toml'),'w').close()\n")
        with fake(text + "os.mkdir(os.path.join(sys.argv[2],'paket',sys.argv[4]+'-hd'))"):
            got = wait(self.job())
        self.assertEqual(got["hd"], os.path.join(self.root, "oval", "paket", "mmtrack.oval-hd"))
        with fake(text):
            self.assertIsNone(wait(self.job())["hd"])                   # those of the build before are gone

    def test_success_without_a_package(self):
        with fake("pass"):
            self.assertFalse(wait(self.job())["ok"])

    def test_runs_and_is_stopped(self):
        with fake("import time; print('da', flush=True); time.sleep(60)"):
            j = self.job()
            self.assertFalse(j.status()["fertig"])
            j.stop()
            self.assertFalse(wait(j)["ok"])


class InstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.game, self.installed = os.path.join(tmp.name, "spiel"), os.path.join(tmp.name, "spiel", "mods", "installed")
        os.makedirs(os.path.join(self.game, "mods", "bundled", "mmr.extra"))
        self.built = package(os.path.join(tmp.name, "paket"), "mmtrack.oval")

    def text(self, mod_id):
        with open(os.path.join(self.installed, mod_id, job.VERSION, "manifest.toml"), encoding="utf-8") as fh:
            return fh.read()

    def test_new_and_again(self):
        got = job.install(self.built, self.game)
        self.assertEqual(got, {"ordner": os.path.join(self.installed, "mmtrack.oval", job.VERSION), "ersetzt_strecke": []})
        self.assertEqual(self.text("mmtrack.oval"), FEATURE)
        with open(os.path.join(self.built, "manifest.toml"), "a") as fh:
            fh.write("# neu\n")
        open(os.path.join(got["ordner"], "alt"), "w").close()
        with self.assertRaises(job.Exists):
            job.install(self.built, self.game)
        self.assertEqual(self.text("mmtrack.oval"), FEATURE)
        job.install(self.built, self.game, replace=True)
        self.assertEqual(self.text("mmtrack.oval"), FEATURE + "# neu\n")
        self.assertFalse(os.path.exists(os.path.join(got["ordner"], "alt")))
        self.assertEqual(sorted(os.listdir(os.path.join(self.game, "mods"))), ["bundled", "installed"])     # nothing left behind

    def hd(self, mod_id, **files):
        folder = os.path.join(os.path.dirname(self.game), mod_id + "-hd")
        os.makedirs(folder, exist_ok=True)
        os.makedirs(os.path.join(self.installed, mod_id), exist_ok=True)
        for name in os.listdir(folder):
            os.remove(os.path.join(folder, name))
        for name, text in files.items():
            with open(os.path.join(folder, "texupload-%s.png" % name), "w") as fh:
                fh.write(text)
        with open(os.path.join(folder, "LIESMICH.txt"), "w") as fh:
            fh.write("lies")
        return folder

    def large(self, root=None):
        root = root or os.path.join(self.game, "mods", "texture-packs", "SLES-01921", "replacements")
        out = {}
        for d, _, names in os.walk(root):
            for n in names:
                with open(os.path.join(d, n)) as fh:
                    out[os.path.relpath(os.path.join(d, n), root)] = fh.read()
        return out

    def test_large_pictures_of_two_tracks(self):
        both, one, two = "mmtrack/texupload-ab.png", "mmtrack/texupload-a.png", "mmtrack/texupload-b.png"
        self.assertEqual(job.install_hd(None, self.game, "a.a"), 0)
        self.assertFalse(os.path.exists(os.path.join(self.game, "mods", "texture-packs")))
        self.assertEqual(job.install_hd(self.hd("a.a", ab="1", a="2"), self.game, "a.a"), 2)
        self.assertEqual(job.install_hd(self.hd("a.b", ab="1", b="3"), self.game, "a.b"), 2)
        self.assertEqual(self.large(), {both: "1", one: "2", two: "3"})
        foreign = os.path.join(self.game, "mods", "texture-packs", "SLES-01921", "replacements")
        for path in ("texupload-ab.png", "mmtrack/texupload-fremd.png", "mmtrack/texupload-neu.png"):
            with open(os.path.join(foreign, path), "w") as fh:
                fh.write("fremd")
        rest = {"texupload-ab.png": "fremd", "mmtrack/texupload-fremd.png": "fremd", "mmtrack/texupload-neu.png": "fremd"}
        self.assertEqual(job.install_hd(self.hd("a.a", neu="9"), self.game, "a.a"), 0)      # the first without that picture
        self.assertEqual(self.large(), {two: "3", **rest})           # twice the same name and the game shows neither
        self.assertEqual(job.install_hd(None, self.game, "a.b"), 0)
        self.assertEqual(self.large(), rest)
        job.install_hd(None, self.game, "a.a")
        self.assertEqual(self.large(), rest)

    def test_large_pictures_where_the_player_wants_them(self):
        own = os.path.join(os.path.dirname(self.game), "meine Bilder")
        os.mkdir(own)
        path = os.path.join(self.game, "mods", "state.toml")
        text = ('[[feature]]\npackage_id = "psx.enhancement.hd-textures"\nid = "hd-textures"\nenabled = %s\n'
                '[feature.resources]\npack = "%s"\n')
        with open(path, "w") as fh:
            fh.write(text % ("true", own))
        self.assertTrue(job.hd_on(self.game))
        job.install_hd(self.hd("a.a", a="2"), self.game, "a.a")
        self.assertEqual(self.large(os.path.join(own, "replacements")), {"mmtrack/texupload-a.png": "2"})
        with open(path, "w") as fh:
            fh.write(text % ("false", os.path.join(own, "replacements")))
        self.assertFalse(job.hd_on(self.game))
        job.install_hd(self.hd("a.a", b="3"), self.game, "a.a")
        self.assertEqual(self.large(os.path.join(own, "replacements")), {"mmtrack/texupload-b.png": "3"})

    def test_a_broken_list_deletes_nothing(self):
        root = os.path.join(self.game, "mods", "texture-packs", "SLES-01921")
        job.install_hd(self.hd("a.a", a="2"), self.game, "a.a")
        for text in ("{", "[]", '{"strecken": 5}', '{"strecken": {"a.a": ["../../../state.toml", 5]}}'):
            with open(os.path.join(root, "mmtrack.json"), "w") as fh:
                fh.write(text)
            open(os.path.join(self.game, "mods", "state.toml"), "w").close()
            job.install_hd(None, self.game, "a.a")
            self.assertEqual(self.large(), {"mmtrack/texupload-a.png": "2"}, text)
            self.assertTrue(os.path.exists(os.path.join(self.game, "mods", "state.toml")))

    def test_without_the_list_our_pictures_are_taken_over(self):
        root = os.path.join(self.game, "mods", "texture-packs", "SLES-01921")
        job.install_hd(self.hd("a.a", a="2", b="3"), self.game, "a.a")
        for broken in (False, True):
            os.remove(os.path.join(root, "mmtrack.json"))
            if broken:
                open(os.path.join(root, "mmtrack.json"), "w").close()
            self.assertEqual(job.install_hd(self.hd("a.a", a="5", b="6"), self.game, "a.a"), 2)
            self.assertEqual(self.large(), {"mmtrack/texupload-a.png": "5", "mmtrack/texupload-b.png": "6"})

    def test_a_track_that_was_removed_in_the_launcher(self):
        job.install_hd(self.hd("a.a", a="2", ab="1"), self.game, "a.a")
        os.rmdir(os.path.join(self.installed, "a.a"))
        job.install_hd(self.hd("a.b", b="3", ab="1"), self.game, "a.b")
        self.assertEqual(self.large(), {"mmtrack/texupload-b.png": "3", "mmtrack/texupload-ab.png": "1"})

    def extra(self, mod_id):
        folder = os.path.join(self.game, "..", "gebaut", mod_id, "1.0.0")
        os.makedirs(folder)
        with open(os.path.join(folder, "manifest.toml"), "w") as fh:
            fh.write('id = "%s"\n\n[[feature]]\nid = "extra-circuit"\n\n[[plugin]]\nfeature = "extra-circuit"\n'
                     'id = "mmr.extra.01"\n' % mod_id)
        return folder

    def place(self, mod_id):
        with open(os.path.join(self.game, "mods", "installed", mod_id, "1.0.0", "manifest.toml"), "rb") as fh:
            return tomllib.load(fh)["plugin"][0]["id"]

    def test_beside_the_originals_needs_a_game_that_can(self):
        shutil.rmtree(os.path.join(self.game, "mods", "bundled"))
        with self.assertRaisesRegex(ValueError, "neuere Fassung"):
            job.install(self.extra("x.a"), self.game)
        self.assertFalse(os.path.exists(os.path.join(self.game, "mods", "installed", "x.a")))

    def test_beside_the_originals_each_has_its_place(self):
        a, b, c = map(self.extra, ("x.a", "x.b", "x.c"))
        for p in a, b:
            self.assertEqual(job.install(p, self.game)["ersetzt_strecke"], [])
        self.assertEqual([self.place("x.a"), self.place("x.b")], ["mmr.extra.01", "mmr.extra.02"])
        shutil.rmtree(os.path.join(self.game, "mods", "installed", "x.a"))
        job.install(b, self.game, True)
        self.assertEqual(self.place("x.b"), "mmr.extra.02")
        job.install(c, self.game)
        self.assertEqual(self.place("x.c"), "mmr.extra.01")

    def test_beside_the_originals_all_taken(self):
        for i in range(32):
            job.install(self.extra("x.n%d" % i), self.game)
        last = self.extra("x.last")
        with self.assertRaises(ValueError):
            job.install(last, self.game)
        installed = os.path.join(self.game, "mods", "installed")
        self.assertNotIn("x.last", os.listdir(installed))
        self.assertEqual(len({self.place(i) for i in os.listdir(installed) if i.startswith("x.n")}), 32)
        job.install(os.path.join(self.game, "..", "gebaut", "x.n5", "1.0.0"), self.game, True)
        self.assertEqual(self.place("x.n5"), "mmr.extra.06")

    def test_same_circuit(self):
        package(self.installed, "test.anders")
        path = os.path.join(self.game, "mods", "state.toml")
        for text, want in ((STATE % ("test.anders", "true"), ["test.anders"]), (STATE % ("test.anders", "false"), []),
                           (STATE % ("mmtrack.oval", "true"), []), (STATE % ("test.weg", "true"), []),
                           ("kaputt [", []), ("feature = 5", [])):
            with open(path, "w") as fh:
                fh.write(text)
            self.assertEqual(job.install(self.built, self.game, True)["ersetzt_strecke"], want, text)
            with open(path) as fh:
                self.assertEqual(fh.read(), text)


class CollectionTest(unittest.TestCase):
    """Several tracks in one file, each to be switched on by itself."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = os.path.realpath(tmp.name)

    def track(self, name, feature="extra-circuit", plugin="mmr.extra.01", disc="a" * 64, picture=b"1"):
        folder = os.path.join(self.tmp, name, "paket", "mmtrack." + name, "1.0.0")
        os.makedirs(os.path.join(folder, "assets"))
        with open(os.path.join(folder, "assets", "gt.bin"), "w") as fh:
            fh.write(name)
        with open(os.path.join(folder, "manifest.toml"), "w") as fh:
            fh.write("\n".join(pack._head("mmtrack." + name, "1.0.0", name.title(), disc, "DIY", feature) + [
                "[[plugin]]", 'feature = "%s"' % feature, 'id = "%s"' % plugin, "", "[[resource]]", 'feature = "%s"' % feature,
                'id = "gt"', 'default = "assets/gt.bin"', "", "[[requirement]]", 'feature = "%s"' % feature,
                'package = "mmr.extra"', 'requires_feature = "page"', ""]))
        hd = os.path.join(self.tmp, name, "paket", "mmtrack." + name + "-hd")
        os.makedirs(hd)
        for n in ("texupload-gleich.png", "texupload-%s.png" % name):
            with open(os.path.join(hd, n), "wb") as fh:
                fh.write(picture)
        return folder, hd

    def collect(self, tracks, name="Meine Zehn"):
        return job.collect(tracks, self.tmp, name, "mmtrack.paket.meinezehn", os.path.join(self.tmp, "installed"))

    def test_ten(self):
        there = os.path.join(self.tmp, "installed", "anderes", "1.0.0")
        os.makedirs(there)
        with open(os.path.join(there, "manifest.toml"), "w") as fh:
            fh.write('id = "%s"\n' % pack.extra_id(3))
        names = ["s%d" % n for n in range(10)]
        tracks = [self.track(n) for n in names] + [self.track("um", "circuit-diy", "mmr.track.diy")]
        got = self.collect(tracks)
        self.assertEqual(got, os.path.join(self.tmp, "Meine Zehn.psxmod"))
        with zipfile.ZipFile(got) as z:
            m = tomllib.loads(z.read("manifest.toml").decode())
            files = z.namelist()
            self.assertEqual((m["id"], m["name"], len(m["target"])), ("mmtrack.paket.meinezehn", "Meine Zehn", 1))
            self.assertEqual([f["name"] for f in m["feature"]], [n.title() for n in names] + ["Um"])
            ids = [f["id"] for f in m["feature"]]
            self.assertEqual(ids[0], "extra-circuit-mmtrack.s0")
            self.assertEqual((ids[-1], len(set(ids))), ("circuit-diy", 11))
            self.assertEqual([p["id"] for p in m["plugin"]],
                             [pack.extra_id(n) for n in (1, 2, 4, 5, 6, 7, 8, 9, 10, 11)] + ["mmr.track.diy"])
            for kind in ("plugin", "resource", "requirement"):
                self.assertEqual([e["feature"] for e in m[kind]], ids)
            self.assertEqual([z.read(r["default"]).decode() for r in m["resource"]], names + ["um"])
        self.assertEqual(len([f for f in files if f.startswith("hd/")]), 12)
        self.assertEqual(len(files), len(set(files)))
        with open(got, "rb") as fh:
            first = fh.read()
        self.collect(tracks)
        with open(got, "rb") as fh:
            self.assertEqual(fh.read(), first)

    def test_refused(self):
        a = self.track("a", "circuit-diy", "mmr.track.diy")
        for other in (self.track("b", "circuit-diy", "mmr.track.diy"), self.track("c", disc="b" * 64)):
            with self.assertRaises(ValueError):
                self.collect([a, other])
        with mock.patch.object(job, "MOST_BYTES", 4), self.assertRaises(ValueError):
            self.collect([a, self.track("d")])
        with mock.patch.object(pack, "PLACES", 1), self.assertRaises(ValueError):
            self.collect([self.track("e"), self.track("f")])
        self.assertFalse([n for n in os.listdir(self.tmp) if n.endswith(".psxmod") or n.startswith(".mmtrack-")])


if __name__ == "__main__":
    unittest.main()
