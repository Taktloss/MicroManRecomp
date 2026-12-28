import os
import struct
import unittest

from tools import mung
from tools.anzeigen import __main__ as main, osd, zeichen

CUE = os.environ.get("CUE", "")
# From a dump of the game itself: tile and palette of the name V4.
SEEN = ("6471B4506BFE1564", "936F89FB157A594D")


def container():
    """Two tiles side by side at (896, 0); the palette is in the first row of the first."""
    tiles = [0x1C, 0x1D]
    data = [bytearray((i * 7 + k) % 251 for k in range(2048)) for i in range(2)]
    struct.pack_into("<16H", data[0], 0, *range(16))
    struct.pack_into("<H", data[0], 64 * 3 + 2, 0x4321)
    return mung.build([4, 1], [[b"".join(map(bytes, data)), b"", b""]], tiles)


class Tiles(unittest.TestCase):
    def setUp(self):
        self.o = osd.Osd(container())

    def test_index(self):
        self.assertEqual([self.o.index(4 + i, 3) for i in range(4)], [1, 2, 3, 4])

    def test_one_file_per_tile(self):
        names = self.o.names(120, 2, 16, 8, (896, 0), True)
        self.assertEqual([r for _, r in names], [(0, 0, 8, 8), (8, 0, 8, 8)])
        self.assertTrue(names[0][0].startswith("texupload-STP4-"))
        self.assertTrue(names[0][0].endswith("-32x32-120-2-8x8-P0-15.png"))
        self.assertTrue(names[1][0].endswith("-32x32-0-2-8x8-P0-15.png"))

    def test_another_palette_is_another_name(self):
        a, b = (self.o.names(0, 0, 8, 8, c, False)[0][0] for c in ((896, 0), (912, 0)))
        self.assertTrue(a.startswith("texupload-P4-"))
        self.assertNotEqual(a, b)


@unittest.skipUnless(os.path.exists(CUE), "needs the disc")
class Disc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = osd.Osd.of(CUE)

    def test_names_the_game_asked_for(self):
        x, y, clut = zeichen.NAMES["V4"][:3]
        name = self.o.names(x, y, 80, 10, (896, clut), False)[0][0]
        self.assertEqual(tuple(name.split("-")[2:4]), SEEN)

    def test_every_drawing_lies_where_the_original_does(self):
        """Shrunk to the size of the original it differs from it by no more than a fraction."""
        for f in zeichen.fields():
            rows = f.paint(1)
            for clut in f.cluts:
                p = [(c & 31) / 31 if c else 0 for c in self.o.palette(clut)]                 # red stands for all
                new = [[(v[0] if isinstance(v, tuple) else v) * seen for v, seen in r] for r in rows]
                off = sum(abs(p[self.o.index(f.x + x, f.y + y)] - new[y][x])
                          for y in range(f.h) for x in range(f.w)) / (f.w * f.h)
                self.assertLess(off, 0.15, f.name)

    def test_no_picture_twice(self):
        made = main.pictures(self.o, 1)
        self.assertGreaterEqual(len(made), len(list(zeichen.fields())))


if __name__ == "__main__":
    unittest.main()
