import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
import tempfile  # noqa: E402

import struct  # noqa: E402
import time  # noqa: E402
from unittest import mock  # noqa: E402

from mmtrack import gt, images, png, vram  # noqa: E402
import synth  # noqa: E402
from test_visual import FLOOR, SEMI, UV12, WALL12, poly12  # noqa: E402

RAT_OWN = [0x410, 0x411, 0x412, 0x510, 0x511, 0x512, 0x610, 0x611, 0x612, 0x710, 0x711, 0x712]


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


def c15(r, g, b):
    return (r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10)


class Prepare(unittest.TestCase):
    def test_target_size(self):
        for src, dst in (((256, 256), (256, 256)), ((512, 256), (256, 128)), ((300, 200), (256, 171)),
                         ((1000, 1), (256, 1)), ((10, 20), (10, 20)), ((200, 300), (171, 256))):
            self.assertEqual(images.target_size(*src), dst, src)

    def test_shrink_box_average(self):
        row = [(0, 0, 0, 255), (255, 255, 255, 255)] * 256
        w, h, rows = images.shrink(512, 2, [row, row])
        self.assertEqual((w, h), (256, 1))
        self.assertEqual(rows[0][0], (127, 127, 127, 255))

    def test_shrink_alpha_half(self):
        _, _, rows = images.shrink(512, 1, [[(0, 0, 0, 0), (200, 100, 50, 255)] * 256])
        self.assertEqual(rows[0][0], (200, 100, 50, 255))
        _, _, rows = images.shrink(1024, 1, [([(0, 0, 0, 0)] * 3 + [(200, 100, 50, 255)]) * 256])
        self.assertEqual(rows[0][0][3], 0)

    def test_shrink_small_unchanged(self):
        rows = [[(1, 2, 3, 255), (4, 5, 6, 0)]]
        self.assertEqual(images.shrink(2, 1, rows), (2, 1, rows))

    def test_quantize_few_colors(self):
        rows = [[(255, 0, 0, 255), (0, 0, 0, 255), (0, 255, 0, 255), (9, 9, 9, 10)]]
        pal, idx = images.quantize(rows)
        self.assertEqual(len(pal), 16)
        self.assertEqual(pal[0], 0)
        self.assertEqual(pal[1:4], [0x8000, c15(255, 0, 0), c15(0, 255, 0)])
        self.assertEqual(idx, [[2, 1, 3, 0]])

    def test_quantize_many_colors(self):
        rows = [[(i * 8, i * 8, i * 8, 255) for i in range(32)]]
        pal, idx = images.quantize(rows)
        self.assertEqual(images.quantize(rows), (pal, idx))
        self.assertEqual(len(set(pal[1:])), 15)
        self.assertTrue(all(1 <= i <= 15 for i in idx[0]))
        self.assertEqual(sorted(set(idx[0])), list(range(1, 16)))

    def test_quantize_large_areas_keep_their_colour(self):
        """Big flat areas keep their own palette colour although JPEG edges add many rare mixed
        colours (seen on a black-bordered sign: border and green field shared one colour)."""
        black, green, red, yellow, blue = (0, 0, 0), (24, 180, 48), (230, 24, 24), (250, 220, 24), (24, 72, 230)
        rows = [[black + (255,)] * 6000, [green + (255,)] * 10000, [red + (255,)] * 10000,
                [yellow + (255,)] * 9000, [blue + (255,)] * 9000]
        rare = []
        for i in range(60):                          # 1..3 pixels each, spread over the cube
            c = ((i * 37) % 256, (i * 91) % 256, (i * 53) % 256)
            rare += [c + (255,)] * (1 + i % 3)
        rows.append(rare)
        pal, idx = images.quantize(rows)
        for row, c in zip(idx, (black, green, red, yellow, blue)):
            got = images._ch(pal[row[0]] & 0x7FFF)
            want = images._ch(images._c15(c + (255,)))
            self.assertLessEqual(max(abs(x - y) for x, y in zip(want, got)), 1, (c, got))

    def test_split_keeps_heavy_colours_apart(self):
        """The weighted median falls on a heavy colour: it goes to the side that balances better
        (sign: black border 6138 px and green field 10219 px ended in one box)."""
        def c(r, g, b):
            return r | (g << 5) | (b << 10)
        box = [(c(0, 0, 0), 6138), (c(3, 11, 4), 203), (c(3, 22, 6), 10219), (c(2, 23, 5), 2), (c(2, 23, 4), 1)]
        lo, hi = images._split(box, 1)
        self.assertIn((c(0, 0, 0), 6138), lo)
        self.assertIn((c(3, 22, 6), 10219), hi)
        self.assertTrue(lo and hi)
        self.assertEqual(images._split([(c(0, 0, 0), 5), (c(0, 9, 0), 1)], 1), ([(c(0, 0, 0), 5)], [(c(0, 9, 0), 1)]))

    def test_quantize_degenerate(self):
        pal, idx = images.quantize([[(5, 5, 5, 0)] * 3])
        self.assertEqual(idx, [[0, 0, 0]])
        self.assertEqual(pal, [0] + [0x8000] * 15)
        pal, idx = images.quantize([[(255, 255, 255, 255)] * 3])
        self.assertEqual(pal[1], 0x7FFF)
        self.assertEqual(idx, [[1, 1, 1]])

    def test_prepare_ok(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "textures", "eigene"))
            png.write(os.path.join(d, "textures", "eigene", "a.png"), 300, 2, [[(255, 0, 0, 255)] * 300] * 2)
            errors = []
            out = images.prepare(d, {"a": {"file": "textures/eigene/a.png", "size": [256, 2]}}, errors)
        self.assertEqual(errors, [])
        self.assertEqual([(p.name, p.w, p.h) for p in out], [("a", 256, 2)])
        self.assertEqual(out[0].index[0][0], 1)
        self.assertEqual(images.prepare(d, None, errors), [])
        self.assertEqual(images.prepare(d, {}, errors), [])

    def test_prepare_levels(self):
        with tempfile.TemporaryDirectory() as d:
            rows = [[(x, 255 - x, 3 * x & 255, 255) for x in range(64)]] * 8
            png.write(os.path.join(d, "a.png"), 64, 8, rows)
            base = {"file": "a.png", "size": [64, 8]}
            errors = []
            p16 = images.prepare(d, {"a": dict(base)}, errors)[0]
            p256 = images.prepare(d, {"a": dict(base, farben=256)}, errors)[0]
            pr = images.prepare(d, {"a": dict(base, raster=True)}, errors)[0]
            self.assertEqual(errors, [])
            self.assertEqual((p16.bits, len(p16.palette)), (4, 16))
            self.assertEqual((p256.bits, len(p256.palette)), (8, 256))
            self.assertEqual((pr.bits, pr.index), (4, images.quantize(rows, 15, True)[1]))
            self.assertEqual(p256.index, images.quantize(rows, 255)[1])
            for extra, text in ((dict(farben=255), "farben muss 16 oder 256 sein."),
                                (dict(farben=True), "farben muss 16 oder 256 sein."),
                                (dict(raster=1), "raster muss true oder false sein.")):
                errors = []
                self.assertEqual(images.prepare(d, {"a": dict(base, **extra)}, errors), [])
                self.assertEqual(errors, ["Bild a: " + text])

    def test_prepare_corrupt_png_is_message(self):
        with tempfile.TemporaryDirectory() as d:
            png.write(os.path.join(d, "x.png"), 20, 20, [[(i, 2 * i, 3, 255) for i in range(20)]] * 20)
            data = bytearray(open(os.path.join(d, "x.png"), "rb").read())
            at = data.index(b"IDAT") + 12
            data[at:at + 6] = b"\xff" * 6
            open(os.path.join(d, "x.png"), "wb").write(bytes(data))
            open(os.path.join(d, "t.png"), "wb").write(png.SIG + b"\0\0\0\x0dIHDR\0\0")
            for f in ("x.png", "t.png", "a\0b.png"):
                errors = []
                self.assertEqual(images.prepare(d, {"x": {"file": f, "size": [20, 20]}}, errors), [])
                self.assertEqual(len(errors), 1, f)
                self.assertTrue(errors[0].startswith("Bild x: "), errors[0])

    def test_prepare_errors(self):
        with tempfile.TemporaryDirectory() as d:
            png.write(os.path.join(d, "x.png"), 300, 200, [[(1, 2, 3, 255)] * 300] * 200)
            with open(os.path.join(d, "bad.png"), "wb") as fh:
                fh.write(b"JPEG")
            cases = [
                {"x": {"file": "fehlt.png", "size": [1, 1]}},
                {"x": {"file": "bad.png", "size": [1, 1]}},
                {"x": {"file": "x.png", "size": [256, 128]}},
                {"x": {"file": "x.png"}},
                {"A-b": {"file": "x.png", "size": [256, 171]}},
            ]
            msgs = []
            for c in cases:
                errors = []
                self.assertEqual(images.prepare(d, c, errors), [])
                self.assertEqual(len(errors), 1, (c, errors))
                msgs.append(errors[0])
            errors = []
            images.prepare(d, ["x"], errors)
            self.assertEqual(len(errors), 1)
        for m in msgs[:4]:
            self.assertTrue(m.startswith("Bild x: "), m)
        self.assertIn("neu exportieren", msgs[2])
        self.assertIn("256 × 171", msgs[2])
        self.assertTrue(msgs[4].startswith("Bild A-b: "), msgs[4])


def ramp(w=256, h=8):
    return [[(x, x, x, 255) for x in range(w)] for _ in range(h)]


def grey8(pal, i):                       # palette entry -> 8-bit grey (red channel)
    return (pal[i] & 31) * 255 // 31


class Quantize8(unittest.TestCase):
    def test_quantize_default_unchanged(self):
        rows = ramp()
        self.assertEqual(images.quantize(rows), images.quantize(rows, 15, False))
        self.assertEqual(len(images.quantize(rows)[0]), 16)

    def test_quantize256_exact_and_cut(self):
        rows = [[((i * 8) & 255, (i * 8) >> 8 << 3, 0, 255) for i in range(255)]]
        pal, idx = images.quantize(rows, 255)
        self.assertEqual(len(pal), 256)
        self.assertEqual(pal[0], 0)
        self.assertEqual(sorted(pal[i] & 0x7FFF for i in set(idx[0])), sorted({images._c15(p) for p in rows[0]}))
        rows = [[((i * 8) & 255, (i * 8) >> 8 << 3, 0, 255) for i in range(256)]]
        pal, idx = images.quantize(rows, 255)
        self.assertEqual(len(pal), 256)
        self.assertTrue(all(1 <= v <= 255 for v in idx[0]))

    def test_dither_tracks_brightness(self):
        rows = ramp()
        for dither in (True, False):
            pal, idx = images.quantize(rows, 15, dither)
            errs = [abs(sum(grey8(pal, idx[y][x]) for y in range(8) for x in range(b, b + 16)) / 128
                        - sum(range(b, b + 16)) / 16) for b in range(16, 240, 16)]   # inner blocks: the
            # palette (box means) has no colour beyond the outermost ones, so the end blocks cannot match
            if dither:
                self.assertLessEqual(max(errs), 3, errs)
            else:
                self.assertGreater(max(errs), 3, errs)

    def test_dither_transparent_and_flat(self):
        c, t = (200, 100, 50, 255), (0, 0, 0, 0)
        pal, idx = images.quantize([[c, t, c], [t, t, t]], 15, True)
        self.assertEqual(idx, [[1, 0, 1], [0, 0, 0]])
        pa, ia = images.quantize([[c, (10, 200, 30, 255), t, c]], 15, True)
        pb, ib = images.quantize([[t, t, t, c]], 15, True)
        self.assertEqual(pa[ia[0][3]], pb[ib[0][3]])

    def test_dither_speed(self):
        rows = [[((x * 7 + y * 3) & 255, (x * y) & 255, (x ^ y) & 255, 255) for x in range(256)] for y in range(256)]
        t0 = time.time()
        images.quantize(rows, 255, True)
        self.assertLess(time.time() - t0, 15)


def colour_of(pal, i):
    return pal[i] & 0x7FFF


class QuantizeBlocks(unittest.TestCase):
    def test_single_block_equals_quantize(self):
        rows = [[(x * 4, y * 4, ((x ^ y) * 4) & 255, 255) for x in range(64)] for y in range(64)]
        for dither in (False, True):
            pal, idx = images.quantize(rows, dither=dither)
            self.assertEqual(images.quantize_blocks(rows, dither=dither), ([pal], idx))

    def test_blocks_exact(self):
        reds = [(40 + 24 * i, 8, 8, 255) for i in range(8)]
        blues = [(8, 8, 40 + 24 * i, 255) for i in range(7)]
        rows = [[reds[(x + y) % 8] if x < 64 else blues[(x + y) % 7] for x in range(128)] for y in range(64)]
        pals, idx = images.quantize_blocks(rows)
        self.assertEqual(len(pals), 2)
        self.assertTrue(all(len(p) == 16 for p in pals))
        for y in range(64):
            for x in range(128):
                self.assertEqual(colour_of(pals[x // 64], idx[y][x]), images._c15(rows[y][x]), (x, y))

    def test_blocks_odd_size(self):
        a, b, g = (200, 200, 200, 255), (16, 16, 16, 255), (0, 248, 0, 255)
        rows = [[a if (x // 5 + y // 5) % 2 else b for x in range(100)] for y in range(70)]
        rows[69][99] = g
        pals, idx = images.quantize_blocks(rows)
        self.assertEqual(len(pals), 4)
        self.assertEqual((len(idx), len(idx[0])), (70, 100))
        self.assertEqual(colour_of(pals[3], idx[69][99]), images._c15(g))

    def test_blocks_transparent(self):
        t = (0, 0, 0, 0)
        rows = [[t if (x + y) % 3 == 0 else (x * 2, y * 4, 99, 255) for x in range(128)] for y in range(64)]
        for dither in (False, True):
            pals, idx = images.quantize_blocks(rows, dither=dither)
            for y in range(64):
                for x in range(128):
                    self.assertEqual(idx[y][x] == 0, rows[y][x][3] < 128, (x, y, dither))

    def test_blocks_dither_crosses(self):
        rows = [[(2 * x, 2 * x, 2 * x, 255) for x in range(128)] for _ in range(16)]
        pals, idx = images.quantize_blocks(rows, dither=True)
        for b in range(8, 120, 8):
            got = sum(grey8(pals[x // 64], idx[y][x]) for y in range(16) for x in range(b, b + 8)) / 128
            want = sum(2 * x for x in range(b, b + 8)) / 8
            self.assertLessEqual(abs(got - want), 4, (b, got, want))

    def test_prepare_blocks(self):
        with tempfile.TemporaryDirectory() as d:
            rows = [[(x, y, (x * y) & 255, 255) for x in range(256)] for y in range(256)]
            png.write(os.path.join(d, "a.png"), 256, 256, rows)
            base = {"file": "a.png", "size": [256, 256]}
            errors = []
            pb = images.prepare(d, {"a": dict(base, bloecke=True)}, errors)[0]
            pr = images.prepare(d, {"a": dict(base, bloecke=True, raster=True)}, errors)[0]
            p0 = images.prepare(d, {"a": dict(base, bloecke=False)}, errors)[0]
            self.assertEqual(errors, [])
            self.assertEqual((pb.block, pb.bits, len(pb.palettes)), (64, 4, 16))
            self.assertEqual(pb.palette, pb.palettes[0])
            self.assertEqual((pb.palettes, pb.index), images.quantize_blocks(rows))
            self.assertEqual((pr.palettes, pr.index), images.quantize_blocks(rows, dither=True))
            self.assertEqual((p0.block, p0.palettes), (0, None))
            for extra, text in ((dict(bloecke=1), "bloecke muss true oder false sein."),
                                (dict(bloecke="ja"), "bloecke muss true oder false sein."),
                                (dict(farben=256, bloecke=True), "bloecke geht nur mit 16 Farben.")):
                errors = []
                self.assertEqual(images.prepare(d, {"a": dict(base, **extra)}, errors), [])
                self.assertEqual(errors, ["Bild a: " + text])


def prep(name, w, h, fill=1, bits=4):
    n = 16 if bits == 4 else 256
    return images.Prepared(name, w, h, [0] + [0x1234] * (n - 1), [[fill] * w for _ in range(h)], bits)



def prepb(name, w, h, base=0x100):
    n = -(-w // 64) * -(-h // 64)
    pals = [[0] + [base + 16 * i + j for j in range(15)] for i in range(n)]
    return images.Prepared(name, w, h, pals[0], [[1] * w for _ in range(h)], 4, pals, 64)


def read_palette(tiles, clut):
    cx, cy = (clut & 63) * 16, clut >> 6
    return list(struct.unpack_from("<16H", tiles[tid(cx, cy)], ((cy % 32) * 32 + cx % 32) * 2))

def rat_free():
    return sorted(images.ORIGINAL_TILES - set(RAT_OWN), key=images._order)


def tid(x, y):
    return ((y // 32) << 8) | (x // 32)


class Layout(unittest.TestCase):
    def test_layout_sizes(self):
        errors = []
        slots, tiles = images.layout([prep("a", 128, 32), prep("b", 129, 32), prep("c", 128, 33)],
                                     rat_free(), errors)
        self.assertEqual(errors, [])
        self.assertEqual(len(tiles), 1 + 2 + 2 + 1)            # images + one palette tile
        for s in slots.values():
            self.assertLessEqual(s.u0 + s.w - 1, 255)
            self.assertLessEqual(s.v0 + s.h - 1, 255)

    def test_layout_same_page(self):
        errors = []
        slots, tiles = images.layout([prep("a", 256, 64)], rat_free(), errors)
        s = slots["a"]
        self.assertEqual(s.u0, 0)
        pal = tid((s.clut & 63) * 16, s.clut >> 6)
        pages = {(vram._tile_xy(t)[0] // 64, vram._tile_xy(t)[1] // 256) for t in tiles if t != pal}
        self.assertEqual(len(pages), 1)

    def test_layout_pixels(self):
        p = images.Prepared("a", 4, 1, [0, 1, 2, 3, 4] + [0x8000] * 11, [[1, 2, 3, 4]])
        errors = []
        slots, tiles = images.layout([p], rat_free(), errors)
        s = slots["a"]
        x = (s.page & 15) * 64 + s.u0 // 4
        y = (s.page >> 4) * 256 + s.v0
        blk = tiles[tid(x, y)]
        o = ((y % 32) * 32 + x % 32) * 2
        self.assertEqual(struct.unpack_from("<H", blk, o)[0], 0x4321)
        cx, cy = (s.clut & 63) * 16, s.clut >> 6
        self.assertEqual(cx % 16, 0)
        pb = tiles[tid(cx, cy)]
        po = ((cy % 32) * 32 + cx % 32) * 2
        self.assertEqual(list(struct.unpack_from("<16H", pb, po)), p.palette)

    def test_layout_full(self):
        imgs = ([prep("q%d" % i, 256, 256) for i in range(8)] + [prep("h%d" % i, 256, 128) for i in range(5)]
                + [prep("k", 128, 96)])
        errors = []
        slots, tiles = images.layout(imgs, rat_free(), errors)
        self.assertEqual(errors, [])
        self.assertEqual(len(tiles), 172)
        self.assertEqual(set(tiles), set(rat_free()))
        errors = []
        self.assertEqual(images.layout(imgs + [prep("z", 16, 16)], rat_free(), errors), ({}, {}))
        self.assertEqual(len(errors), 1)
        self.assertIn("Kacheln fehlen", errors[0])

    def test_layout_block_palettes(self):
        b = prepb("b", 256, 256)
        errors = []
        slots, tiles = images.layout([b, prep("n1", 128, 32), prep("n2", 128, 32)], rat_free(), errors)
        self.assertEqual(errors, [])
        s = slots["b"]
        self.assertEqual((s.block, len(s.cluts), len(set(s.cluts))), (64, 16, 16))
        self.assertEqual(s.clut, s.cluts[0])
        for i, c in enumerate(s.cluts):
            self.assertEqual(read_palette(tiles, c), b.palettes[i])
        for n in ("n1", "n2"):
            self.assertEqual((slots[n].block, slots[n].cluts), (0, ()))
            self.assertEqual(read_palette(tiles, slots[n].clut), [0] + [0x1234] * 15)
            self.assertNotIn(slots[n].clut, s.cluts)
        self.assertEqual(len(tiles), 16 + 1 + 1 + 1)

    def test_layout_block_palettes_span_tiles(self):
        bs = [prepb("b%d" % i, 256, 256, 0x100 + 0x400 * i) for i in range(5)]
        errors = []
        slots, tiles = images.layout(bs, rat_free(), errors)
        self.assertEqual(errors, [])
        self.assertEqual(len(tiles), 5 * 16 + 2)
        for b in bs:
            for i, c in enumerate(slots[b.name].cluts):
                self.assertEqual(read_palette(tiles, c), b.palettes[i])
        imgs = ([prepb("q%d" % i, 256, 256) for i in range(8)]
                + [prep("h%d" % i, 256, 128) for i in range(5)] + [prep("k", 128, 96)])
        errors = []
        self.assertEqual(images.layout(imgs, rat_free(), errors), ({}, {}))           # 134 palettes: 3 tiles
        self.assertEqual(errors, ["Bilder: 2 Kacheln fehlen (frei 172, gebraucht 174); kleinere oder weniger "
                                  "Bilder verwenden."])

    def test_layout_no_piece_names_image(self):
        column = [((y // 32) << 8) | 0x1e for y in range(256, 512, 32)]    # one free column (SCALECTR)
        errors = []
        self.assertEqual(images.layout([prep("w", 256, 64)], column, errors), ({}, {}))
        self.assertEqual(len(errors), 1)
        self.assertIn("Bild w (256 × 64)", errors[0])
        self.assertNotIn("Kacheln fehlen", errors[0])

    def test_layout_no_free(self):
        errors = []
        self.assertEqual(images.layout([prep("a", 8, 8)], [], errors), ({}, {}))
        self.assertIn("Kacheln fehlen", errors[0])
        self.assertEqual(images.layout([], [], errors), ({}, {}))


class Room(unittest.TestCase):
    def both(self, entries):
        """The same from room and from layout with real pictures of these sizes."""
        prepared = [prepb(n, *e["size"]) if e.get("bloecke") else prep(n, *e["size"], bits=8 if e.get("farben") == 256 else 4)
                    for n, e in sorted(entries.items())]
        errors, container = [], {"tiles": RAT_OWN, "blocks": [(b"", b"", b"")]}
        with mock.patch.object(vram, "_entry_tiles", return_value=[RAT_OWN]):
            free = images.free_tiles(container)
            _, tiles = images.layout(prepared, free, errors)
            t = time.perf_counter()
            taken, left, messages = images.room(container, entries, set(entries))
            self.assertLess(time.perf_counter() - t, .05)
        self.assertEqual(messages, errors)
        self.assertEqual((taken, left), (len(free), 0) if errors else (len(tiles), len(free) - len(tiles)))
        return errors

    def test_the_same_as_layout(self):
        for n in 0, 1, 12, 42, 43:
            got = self.both({"b%02d" % i: {"file": "", "size": [128, 128]} for i in range(n)})
            self.assertEqual(bool(got), n == 43)
        self.assertFalse(self.both({"a": {"size": [256, 256], "farben": 256}, "b": {"size": [200, 70], "bloecke": True},
                                    "c": {"size": [1, 1]}}))

    def test_only_what_is_used(self):
        with mock.patch.object(vram, "_entry_tiles", return_value=[RAT_OWN]):
            self.assertEqual(images.room({}, {"a": {"size": [128, 128]}, "b": {"size": [128, 128]}, "c": {}}, {"a", "c", "d"}),
                             (5, 167, []))


class Layout8(unittest.TestCase):
    def one(self, w, h=32):
        errors = []
        slots, tiles = images.layout([prep("a", w, h, 7, bits=8)], rat_free(), errors)
        self.assertEqual(errors, [])
        return slots["a"], tiles

    def test_layout8_widths(self):
        for w, n, u0 in ((64, 1, 64), (65, 2, 64), (192, 3, 64), (193, 4, 0), (256, 4, 0)):
            s, tiles = self.one(w)
            self.assertEqual(len(tiles), n + 8, w)                    # image + palette strip
            self.assertEqual((s.mode, s.u0), (1, u0), w)
            self.assertLessEqual(s.u0 + s.w - 1, 255)
            x = (s.page & 15) * 64 + s.u0 // 2
            self.assertEqual(x % 64 + 32 * n <= 128, True)

    def test_layout8_bytes(self):
        p = images.Prepared("a", 4, 1, [0] + list(range(1, 256)), [[1, 2, 3, 4]], 8)
        errors = []
        slots, tiles = images.layout([p], rat_free(), errors)
        s = slots["a"]
        x, y = (s.page & 15) * 64 + s.u0 // 2, (s.page >> 4) * 256 + s.v0
        blk = tiles[tid(x, y)]
        o = ((y % 32) * 32 + x % 32) * 2
        self.assertEqual(struct.unpack_from("<2H", blk, o), (0x0201, 0x0403))
        cx, cy = (s.clut & 63) * 16, s.clut >> 6
        row = b"".join(tiles[tid(cx + 32 * i, cy)][(cy % 32) * 64:(cy % 32) * 64 + 64] for i in range(8))
        self.assertEqual(list(struct.unpack("<256H", row)), p.palette)

    def test_layout8_strip_rows(self):
        imgs = [prep("p%02d" % k, 64, 32, bits=8) for k in range(33)]
        errors = []
        slots, tiles = images.layout(imgs, rat_free(), errors)
        self.assertEqual(errors, [])
        self.assertEqual(len(tiles), 33 + 16)
        cluts = [(slots["p%02d" % k].clut & 63, slots["p%02d" % k].clut >> 6) for k in range(33)]
        self.assertEqual([cy % 32 for _, cy in cluts], [k % 32 for k in range(33)])
        self.assertEqual(len({cx for cx, _ in cluts[:32]}), 1)
        self.assertNotEqual((cluts[0][0], cluts[0][1] // 32), (cluts[32][0], cluts[32][1] // 32))

    def test_layout_mixed_disjoint(self):
        imgs = [prep("e", 256, 128, bits=8)] + [prep("f%d" % i, 256, 256) for i in range(3)]
        errors = []
        slots, tiles = images.layout(imgs, rat_free(), errors)
        self.assertEqual(errors, [])
        self.assertEqual(len(tiles), 16 + 8 + 48 + 1)
        self.assertTrue(set(tiles) <= set(rat_free()))
        self.assertEqual([slots[n].mode for n in ("e", "f0", "f1", "f2")], [1, 0, 0, 0])

    def test_layout8_no_room(self):
        column = [((y // 32) << 8) | 0x1e for y in range(256, 512, 32)]
        errors = []
        self.assertEqual(images.layout([prep("w", 256, 256, bits=8)], column, errors), ({}, {}))
        self.assertEqual(errors, ["Bild w (256 Farben, 256 × 256) findet keinen Platz; auf 16 Farben stellen "
                                  "oder kleiner machen."])

    def test_layout8_no_strip(self):
        column = [((y // 32) << 8) | 0x1e for y in range(256, 512, 32)]
        errors = []
        self.assertEqual(images.layout([prep("w", 64, 32, bits=8)], column, errors), ({}, {}))
        self.assertEqual(errors, ["Bilder: keine 8 freien Kacheln nebeneinander für die 256-Farben-Palette; "
                                  "Bilder auf 16 Farben stellen."])


class Template(unittest.TestCase):
    def slot(self):
        return images.Slot("a", 64, 32, page=0x19, clut=0x4036, u0=128, v0=96)

    def test_retarget(self):
        p = gt.Poly(12, poly12(WALL12, UV12, tpage=0x0015 | 0x0060 | 0x0100))
        q = images.retarget(p, self.slot())
        self.assertEqual(q.tpage & 0x19F, 0x19)
        self.assertEqual(q.tpage & ~0x19F & 0xFFFF, 0x0060)
        self.assertEqual(q.clut, 0x4036)
        self.assertEqual(bytes(q.raw[40:43]), bytes((128, 128, 128)))
        self.assertEqual(p.tpage, 0x0175)               # the template stays as it was
        t = gt.Poly(8, synth.poly8([(1, 2, 3), (4, 5, 6), (7, 8, 9)]))
        r = images.retarget(t, self.slot())
        self.assertEqual((r.clut, r.tpage & 0x19F), (0x4036, 0x19))
        self.assertEqual(bytes(r.raw[32:35]), bytes((128, 128, 128)))

    def test_retarget_mode(self):
        p = gt.Poly(12, poly12(WALL12, UV12, tpage=0x0015 | 0x0060 | 0x0100))
        s = self.slot()
        self.assertEqual(images.retarget(p, s).tpage & 0x1E0, 0x0060)
        s.mode = 1
        self.assertEqual(images.retarget(p, s).tpage & 0x1E0, 0x0060 | 0x0080)

    def test_poly_template(self):
        semi = poly12(SEMI, UV12, code=0x2E)
        tri = synth.poly8([(1, 2, 3), (4, 5, 6), (7, 8, 9)])
        quad = poly12(WALL12, UV12)
        g = gt.Geometry(synth.section((3, 1, 1), {0: [semi], 1: [tri], 2: [quad]}))
        self.assertEqual(images.poly_template(g).kind, 12)
        g = gt.Geometry(synth.section((2, 1, 1), {0: [semi], 1: [tri]}))
        self.assertEqual(images.poly_template(g).kind, 8)
        self.assertIsNone(images.poly_template(g, quad_only=True))
        g = gt.Geometry(synth.section((1, 1, 1), {0: [semi]}))
        self.assertIsNone(images.poly_template(g))

    def test_wall_template(self):
        g = gt.Geometry(synth.section((1, 1, 1), {0: [poly12(WALL12, UV12)]}))
        t = images.wall_template(g, self.slot())
        self.assertEqual(t.size, (1024, 1024))
        self.assertEqual(t.uv, {(0, 0): (128, 127), (1, 0): (191, 127), (0, 1): (128, 96), (1, 1): (191, 96)})
        self.assertEqual(gt.Poly(t.kind, t.raw).clut, 0x4036)
        self.assertEqual(images.wall_template(g, self.slot(), 754).size, (1024, 754))
        self.assertEqual(images.wall_template(g, self.slot(), 3000).size, (1024, 1000))

    def test_install_roundtrip(self):
        data = synth.make_gt(vram=b"\0" * 2048, tiles=[0x410])
        t = gt.read(data)
        pattern = bytes(range(256)) * 8
        images.install(t.container, {0x411: pattern})
        t2 = gt.read(gt.write(t))
        self.assertEqual(t2.container["tiles"], [0x410, 0x411, 0x410, 0x411])
        for e in (0, 1):
            v = vram.Vram.from_container(t2.container, e)
            self.assertEqual(v._hw(544, 128), 0x0100)
        t3 = gt.read(data)
        images.install(t3.container, {})
        self.assertEqual(gt.write(t3), data)

    def test_install_in_place(self):
        t = gt.read(synth.make_gt(vram=b"\1" * 2048 + b"\2" * 2048, tiles=[0x410, 0x412]))
        images.install(t.container, {0x412: b"\3" * 2048, 0x411: b"\4" * 2048})
        self.assertEqual(t.container["tiles"], [0x410, 0x412, 0x411] * 2)
        for v, _, _ in t.container["blocks"]:
            self.assertEqual(v, b"\1" * 2048 + b"\3" * 2048 + b"\4" * 2048)

    def test_tiles_that_only_the_old_faces_show(self):
        g = gt.Geometry(synth.section((1, 1, 1), {0: [poly12(WALL12, UV12)]}))
        p = next(p for p in g.polys() if p.textured)
        shown, palette = vram.tiles_of(p)
        own = sorted(shown | palette) + [0x0f1f]

        class Stock:
            container = {"blocks": [(bytes(2048 * len(own)), b"", b"")] * 2, "tiles": own * 2}
            entries = [None, None]

            @staticmethod
            def geometry(_):
                return g
        with mock.patch.object(images, "ORIGINAL_TILES", frozenset(own)):
            self.assertEqual(set(images.spare_tiles(Stock)), shown - palette)       # not 0f1f, which something else shows
            self.assertEqual(images.spare_tiles(Stock, {vram.texture_key(p)}), [])


if __name__ == "__main__":
    unittest.main()


class NearestTest(unittest.TestCase):
    def test_index_is_nearest_lowest_index_on_tie(self):
        """_Pal.index: smallest squared 5-bit distance, lowest palette index on a tie, for every
        15-bit colour (palette with duplicates and equidistant colours)."""
        import random
        r = random.Random(3)
        for n in (1, 2, 15, 255):
            cols = [r.randrange(1 << 15) for _ in range(n)]
            if n > 2:
                cols[1] = cols[0]
            pal = images._Pal({c: 1 for c in cols}, n)
            chans = [images._ch(c) for c in sorted(set(cols))]
            for c in range(0, 1 << 15, 37 if n == 255 else 7):
                q = images._ch(c)
                want = 1 + min(range(len(chans)),
                               key=lambda i: (sum((a - b) ** 2 for a, b in zip(q, chans[i])), i))
                self.assertEqual(pal.index(c), want, (n, c))
