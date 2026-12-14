import contextlib
import hashlib
import io
import os
import sys
import tempfile
import tomllib
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import cli, pack  # noqa: E402
from mmtrack.disc import DiscFile  # noqa: E402
import synth  # noqa: E402

ORIG = synth.make_gt()
FILE = DiscFile("MANIACS/TRACK/A.GT", 1000, len(ORIG) + 4096)
STOCK = ORIG + b"\x00" * 4096
DISC = "ab" * 32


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

    def run_pack(self, sub, gt_bytes=ORIG):
        return pack.pack(gt_bytes, FILE, STOCK, DISC, os.path.join(self.tmp.name, sub), "my.track", "1.0.0", "My Track")

    def test_pack_deterministic(self):
        self.run_pack("a")
        self.run_pack("b")
        a, b = files(os.path.join(self.tmp.name, "a")), files(os.path.join(self.tmp.name, "b"))
        self.assertEqual(a, b)
        self.assertIn(os.path.join("my.track", "1.0.0", "manifest.toml"), a)

    def test_pack_too_large(self):
        with self.assertRaises(pack.PackError) as cm:
            self.run_pack("a", ORIG + b"\x00" * 8192)
        self.assertIn("größer als das Original", str(cm.exception))
        self.assertIn("%d > %d Bytes" % (len(ORIG) + 8192, FILE.size), str(cm.exception))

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
