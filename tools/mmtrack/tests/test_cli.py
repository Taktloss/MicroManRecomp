import contextlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import cli  # noqa: E402
import synth  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
