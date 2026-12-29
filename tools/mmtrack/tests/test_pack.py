import contextlib
import hashlib
import io
import os
import struct
import sys
import tempfile
import tomllib
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import cli, gt, images, limits, menu, pack  # noqa: E402
from mmtrack.disc import DiscFile  # noqa: E402
import synth  # noqa: E402

ORIG = synth.make_gt()
FILE = DiscFile("MANIACS/TRACK/A.GT", 1000, len(ORIG) + 4096)
STOCK = ORIG + b"\x00" * 4096
DISC = "ab" * 32
GHOST = DiscFile("MANIACS/TRACK/A.TT", 3000, 4096)
STOCK_TT, NEW_TT = b"\x01" * 4096, b"\x02" * 4096
GROWTH = 8192        # test limit: the data block may grow by this many bytes


def grow(n, sound=0):
    """ORIG with every entry's data block n bytes longer (and the sound block by `sound`)."""
    t = gt.read(ORIG)
    t.tails = [x + b"\x5a" * n for x in t.tails]
    t.container["blocks"] = [(v, s + b"\x00" * sound, d) for v, s, d in t.container["blocks"]]
    return gt.write(t)


EXACT = 3744         # grow(EXACT) is exactly FILE.size; grow(EXACT + 1) is one sector larger


def files(root):
    out = {}
    for d, _, names in os.walk(root):
        for n in names:
            p = os.path.join(d, n)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, root)] = fh.read()
    return out


class PackTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def run_pack(self, sub, gt_bytes=ORIG, growth=GROWTH, growth8=GROWTH, **more):
        return pack.pack(gt_bytes, FILE, STOCK, DISC, os.path.join(self.tmp.name, sub), "my.track", "1.0.0", "My Track",
                         growth=growth, growth8=growth8, **more)

    def manifest(self, folder):
        with open(os.path.join(folder, "manifest.toml"), "rb") as fh:
            return tomllib.load(fh)

    def with_tiles(self, tiles):
        t = gt.read(ORIG)
        images.install(t.container, {x: bytes(2048) for x in tiles})
        return gt.write(t)

    def test_manifest_name_with_control_characters_is_valid_toml(self):
        name = 'Meine\tStrecke\nNeu "x" \\ \x7f\x01'
        m = tomllib.loads(pack.manifest("my.track", "1.0.0", name, "ab" * 32, "RATMAZE1", "a.GT", 0, "cd" * 32,
                                        "ef" * 32))
        self.assertEqual(m["name"], name)

    def test_vram_extra_free_ok(self):
        self.run_pack("a", self.with_tiles([0x411, 0x412]))

    def test_vram_extra_taken_error(self):
        with self.assertRaises(pack.PackError) as cm:
            self.run_pack("a", self.with_tiles([0x0000]))
        self.assertIn("VRAM", str(cm.exception))

    def test_vram_same_unchanged(self):
        self.run_pack("a", ORIG)

    def test_pack_deterministic(self):
        self.run_pack("a")
        self.run_pack("b")
        a, b = files(os.path.join(self.tmp.name, "a")), files(os.path.join(self.tmp.name, "b"))
        self.assertEqual(a, b)
        self.assertIn(os.path.join("my.track", "1.0.0", "manifest.toml"), a)

    def test_pack_too_large(self):
        with self.assertRaises(pack.PackError) as cm:
            self.run_pack("a", grow(GROWTH + 100))
        msg = str(cm.exception)
        self.assertIn("zu groß", msg)
        self.assertIn("100 Bytes", msg)

    def test_pack_exact_original_keeps_overlay(self):
        new = grow(EXACT)
        self.assertEqual(len(new), FILE.size)
        folder = self.run_pack("a", new)
        m = self.manifest(folder)
        self.assertIn("overlay", m)
        self.assertNotIn("plugin", m)
        self.assertNotIn("resource", m)
        with open(os.path.join(folder, m["overlay"][0]["file"]), "rb") as fh:
            self.assertEqual(fh.read(), new)

    def test_pack_larger_uses_plugin(self):
        new = grow(EXACT + 1)
        self.assertGreater(len(new), FILE.size)
        folder = self.run_pack("a", new)
        m = self.manifest(folder)
        self.assertEqual(m["format_version"], 11)
        self.assertEqual(m["plugin"][0], {"feature": "circuit-a", "id": "mmr.track.a"})
        r = m["resource"][0]
        with open(os.path.join(folder, "assets", "A.GT"), "rb") as fh:
            asset = fh.read()
        self.assertEqual(asset, new)
        self.assertEqual((r["feature"], r["id"], r["format"], r["default"]), ("circuit-a", "gt", "file", "assets/A.GT"))
        self.assertEqual(r["size"], len(new))
        self.assertEqual(r["sha256"], hashlib.sha256(new).hexdigest())
        self.assertTrue(r["hidden"])
        self.assertTrue(r["required"])
        self.assertNotIn("overlay", m)
        self.assertEqual(m["target"][0], {"game_id": "SLES-01921", "disc_sha256": DISC})
        self.assertEqual(pack.plugin_id("FLYONBEE"), "mmr.track.flyonbee")

    def test_pack_at_limit_ok(self):
        folder = self.run_pack("a", grow(GROWTH))
        self.assertIn("plugin", self.manifest(folder))

    def test_pack_over_limit(self):
        out = os.path.join(self.tmp.name, "a")
        with self.assertRaises(pack.PackError) as cm:
            self.run_pack("a", grow(GROWTH + 1))
        msg = str(cm.exception)
        self.assertIn("zu groß", msg)
        self.assertIn("1 Bytes", msg)
        self.assertIn(str(352 + GROWTH), msg)      # limit
        self.assertIn("352", msg)                  # original data block
        self.assertFalse(os.path.exists(out) and os.listdir(out))

    def test_pack_sound_growth_rejected(self):
        with self.assertRaises(pack.PackError) as cm:
            self.run_pack("a", grow(0, sound=16))
        self.assertIn("Klang", str(cm.exception))

    def test_pack_larger_deterministic(self):
        new = grow(5000)
        self.run_pack("a", new)
        self.run_pack("b", new)
        self.assertEqual(files(os.path.join(self.tmp.name, "a")), files(os.path.join(self.tmp.name, "b")))

    RAM8 = {"feature": "circuit-a", "package": "mmr.ram8", "requires_feature": "heap8"}

    def test_pack_2mb_limit_no_requirement(self):
        m = self.manifest(self.run_pack("a", grow(GROWTH), growth8=3 * GROWTH))
        self.assertIn("plugin", m)
        self.assertNotIn("requirement", m)

    def test_pack_over_2mb_needs_8mb(self):
        m = self.manifest(self.run_pack("a", grow(GROWTH + 4), growth8=3 * GROWTH))
        self.assertEqual(m["plugin"][0], {"feature": "circuit-a", "id": "mmr.track.a"})
        self.assertEqual(m["requirement"], [self.RAM8])
        self.assertEqual((pack.RAM8_PACKAGE, pack.RAM8_FEATURE), ("mmr.ram8", "heap8"))
        self.assertIn("8 MB RAM", m["feature"][0]["description"])
        self.assertIn("8 MB RAM", m["description"])

    def test_pack_2mb_description_without_8mb(self):
        m = self.manifest(self.run_pack("a", grow(GROWTH), growth8=3 * GROWTH))
        self.assertNotIn("8 MB", m["description"] + m["feature"][0]["description"])

    def test_pack_slack_growth_needs_8mb(self):
        new = grow(EXACT)
        self.assertEqual(len(new), FILE.size)
        m = self.manifest(self.run_pack("a", new, growth=0, growth8=GROWTH))
        self.assertNotIn("overlay", m)
        self.assertIn("plugin", m)
        self.assertEqual(m["requirement"], [self.RAM8])

    def test_pack_over_8mb_limit(self):
        out = os.path.join(self.tmp.name, "a")
        with self.assertRaises(pack.PackError) as cm:
            self.run_pack("a", grow(3 * GROWTH + 4), growth8=3 * GROWTH)
        msg = str(cm.exception)
        self.assertIn("zu groß", msg)
        self.assertIn("8 MB", msg)
        self.assertIn("4 Bytes", msg)
        self.assertIn(str(352 + 3 * GROWTH), msg)
        self.assertFalse(os.path.exists(out))

    def test_limits_table(self):
        self.assertEqual(len(limits.MEASURED_FREE), 41)
        # RUN.GC, per character: data + SA_BIN + skeleton block (once) and the racer block (each racer)
        self.assertEqual(limits.character_load(0, 9), 64400 + 13392 + 528)
        self.assertEqual(limits.racer_block(9), 1156 + 140 * 18)
        self.assertEqual(limits.racer_block(8), 1156 + 140 * 15)
        self.assertEqual(limits.racer_block(0), 3116)
        # 8-player run 2026-12-15 (RATMAZE1, characters 0 0 8 8 9 9 10 11) against the measurement
        # run (4 4 1 5 2 2 6 6): tail 321680 vs 325552 plus the skeleton block (+160) left in a gap
        self.assertEqual(limits.character_heap(0, [0, 0, 8, 8, 9, 9, 10, 11])
                         - limits.character_heap(0, [4, 4, 1, 5, 2, 2, 6, 6]), 325552 - 321680 + 160)
        # worst: characters 3 9 4 0 2, the three extra racers on 9
        self.assertEqual(limits.character_heap(0, [3, 9, 4, 0, 2, 9, 9, 9]), 417308)
        self.assertEqual(limits.character_extra("SCALECTR"), 417308 - 387000)
        self.assertEqual(limits.max_data_growth("ratmaze1"), 325552 - 30308 - 16384)
        # RIDE.GC (bees): blocks land in other gaps; measured up to 1776 below the model (FLYONBEE)
        self.assertEqual(limits.LAYOUT[2], 1776)
        self.assertEqual(limits.max_data_growth("FLYONBEE"),
                         150636 - limits.character_extra("FLYONBEE") - 1776 - 16384)
        # tracks already short of the reserve with the original circuit may not grow at all
        self.assertEqual(limits.max_data_growth("SCALECTR"), 0)
        self.assertTrue(all(limits.max_data_growth(t) >= 0 for t in limits.MEASURED_FREE))
        with self.assertRaises(KeyError):
            limits.max_data_growth("A")

    def test_limits_8mb(self):
        self.assertEqual(limits.EXPANDED_BYTES, 6291456)
        self.assertEqual(limits.max_data_growth_8mb("RATMAZE1"),
                         325552 + 6291456 - limits.character_extra("RATMAZE1") - 16384)
        self.assertEqual(limits.max_data_growth_8mb("FLYONBEE"),
                         150636 + 6291456 - limits.character_extra("FLYONBEE") - 1776 - 16384)
        # SCALECTR may not grow with 2 MB, but with 8 MB
        self.assertEqual(limits.max_data_growth("SCALECTR"), 0)
        self.assertGreater(limits.max_data_growth_8mb("SCALECTR"), 6000000)
        with self.assertRaises(KeyError):
            limits.max_data_growth_8mb("A")

    def test_pack_unknown_track_without_limit(self):
        with self.assertRaises(pack.PackError) as cm:
            pack.pack(ORIG, FILE, STOCK, DISC, os.path.join(self.tmp.name, "a"), "my.track", "1.0.0", "My Track")
        self.assertIn("Grenze", str(cm.exception))

    def test_pack_pads_to_original(self):
        folder = self.run_pack("a")
        with open(os.path.join(folder, "manifest.toml"), "rb") as fh:
            m = tomllib.load(fh)
        ov = m["overlay"][0]
        with open(os.path.join(folder, ov["file"]), "rb") as fh:
            asset = fh.read()
        self.assertEqual(len(asset), FILE.size)
        self.assertEqual(asset, STOCK)
        self.assertEqual(ov["target"], "disc_user")
        self.assertEqual(ov["offset"], FILE.lba * 2048)
        self.assertEqual(ov["sha256"], hashlib.sha256(asset).hexdigest())
        self.assertEqual(ov["expected_sha256"], hashlib.sha256(STOCK).hexdigest())
        self.assertEqual(m["target"][0], {"game_id": "SLES-01921", "disc_sha256": DISC})
        self.assertEqual(ov["feature"], m["feature"][0]["id"])

    def check_ghost(self, folder, ov):
        with open(os.path.join(folder, "assets", "A.TT"), "rb") as fh:
            self.assertEqual(fh.read(), NEW_TT)
        self.assertEqual(ov, {"feature": "circuit-a", "target": "disc_user", "offset": 3000 * 2048,
                              "file": "assets/A.TT", "sha256": hashlib.sha256(NEW_TT).hexdigest(),
                              "expected_sha256": hashlib.sha256(STOCK_TT).hexdigest()})

    def test_ghost_second_overlay(self):
        plain = self.manifest(self.run_pack("a"))
        folder = self.run_pack("b", ghost=(GHOST, STOCK_TT, NEW_TT))
        m = self.manifest(folder)
        self.assertEqual(len(m["overlay"]), 2)
        self.assertEqual(m["overlay"][0], plain["overlay"][0])
        self.check_ghost(folder, m["overlay"][1])

    def test_ghost_beside_plugin(self):
        for growth, need in ((GROWTH, False), (0, True)):
            folder = self.run_pack("b%d" % need, grow(EXACT + 1), growth=growth, ghost=(GHOST, STOCK_TT, NEW_TT))
            m = self.manifest(folder)
            self.assertEqual((len(m["plugin"]), len(m["resource"]), "requirement" in m), (1, 1, need))
            self.assertEqual(len(m["overlay"]), 1)
            self.check_ghost(folder, m["overlay"][0])

    def test_without_ghost_text_unchanged(self):
        """The whole text as packages had it before there was a ghost."""
        with open(os.path.join(self.run_pack("a"), "manifest.toml"), "rb") as fh:
            small = fh.read()
        with open(os.path.join(self.run_pack("b", grow(EXACT + 1), growth=0), "manifest.toml"), "rb") as fh:
            large = fh.read()
        self.assertEqual((hashlib.sha256(small).hexdigest(), hashlib.sha256(large).hexdigest()),
                         ("072af7209c2cff76b53899b587074248ff0228c00c3340f891a5c7f501ebb7e7",
                          "4d262d975a67c181d1ffbd84a50fb4db7007825697e03beab0f7b994626f2c15"))

    def test_menu(self):
        shown = menu.Entry([(0x800639F8, b"A\0", b"B\0")], [("assets/bild.bin", 5001, b"\1\2", b"\3\4")])
        for kind, more in ("a", {}), ("b", {"growth": 0, "gt_bytes": grow(EXACT + 1)}):
            plain = self.manifest(self.run_pack(kind + "0", **more))
            folder = self.run_pack(kind, menu=shown, **more)
            m = self.manifest(folder)
            self.assertEqual(m.pop("patch"), [{"feature": "circuit-a", "target": "main_exe", "address": 0x800639F8,
                                               "expected": "41 00", "replace": "42 00"}])
            self.assertEqual(m["overlay"].pop(), {
                "feature": "circuit-a", "target": "disc_user", "offset": 5001, "file": "assets/bild.bin",
                "sha256": hashlib.sha256(b"\3\4").hexdigest(), "expected_sha256": hashlib.sha256(b"\1\2").hexdigest()})
            self.assertEqual(dict(m, overlay=m["overlay"] or None), dict(plain, overlay=plain.get("overlay")))
            with open(os.path.join(folder, "assets", "bild.bin"), "rb") as fh:
                self.assertEqual(fh.read(), b"\3\4")

    EXTRA = menu.Extra("KEKSRENNEN", "A", 13, 2550, bytes(range(256)), b"\x07" * 402)

    def run_extra(self, place, gt_bytes=ORIG, growth=GROWTH, growth8=GROWTH, extra=EXTRA, **more):
        return pack.pack_extra(gt_bytes, FILE, STOCK, DISC, os.path.join(self.tmp.name, "x"), "my.track", "1.0.0",
                               "My Track", place, extra, growth=growth, growth8=growth8, **more)

    def test_extra(self):
        folder = self.run_extra(7, ghost=(GHOST, STOCK_TT, NEW_TT))
        m = self.manifest(folder)
        self.assertNotIn("overlay", m)
        self.assertNotIn("patch", m)
        self.assertEqual([p["id"] for p in m["plugin"]], ["mmr.extra.07"])
        self.assertEqual([(r["package"], r["requires_feature"]) for r in m["requirement"]], [("mmr.extra", "page")])
        got = {}
        for r in m["resource"]:
            with open(os.path.join(folder, r["default"]), "rb") as fh:
                got[r["id"]] = fh.read()
            self.assertEqual((len(got[r["id"]]), hashlib.sha256(got[r["id"]]).hexdigest()), (r["size"], r["sha256"]))
        self.assertEqual(sorted(got), ["gt", "info", "tt"])
        for raw, data in ((got["gt"], ORIG), (got["tt"], NEW_TT)):
            self.assertEqual(len(raw) % 2336, 0)
            sectors = [raw[i:i + 2336] for i in range(0, len(raw), 2336)]
            self.assertTrue(all(s[:4] == s[4:8] == b"\0\0\x08\0" for s in sectors))
            self.assertEqual(b"".join(s[8:2056] for s in sectors)[:len(data)], data)
        info = got["info"]
        self.assertEqual(struct.unpack_from("<4s6I", info), (b"MMX1", 13, len(ORIG), len(NEW_TT), 2550, 32, 404))
        self.assertEqual((info[28:52].rstrip(b"\0"), info[52:64].rstrip(b"\0")), (b"KEKSRENNEN", b"A"))
        self.assertEqual(info[64:], bytes(range(256)) + b"\x07" * 402 + b"\0\0")

    def test_extra_of_a_bonus_circuit(self):
        bonus = DiscFile("MANIACS/TRACK/BONUS1.GT", FILE.lba, FILE.size)
        with self.assertRaisesRegex(pack.PackError, "Bonusstrecke"):
            pack.pack_extra(ORIG, bonus, STOCK, DISC, os.path.join(self.tmp.name, "x"), "my.track", "1.0.0", "My",
                            1, self.EXTRA, growth=GROWTH, growth8=GROWTH)

    def test_extra_with_8mb_ram(self):
        m = self.manifest(self.run_extra(32, grow(8192), growth=0))
        self.assertEqual([r["package"] for r in m["requirement"]], ["mmr.extra", "mmr.ram8"])

    def test_extra_refused(self):
        for place in (0, 33):
            with self.assertRaises(pack.PackError):
                self.run_extra(place)
        with self.assertRaises(pack.PackError):
            self.run_extra(1, grow(8193))
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "x")))

    def test_extra_never_touches_the_original(self):
        self.assertNotIn("Replaces", self.manifest(self.run_extra(1))["description"])

    def test_ghost_rejected(self):
        other = DiscFile("MANIACS/TRACK/B.TT", 3000, 4096)
        for g in ((GHOST, STOCK_TT, NEW_TT[:-1]), (GHOST, STOCK_TT, NEW_TT + b"x"), (GHOST, STOCK_TT[:-1], NEW_TT),
                  (other, STOCK_TT, NEW_TT)):
            with self.assertRaises(pack.PackError):
                self.run_pack("a", ghost=g)
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "a")))

    def test_pack_rejects_non_circuit(self):
        with self.assertRaises(pack.PackError):
            self.run_pack("a", b"NOPE" * 100)

    def test_pack_wrong_disc(self):
        with tempfile.TemporaryDirectory() as d:
            cue = synth.make_disc(d, {"MANIACS/TRACK/A.GT": ORIG})
            gt_path = os.path.join(d, "edit.gt")
            with open(gt_path, "wb") as fh:
                fh.write(ORIG)
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                rc = cli.main(["pack", cue, "A", gt_path, "--out", os.path.join(d, "out"), "--id", "my.track"])
        self.assertEqual(rc, 2)
        self.assertIn("SLES-01921", err.getvalue())


if __name__ == "__main__":
    unittest.main()
