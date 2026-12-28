import contextlib
import io
import os
import tempfile
import unittest

from tools.anzeigen import eigene, osd
from tools.mmtrack import disc

CUE = os.environ.get("CUE", "")


class Folder(unittest.TestCase):
    def test_refuses_what_is_no_game(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(SystemExit):
                eigene.main(["x.cue", d])
            self.assertEqual(os.listdir(d), [])

    def test_refuses_the_project_folder(self):
        """It has a folder "mods" too, but what lands there could be committed."""
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "mods", "preloaded"))
            with self.assertRaises(SystemExit) as e:
                eigene.main(["x.cue", d])
            self.assertIn("Spielordner", str(e.exception))


@unittest.skipUnless(os.path.exists(CUE), "needs the disc")
class Disc(unittest.TestCase):
    def test_every_drawing_shrunk_is_the_portrait(self):
        """Right figure, right side, right place, in all colours: moved by two of its pixels it fits worse."""
        o = osd.Osd.of(CUE)
        d = eigene.Drawings(disc.read_file(CUE, disc.find(CUE, eigene.FILE)))
        s = eigene.SCALE

        def off(small, rows, dx):
            total = n = 0
            for y in range(2, eigene.H - 2):
                for x in range(2, eigene.W - 2):
                    if small[y][x] is None:
                        continue
                    block = [rows[y * s + j][((x + dx) * s + i) * 4:][:4] for j in range(s) for i in range(s)]
                    for c in range(3):
                        total += abs(sum(p[c] for p in block) / s / s - small[y][x][c])
                    n += 3
            return total / n
        for i, (name, x, y, *_) in enumerate(eigene.PORTRAITS):
            for c in range(eigene.COLOURS):
                p = [((v & 31) * 8, (v >> 5 & 31) * 8, (v >> 10 & 31) * 8) if v else None
                     for v in o.palette((osd.LEFT, 16 + i * eigene.COLOURS + c))]
                small = [[p[o.index(x + a, y + b)] for a in range(eigene.W)] for b in range(eigene.H)]
                rows = d.picture(i, c)
                here = off(small, rows, 0)
                self.assertLess(here, 56, (name, c))
                self.assertLess(here, min(off(small, rows, -2), off(small, rows, 2)), (name, c))

    def test_writes_into_the_players_folder_and_leaves_the_rest(self):
        with tempfile.TemporaryDirectory() as g:
            folder = os.path.join(g, eigene.FOLDER)
            os.makedirs(folder)
            os.makedirs(os.path.join(g, "mods", "bundled"))
            open(os.path.join(folder, "mine.png"), "w").close()
            with contextlib.redirect_stdout(io.StringIO()):
                eigene.main([CUE, g])
            names = os.listdir(folder)
            self.assertIn("mine.png", names)
            self.assertGreaterEqual(len(names), 1 + 12 * 9)


if __name__ == "__main__":
    unittest.main()
