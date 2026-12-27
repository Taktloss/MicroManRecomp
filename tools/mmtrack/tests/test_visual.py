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

    def test_triangular_wall_is_no_style(self):
        # an obstacle on a slope has tiles that run out in a corner; decor looks for styles after the obstacles
        # one without its upper end corner is enough for a template and stays one
        a, b, c, d = WALL4
        for verts, names, near in (([a, b, d, d], ["0015_7fc0"], "0015_7fc0"),
                                   ([b, b, c, d], ["0015_7fc0"], "0015_7fc0"),
                                   ([a, b, c, c], ["0015_7fc0", "beleuchtet"], "beleuchtet")):
            g = gt.Geometry(synth.section((3, 1, 1), {0: [synth.poly4(verts)], 1: [poly12(WALL12, UV12)]}))
            self.assertEqual(list(visual.wall_styles(g)), names)
            self.assertEqual(visual.nearest_wall_style(g, [(900, 100), (950, 100), (950, 200)]), near)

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

    def test_sides_to_the_camera_in_small_pieces(self):
        for t in self.st.values():
            whole, fine = (visual.faces(SQUARE, FLOOR, 754, t, fine=f) for f in (None, (200, 90)))

            def sides(faces, front):
                return [f for f in self.walls(faces) if (f.normal[0] - f.normal[1] < 0) == front]
            self.assertEqual([f.raw for f in sides(whole, False)], [f.raw for f in sides(fine, False)])
            for f in sides(fine, True):
                xs, zs = [v[0] + v[1] for v in f.vertices], [v[2] for v in f.vertices]
                self.assertLessEqual((max(xs) - min(xs) <= 200, max(zs) - min(zs) <= 90), (True, True))
            # no slit between them and the cap: it has a corner wherever they have one
            top = {v for f in fine if f.normal == (0, 0, -4096) for v in f.vertices}
            self.assertEqual({v for f in sides(fine, True) for v in f.vertices if v[2] == FLOOR - 754} - top, set())
            self.assertEqual({v for f in whole for v in f.vertices} - {v for f in fine for v in f.vertices}, set())
            self.assertEqual({c for f in sides(whole, True) for c in f.uv or []} -
                             {c for f in sides(fine, True) for c in f.uv or []}, set())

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

    def test_cap_winds_like_original_floors(self):
        # RATMAZE1: all 590 original floors with an upward normal run counter-clockwise in
        # x/y (stored ring 0-1-3-2); the game culls the other way round (NOTES.md, Teil 6)
        for ring in (SQUARE, L, list(reversed(L)), [(0, 0), (3000, 0), (3000, 2500), (0, 2500)]):
            for f in visual.faces(ring, FLOOR, 754, self.st["beleuchtet"]):
                if f.normal == (0, 0, -4096):
                    v = f.vertices
                    self.assertGreater(area([v[0][:2], v[1][:2], v[3][:2], v[2][:2]]), 0)

    def test_under_none_same_bytes(self):
        for t in self.st.values():
            for ring in (SQUARE, L, [(0, 0), (700, 30), (411, 653)]):
                want = [bytes(f.raw) for f in visual.faces(ring, FLOOR, 754, t)]
                self.assertEqual([bytes(f.raw) for f in visual.faces(ring, FLOOR, 754, t, None, None)], want)
                self.assertEqual([bytes(f.raw) for f in visual.faces(ring, FLOOR, 754, t, under=lambda x, y: FLOOR)],
                                 want)

    def test_under_slanting_floor(self):
        # the floor falls by 3 on 5 along x + y; height counts from its highest point
        def under(x, y):
            return FLOOR + math.floor(3 * (x + y) / 5)
        for ring in (SQUARE, L, L[::-1], [(0, 0), (700, 30), (411, 653)]):
            for t in self.st.values():
                faces = visual.faces(ring, FLOOR, 754, t, under=under)
                top, covered = FLOOR - 754, {}
                flat = visual.faces(ring, FLOOR, 754, t)
                self.assertEqual(*([bytes(f.raw) for f in fs if f.normal[2]] for fs in (faces, flat)))
                for f in faces:
                    if f.normal[2]:
                        continue
                    b1, t1, b0, t0 = f.vertices                               # bottom, top at both ends
                    self.assertEqual((b1[:2], b0[:2]), (t1[:2], t0[:2]))
                    self.assertTrue(b1[2] >= t1[2] and b0[2] >= t0[2] and b1[2] + b0[2] > t1[2] + t0[2])
                    # turns like the wall on level ground: from b1 to b0 the outside is on the same side
                    dx, dy = b0[0] - b1[0], b0[1] - b1[1]
                    self.assertLess(dy * f.normal[0] - dx * f.normal[1], 0)
                    for b, o in ((b1, t1), (b0, t0)):
                        covered.setdefault((b[:2], b1[:2], b0[:2]), []).append((o[2], b[2]))
                    if f.uv is not None:
                        for b, o, k in ((b1, t1, 0), (b0, t0, 2)):            # 32 texels on 400
                            v = abs(f.uv[k][1] - f.uv[k + 1][1])
                            self.assertAlmostEqual(v, 31 * (b[2] - o[2]) / t.size[1], delta=1)
                for (at, *_), parts in covered.items():                       # from the floor to the top, no gap
                    parts = sorted(set(parts))
                    self.assertEqual((parts[0][0], max(b for _, b in parts)), (top, under(*at)))
                    self.assertTrue(all(b == a for (_, b), (a, _) in zip(parts, parts[1:])), parts)

    def test_deterministic(self):
        t = self.st["0015_7fc0"]
        a = [f.raw for f in visual.faces(L, FLOOR, 754, t)]
        b = [f.raw for f in visual.faces(L, FLOOR, 754, t)]
        self.assertEqual(a, b)


def poly20(verts, code=0x38, rgb=(10, 20, 30), flags=(0x0201, 0x0003, 0x0394, 0xC080)):
    """One kind-20 record (gouraud quad, 52 bytes): 4 vertices with their u16, normal, 3 colour
    words (code in the first); the fourth colour lives in the u16 of v0 (r, g) and v1 (b, 0)."""
    r = bytearray(b"".join(struct.pack("<hhhH", x, y, z, fl) for (x, y, z), fl in zip(verts, flags)))
    r += struct.pack("<hhhH", 4096, 0, 0, 0)
    r += bytes(rgb) + bytes((code,)) + bytes(rgb) + b"\0" + bytes(rgb) + b"\0"
    assert len(r) == 52
    return bytes(r)


FLAT20 = [(0, 0, FLOOR), (100, 0, FLOOR), (0, 100, FLOOR), (100, 100, FLOOR)]
WALL20 = [(3000, 0, FLOOR), (3000, 0, FLOOR - 300), (3000, 600, FLOOR), (3000, 600, FLOOR - 300)]
SEMI20 = [(0, 3000, FLOOR), (0, 3000, FLOOR - 300), (600, 3000, FLOOR), (600, 3000, FLOOR - 300)]


def geo20(cells=None):
    cells = cells or {0: [(20, poly20(FLAT20))], 1: [(20, poly20(SEMI20, code=0x3A))],
                      2: [(20, poly20(WALL20, rgb=(1, 2, 3)))]}
    return gt.Geometry(synth.section((3, 1, 1), cells))


class ColorTest(unittest.TestCase):
    def test_parse_color(self):
        self.assertEqual(visual.parse_color("farbe:C05030"), (0xC0, 0x50, 0x30))
        self.assertIsNone(visual.parse_color("beleuchtet"))
        self.assertIsNone(visual.parse_color("0015_7fc0"))
        for bad in ("farbe:12345", "farbe:gg0000", "farbe:", "farbe:1234567"):
            with self.assertRaises(ValueError):
                visual.parse_color(bad)

    def test_color_template_prefers_vertical(self):
        t = visual.color_template(geo20())
        self.assertEqual(t.kind, 20)
        self.assertEqual(t.raw[40:43], bytes((1, 2, 3)))                 # the opaque vertical one
        self.assertEqual(t.size, (1024, 1024))
        self.assertIsNone(t.uv)
        flat = visual.color_template(geo20({0: [(20, poly20(FLAT20))]}))
        self.assertEqual(flat.kind, 20)                                   # any opaque one as fallback
        self.assertIsNone(visual.color_template(geo20({0: [(20, poly20(SEMI20, code=0x3A))]})))
        self.assertIsNone(visual.color_template(geo()))

    def test_shade(self):
        self.assertEqual(visual.shade((0, 0, -4096)), 256)
        self.assertEqual(visual.shade((0, 4096, 0)), 140 + 90 * (3276 + 4096) // 8192)
        self.assertEqual(visual.shade((0, -4096, 0)), 140 + 90 * (-3277 + 4096) // 8192)

    def test_colored_faces(self):
        t = visual.color_template(geo20())
        faces = visual.faces(SQUARE, FLOOR, 2500, t, (200, 100, 50))
        self.assertTrue(all(f.kind == 20 for f in faces))
        for f in faces:
            k = visual.shade(f.normal)
            c = tuple(v * k // 256 for v in (200, 100, 50))
            self.assertEqual(f.colors, [c, c, c])
            self.assertEqual(bytes(f.raw[6:8]), bytes(c[:2]))
            self.assertEqual(bytes(f.raw[14:16]), bytes((c[2], 0)))
            self.assertEqual(bytes(f.raw[43:52:4]), bytes(t.raw[43:52:4]))   # codes kept
            self.assertEqual(bytes(f.raw[22:24] + f.raw[30:32]), bytes(t.raw[22:24] + t.raw[30:32]))
            xs = [v[0] for v in f.vertices]
            ys = [v[1] for v in f.vertices]
            zs = [v[2] for v in f.vertices]
            self.assertLessEqual(max(zs) - min(zs), 1024)
            if max(zs) != min(zs):
                self.assertLessEqual(math.hypot(max(xs) - min(xs), max(ys) - min(ys)), 1024)
        caps = [f for f in faces if f.normal == (0, 0, -4096)]
        self.assertEqual(caps[0].colors[0], (200, 100, 50))

    def test_large_cap_is_tiled(self):
        t = visual.color_template(geo20())
        for ring, exact in (([(0, 0), (3000, 0), (3000, 2500), (0, 2500)], True),
                            ([(1500, 0), (3000, 1500), (1500, 3000), (0, 1500)], False)):
            caps = [f for f in visual.faces(ring, FLOOR, 300, t, (9, 8, 7)) if f.normal == (0, 0, -4096)]
            self.assertGreater(len(caps), 1)
            total = 0
            for f in caps:
                v = f.vertices
                xs = [p[0] for p in v]
                ys = [p[1] for p in v]
                self.assertLessEqual(max(xs) - min(xs), 1024)
                self.assertLessEqual(max(ys) - min(ys), 1024)
                total += abs(area([v[0][:2], v[1][:2], v[3][:2], v[2][:2]]))
            if exact:
                self.assertEqual(total, abs(area(ring)))
            else:
                self.assertAlmostEqual(total / abs(area(ring)), 1.0, places=3)

    def test_colored_deterministic(self):
        t = visual.color_template(geo20())
        a = [bytes(f.raw) for f in visual.faces(L, FLOOR, 754, t, (9, 8, 7))]
        b = [bytes(f.raw) for f in visual.faces(L, FLOOR, 754, t, (9, 8, 7))]
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
