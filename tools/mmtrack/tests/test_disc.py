import hashlib
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import disc  # noqa: E402
from synth import make_disc  # noqa: E402

PATTERN = bytes((i * 7) & 0xFF for i in range(3000))


class DiscTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cue = make_disc(self.tmp.name, {"MANIACS/TRACK/A.GT": PATTERN})

    def tearDown(self):
        self.tmp.cleanup()

    def test_list_files(self):
        self.assertEqual([f.name for f in disc.list_files(self.cue)], ["MANIACS/TRACK/A.GT"])
        self.assertEqual(disc.list_files(self.cue)[0].size, 3000)

    def test_read_file(self):
        f = disc.list_files(self.cue)[0]
        self.assertEqual(disc.read_file(self.cue, f), PATTERN)

    def test_image_sha256_is_data_track_file(self):
        with open(os.path.join(self.tmp.name, "t.bin"), "rb") as fh:
            want = hashlib.sha256(fh.read()).hexdigest()
        self.assertEqual(disc.image_sha256(self.cue), want)

    def test_find(self):
        self.assertEqual(disc.find(self.cue, "a.gt").name, "MANIACS/TRACK/A.GT")
        with self.assertRaises(disc.DiscError):
            disc.find(self.cue, "NOPE.GT")


if __name__ == "__main__":
    unittest.main()
