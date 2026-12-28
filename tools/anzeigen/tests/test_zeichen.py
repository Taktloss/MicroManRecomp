import contextlib
import io
import os
import tempfile
import unittest

from tools.anzeigen import __main__ as main, osd, zeichen
from tools.mmtrack import png

CUE = os.environ.get("CUE", "")
FOLDER = os.path.join(os.path.dirname(__file__), *[os.pardir] * 3, "mods", "preloaded", "textures", "SLES-01921")
# x, y, w, h and palette from the game's own table of its displays (199 entries, in the race's memory). Left out: the 108
# portraits, the symbols of the abilities, and soft shades like the gauge, where enlarging does as well.
DISPLAYS = (
    (256, 194, 56, 56, 896, 9), (256, 118, 76, 76, 896, 8), (208, 52, 16, 16, 896, 126), (112, 111, 16, 9, 896, 12),
    (112, 102, 16, 9, 896, 12), (112, 93, 16, 9, 896, 12), (112, 84, 16, 9, 896, 12), (240, 108, 8, 9, 896, 12),
    (240, 48, 12, 9, 896, 12), (240, 99, 8, 9, 896, 12), (240, 39, 12, 9, 896, 12), (240, 90, 8, 9, 896, 13),
    (336, 233, 36, 16, 896, 12), (480, 160, 32, 16, 896, 14), (480, 160, 32, 16, 896, 15),
    (480, 195, 28, 19, 896, 14), (480, 234, 24, 20, 896, 15), (64, 107, 44, 16, 896, 12), (440, 234, 40, 16, 896, 14),
    (440, 234, 40, 16, 896, 15), (480, 214, 24, 20, 896, 14), (480, 176, 28, 19, 896, 15),
    (208, 116, 16, 11, 912, 12), (240, 28, 12, 11, 912, 12), (240, 79, 8, 11, 912, 12), (240, 68, 8, 11, 912, 12),
    (336, 249, 28, 7, 896, 127), (336, 249, 28, 7, 912, 0), (336, 249, 28, 7, 912, 1), (336, 249, 28, 7, 912, 2),
    (336, 249, 28, 7, 912, 3), (336, 249, 28, 7, 912, 4), (336, 249, 28, 7, 912, 5), (336, 249, 28, 7, 912, 6),
    (336, 249, 28, 7, 912, 7), (256, 108, 80, 10, 896, 6), (256, 98, 80, 10, 896, 6), (256, 88, 80, 10, 896, 6),
    (128, 116, 80, 10, 896, 7), (128, 106, 80, 10, 896, 6), (128, 96, 80, 10, 896, 6), (128, 86, 80, 10, 896, 6),
    (128, 76, 80, 10, 896, 6), (128, 66, 80, 10, 896, 6), (128, 56, 80, 10, 896, 6), (128, 46, 80, 10, 896, 6),
    (128, 36, 80, 10, 896, 6), (336, 127, 44, 28, 896, 13), (112, 71, 16, 13, 912, 13), (312, 194, 20, 17, 912, 8),
    (112, 58, 16, 13, 912, 14), (112, 45, 16, 13, 912, 15), (336, 88, 44, 39, 896, 10), (336, 88, 44, 39, 896, 11),
    (64, 29, 48, 39, 896, 10), (64, 29, 48, 39, 896, 11), (64, 68, 44, 39, 896, 10), (64, 68, 44, 39, 896, 11),
    (312, 211, 16, 27, 912, 16), (240, 57, 8, 11, 912, 27), (256, 0, 184, 16, 896, 0), (256, 16, 176, 16, 896, 1),
    (128, 0, 112, 18, 896, 4), (128, 18, 104, 18, 896, 5), (256, 72, 148, 16, 896, 3), (256, 32, 152, 40, 896, 2),
)


class Table(unittest.TestCase):
    def test_every_display_is_drawn(self):
        drawn = [(f.x, f.y, f.x + f.w, f.y + f.h, c) for f in zeichen.fields() for c in f.cluts]
        for x, y, w, h, cx, cy in DISPLAYS:
            parts = [d for d in drawn if d[4] == (cx, cy) and d[0] >= x and d[1] >= y and d[2] <= x + w and d[3] <= y + h]
            self.assertTrue(parts, (x, y, cx, cy))

    def test_nothing_else_is_drawn(self):
        known = {(cx, cy) for *_, cx, cy in DISPLAYS}
        self.assertEqual({c for f in zeichen.fields() for c in f.cluts} - known, set())

    def test_a_picture_has_the_size_of_its_field(self):
        for f in zeichen.fields():
            rows = f.paint(2)
            self.assertEqual((len(rows), {len(r) for r in rows}), (f.h * 2, {f.w * 2}), f.name)

    def test_fields_do_not_overlap_with_one_palette(self):
        seen = {}
        for f in zeichen.fields():
            for c in f.cluts:
                for y in range(f.y, f.y + f.h):
                    for x in range(f.x, f.x + f.w):
                        self.assertNotIn((x, y, c), seen, f.name)
                        seen[x, y, c] = f.name


@unittest.skipUnless(os.path.exists(CUE), "needs the disc")
class Shipped(unittest.TestCase):
    def test_the_files_are_those_of_a_fresh_run(self):
        with tempfile.TemporaryDirectory() as fresh:
            with contextlib.redirect_stdout(io.StringIO()):
                main.main([CUE, fresh])
            self.assertEqual(set(os.listdir(FOLDER)) - {"LIESMICH.txt"}, set(os.listdir(fresh)))
            for name in os.listdir(fresh):
                self.assertEqual(png.read(os.path.join(FOLDER, name)), png.read(os.path.join(fresh, name)), name)


if __name__ == "__main__":
    unittest.main()
