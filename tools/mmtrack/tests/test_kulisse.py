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
from mmtrack import gt, images, kulisse, room as rooms, trackdir  # noqa: E402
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


def room(nodes, across, step=(1000, 0, 0), down=(0, 500, 0), origin=(100, 200, 300)):
    """A face of chunk 10: nodes (r, g, b, u, v, w, h) or (r, g, b) without a picture, across in a row."""
    body = b"".join(bytes((*n[:3], 0x3C)) + struct.pack("<2B H 2B H", *n[3:5], CLUT, n[5] - 1, n[6] - 1, TPAGE) if len(n) > 3
                    else bytes((*n, 0)) + bytes(8) for n in nodes)
    head = bytearray(92)
    struct.pack_into("<I", head, 0, 128 + len(body))
    struct.pack_into("<3i", head, 44, *origin)
    return bytes(head) + struct.pack("<3iI3iI4x", *step, across, *down, len(nodes) // across) + body


def in_a_room(*faces):
    return gt.read(synth.make_gt([synth.chunk(10, len(faces), b"".join(faces))], geo=synth.section((3, 1, 1), {}),
                                 nodes=[(0, 0, 0, 0)], vram=own_tile(), tiles=[0x410]))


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

    def test_the_room(self):
        """Its floor and walls are grids: a node has the colour of a corner and the picture of the cell that begins there."""
        tile, grey = (128, 64, 0, 0, 129, 4, 2), (64, 64, 64)
        t = in_a_room(room([tile, tile, grey, grey, grey, grey], 3), room([grey] * 4, 2))
        piece, = kulisse.pieces(t, {"lists": []}, LINE)
        style = "raum:%04x_%04x_00810402" % (TPAGE, CLUT)
        self.assertEqual((piece["stil"], piece["hoch"], piece["anzahl"]), (style, False, 12))
        near(self, corners(piece)[0], (.1, -.2, -.3, 1, .5, 0, .125, .25))
        near(self, corners(piece)[1], (1.1, -.2, -.3, 1, .5, 0, .875, .25))
        near(self, corners(piece)[2], (.1, -.7, -.3, .5, .5, .5, .125, .75))
        got, = kulisse.textures(t)
        self.assertEqual((got["stil"], got["b"], got["h"], got["tauschbar"], got["flaechen"]), (style, 4, 2, False, 2))

    def test_a_room_that_cannot_be_read(self):
        good = room([(128, 64, 0, 0, 129, 4, 2)] * 4, 2)
        for bad in (good[:100], good[:-1], struct.pack("<I", 0) + good[4:], good[:104] + struct.pack("<I", 9999) + good[108:]):
            self.assertEqual(kulisse.pieces(in_a_room(bad), {"lists": []}), [], len(bad))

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


class OwnRoomTest(unittest.TestCase):
    def test_as_the_game_gets_it(self):
        """Every cell of the built chunk lies in the preview at the same place with the same piece of the same picture."""
        slots = {"a": images.Slot("a", 64, 64, 5, 1, 0, 0), "b": images.Slot("b", 128, 64, 6, 2, 0, 64)}
        raum = {"boden": "bild:a", "wand": [["bild:b", "bild:a"]], "flecken": [[0, 0, 4000, 4000, "bild:b"]]}
        points = [(0, 0, -4000), (22000, 0, -3500), (9000, 7000, -4000)]
        sizes = {n: (s.w, s.h, False) for n, s in slots.items()}
        squares = {}
        for piece in kulisse.room_pieces(points, raum, sizes):
            c = corners(piece)
            for i in range(0, len(c), 6):
                squares.setdefault(piece["stil"], []).append((c[i], c[i + 1], c[i + 2]))
        names = {(s.page | s.mode << 7, s.clut): (n, s) for n, s in slots.items()}
        cells = kulisse._cells(*rooms.build(points, raum, slots))
        found = 0
        for at, _, (u, v, w, h), key, _ in cells:
            name, s = next((n, s) for (page, clut), (n, s) in names.items() if clut in key)
            begin = [at[0][0] / 1000, -at[0][1] / 1000, -at[0][2] / 1000]
            a, b = (u - s.u0) / s.w, (v - s.v0) / s.h
            for o, right, down in squares["bild:" + name]:
                here = [p + a * (r - p) + b * (d - p) for p, r, d in zip(o[:3], right[:3], down[:3])]
                if all(abs(x - y) < 1e-3 for x, y in zip(here, begin)):
                    found += 1
                    break
        self.assertEqual(found, len(cells))
        self.assertEqual(sum(map(len, squares.values())) , sum(1 / (4 if at[0][2] == at[2][2] else 16) for at, *_ in cells))

if __name__ == "__main__":
    unittest.main()
