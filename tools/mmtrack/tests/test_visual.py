import math
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import gt, visual  # noqa: E402
import synth  # noqa: E402


def poly12(verts, uv, code=0x2C, rgb=(100, 110, 120), clut=0x7FC0, tpage=0x0015):
    """One kind-12 record (textured quad, 52 bytes), vertices in stored order 0-1-3-2."""
    r = bytearray(b"".join(struct.pack("<hhhH", x, y, z, 0) for x, y, z in verts))
    r += struct.pack("<hhhH", 4096, 0, 0, 0)
    r += bytes(rgb) + bytes((code,))
    r += bytes(uv[0]) + struct.pack("<H", clut) + bytes(uv[1]) + struct.pack("<H", tpage)
    r[6], r[7] = uv[2]
    r[14], r[15] = uv[3]
    assert len(r) == 52
    return bytes(r)


FLOOR = -100
# vertical walls: v0 bottom start, v1 top start, v2 bottom end, v3 top end (as RATMAZE1 kind 4)
WALL4 = [(1000, 0, FLOOR), (1000, 0, FLOOR - 754), (1000, 500, FLOOR), (1000, 500, FLOOR - 754)]
WALL12 = [(0, 3000, FLOOR), (0, 3000, FLOOR - 400), (200, 3000, FLOOR), (200, 3000, FLOOR - 400)]
UV12 = [(0, 31), (0, 0), (15, 31), (15, 0)]               # 16 x 32 texels over 200 x 400 units
SEMI = [(5000, 0, FLOOR), (5000, 0, FLOOR - 400), (5200, 0, FLOOR), (5200, 0, FLOOR - 400)]


def geo():
    cells = {0: [synth.poly4(WALL4)], 1: [poly12(WALL12, UV12)], 2: [poly12(SEMI, UV12, code=0x2E, tpage=0x0016)]}
    return gt.Geometry(synth.section((3, 1, 1), cells))


def area(ring):
    return sum(ring[i - 1][0] * ring[i][1] - ring[i][0] * ring[i - 1][1] for i in range(len(ring))) / 2


def inside(pt, ring):
    x, y = pt
    c = False
    for i in range(len(ring)):
        (x1, y1), (x2, y2) = ring[i - 1], ring[i]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            c = not c
    return c


SQUARE = [(0, 0), (1000, 0), (1000, 1000), (0, 1000)]
L = [(0, 0), (600, 0), (600, 200), (200, 200), (200, 600), (0, 600)]


class StylesTest(unittest.TestCase):
    def test_wall_styles(self):
        st = visual.wall_styles(geo())
        self.assertEqual(sorted(st), ["0015_7fc0", "beleuchtet"])       # semi-transparent left out
        self.assertEqual(st["beleuchtet"].kind, 4)
        self.assertEqual(st["0015_7fc0"].kind, 12)
        self.assertEqual(st["0015_7fc0"].size, (200, 400))

    def test_nearest_wall_style(self):
        g = geo()
        self.assertEqual(visual.nearest_wall_style(g, [(900, 100), (950, 100), (950, 200)]), "beleuchtet")
        self.assertEqual(visual.nearest_wall_style(g, [(0, 2900), (100, 2900), (100, 2950)]), "0015_7fc0")


class FacesTest(unittest.TestCase):
    def setUp(self):
        self.st = visual.wall_styles(geo())

    def walls(self, faces):
        return [f for f in faces if len({v[2] for v in f.vertices}) > 1]

    def test_square_faces(self):
        t = self.st["0015_7fc0"]
        faces = visual.faces(SQUARE, FLOOR, 754, t)
        walls = self.walls(faces)
        self.assertEqual(len(walls), 4 * math.ceil(1000 / 200) * math.ceil(754 / 400))
        self.assertEqual(len(faces) - len(walls), 1)                       # one cap quad
        zs = {v[2] for f in faces for v in f.vertices}
        self.assertEqual(min(zs), FLOOR - 754)
        self.assertEqual(max(zs), FLOOR)
        self.assertTrue(all(f.kind == 12 for f in faces))

    def test_lit_style_kind4(self):
        faces = visual.faces(SQUARE, FLOOR, 754, self.st["beleuchtet"])
        self.assertTrue(all(f.kind == 4 for f in faces))
        self.assertEqual(len(self.walls(faces)), 4 * 2 * 1)              # tile 500 x 754

    def test_short_edge_tile(self):
        ring = [(0, 0), (3, 0), (3, 500), (0, 500)]
        t = self.st["0015_7fc0"]
        for f in self.walls(visual.faces(ring, FLOOR, 400, t)):
            xs = {(v[0], v[1]) for v in f.vertices}
            self.assertEqual(len(xs), 2)                                  # never a zero-width tile
            us = [u for u, _ in f.uv]
            self.assertGreaterEqual(max(us) - min(us), 1)

    def test_walls_face_outward(self):
        for ring in (L, list(reversed(L))):
            for f in self.walls(visual.faces(ring, FLOOR, 754, self.st["beleuchtet"])):
                v = f.vertices
                mx = sum(p[0] for p in v) / 4
                my = sum(p[1] for p in v) / 4
                nx, ny, nz = f.normal
                self.assertEqual(nz, 0)
                self.assertFalse(inside((mx + nx / 409.6, my + ny / 409.6), L))
                self.assertTrue(inside((mx - nx / 409.6, my - ny / 409.6), L))

    def test_cap_covers_footprint(self):
        caps = [f for f in visual.faces(L, FLOOR, 754, self.st["beleuchtet"])
                if len({v[2] for v in f.vertices}) == 1]
        total = 0
        for f in caps:
            v = f.vertices
            ring = [v[0][:2], v[1][:2], v[3][:2], v[2][:2]]              # stored 0-1-3-2
            total += abs(area(ring))
            self.assertEqual({p[2] for p in v}, {FLOOR - 754})
            self.assertEqual(f.normal, (0, 0, -4096))
        self.assertEqual(total, abs(area(L)))

    def test_deterministic(self):
        t = self.st["0015_7fc0"]
        a = [f.raw for f in visual.faces(L, FLOOR, 754, t)]
        b = [f.raw for f in visual.faces(L, FLOOR, 754, t)]
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
