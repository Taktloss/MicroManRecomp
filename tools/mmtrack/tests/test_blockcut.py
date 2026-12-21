import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import blockcut, gt, images  # noqa: E402
import synth  # noqa: E402
from test_visual import poly12  # noqa: E402

CLUTS = tuple(0x4000 + 0x40 * i for i in range(16))


def slot(w=256, h=256, u0=0, v0=0):
    n = -(-w // 64) * -(-h // 64)
    return images.Slot("a", w, h, 0x15, CLUTS[0], u0, v0, 0, CLUTS[:n], 64)


def quad(verts, uv):
    return gt.Poly(12, poly12(verts, uv))


def tri(verts, uv):
    return gt.Poly(8, synth.poly8(verts, uv=uv))


# wall 1024 x 1024 in x/z, stored v0 bottom start, v1 top start, v2 bottom end, v3 top end
WALL = [(0, 0, 0), (0, 0, -1024), (1024, 0, 0), (1024, 0, -1024)]
WALL_UV = [(0, 255), (0, 0), (255, 255), (255, 0)]


def ring(p):
    v = p.vertices
    return [v[0], v[1], v[3], v[2]] if p.nv == 4 else list(v)


def area3(pts):
    n = [0, 0, 0]
    for i in range(len(pts)):
        a, b = pts[i - 1], pts[i]
        n[0] += (a[1] - b[1]) * (a[2] + b[2])
        n[1] += (a[2] - b[2]) * (a[0] + b[0])
        n[2] += (a[0] - b[0]) * (a[1] + b[1])
    return sum(c * c for c in n) ** 0.5 / 2


def block_of(p, s):
    us = [u for u, _ in p.uv]
    vs = [v for _, v in p.uv]
    return (min(us) - s.u0) // 64, (min(vs) - s.v0) // 64


def on_segment(c, a, b):
    ab = [b[k] - a[k] for k in range(3)]
    ac = [c[k] - a[k] for k in range(3)]
    cross = (ab[1] * ac[2] - ab[2] * ac[1], ab[2] * ac[0] - ab[0] * ac[2], ab[0] * ac[1] - ab[1] * ac[0])
    if cross != (0, 0, 0):
        return False
    d = sum(ab[k] * ac[k] for k in range(3))
    return 0 < d < sum(x * x for x in ab)


class Split(unittest.TestCase):
    def check_blocks(self, pieces, s):
        for p in pieces:
            bx, by = block_of(p, s)
            for u, v in p.uv:
                self.assertTrue(s.u0 + 64 * bx <= u <= s.u0 + 64 * bx + 63, (p.uv, bx))
                self.assertTrue(s.v0 + 64 * by <= v <= s.v0 + 64 * by + 63, (p.uv, by))
            self.assertEqual(p.clut, s.cluts[by * -(-s.w // 64) + bx])

    def check_no_cracks(self, pieces):
        rings = [ring(p) for p in pieces]
        for i, r in enumerate(rings):
            for j, other in enumerate(rings):
                if i == j:
                    continue
                for c in other:
                    for k in range(len(r)):
                        self.assertFalse(on_segment(c, r[k - 1], r[k]), (c, r[k - 1], r[k]))

    def test_split_whole_image(self):
        s = slot()
        pieces = blockcut.split([quad(WALL, WALL_UV)], s)
        self.assertEqual(len(pieces), 16)
        self.check_blocks(pieces, s)
        self.assertEqual(len({p.clut for p in pieces}), 16)
        left = [p for p in pieces if block_of(p, s) == (0, 0)][0]
        right = [p for p in pieces if block_of(p, s) == (1, 0)][0]
        self.assertEqual(max(u for u, _ in left.uv), 63)
        self.assertEqual(min(u for u, _ in right.uv), 64)
        self.assertAlmostEqual(sum(area3(ring(p)) for p in pieces), 1024 * 1024, delta=1024 * 1024 * 0.01)

    def test_split_no_cracks(self):
        s = slot()
        self.check_no_cracks(blockcut.split([quad(WALL, WALL_UV)], s))
        t = tri([(0, 0, 0), (900, 37, -100), (130, 500, -800)], ((3, 250), (240, 200), (90, 10)))
        pieces = blockcut.split([t], s)
        self.assertGreater(len(pieces), 4)
        self.check_blocks(pieces, s)
        self.check_no_cracks(pieces)

    def test_split_single_block(self):
        s = slot()
        p = quad(WALL, [(70, 120), (70, 70), (120, 120), (120, 70)])
        pieces = blockcut.split([p], s)
        self.assertEqual(len(pieces), 1)
        o = p._tex() + 2
        a, b = bytearray(p.raw), bytearray(pieces[0].raw)
        self.assertEqual(struct.unpack_from("<H", b, o)[0], CLUTS[5])
        a[o:o + 2] = b[o:o + 2] = b"\0\0"
        self.assertEqual(a, b)

    def test_split_mirrored(self):
        s = slot()
        uv = [(255, 255), (255, 0), (0, 255), (0, 0)]
        pieces = blockcut.split([quad(WALL, uv)], s)
        self.assertEqual(len(pieces), 16)
        self.check_blocks(pieces, s)
        for p in pieces:
            if block_of(p, s)[0] == 0:                                            # block column 0 at the far end
                self.assertTrue(all(x >= 1024 - 260 for x, _, _ in p.vertices), p.vertices)

    def test_split_degenerate_quad(self):
        s = slot()
        v = [(0, 0, 0), (0, 0, -1024), (1024, 0, 0), (1024, 0, 0)]
        uv = [(0, 255), (0, 0), (255, 255), (255, 255)]
        pieces = blockcut.split([quad(v, uv)], s)
        self.assertTrue(pieces)
        for p in pieces:
            self.assertGreater(area3(ring(p)), 0)
        self.assertAlmostEqual(sum(area3(ring(p)) for p in pieces), 1024 * 1024 / 2, delta=1024 * 1024 * 0.005)
        self.check_blocks(pieces, s)

    def test_split_cap_triangle(self):
        # obstacle caps store a triangle as quad [q0, q1, q2, q2] with four different UVs: the GPU's
        # second triangle (1-3-2) has no area in space and must not leave sliver pieces
        s = slot()
        v = [(0, 0, -500), (900, 130, -500), (310, 770, -500), (310, 770, -500)]
        uv = [(0, 0), (255, 0), (0, 255), (255, 255)]
        pieces = blockcut.split([quad(v, uv)], s)
        self.assertTrue(pieces)
        self.check_blocks(pieces, s)
        for p in pieces:
            for u, w in p.uv:
                self.assertLessEqual(u + w, 255 + 2, p.uv)                       # inside triangle 0-1-2
        full = area3([v[0], v[1], v[2]])
        self.assertAlmostEqual(sum(area3(ring(p)) for p in pieces), full, delta=full * 0.01)

    def test_split_odd_size(self):
        s = slot(100, 70, u0=8, v0=32)
        uv = [(8, 101), (8, 32), (107, 101), (107, 32)]
        pieces = blockcut.split([quad(WALL, uv)], s)
        self.assertEqual(len(pieces), 4)
        self.check_blocks(pieces, s)
        cuts = {u for p in pieces for u, _ in p.uv} | {v for p in pieces for _, v in p.uv}
        self.assertTrue({71, 72, 95, 96} <= cuts, cuts)                           # u 72 = 8 + 64, v 96 = 32 + 64

    def test_split_kind_kept(self):
        s = slot()
        t = tri([(0, 0, 0), (900, 37, -100), (130, 500, -800)], ((3, 250), (240, 200), (90, 10)))
        self.assertEqual({p.kind for p in blockcut.split([t], s)}, {8})
        q = quad(WALL, WALL_UV)
        pieces = blockcut.split([q], s)
        self.assertEqual({p.kind for p in pieces}, {12})
        for p in pieces:
            self.assertEqual(p.normal, q.normal)
            self.assertEqual(p.tpage, q.tpage)
        # a pentagon piece: cut a slanted quad so one piece has 5 corners -> two quads, one with a twice corner
        v = [(0, 0, 0), (0, 0, -1000), (1000, 0, 0), (1000, 0, -1000)]
        uv = [(10, 100), (30, 10), (100, 120), (120, 30)]
        pieces = blockcut.split([quad(v, uv)], s)
        self.assertTrue(all(p.kind == 12 for p in pieces))
        self.check_blocks(pieces, s)
        self.assertAlmostEqual(sum(area3(ring(p)) for p in pieces), 1000 * 1000, delta=1000 * 1000 * 0.01)

    def test_split_no_blocks(self):
        s = images.Slot("a", 256, 256, 0x15, 0x4000, 0, 0)
        polys = [quad(WALL, WALL_UV)]
        self.assertIs(blockcut.split(polys, s), polys)

    def test_split_deterministic(self):
        s = slot()
        a = blockcut.split([quad(WALL, WALL_UV)], s)
        b = blockcut.split([quad(WALL, WALL_UV)], s)
        self.assertEqual([bytes(p.raw) for p in a], [bytes(p.raw) for p in b])


if __name__ == "__main__":
    unittest.main()
