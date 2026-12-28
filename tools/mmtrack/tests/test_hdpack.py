import os
import random
import re
import struct
import tempfile
import time
import unittest
from unittest import mock

from tools.mmtrack import hdpack, images, png, xxh3

NAME = re.compile(r"texupload-(P[48])-([0-9A-F]{16})-([0-9A-F]{16})-32x32-(\d+)-(\d+)-(\d+)x(\d+)-P0-(15|255)\.png\Z")


def picture(w, h, colour):
    return [[colour(x, y) for x in range(w)] for y in range(h)]


def many(x, y):
    return (x * 255 // 64 % 256, y * 255 // 64 % 256, (x // 3 * 7 + y) % 256, 255)


class HdpackTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir, self.out = os.path.join(tmp.name, "strecke"), os.path.join(tmp.name, "hd")
        os.mkdir(self.dir)
        patch = mock.patch.dict(os.environ, MMTRACK_CONFIG=os.path.join(tmp.name, "config"))
        patch.start()
        self.addCleanup(patch.stop)

    def laid(self, w, h, rows, **more):
        png.write(os.path.join(self.dir, "a.png"), w, h, rows)
        j = {"images": {"a": dict({"file": "a.png", "size": list(images.target_size(w, h))}, **more)}}
        errors = []
        slots, tiles = images.layout(images.prepare(self.dir, j["images"], errors), sorted(images.ORIGINAL_TILES), errors)
        self.assertEqual(errors, [])
        return j, tiles, slots

    def covered(self, tiles, slot):
        """The rectangles of the picture that the names stand for; the hashes are those of the tiles and the palette."""
        out = []
        blocks = {"%016X" % xxh3.hash64(b) for b in tiles.values()}
        for name, box in hdpack.names(tiles, slot):
            kind, tile, _, ox, oy, w, h, last = NAME.match(name).groups()
            per = 4 if kind == "P4" else 2
            self.assertIn(tile, blocks)
            self.assertEqual((int(w), int(h)), box[2:])
            self.assertEqual((int(ox) % per, int(w) % per), (0, 0))
            self.assertLessEqual(int(ox) + int(w), 32 * per)
            self.assertLessEqual(int(oy) + int(h), 32)
            self.assertEqual(last, "15" if per == 4 else "255")
            out.append(box)
        return out

    def test_names_of_16_colours(self):
        j, tiles, slots = self.laid(256, 64, picture(256, 64, many))
        s = slots["a"]
        self.assertEqual(sorted(self.covered(tiles, s)), [(0, 0, 128, 32), (0, 32, 128, 32), (128, 0, 128, 32), (128, 32, 128, 32)])
        x, y = s.clut % 64 * 16, s.clut >> 6
        tile = tiles[(y // 32) << 8 | x // 32]
        at = (y % 32 * 32 + x % 32) * 2
        self.assertIn("-%016X-32x32-" % xxh3.hash64(tile[at:at + 32]), hdpack.names(tiles, s)[0][0])

    def test_names_of_256_colours(self):
        j, tiles, slots = self.laid(128, 40, picture(128, 40, many), farben=256)
        self.assertEqual(sorted(self.covered(tiles, slots["a"])), [(0, 0, 64, 32), (0, 32, 64, 8), (64, 0, 64, 32), (64, 32, 64, 8)])
        s = slots["a"]
        x, y = s.clut % 64 * 16, s.clut >> 6
        palette = b"".join(tiles[(y // 32) << 8 | (x // 32 + i)][y % 32 * 64:][:64] for i in range(8))
        self.assertIn("-%016X-32x32-" % xxh3.hash64(palette), hdpack.names(tiles, s)[0][0])

    def test_names_of_block_palettes(self):
        j, tiles, slots = self.laid(128, 64, picture(128, 64, many), bloecke=True)
        got = hdpack.names(tiles, slots["a"])
        self.assertEqual(sorted(self.covered(tiles, slots["a"])), [(0, 0, 64, 32), (0, 32, 64, 32), (64, 0, 64, 32), (64, 32, 64, 32)])
        first = [NAME.match(n) for n, box in got if box[1] == 0]
        self.assertEqual(first[0][2], first[1][2])                  # the same tile
        self.assertNotEqual(first[0][3], first[1][3])               # with two palettes
        self.assertEqual({m[4] for m in first}, {"0", "64"})

    def test_narrow_picture(self):
        j, tiles, slots = self.laid(30, 10, picture(30, 10, many))
        self.assertEqual(self.covered(tiles, slots["a"]), [(0, 0, 32, 10)])

    def read(self):
        return {e: png.read(os.path.join(self.out, e)) for e in sorted(os.listdir(self.out))}

    def test_write_in_full_size(self):
        rows = picture(1024, 512, lambda x, y: (x // 4, y // 2, 7, 0 if x < 64 and y < 64 else 255))
        j, tiles, slots = self.laid(1024, 512, rows)
        self.assertEqual(hdpack.write(self.dir, j, tiles, slots, self.out), 8)
        got = self.read()
        for name, (x, y, w, h) in hdpack.names(tiles, slots["a"]):
            gw, gh, there = got[name]
            self.assertEqual((gw, gh), (4 * w, 4 * h))
            self.assertEqual([[p if p[3] else 0 for p in row] for row in there],
                             [[p if p[3] else 0 for p in row[4 * x:4 * (x + w)]] for row in rows[4 * y:4 * (y + h)]])

    def test_small_in_the_memory_large_in_hd(self):
        """"seite": 128 takes a quarter of the room and loses nothing in HD."""
        rows = picture(1024, 1024, lambda x, y: (x // 4, y // 4, (x ^ y) & 255, 255))
        png.write(os.path.join(self.dir, "a.png"), 1024, 1024, rows)
        errors = []
        for entry, want in (({"size": [128, 128], "seite": 128}, 8), ({"size": [256, 256]}, 4)):
            j = {"images": {"a": dict(entry, file="a.png")}}
            slots, tiles = images.layout(images.prepare(self.dir, j["images"], errors), sorted(images.ORIGINAL_TILES), errors)
            self.assertEqual((errors, slots["a"].w), ([], entry["size"][0]))
            self.assertEqual(hdpack.factor(1024, 1024, entry.get("seite", 256)), want)
            out = self.out + str(want)
            hdpack.write(self.dir, j, tiles, slots, out)
            self.assertEqual({png.size(os.path.join(out, n)) for n in os.listdir(out)}, {(512 // (1 if want == 4 else .5), 32 * want)})
        for bad in (100, True, "128"):
            errors = []
            images.prepare(self.dir, {"a": {"file": "a.png", "size": [128, 128], "seite": bad}}, errors)
            self.assertIn("seite", errors[0])

    def test_factor(self):
        for size, factor in ((500, 0), (512, 2), (1023, 2), (1024, 4), (2047, 4)):
            with self.subTest(size=size):
                self.assertEqual(hdpack.factor(size, size), factor)
        self.assertEqual(hdpack.factor(2048, 2048), 8)
        self.assertEqual(hdpack.factor(200, 200), 0)
        for short in range(1, 1025):                    # the shorter side is rounded, the longer one says it
            self.assertEqual((hdpack.factor(1024, short), hdpack.factor(short, 1024)), (4, 4), short)
            self.assertEqual(hdpack.factor(512, min(short, 512)), 2, short)

    def test_colours_stay_when_it_gets_smaller(self):
        rows = picture(700, 700, lambda x, y: (200, 100, 50, 255) if x < 350 else (9, 9, 9, 0))
        j, tiles, slots = self.laid(700, 700, rows)
        hdpack.write(self.dir, j, tiles, slots, self.out)
        seen = {p for w, h, there in self.read().values() for row in there for p in row}
        self.assertEqual({p for p in seen if p[3]}, {(200, 100, 50, 255)})      # nothing of what cannot be seen
        self.assertIn(0, {p[3] for p in seen})

    def test_small_pictures_give_nothing(self):
        j, tiles, slots = self.laid(64, 64, picture(64, 64, many))
        self.assertEqual(hdpack.write(self.dir, j, tiles, slots, self.out), 0)
        self.assertFalse(os.path.exists(self.out))
        self.assertEqual(hdpack.write(self.dir, {}, {}, {}, self.out), 0)

    def test_largest_is_fast_and_kept(self):
        r = random.Random(3)
        noise = [bytes(r.randrange(256) for _ in range(4 * 2000)) for _ in range(16)]
        rows = [[(*noise[y % 16][4 * x:4 * x + 3], 255) for x in range(2000)] for y in range(2000)]
        path = os.path.join(self.dir, "a.png")
        png.write(path, 2000, 2000, rows)
        begin = time.monotonic()
        first = hdpack.large(path, 1024, 1024)
        self.assertLess(time.monotonic() - begin, 15)
        begin = time.monotonic()
        self.assertEqual(hdpack.large(path, 1024, 1024), first)
        self.assertLess(time.monotonic() - begin, 1)
        self.assertEqual(len(first), 1024 * 1024 * 4)


if __name__ == "__main__":
    unittest.main()
