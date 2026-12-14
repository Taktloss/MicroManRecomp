import contextlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import cli  # noqa: E402
import synth  # noqa: E402


def make_disc_in(d, sub, files):
    os.makedirs(os.path.join(d, sub))
    return synth.make_disc(os.path.join(d, sub), files)


class CliTest(unittest.TestCase):
    def test_check_ok(self):
        with tempfile.TemporaryDirectory() as d:
            cue = synth.make_disc(d, {"MANIACS/TRACK/A.GT": synth.make_gt(), "MANIACS/TRACK/B.GT": synth.make_gt()})
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli.main(["check", cue])
        self.assertEqual(rc, 0)
        self.assertIn("GT ok 2/2", out.getvalue())

    def test_check_bad_file(self):
        with tempfile.TemporaryDirectory() as d:
            cue = synth.make_disc(d, {"MANIACS/TRACK/A.GT": b"NOPE" * 600})
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli.main(["check", cue])
        self.assertEqual(rc, 1)
        self.assertIn("A.GT", out.getvalue())

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = cli.main(list(args))
        return rc, out.getvalue() + err.getvalue()

    def test_export_build_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            gt_bytes = synth.make_gt()
            cue = make_disc_in(d, "disc", {"MANIACS/TRACK/A.GT": gt_bytes})
            folder, out = os.path.join(d, "a"), os.path.join(d, "A.GT")
            self.assertEqual(self.cli("export", cue, "A", folder)[0], 0)
            rc, text = self.cli("build", cue, folder, "--out", out)
            self.assertEqual(rc, 0, text)
            self.assertEqual(open(out, "rb").read(), gt_bytes)
            rc, text = self.cli("info", cue, "A")
            self.assertEqual(rc, 0)
            self.assertIn("Polygone", text)

    def test_export_refuses_existing_folder(self):
        with tempfile.TemporaryDirectory() as d:
            cue = make_disc_in(d, "disc", {"MANIACS/TRACK/A.GT": synth.make_gt()})
            folder = os.path.join(d, "a")
            self.cli("export", cue, "A", folder)
            rc, text = self.cli("export", cue, "A", folder)
            self.assertEqual(rc, 2)
            self.assertIn("track.json", text)

    def test_build_wrong_disc(self):
        with tempfile.TemporaryDirectory() as d:
            cue_a = make_disc_in(d, "da", {"MANIACS/TRACK/A.GT": synth.make_gt()})
            other = synth.make_gt(nodes=[(1, 2, 3, 0)])
            cue_b = make_disc_in(d, "db", {"MANIACS/TRACK/A.GT": other})
            folder = os.path.join(d, "a")
            self.cli("export", cue_a, "A", folder)
            rc, text = self.cli("build", cue_b, folder, "--out", os.path.join(d, "x.GT"))
            self.assertEqual(rc, 2)
            self.assertIn("Disc", text)
            self.assertFalse(os.path.exists(os.path.join(d, "x.GT")))


if __name__ == "__main__":
    unittest.main()
