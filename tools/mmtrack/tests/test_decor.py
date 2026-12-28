import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.dirname(__file__))
from mmtrack import decor, gt, images, spatial, visual  # noqa: E402
import synth  # noqa: E402
from test_visual import FLAT20, UV12, WALL4, WALL12, poly12, poly20  # noqa: E402

Z = -100
FLAT20_2 = [(v[0] + 4096, v[1], v[2]) for v in FLAT20]
TRI8 = [(6200, 100, Z), (6300, 100, Z), (6200, 200, Z)]


def payload():
    """5 cells in x (2048 each): lit wall, textured quad 0015_7fc0, colour quad, textured
    triangle 0016_7fc0, empty."""
    cells = {0: [synth.poly4(WALL4)], 1: [poly12([(v[0] + 2048, v[1], v[2]) for v in WALL12], UV12)],
             2: [(20, poly20([(v[0] + 4096, v[1], v[2]) for v in FLAT20]))],
             3: [synth.poly8(TRI8, tpage=0x0016)]}
    return synth.section((5, 1, 1), cells, translation=(0, 0, 2048))


def sq(x, y, n=400, z=Z - 300):
    """Square ring counter-clockwise in x/y (visible from above with its own winding)."""
    return [[x, y, z], [x + n, y, z], [x + n, y + n, z], [x, y + n, z]]


def run(decor_, textures=None):
    errors = []
    out = decor.apply(payload(), decor_, textures or {}, errors)
    return out, errors


def new_polys(before, after):
    old = [p.raw for p in gt.Geometry(before).polys()]
    return [p for p in gt.Geometry(after).polys() if p.raw not in old or old.remove(p.raw)]


class FixtureTest(unittest.TestCase):
    def test_fixture_consistent(self):
        self.assertEqual(spatial.build(gt.Geometry(payload())), payload())


class AnywhereTest(unittest.TestCase):
    def test_beside_every_grid(self):
        """Sections at x 0 and 20480: what lies between them goes to the one that is nearer."""
        two = synth.section((5, 1, 1), {0: [synth.poly4(WALL4)], 2: [(20, poly20(FLAT20_2))]},
                                            translation=(0, 0, 2048))
        two += synth.section((5, 1, 1), {0: [synth.poly4([(v[0] + 20480, *v[1:]) for v in WALL4])]}, translation=(-20480, 0, 2048))
        count = [len(gt.Geometry(two).polys())]
        ends = [s.end for s in spatial.sections(two)]
        for x, where in ((12000, 0), (18000, 1), (32000, 1), (-5000, 0)):
            face = [{"name": "d", "faces": [{"v": sq(x, 500), "style": "farbe:ff0000"}]}]
            errors = []
            self.assertEqual(decor.apply(two, face, {}, errors), two)
            self.assertIn("liegt in keiner Sektion", errors[0])
            errors = []
            out = decor.apply(two, face, {}, errors, anywhere=True)
            self.assertEqual(errors, [])
            self.assertEqual(len(gt.Geometry(out).polys()), count[0] + 2)
            grown = [a.end - a.offset > b.end - b.offset for a, b in zip(spatial.sections(out), spatial.sections(two))]
            self.assertEqual(grown, [where == 0, where == 1], x)


class ShadeNormalTest(unittest.TestCase):
    def test_shade(self):
        self.assertEqual(decor.shade((0, 0, -4096)), 256)
        for n in ((4096, 0, 0), (0, 4096, 0), (-2896, 2896, 0)):
            self.assertEqual(decor.shade(n), visual.shade(n))
        mid = decor.shade((0, 2896, -2896))
        self.assertTrue(visual.shade((0, 4096, 0)) < mid < 256, mid)
        self.assertEqual(decor.shade((0, 0, 4096)), 185)

    def test_normal_unit(self):
        self.assertEqual(decor.normal(sq(0, 0)), (0, 0, -4096))
        n = decor.normal([[0, 0, 0], [1000, 0, -1000], [1000, 1000, -1000]])
        self.assertLessEqual(abs(sum(c * c for c in n) ** 0.5 - 4096), 2)


class FacesTest(unittest.TestCase):
    def setUp(self):
        self.geo = gt.Geometry(payload())
        self.tex = decor.texture_templates(self.geo)

    def test_texture_templates(self):
        self.assertEqual(sorted(self.tex), ["0015_7fc0", "0016_7fc0"])
        self.assertEqual(self.tex["0015_7fc0"].kind, 12)
        self.assertEqual(self.tex["0016_7fc0"].kind, 8)

    def test_double_sided(self):
        self.assertTrue(decor.DOUBLE_SIDED)
        ps = decor.faces({"v": sq(0, 0)}, self.tex["0015_7fc0"], None, (0, 0, 16, 32))
        self.assertEqual(len(ps), 2)
        self.assertEqual(ps[0].normal, (0, 0, -4096))
        self.assertEqual(ps[1].normal, (0, 0, 4096))
        self.assertEqual(sorted(ps[0].vertices), sorted(ps[1].vertices))

    def test_quad_stored_0132(self):
        ring = sq(0, 0)
        p = decor.faces({"v": ring}, self.tex["0015_7fc0"], None, (0, 0, 16, 32))[0]
        self.assertEqual(p.vertices, [tuple(ring[0]), tuple(ring[1]), tuple(ring[3]), tuple(ring[2])])

    def test_triangle_with_quad_template(self):
        tri = sq(0, 0)[:3]
        p = decor.faces({"v": tri}, self.tex["0015_7fc0"], None, (0, 0, 16, 32))[0]
        self.assertEqual(p.kind, 12)
        self.assertEqual(p.vertices, [tuple(tri[0]), tuple(tri[1]), tuple(tri[2]), tuple(tri[2])])

    def test_quad_with_triangle_template(self):
        ps = decor.faces({"v": sq(0, 0)}, self.tex["0016_7fc0"], None, (0, 0, 16, 32))
        self.assertEqual([p.kind for p in ps], [8] * 4)
        self.assertEqual(ps[0].vertices, [tuple(v) for v in sq(0, 0)[:3]])

    def test_uv_default_rect(self):
        p = decor.faces({"v": sq(0, 0)}, self.tex["0015_7fc0"], None, (8, 16, 32, 32))[0]
        ring_uv = [p.uv[0], p.uv[1], p.uv[3], p.uv[2]]
        self.assertEqual(ring_uv, [(8, 16), (39, 16), (39, 47), (8, 47)])

    def test_uv_given(self):
        uv = [[8, 16], [20, 16], [20, 30], [8, 30]]
        p = decor.faces({"v": sq(0, 0), "uv": uv}, self.tex["0015_7fc0"], None, (8, 16, 32, 32))[0]
        self.assertEqual([p.uv[0], p.uv[1], p.uv[3], p.uv[2]], [tuple(u) for u in uv])

    def test_colour_painted_by_shade(self):
        tmpl = visual.color_template(self.geo)
        top, bottom = decor.faces({"v": sq(0, 0)}, tmpl, (200, 100, 50), None)
        self.assertEqual(bytes(top.raw[40:43]), bytes((200, 100, 50)))
        k = decor.shade(bottom.normal)
        self.assertEqual(bytes(bottom.raw[40:43]), bytes(v * k // 256 for v in (200, 100, 50)))


class ApplyTest(unittest.TestCase):
    def test_apply_empty_unchanged(self):
        p = payload()
        self.assertIs(decor.apply(p, [], {}, []), p)

    def test_section_of(self):
        self.assertEqual(decor.section_of(payload(), (100, 100, Z)), 0)
        self.assertIsNone(decor.section_of(payload(), (100, 5000, Z)))
        self.assertEqual(decor.section_of(payload(), (100, 100, -9000)), 0)    # above the grid: same column

    def test_face_above_grid_hangs_in_top_cell(self):
        out, e = run([{"name": "a", "faces": [{"v": sq(100, 100, z=-6000), "style": "farbe:ff0000"}]}])
        self.assertEqual(e, [])
        self.assertEqual(len(new_polys(payload(), out)), 2)

    def test_apply_groups_by_cell(self):
        before = payload()
        out, e = run([{"name": "a", "faces": [{"v": sq(100, 100), "style": "farbe:ff0000"},
                                              {"v": sq(6300, 100), "style": "farbe:00ff00"}]}])
        self.assertEqual(e, [])
        cells = spatial.sections(out)[0].cells
        lists = gt.Geometry(out).lists()
        self.assertEqual(len(new_polys(before, out)), 4)
        self.assertTrue(cells[0] and cells[3])
        self.assertEqual(sum(len(ps) for pl in lists for _, ps in pl.groups), 4 + 4)

    def test_face_on_cell_border(self):
        out, e = run([{"name": "a", "faces": [{"v": sq(2048 - 200, 100), "style": "farbe:ff0000"}]}])
        self.assertEqual(e, [])
        self.assertEqual(len(new_polys(payload(), out)), 2)
        self.assertEqual(spatial.build(gt.Geometry(out)), out)

    def test_uv_outside_rect_error(self):
        _, e = run([{"name": "a", "faces": [{"v": sq(0, 0), "style": "0015_7fc0",
                                             "uv": [[0, 0], [40, 0], [40, 10], [0, 10]]}]}],
                   {"0015_7fc0": {"rect": [0, 0, 16, 32]}})
        self.assertEqual(len(e), 1)
        self.assertIn("Deko a, Fläche 1", e[0])
        self.assertIn("UV", e[0])

    def test_edge_too_long_error(self):
        _, e = run([{"name": "a", "faces": [{"v": sq(0, 0, decor.MAX_EDGE + 1), "style": "farbe:ff0000"}]}])
        self.assertTrue(e and "unterteilen" in e[0], e)
        _, e = run([{"name": "a", "faces": [{"v": sq(0, 0, decor.MAX_EDGE), "style": "farbe:ff0000"}]}])
        self.assertEqual(e, [])

    def test_face_outside_sections_error(self):
        _, e = run([{"name": "a", "faces": [{"v": sq(100, 5000), "style": "farbe:ff0000"}]}])
        self.assertTrue(e and "Sektion" in e[0], e)

    def test_degenerate_error(self):
        _, e = run([{"name": "a", "faces": [{"v": [[0, 0, Z], [100, 0, Z], [200, 0, Z]], "style": "farbe:ff0000"}]}])
        self.assertTrue(e and "Fläche 1" in e[0], e)

    def test_unknown_style_error(self):
        _, e = run([{"name": "a", "faces": [{"v": sq(0, 0), "style": "abcd_0000"}]}])
        self.assertTrue(e and "0015_7fc0" in e[0] and "beleuchtet" in e[0], e)

    def test_into_a_certain_section(self):
        """Faces of drawn that are named go there, all others into one of the first count sections."""
        two = payload() + payload()
        entries = [{"name": "a", "faces": [{"v": sq(100, 100)}, {"v": sq(1200, 100)}]}]
        errors = []

        def sections(**kw):
            """How many polygons more each section has."""
            out = decor.apply(two, entries, {}, errors, drawn=[("x", entries[0])], **kw)
            self.assertEqual(errors, [])
            secs = spatial.sections(out)
            lists = gt.Geometry(out).lists()
            polys = [sum(s.offset < pl.start < s.end for pl in lists for _, g in pl.groups for _ in g) for s in secs]
            old = len(gt.Geometry(payload()).polys())
            return [n - old for n in polys]
        first, none = sections()
        self.assertEqual((first % 4, none), (0, 0))
        self.assertEqual(sections(into={(0, 1): 1}), [first * 3 // 4, first // 4])
        self.assertEqual(sections(into={(1, 1): 1}), [first, 0])
        # a face for which no section is found goes where others of its entry go
        entries[0]["faces"].append({"v": sq(100, 5000)})
        decor.apply(two, [], {}, errors, drawn=[("x", entries[0])])
        self.assertEqual(errors, ["x, Fläche 3: liegt in keiner Sektion mit Raster (außerhalb der Strecke)."])
        out = decor.apply(two, [], {}, errors[1:], drawn=[("x", entries[0])], into={(0, 0): 1})
        end = spatial.sections(out)[1].offset
        self.assertEqual(sum(p.vertices[0][1] >= 5000 for pl in gt.Geometry(out).lists() if pl.start > end
                             for _, g in pl.groups for p in g), first // 4)
        # high above both the higher one is nearer, unless it does not count
        high = payload() + bytes(self.raised(payload()))
        ring = (300, 300, -9000)
        self.assertEqual((decor.section_of(high, ring), decor.section_of(high, ring, range(1))), (1, 0))

    @staticmethod
    def raised(pay):
        out = bytearray(pay)
        z, = struct.unpack_from("<i", out, 0x58)
        struct.pack_into("<i", out, 0x58, z + 4096)
        return out

    def test_auto_style(self):
        ring = sq(1200, 100)
        auto, e1 = run([{"name": "a", "faces": [{"v": ring}]}])
        key = visual.nearest_wall_style(gt.Geometry(payload()), [tuple(v[:2]) for v in ring])
        given, e2 = run([{"name": "a", "faces": [{"v": ring, "style": key}]}])
        self.assertEqual((e1, e2), ([], []))
        self.assertEqual(auto, given)

    def test_lit_style(self):
        out, e = run([{"name": "a", "faces": [{"v": sq(100, 100), "style": "beleuchtet"}]}])
        self.assertEqual(e, [])
        self.assertEqual({p.kind for p in new_polys(payload(), out)}, {4})



SLOT = images.Slot("a", 16, 8, page=0x19, clut=0x4036, u0=8, v0=32)


def run_img(decor_, pay=None):
    errors = []
    before = pay or payload()
    out = decor.apply(before, decor_, {}, errors, images={"a": SLOT})
    return before, out, errors


class ImageDecorTest(unittest.TestCase):
    def test_image_style_uv_offset(self):
        before, out, e = run_img([{"name": "a", "faces": [{"v": sq(100, 100)[:3], "style": "bild:a",
                                                           "uv": [[0, 0], [3, 0], [3, 1]]}]}])
        self.assertEqual(e, [])
        ps = new_polys(before, out)
        self.assertEqual(set(ps[0].uv), {(8, 32), (11, 32), (11, 33)})
        for p in ps:
            self.assertEqual(p.tpage & 0x19F, 0x19)
            self.assertEqual(p.clut, 0x4036)

    def test_image_style_default_uv(self):
        before, out, e = run_img([{"name": "a", "faces": [{"v": sq(100, 100), "style": "bild:a"}]}])
        self.assertEqual(e, [])
        self.assertEqual(set(new_polys(before, out)[0].uv), {(8, 32), (23, 32), (23, 39), (8, 39)})

    def test_image_uv_outside(self):
        _, _, e = run_img([{"name": "a", "faces": [{"v": sq(100, 100)[:3], "style": "bild:a",
                                                    "uv": [[0, 0], [16, 0], [3, 1]]}]}])
        self.assertIn("UV liegt außerhalb des Bildes a", " ".join(e))
        self.assertTrue(e[0].startswith("Deko a, Fläche 1"))

    def test_image_unknown(self):
        _, _, e = run_img([{"name": "a", "faces": [{"v": sq(100, 100), "style": "bild:b"}]}])
        self.assertIn("Bild b gibt es nicht", " ".join(e))

    def test_image_no_template(self):
        pay = synth.section((1, 1, 1), {0: [synth.poly4(WALL4)]}, translation=(0, 0, 2048))
        _, out, e = run_img([{"name": "a", "faces": [{"v": sq(100, 100), "style": "bild:a"}]}], pay)
        self.assertIn("keine deckende texturierte Vorlage", " ".join(e))
        self.assertEqual(out, pay)


if __name__ == "__main__":
    unittest.main()
