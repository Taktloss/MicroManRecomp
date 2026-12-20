import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import images  # noqa: E402


def _xy(t):
    return (t & 0xFF) * 32, (t >> 8) * 32


class TileTable(unittest.TestCase):
    def test_original_tiles_size(self):
        self.assertEqual(len(images.ORIGINAL_TILES), 184)
        for t in images.ORIGINAL_TILES:
            x, y = _xy(t)
            self.assertGreaterEqual(x, 512)
            self.assertGreaterEqual(y, 128)

    def test_free_tiles_excludes_own(self):
        own = min(images.ORIGINAL_TILES)
        c = {"blocks": [(b"\0" * 2048, b"", b""), (b"\0" * 2048, b"", b"")], "tiles": [own, own]}
        free = images.free_tiles(c)
        self.assertEqual(len(free), 183)
        self.assertNotIn(own, free)
        self.assertEqual(free, sorted(free, key=images._order))

    def test_tile_union(self):
        c = {"blocks": [(b"\0" * 4096, b"", b"")], "tiles": [0x0410, 0x0411]}
        self.assertEqual(images.tile_union([c]), {0x0410, 0x0411})


if __name__ == "__main__":
    unittest.main()
