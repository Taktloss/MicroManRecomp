import os
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import png, vram  # noqa: E402


def rgb15(r, g, b):
    return (r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10)


def container():
    """Two entries sharing two tiles: tile 0x410 (x 512, y 128) holds a CLUT row at y=128 and a
    4-bit page region; tile 0x411 (x 544) holds 8-bit texels."""
    t0, t1 = bytearray(2048), bytearray(2048)
    clut = [0, rgb15(255, 0, 0), rgb15(0, 255, 0), rgb15(0, 0, 255), rgb15(255, 0, 0)]
    for i, c in enumerate(clut):
        struct.pack_into("<H", t0, 2 * i, c)
    struct.pack_into("<H", t0, 64 * 1 + 2 * 0, 0x3210)      # row y=129, x=512: indices 0,1,2,3
    t1[64 * 2] = 2                                          # row y=130, x=544: 8-bit index 2
    t1[64 * 2 + 1] = 3
    v = bytes(t0 + t1)
    return {"blocks": [(v, b"", b"x"), (v, b"", b"y")], "tiles": [0x410, 0x411, 0x410, 0x411]}


# tpage: x = (tp & 15) * 64, y = ((tp >> 4) & 1) * 256, mode = (tp >> 7) & 3
TP4 = 8                         # x 512, 4-bit
TP8 = 8 | (1 << 7)              # x 512, 8-bit
CLUT = (512 // 16) | (128 << 6)


def paeth(a, b, c):
    p = a + b - c
    return min((abs(p - a), 0, a), (abs(p - b), 1, b), (abs(p - c), 2, c))[2]


class PngTest(unittest.TestCase):
    def test_png_roundtrip(self):
        rows = [[(x * 40, y * 60, 7, 255 if x else 0) for x in range(5)] for y in range(4)]
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.png")
            png.write(p, 5, 4, rows)
            self.assertEqual(png.read(p), (5, 4, rows))

    def test_png_all_filters(self):
        w, h = 4, 5
        rows = [[((x * 37 + y * 11) & 255, (x * y * 13) & 255, (200 - x * 9) & 255) for x in range(w)]
                for y in range(h)]
        raw = b""
        prev = bytes(3 * w)
        for y, (row, ft) in enumerate(zip(rows, (0, 1, 2, 3, 4))):
            cur = bytes(c for px in row for c in px)
            out = bytearray()
            for i, x in enumerate(cur):
                a = cur[i - 3] if i >= 3 else 0
                b = prev[i]
                c = prev[i - 3] if i >= 3 else 0
                pred = (0, a, b, (a + b) // 2, paeth(a, b, c))[ft]
                out.append((x - pred) & 255)
            raw += bytes([ft]) + out
            prev = cur

        def chunk(t, data):
            return struct.pack(">I", len(data)) + t + data + struct.pack(">I", zlib.crc32(t + data))
        blob = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "f.png")
            open(p, "wb").write(blob)
            self.assertEqual(png.read(p), (w, h, [[px + (255,) for px in r] for r in rows]))

    def test_png_rejects_16bit(self):
        blob = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">IIBBBBB", 1, 1, 16, 2, 0, 0, 0) + b"\0" * 4
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.png")
            open(p, "wb").write(blob)
            with self.assertRaises(png.PngError):
                png.read(p)


    def test_png_rejects_zero_size(self):
        """Height 0 with a huge width must not allocate a row of 4 * width bytes (PngError)."""
        idat = zlib.compress(b"")
        blob = (b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR"
                + struct.pack(">IIBBBBB", 0xFFFFFFFF, 0, 8, 6, 0, 0, 0) + b"\0" * 4
                + struct.pack(">I", len(idat)) + b"IDAT" + idat + b"\0" * 4)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.png")
            open(p, "wb").write(blob)
            with self.assertRaises(png.PngError):
                png.read(p)

class VramTest(unittest.TestCase):
    def test_vram_roundtrip(self):
        c = container()
        before = [b[0] for b in c["blocks"]]
        vram.Vram.from_container(c).to_container(c)
        self.assertEqual([b[0] for b in c["blocks"]], before)
        self.assertEqual([b[2] for b in c["blocks"]], [b"x", b"y"])

    def test_texture_4bit_and_8bit(self):
        v = vram.Vram.from_container(container())
        rows = v.read_texture((TP4, CLUT), (0, 129, 4, 1))
        self.assertEqual(rows, [[(0, 0, 0, 0), (255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255)]])
        rows = v.read_texture((TP8, CLUT), (64, 130, 2, 1))       # x 512 + 64/2 = 544, y 130
        self.assertEqual(rows, [[(0, 255, 0, 255), (0, 0, 255, 255)]])

    def test_write_texture_nearest_colour(self):
        c = container()
        v = vram.Vram.from_container(c)
        v.write_texture((TP4, CLUT), (0, 129, 4, 1),
                        [[(0, 0, 0, 0), (250, 10, 10, 255), (0, 0, 200, 255), (0, 0, 0, 0)]])
        rows = v.read_texture((TP4, CLUT), (0, 129, 4, 1))
        self.assertEqual(rows, [[(0, 0, 0, 0), (255, 0, 0, 255), (0, 0, 255, 255), (0, 0, 0, 0)]])
        v.to_container(c)
        self.assertEqual(c["blocks"][0][0], c["blocks"][1][0])

    def test_unchanged_pixel_keeps_duplicate_index(self):
        c = container()
        v = vram.Vram.from_container(c)
        struct.pack_into("<H", v.data, ((129 * 1024) + 512) * 2, 0x0004)     # index 4 = red duplicate
        rows = v.read_texture((TP4, CLUT), (0, 129, 1, 1))
        v.write_texture((TP4, CLUT), (0, 129, 1, 1), rows)
        self.assertEqual(struct.unpack_from("<H", v.data, ((129 * 1024) + 512) * 2)[0] & 15, 4)

    def test_write_texture_wrong_size_raises(self):
        v = vram.Vram.from_container(container())
        with self.assertRaises(ValueError):
            v.write_texture((TP4, CLUT), (0, 129, 4, 1), [[(0, 0, 0, 0)] * 3])

    def test_write_outside_track_vram_raises(self):
        v = vram.Vram.from_container(container())
        other_clut = (0 // 16) | (300 << 6)                 # CLUT row y=300: no tile there
        with self.assertRaises(ValueError) as cm:
            v.write_texture((TP4, other_clut), (0, 129, 1, 1), [[(255, 0, 0, 255)]])
        self.assertIn("VRAM", str(cm.exception))
        self.assertFalse(v.editable((TP4, CLUT), (0, 0, 4, 1)))      # page rows 0..: no tile
        self.assertTrue(v.editable((TP4, CLUT), (0, 129, 4, 1)))

    def test_write_never_touches_a_palette(self):
        """The CLUT row (512..527, 128) lies inside a 4-bit page area at v=128: painting there
        must leave the palette alone."""
        v = vram.Vram.from_container(container())
        v.protect([(TP4, CLUT)])
        clut_before = bytes(v.data[(128 * 1024 + 512) * 2:(128 * 1024 + 528) * 2])
        v.write_texture((TP4, CLUT), (0, 128, 64, 2), [[(0, 0, 255, 255)] * 64] * 2)
        self.assertEqual(bytes(v.data[(128 * 1024 + 512) * 2:(128 * 1024 + 528) * 2]), clut_before)
        self.assertEqual(v.read_texture((TP4, CLUT), (0, 129, 4, 1)), [[(0, 0, 255, 255)] * 4])

    def test_coverage_triangle(self):
        cov = vram.coverage([[(0, 0), (3, 0), (0, 3)]])
        self.assertIn((0, 0), cov)
        self.assertIn((1, 1), cov)
        self.assertNotIn((3, 3), cov)
        self.assertNotIn((5, 0), cov)

    def test_coverage_quad_uses_both_triangles(self):
        cov = vram.coverage([[(0, 0), (4, 0), (0, 4), (4, 4)]])
        self.assertIn((3, 3), cov)
        self.assertIn((0, 3), cov)

    def test_coverage_matches_per_texel_test(self):
        """The range form gives exactly the texels of the plain per-texel test (centre or a
        corner inside), for random, flat, thin and degenerate triangles and quads."""
        import random

        def brute(uv_sets):
            out = set()
            for uvs in uv_sets:
                for a, b, c in [uvs[:3]] + ([uvs[1:4]] if len(uvs) == 4 else []):
                    out.update({tuple(a), tuple(b), tuple(c)})
                    if not (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]):
                        continue

                    def inside(px, py):
                        w = [(q[0] - p[0]) * (py - p[1]) - (q[1] - p[1]) * (px - p[0])
                             for p, q in ((a, b), (b, c), (c, a))]
                        return min(w) >= 0 or max(w) <= 0
                    for v in range(min(a[1], b[1], c[1]), max(a[1], b[1], c[1]) + 1):
                        for u in range(min(a[0], b[0], c[0]), max(a[0], b[0], c[0]) + 1):
                            if any(inside(u + dx, v + dy) for dx, dy in
                                   ((0.5, 0.5), (0, 0), (1, 0), (0, 1), (1, 1))):
                                out.add((u, v))
            return out
        r = random.Random(7)
        for _ in range(300):
            span = r.choice([2, 5, 20, 60])
            sets = []
            for _ in range(r.randint(1, 3)):
                pts = [(r.randint(0, span), r.randint(0, span)) for _ in range(r.choice([3, 4]))]
                if r.random() < 0.2:
                    pts[1] = (pts[0][0], pts[1][1])
                if r.random() < 0.1:
                    pts[2] = pts[0]
                sets.append(pts)
            self.assertEqual(vram.coverage(sets), brute(sets), sets)

    def test_write_only_covered_texels(self):
        v = vram.Vram.from_container(container())
        v.write_texture((TP4, CLUT), (0, 129, 4, 1), [[(0, 0, 255, 255)] * 4], covered={(1, 129)})
        self.assertEqual(v.read_texture((TP4, CLUT), (0, 129, 4, 1)),
                         [[(0, 0, 0, 0), (0, 0, 255, 255), (0, 255, 0, 255), (0, 0, 255, 255)]])

    def test_rect_for_uvs(self):
        self.assertEqual(vram.rect_for([[(3, 7), (10, 2), (5, 5)], [(1, 1), (2, 2), (3, 3)]]), (1, 1, 10, 7))


if __name__ == "__main__":
    unittest.main()
