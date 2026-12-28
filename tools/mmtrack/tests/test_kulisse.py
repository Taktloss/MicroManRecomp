"""A circuit of the game for the page to draw (kulisse.py)."""
import base64
import os
import struct
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

import synth  # noqa: E402
import test_trackdir  # noqa: E402
from mmtrack import gt, kulisse, trackdir  # noqa: E402
from test_trackdir import CLUT, TPAGE, own_tile, tri  # noqa: E402

LINE = [(500 * i, 0, -100) for i in range(9)]


def smooth(verts, colours):
    """One kind-16 record: a smooth triangle without a picture; its last colour in the free halfwords."""
    r = bytearray(b"".join(struct.pack("<4h", *v, 0) for v in verts) + struct.pack("<4h", 0, 0, 4096, 0))
    r += bytes((*colours[0], 0x30)) + bytes((*colours[1], 0))
    r[6], r[7], r[14] = colours[2]
    return 16, bytes(r)


def track(cells):
    return gt.read(synth.make_gt(geo=synth.section((3, 1, 1), cells), nodes=[(0, 0, 0, 0)], vram=own_tile(), tiles=[0x410]))


def corners(piece):
    data = base64.b64decode(piece["zahlen"])
    assert len(data) == 32 * piece["anzahl"]
    return [struct.unpack_from("<8f", data, 32 * i) for i in range(piece["anzahl"])]


def near(case, got, want):
    for a, b in zip(got, want, strict=True):
        case.assertAlmostEqual(a, b, places=5)


class PiecesTest(unittest.TestCase):
    def test_a_face_with_its_picture(self):
        piece, = kulisse.pieces(track({0: [tri(100, 200, -300)]}), {})
        self.assertEqual({k: v for k, v in piece.items() if k != "zahlen"},
                         {"stil": "%04x_%04x" % (TPAGE, CLUT), "halb": False, "misch": 0, "hoch": False, "anzahl": 3})
        near(self, corners(piece)[0], (.1, -.2, .3, 10 / 128, 20 / 128, 30 / 128, .125, .25))
        near(self, corners(piece)[1][6:], (.875, .25))
        near(self, corners(piece)[2][6:], (.125, .75))

    def test_colours_of_the_corners(self):
        piece, = kulisse.pieces(track({0: [smooth([(0, 0, 0), (100, 0, 0), (0, 100, 0)], [(255, 0, 0), (0, 51, 0), (1, 2, 255)])]}), {})
        self.assertEqual(piece["stil"], "")
        near(self, corners(piece)[0][3:], (1, 0, 0, 0, 0))
        near(self, corners(piece)[1][3:], (0, .2, 0, 0, 0))
        near(self, corners(piece)[2][3:], (1 / 255, 2 / 255, 1, 0, 0))

    def test_all_faces_that_can_be_seen(self):
        quad = [(0, 0, 0), (100, 0, 0), (0, 100, 0), (100, 100, 0)]
        t = track({0: [tri(0, 0)] * 2, 1: [synth.poly4(quad)], 2: [test_trackdir.poly12(
            quad, ((0, 129), (3, 129), (0, 130), (3, 130)), 0x2E, clut=CLUT, tpage=TPAGE | 0x20)]})
        half, whole = sorted(kulisse.pieces(t, {}), key=lambda p: not p["halb"])
        self.assertEqual((half["halb"], half["misch"], half["anzahl"]), (True, 1, 6))
        self.assertEqual([c[:2] for c in corners(half)][3:], [(c[0], c[1]) for c in (
            tuple(struct.unpack("<2f", struct.pack("<2f", x / 1000, -y / 1000))) for x, y in ((100, 0), (100, 100), (0, 100)))])
        self.assertEqual((whole["halb"], whole["anzahl"]), (False, 6))

    def test_what_hangs_above_the_line(self):
        def high(z, x=1000, line=LINE):
            return kulisse.pieces(track({0: [tri(x, 0, z)]}), {}, line)[0]["hoch"]
        self.assertEqual([high(z) for z in (-100, -790, -810, -3000, 500)], [False, False, True, True, False])
        self.assertTrue(high(-1000, x=5400))
        self.assertFalse(high(-1000, x=5600))                           # the line ends at 4000
        self.assertFalse(high(-1000, line=LINE + [(1000, 1000, -1000)]))        # and it drives up there as well
        self.assertFalse(high(-1000, line=()))

    def test_faces_that_blender_moved(self):
        t = track({0: [tri(100, 200)]})
        with tempfile.TemporaryDirectory() as d:
            trackdir.export(t, "X", "ab" * 32, d)
            j = trackdir.read_json(d)
        j["lists"][0]["polys"][0]["v"][0] = [150, 200, 0]
        self.assertAlmostEqual(corners(kulisse.pieces(t, j)[0])[0][0], .15, places=5)
        j["lists"][0]["polys"].pop()                                    # the build refuses this: as it was
        self.assertAlmostEqual(corners(kulisse.pieces(t, j)[0])[0][0], .1, places=5)
        self.assertAlmostEqual(corners(kulisse.pieces(t, {})[0])[0][0], .1, places=5)


class TexturesTest(unittest.TestCase):
    def test_all_of_them(self):
        got = kulisse.textures(test_trackdir.StockTest().track(code=0x2E))
        self.assertEqual([(t["b"], t["h"], t["tauschbar"], t["flaechen"]) for t in got], [(4, 2, True, 2), (4, 2, False, 1)])
        self.assertEqual(len(base64.b64decode(got[0]["punkte"])), 4 * 2 * 4)
        self.assertRegex(got[0]["farbe"], "^#[0-9a-f]{6}$")


if __name__ == "__main__":
    unittest.main()
