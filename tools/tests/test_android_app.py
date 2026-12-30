"""tools/android_app.py against made-up tools, archives and devices: python3 -m unittest tools.tests.test_android_app"""
import gzip
import hashlib
import io
import json
import os
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import android_app as app  # noqa: E402

LICENSE = "<r><license id='android-sdk-license' type='text'>  Read me.\nAll of me. </license></r>"


def script(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!{sys.executable}\nimport os, sys, time\na = sys.argv[1:]\n" + text)
    path.chmod(0o755)


class Case(unittest.TestCase):
    def setUp(self):
        base = Path(__file__).resolve().parents[2] / "build" / "tests"      # not in /tmp
        base.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=base)
        self.addCleanup(tmp.cleanup)
        self.t = Path(tmp.name)
        self.root, self.home, self.bin = self.t / "game", self.t / "home", self.t / "bin"
        for d in (self.root, self.home, self.bin):
            d.mkdir()
        script(self.bin / "javac", "print('javac 21.0.1') if '-version' in a else None\n")
        script(self.bin / "cmake", "")
        script(self.bin / "ninja", "")
        self.xml = self.t / "repo.xml"
        self.xml.write_text(LICENSE)
        self.env = {"HOME": str(self.home), "PATH": str(self.bin), "MM_ANDROID_REPO_XML": self.xml.as_uri(),
                    "MM_ANDROID_URL_BASE": (self.t / "nowhere").as_uri() + "/"}      # never the real thing
        (self.root / "generated").mkdir()
        (self.root / "generated" / "X_dispatch.c").write_text("")
        (self.root / "psxrecomp/third_party").mkdir(parents=True)
        self.manifest("0" * 64)

    def manifest(self, sha):
        (self.root / "psxrecomp/third_party/deps.manifest").write_text(
            f"# x\nSDL3 SDL3-1.tar.gz {sha} https://github.com/a/SDL3-1.tar.gz\n"
            f"psx_libwebp libwebp-2.tar.gz {sha} https://codeload.github.com/b/2\n"
            f"psx_openxr_sdk OpenXR-SDK-3.tar.gz {sha} https://github.com/c/3.tar.gz\n")

    def call(self, *argv, env=None):
        out = io.StringIO()
        with redirect_stdout(out):
            code = app.main([str(a) for a in argv], root=self.root, env=env or self.env)
        events = [json.loads(l) for l in out.getvalue().splitlines()]
        self.assertEqual(events[-1], {"event": "result", "code": code})
        return events

    def error(self, *argv, **kw):
        return next(e["code"] for e in self.call(*argv, **kw) if e["event"] == "error")

    def full_sdk(self, where):
        for p in app.SDK:
            f = where / p.target / p.marker
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("")

    def sources(self):
        for p in app.sources(self.root, True):
            d = app.own_tools(self.env) / p.target
            d.mkdir(parents=True, exist_ok=True)
            (d / p.marker).write_text("")


class Check(Case):
    def ids(self):
        return [e["id"] for e in self.call("check") if e["event"] == "missing"]

    def test_names_what_is_missing(self):
        for f in ("javac", "cmake"):
            (self.bin / f).unlink()
        (self.root / "generated/X_dispatch.c").unlink()
        self.assertEqual(self.ids(), ["code", "jdk", "cmake", "license", "platform-tools", "platform", "build-tools",
                                      "ndk", "SDL3", "psx_libwebp"])

    def test_missing_tools_are_an_answer(self):          # the menu takes any other code for a failure
        events = self.call("check")
        self.assertGreater(len(events), 1)
        self.assertEqual(events[-1]["code"], 0)

    def test_old_java(self):
        script(self.bin / "javac", "print('javac 1.8.0_392')\n")
        self.assertIn("jdk", self.ids())

    def test_other_sdk_is_used_and_left_alone(self):
        sdk = self.home / "Android/Sdk"
        self.full_sdk(sdk)
        before = sorted(sdk.rglob("*"))
        self.assertEqual(self.ids(), ["SDL3", "psx_libwebp"])
        self.error("fetch")
        self.assertEqual(sorted(sdk.rglob("*")), before)

    def test_half_sdk_does_not_count(self):
        self.full_sdk(self.home / "Android/Sdk")
        (self.home / "Android/Sdk/build-tools/36.1.0/apksigner").unlink()
        self.assertIn("ndk", self.ids())

    def test_nothing_missing(self):
        self.full_sdk(app.own_tools(self.env))
        self.sources()
        self.assertEqual(self.call("check"), [{"event": "result", "code": 0}])

    def test_the_headset_needs_one_more(self):
        self.full_sdk(app.own_tools(self.env))
        self.sources()
        (app.own_tools(self.env) / "src/OpenXR-SDK-3/CMakeLists.txt").unlink()
        self.assertEqual(self.ids(), [])
        self.assertEqual([e["id"] for e in self.call("check", "--vr", "yes")[:-1]], ["psx_openxr_sdk"])


class License(Case):
    def test_shown_then_accepted(self):
        e = self.call("license")[0]
        self.assertEqual(e["text"], "Read me.\nAll of me.")
        self.assertFalse(app.license_accepted(self.env))
        self.call("accept-license", "--sha1", e["sha1"])
        self.assertTrue(app.license_accepted(self.env))

    def test_other_text_is_not_accepted(self):
        self.assertEqual(self.error("accept-license", "--sha1", "0" * 40), "license")
        self.assertFalse(app.license_accepted(self.env))

    def test_offline(self):
        self.xml.unlink()
        self.assertEqual(self.error("license"), "offline")


class Fetch(Case):
    def archive(self, evil=None):
        files = self.t / "files"
        files.mkdir(exist_ok=True)
        with tarfile.open(files / "SDL3-1.tar.gz", "w:gz") as t:
            for n in ("top/CMakeLists.txt", evil or "top/src/a.c"):
                i = tarfile.TarInfo(n)
                i.size = 3
                t.addfile(i, io.BytesIO(b"abc"))
        (files / "libwebp-2.tar.gz").write_bytes((files / "SDL3-1.tar.gz").read_bytes())
        self.full_sdk(app.own_tools(self.env))
        self.env["MM_ANDROID_URL_BASE"] = files.as_uri() + "/"
        self.manifest(hashlib.sha256((files / "SDL3-1.tar.gz").read_bytes()).hexdigest())

    def test_no_licence_no_connection(self):
        with mock.patch("urllib.request.urlopen", side_effect=AssertionError):
            self.assertEqual(self.error("fetch"), "license")

    def test_fetches_once(self):
        self.archive()
        events = self.call("fetch")
        self.assertEqual((events[-1]["code"], events[0]["id"]), (0, "SDL3"))
        for name in ("SDL3-1", "libwebp-2"):
            self.assertEqual((app.own_tools(self.env) / "src" / name / "src/a.c").read_text(), "abc")
        self.assertEqual(self.call("fetch"), [{"event": "result", "code": 0}])
        self.assertEqual(list((app.own_tools(self.env) / "download").iterdir()), [])

    def test_wrong_checksum_unpacks_nothing(self):
        self.archive()
        self.manifest("1" * 64)
        self.assertEqual(self.error("fetch"), "hash")
        self.assertEqual(list(app.own_tools(self.env).glob("src/*")), [])

    def test_path_out_of_the_folder(self):
        for evil in ("top/../../evil", "/evil"):
            self.archive(evil)
            self.assertEqual(self.error("fetch"), "hash")
        self.assertEqual(list(self.home.rglob("evil")), [])

    def test_zip_keeps_links_and_rights(self):
        z = self.t / "a.zip"
        with zipfile.ZipFile(z, "w") as f:
            for name, mode, data in (("ndk/bin/clang", 0o100755, b"x"), ("ndk/bin/cc", 0o120777, b"clang")):
                i = zipfile.ZipInfo(name)
                i.external_attr = mode << 16
                f.writestr(i, data)
        app.unpack(z, self.t / "out", app.Job())
        self.assertEqual(os.readlink(self.t / "out/bin/cc"), "clang")
        self.assertTrue(os.access(self.t / "out/bin/clang", os.X_OK))
        with zipfile.ZipFile(z, "a") as f:
            i = zipfile.ZipInfo("ndk/bad")
            i.external_attr = 0o120777 << 16
            f.writestr(i, "../../home")
        with self.assertRaises(app.ToolError):
            app.unpack(z, self.t / "out2", app.Job())

    def test_no_space(self):
        self.archive()
        with mock.patch("shutil.disk_usage", return_value=mock.Mock(free=1)):
            self.assertEqual(self.error("fetch"), "no_space")


class Build(Case):
    def setUp(self):
        super().setUp()
        self.disc = self.t / "My Disc, (Europe)/Game (En,Fr).cue"
        self.disc.parent.mkdir()
        self.disc.write_text('FILE "Game (Track 1).bin" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n'
                             'FILE "Game (Track 2).BIN" BINARY\n  TRACK 02 AUDIO\n')
        for i, n in enumerate(("Game (Track 1).bin", "Game (Track 2).BIN")):
            (self.disc.parent / n).write_bytes(bytes([i]) * (3 << 20))
        self.program = self.t / "program"
        mods = self.program / "mods"
        for f, text in {"state.toml": '[[package]]\nid = "mmr.track.on"\n\n[[feature]]\npackage_id = '
                        '"psx.enhancement.internal-resolution"\nid = "internal-resolution"\n[feature.values]\n'
                        'resolution = "8x"\n', "bundled/a/m.toml": "a", "installed/mmr.track.on/1/t.bin": "on",
                        "installed/mmr.track.off/1/t.bin": "off", "texture-packs/S/p.png": "png"}.items():
            (mods / f).parent.mkdir(parents=True, exist_ok=True)
            (mods / f).write_text(text)
        (self.program / "settings.toml").write_text('[video]\nx=1\n\n[localization]\nlanguage = "fr"\n')
        (self.root / "game.toml").write_text('[game]\nid = "S"\n\n[controller]\n# p1\np1_mode = "digital"\n')
        self.sources()
        java = app.own_tools(self.env) / "src/SDL3-1/android-project/app/src/main/java/S.java"
        java.parent.mkdir(parents=True)
        java.write_text("")
        self.fake_sdk()

    def fake_sdk(self):
        sdk = app.own_tools(self.env)
        self.full_sdk(sdk)
        bt = sdk / "build-tools/36.1.0"
        script(self.bin / "nice", "os.execvp(a[2], a[2:])\n")
        script(self.bin / "ninja", "o = a[1]\nprint('[1/2] a')\nprint('[2/2] b')\nos.makedirs(o + '/_deps/sdl3-build', "
               "exist_ok=True)\nos.makedirs(o + '/bios', exist_ok=True)\nopen(o + '/bios/b.bin', 'w').write('b')\n"
               "open(o + '/libmain.so', 'w').write('m')\nopen(o + '/_deps/sdl3-build/libSDL3.so', 'w').write('s')\n")
        copy = "import shutil\nshutil.copy(a[%s], a[%s])\n"
        script(self.bin / "keytool", "open(a[a.index('-keystore') + 1], 'w').write(str(time.time()))\n")
        script(bt / "d8", "open(a[a.index('--output') + 1] + '/classes.dex', 'w').write('dex')\n")
        script(bt / "aapt2", "import zipfile\nzipfile.ZipFile(a[a.index('-o') + 1], 'w').writestr('AndroidManifest.xml', 'x')\n")
        script(bt / "zipalign", copy % (-2, -1))
        script(bt / "apksigner", "import shutil\nshutil.copy(a[-1], a[a.index('--out') + 1])\n")
        script(sdk / "ndk/28.2.13676358/toolchains/llvm/prebuilt/linux/bin/llvm-strip", copy % (-1, -2))

    def build(self, **kw):
        return self.call("build", "--disc", self.disc, "--from", self.program, **kw)

    def test_app_holds_the_game(self):
        events = self.build()
        self.assertEqual(events[-1]["code"], 0, events)
        self.assertIn({"event": "step", "name": "compile", "done": 2, "total": 2}, events)
        apk = self.program / "android" / app.APP
        self.assertEqual(events[-2], {"event": "apk", "path": str(apk), "size": apk.stat().st_size})
        with zipfile.ZipFile(apk) as z:
            names = z.namelist()
            for n in ("disc/track1.bin.gz", "disc/track2.bin.gz", "bios/b.bin", "mods/bundled/a/m.toml",
                      "mods/texture-packs/S/p.png", "mods/installed/mmr.track.on/1/t.bin", "game.toml"):
                self.assertIn("assets/" + n, names)
            self.assertFalse([n for n in names if "track.off" in n])
            self.assertIn("lib/arm64-v8a/libmain.so", names)
            self.assertIn(b'FILE "track1.bin" BINARY', z.read("assets/disc/game.cue"))
            self.assertIn(b'p1_device = "auto"', z.read("assets/game.toml"))
            self.assertIn(b'language = "fr"', z.read("assets/settings.toml"))
            self.assertIn(b'resolution = "2x"', z.read("assets/mods/state.toml"))
            for line in z.read("assets/files.txt").decode().splitlines():
                size, sha, name = line.split(" ", 2)
                packed = "assets/" + name if "assets/" + name in names else "assets/" + name + ".gz"
                data = z.read(packed)
                if packed.endswith(".gz"):
                    self.assertLess(len(data), int(size))
                    data = gzip.decompress(data)
                self.assertEqual((int(size), sha), (len(data), hashlib.sha256(data).hexdigest()))
                self.assertEqual(z.getinfo(packed).compress_type, zipfile.ZIP_STORED)
        self.assertFalse((self.root / "build/android/app").exists())

    def test_without_the_disc(self):
        events = self.call("build", "--disc", self.disc, "--from", self.program, "--with-disc", "no")
        self.assertEqual(events[-1]["code"], 0, events)
        with zipfile.ZipFile(self.program / "android" / app.APP) as z:
            self.assertFalse([n for n in z.namelist() if "track1" in n or "track2" in n])
            self.assertIn(b'FILE "track1.bin" BINARY', z.read("assets/disc/game.cue"))
            wanted = z.read("assets/disc.txt").decode().splitlines()
            self.assertEqual([l.split(" ", 2)[2] for l in wanted],
                             ["disc/track1.bin\tGame (Track 1).bin", "disc/track2.bin\tGame (Track 2).BIN"])
            data = (self.disc.parent / "Game (Track 1).bin").read_bytes()
            self.assertEqual(wanted[0].split(" ")[:2], [str(len(data)), hashlib.sha256(data).hexdigest()])
            self.assertIn(" disc.txt\n", z.read("assets/files.txt").decode())
        self.build()
        with zipfile.ZipFile(self.program / "android" / app.APP) as z:
            self.assertNotIn("assets/disc.txt", z.namelist())

    def test_the_headset_has_an_app_of_its_own(self):
        self.build()
        first = (self.program / "android" / app.APP).read_bytes()
        saves = self.t / "saves"
        saves.mkdir()
        (saves / "card1.mcd").write_text("won")
        (saves / "state.pst").write_text("of another version")
        script(self.bin / "cmake", "open(os.environ['HOME'] + '/said', 'w').write(' '.join(a))\n")
        events = self.call("build", "--disc", self.disc, "--from", self.program, "--vr", "yes", "--saves", saves)
        self.assertEqual(events[-1]["code"], 0, events)
        self.assertEqual((self.program / "android" / app.APP).read_bytes(), first)
        said = (self.home / "said").read_text()
        self.assertIn("-DPSX_OPENXR=ON", said)
        self.assertIn("arm64-v8a-vr", said)
        with zipfile.ZipFile(self.program / "android" / app.APP_VR) as z:
            self.assertIn(b'resolution = "3x"', z.read("assets/mods/state.toml"))
            self.assertEqual(z.read("assets/saves/card1.mcd"), b"won")
            self.assertNotIn("assets/saves/state.pst", z.namelist())

    def test_the_headset_cannot_ask_for_the_disc(self):
        events = self.call("build", "--disc", self.disc, "--from", self.program, "--vr", "yes", "--with-disc", "no")
        self.assertEqual(events[-1]["code"], 2)

    def test_same_key_every_time(self):
        self.build()
        ks = app.data_home(self.env) / "app.keystore"
        first = ks.read_text()
        self.assertEqual(ks.stat().st_mode & 0o777, 0o600)
        self.assertEqual(ks.parent.stat().st_mode & 0o777, 0o700)
        self.build()
        self.assertEqual(ks.read_text(), first)

    def test_no_space_before_the_first_compiler(self):
        script(self.bin / "cmake", "open(os.environ['HOME'] + '/ran', 'w')\n")
        with mock.patch("shutil.disk_usage", return_value=mock.Mock(free=1000)):
            self.assertEqual(self.error("build", "--disc", self.disc, "--from", self.program), "no_space")
        self.assertFalse((self.home / "ran").exists())

    def test_missing_track(self):
        (self.disc.parent / "Game (Track 2).BIN").unlink()
        self.assertEqual(self.error("build", "--disc", self.disc, "--from", self.program), "no_disc")

    def test_no_code_no_jdk_no_tools(self):
        (self.bin / "javac").rename(self.bin / "x")
        self.assertEqual(self.error("build", "--disc", self.disc, "--from", self.program), "no_jdk")
        (self.bin / "x").rename(self.bin / "javac")
        (app.own_tools(self.env) / "platform-tools/adb").unlink()
        self.assertEqual(self.error("build", "--disc", self.disc, "--from", self.program), "no_tools")
        (self.root / "generated/X_dispatch.c").unlink()
        self.assertEqual(self.error("build", "--disc", self.disc, "--from", self.program), "no_code")

    def test_compiler_error_keeps_the_old_app(self):
        self.build()
        apk = self.program / "android" / app.APP
        before = apk.read_bytes()
        script(self.bin / "ninja", "print('-- Performing Test Werrorunused')\nprint('x.c:3: error: no such thing')\nsys.exit(1)\n")
        events = self.build()
        self.assertIn({"event": "error", "code": "compile", "message": "x.c:3: error: no such thing"}, events)
        self.assertEqual(apk.read_bytes(), before)

    def start_slow_build(self, *extra):
        pid = self.t / "pid"
        script(self.bin / "ninja", "import subprocess\np = subprocess.Popen(['/usr/bin/sleep', '60'])\n"
               f"open({str(pid)!r}, 'w').write(str(p.pid))\nprint('[1/9] a', flush=True)\np.wait()\n")
        code = ("import sys, pathlib; sys.path.insert(0, sys.argv[1]); import android_app as a; "
                "sys.exit(a.main(sys.argv[3:], root=pathlib.Path(sys.argv[2])))")
        p = subprocess.Popen([sys.executable, "-c", code, str(Path(app.__file__).parent), str(self.root), "build",
                              "--disc", str(self.disc), "--from", str(self.program), *extra], env=self.env,
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.addCleanup(p.stdout.close)
        end = time.monotonic() + 20
        while not (pid.exists() and pid.read_text()) and time.monotonic() < end:
            time.sleep(0.02)
        return p, int(pid.read_text())

    def assert_cancelled(self, p, compiler):
        out = p.stdout.read()
        p.wait(5)
        self.assertIn('"code": "cancelled"', out)
        time.sleep(0.1)
        stat = Path(f"/proc/{compiler}/stat")
        self.assertTrue(not stat.exists() or stat.read_text().split()[2] == "Z")

    def test_caller_gone_stops_the_compiler(self):
        p, compiler = self.start_slow_build("--stop-on-stdin-eof")
        p.stdin.close()
        self.assert_cancelled(p, compiler)

    def test_terminated_stops_the_compiler(self):
        p, compiler = self.start_slow_build()
        p.send_signal(signal.SIGTERM)
        self.assert_cancelled(p, compiler)
        p.stdin.close()


class Rules(unittest.TestCase):
    def test_jobs(self):
        self.assertEqual(app.jobs("MemAvailable: 6000000 kB", 32), 4)
        self.assertEqual(app.jobs("MemAvailable: 100000 kB", 32), 1)
        self.assertEqual(app.jobs("MemAvailable: 90000000 kB", 8), 8)

    def test_game_toml(self):
        self.assertEqual(app.game_toml('[controller]\np1_device = "keyboard"\n'), '[controller]\np1_device = "auto"\n')
        with self.assertRaises(app.ToolError):
            app.game_toml("[game]\n")

    def test_resolution_is_only_lowered(self):
        text = ('[[feature]]\npackage_id = "psx.enhancement.internal-resolution"\nresolution = "1x"\n'
                '[[feature]]\npackage_id = "other"\nresolution = "8x"\n')
        self.assertEqual(app.mods_state(text), text)


class Device(Case):
    SERIAL = "R5CT:5555"

    def setUp(self):
        super().setUp()
        self.full_sdk(app.own_tools(self.env))
        self.apk = self.t / "android" / app.APP
        self.apk.parent.mkdir()
        self.apk.write_bytes(b"x" * 1234)

    def adb(self, text):
        script(app.own_tools(self.env) / "platform-tools/adb",
               f"open({str(self.t / 'calls')!r}, 'a').write(' '.join(a) + '\\n')\n" + text)

    def calls(self):
        return (self.t / "calls").read_text().splitlines()

    def test_no_device(self):
        self.adb("print('List of devices attached\\n')")
        self.assertEqual(self.error("devices"), "no_device")

    def test_states(self):
        self.adb("if a == ['devices']: print('* daemon started\\nList of devices attached\\nA\\tdevice\\nB\\tunauthorized"
                 "\\nC\\toffline\\nD\\tno permissions (user x); see [http]')\n"
                 "elif a[-1] == 'ro.product.marketname': print('Pad 6')\n")
        got = [(e["serial"], e["name"], e["hint"]) for e in self.call("devices") if e["event"] == "device"]
        self.assertEqual(got, [("A", "Pad 6", ""), ("B", "B", "unauthorized"), ("C", "C", "offline"),
                               ("D", "D", "no_permissions")])

    def push(self):
        return self.call("push", "--from", self.t, "--serial", self.SERIAL)

    def test_push_checks_the_size_on_the_chosen_device(self):
        self.adb("if 'stat' in a: print(1234)")
        self.assertEqual(self.push()[-1]["code"], 0)
        self.assertTrue(all(c.startswith(f"-s {self.SERIAL} ") for c in self.calls()))
        self.adb("if 'stat' in a: print(1000)")
        self.assertEqual(self.push()[0]["code"], "short_copy")

    def test_push_for_the_headset_takes_its_own_app(self):
        self.apk.rename(self.apk.with_name(app.APP_VR))
        self.assertEqual(self.push()[0]["code"], "no_app")
        self.adb("if 'stat' in a: print(1234)")
        self.assertEqual(self.call("push", "--from", self.t, "--serial", self.SERIAL, "--vr", "yes")[-1]["code"], 0)
        self.assertTrue(self.calls()[0].endswith("/sdcard/Download/" + app.APP_VR))

    def test_cable_pulled(self):
        self.adb("print(\"adb: error: device 'R5CT:5555' not found\")\nsys.exit(1)")
        self.assertEqual(self.push()[0]["code"], "no_device")
        self.assertEqual(self.error("install", "--from", self.t, "--serial", self.SERIAL), "no_device")

    def test_full_device(self):
        self.adb("print('adb: error: failed to copy: remote No space left on device')\nsys.exit(1)")
        self.assertEqual(self.push()[0]["code"], "device_full")

    def test_install_answers(self):
        for answer, code in (("INSTALL_FAILED_USER_RESTRICTED: Install canceled by user", "blocked"),
                             ("INSTALL_FAILED_UPDATE_INCOMPATIBLE: signatures do not match", "other_key"),
                             ("INSTALL_FAILED_INSUFFICIENT_STORAGE", "device_full"),
                             ("INSTALL_FAILED_NO_MATCHING_ABIS", "install")):
            self.adb(f"print('adb: failed to install: Failure [{answer}]')\nsys.exit(1)")
            self.assertEqual(self.error("install", "--from", self.t, "--serial", self.SERIAL), code)
        self.assertFalse([c for c in self.calls() if "uninstall" in c])
        self.adb("print('Success')")
        self.assertEqual(self.call("install", "--from", self.t, "--serial", self.SERIAL)[-1]["code"], 0)

    def test_no_app_yet(self):
        self.apk.unlink()
        self.assertEqual(self.push()[0]["code"], "no_app")


class CommandLine(Case):
    def test_usage(self):
        for argv in (["nonsense"], ["build"], ["push", "--serial"], ["build", "--what", "x"]):
            self.assertEqual(self.call(*argv)[-1]["code"], 2)


if __name__ == "__main__":
    unittest.main()
