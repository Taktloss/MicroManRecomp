import math
import os
import sys
import unittest
import unittest.mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import blocks, images  # noqa: E402

SQ = [(0, 0), (100, 0), (100, 100), (0, 100)]
L = [(0, 0), (300, 0), (300, 100), (100, 100), (100, 300), (0, 300)]
CIRCLE64 = [(round(5000 + 3000 * math.cos(2 * math.pi * i / 64)), round(5000 + 3000 * math.sin(2 * math.pi * i / 64)))
            for i in range(64)]
OCT = [(round(1000 * math.cos(2 * math.pi * i / 8)), round(1000 * math.sin(2 * math.pi * i / 8))) for i in range(8)]
STAR = [(round((1000 if i % 2 == 0 else 400) * math.cos(math.pi * i / 5)),
         round((1000 if i % 2 == 0 else 400) * math.sin(math.pi * i / 5))) for i in range(10)]
TEMPLATE_SIGN = -1          # NOTES.md "Teil 4: Spike": template footprints turn this way (game coordinates)


def area2(r):
    return sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r)))


def cross_signs(r):
    n = len(r)
    out = []
    for i in range(n):
        a, b, c = r[i], r[(i + 1) % n], r[(i + 2) % n]
        out.append((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]))
    return out


def convex(r):
    s = cross_signs(r)
    return all(x < 0 for x in s) or all(x > 0 for x in s)


class BodiesTest(unittest.TestCase):
    """On new tracks an obstacle holds figures a little before what is drawn."""

    def test_grown_box(self):
        self.assertEqual(sorted(blocks.grown([(0, 0), (200, 0), (200, 200), (0, 200)], 60)),
                         [(-60, -60), (-60, 260), (260, -60), (260, 260)])

    def test_grown_does_not_care_about_the_direction(self):
        self.assertEqual(sorted(blocks.grown(L, 60)), sorted(blocks.grown(L[::-1], 60)))
        self.assertIn((160, 160), blocks.grown(L, 60))              # the notch gets smaller

    def test_grown_with_sharp_corners(self):
        for ring in ([(0, 0), (1000, 0), (1000, 100)], STAR, CIRCLE64):
            out = blocks.grown(ring, 60)
            self.assertEqual(blocks.problems(out), [])
            self.assertLessEqual(max(min(math.dist(p, q) for q in ring) for p in out), 121)
            self.assertGreater(abs(area2(out)), abs(area2(ring)))

    def test_bodies_once_and_not_on_bridges(self):
        square = [list(p) for p in SQ]
        one = [{"polygon": square, "height": 5}, {"polygon": square, "boden": "b"}, {"polygon": 3}, None]
        got = blocks.bodies(one)
        self.assertEqual((got[0]["gezeichnet"], got[0]["height"]), (square, 5))
        self.assertEqual(sorted(got[0]["polygon"]), [[-60, -60], [-60, 160], [160, -60], [160, 160]])
        self.assertEqual(got[1:], one[1:])
        self.assertEqual(blocks.bodies(got), got)
        self.assertNotIn("gezeichnet", one[0])
        self.assertEqual(blocks.bodies("x"), "x")


class BlocksTest(unittest.TestCase):
    def test_square_one_piece(self):
        self.assertEqual(len(blocks.decompose(SQ)), 1)

    def test_convex_circle_one_piece(self):
        parts = blocks.decompose(CIRCLE64)
        self.assertEqual(len(parts), 1)
        self.assertEqual(len(parts[0]), 64)

    def test_carriers_octagon(self):
        polys, edges = blocks.carriers(blocks.decompose(OCT)[0])
        self.assertEqual([len(q) for q in polys], [4, 4, 4])
        self.assertEqual(edges, [(0, 0), (0, 1), (0, 2), (1, 1), (1, 2), (2, 1), (2, 2), (2, 3)])

    def test_carriers_pentagon_ends_with_triangle(self):
        polys, edges = blocks.carriers([(0, 0), (0, 10), (5, 15), (10, 10), (10, 0)])
        self.assertEqual([len(q) for q in polys], [4, 3])
        self.assertEqual(edges, [(0, 0), (0, 1), (0, 2), (1, 1), (1, 2)])

    def test_carriers_edges_lie_on_the_piece(self):
        piece = blocks.decompose(OCT)[0]
        polys, edges = blocks.carriers(piece)
        ring = [(piece[i], piece[(i + 1) % len(piece)]) for i in range(len(piece))]
        got = [(polys[j][k], polys[j][(k + 1) % len(polys[j])]) for j, k in edges]
        self.assertEqual(got, ring)

    def test_both_windings_same_result(self):
        self.assertEqual(blocks.decompose(SQ), blocks.decompose(SQ[::-1]))
        self.assertEqual(blocks.decompose(L), blocks.decompose(L[::-1]))

    def test_l_shape_two_pieces_cover_area(self):
        parts = blocks.decompose(L)
        self.assertEqual(len(parts), 2)
        self.assertEqual(sum(abs(area2(p)) for p in parts), abs(area2(L)))
        self.assertTrue(all(convex(p) for p in parts))

    def test_star_concave(self):
        parts = blocks.decompose(STAR)
        self.assertEqual(sum(abs(area2(p)) for p in parts), abs(area2(STAR)))
        self.assertTrue(all(convex(p) for p in parts))
        self.assertLessEqual(len(parts), 6)

    def test_deterministic(self):
        self.assertEqual(blocks.decompose(STAR), blocks.decompose(list(STAR)))

    def test_duplicate_and_collinear_points_removed(self):
        self.assertEqual(blocks.clean([(0, 0), (0, 0), (50, 0), (100, 0), (100, 100), (0, 100), (0, 0)]),
                         [(0, 0), (100, 0), (100, 100), (0, 100)])

    def test_too_few_points_reported(self):
        self.assertIn("Ecken", " ".join(blocks.problems([(0, 0), (10, 0), (20, 0)])))

    def test_self_intersection_reported(self):
        self.assertIn("schneidet", " ".join(blocks.problems([(0, 0), (100, 100), (100, 0), (0, 100)])))

    def test_out_of_range_reported(self):
        self.assertIn("32767", " ".join(blocks.problems([(0, 0), (40000, 0), (0, 100)])))

    def test_valid_has_no_problems(self):
        self.assertEqual(blocks.problems(L), [])
        self.assertEqual(blocks.problems(CIRCLE64), [])

    def test_winding_matches_template(self):
        for ring in (SQ, SQ[::-1], L, STAR):
            self.assertTrue(all(s * TEMPLATE_SIGN > 0 for p in blocks.decompose(ring) for s in cross_signs(p)))



sys.path.insert(0, os.path.dirname(__file__))
import struct  # noqa: E402
import synth  # noqa: E402
from mmtrack import drive, gt, objects, spatial  # noqa: E402

FLOOR_Z = -50
QUAD = [(0, 0, FLOOR_Z), (0, 10, FLOOR_Z), (10, 0, FLOOR_Z), (10, 10, FLOOR_Z)]


def sec(rect, x0=0, wall=None):
    """One section: a list in cell 0 (the base), a floor plane over rect, optional wall box."""
    objs = [synth.plane(FLOOR_Z, rect)]
    if wall:
        objs.append(synth.box(wall, {0x40: synth.quad_tree(1)}))
    q = [(x + x0, y, z) for x, y, z in QUAD]
    return synth.section((2, 1, 1), {0: [synth.poly4(q)]}, objects=objs, grid2=bytes(8))


def two():
    return sec((0, 0, 4000, 4000)) + sec((4000, 0, 4000, 4000), x0=4000)


def boxes(p, section=None):
    return [o for o in objects.read(p) if o.type == 1 and (section is None or o.section == section)]


def apply(p, blks, visible=False):
    """Part-4 tests check the invisible build; visible ones pass visible=None (the default)."""
    if visible is not None:
        blks = [dict(b, visible=b.get("visible", visible)) if isinstance(b, dict) else b for b in blks]
    errors = []
    out = blocks.apply(p, blks, errors)
    return out, errors


WALL4 = [(10, 10, FLOOR_Z), (10, 10, FLOOR_Z - 754), (10, 510, FLOOR_Z), (10, 510, FLOOR_Z - 754)]


def vsec():
    """Section 0 with a vertical lit wall (kind 4) in cell 0 as the only style."""
    objs = [synth.plane(FLOOR_Z, (0, 0, 4000, 4000))]
    return synth.section((2, 1, 1), {0: [synth.poly4(WALL4)]}, objects=objs, grid2=bytes(8))


SQ_BLOCK = {"polygon": [[100, 100], [600, 100], [600, 400], [100, 400]]}


def cell_lists(p):
    s = spatial.sections(p)[0]
    return {ci: gt.Geometry(p).lists() for ci, c in enumerate(s.cells) if c}


def cells_ok(p):
    """Every list hanging in a cell has its vertex centre in that cell (the carrier list of part 4
    hangs in none, so spatial.build cannot compare after a build)."""
    s = spatial.sections(p)[0]
    lists = {l.start: l for l in gt.Geometry(p).lists()}
    for ci, c in enumerate(s.cells):
        if c:
            v = [q for _, ps in lists[s.table + c].groups for p_ in ps for q in p_.vertices]
            if s.cell_of(tuple(sum(a[k] for a in v) / len(v) for k in range(3))) != ci:
                return False
    return True


def kinds_in_cell(p, ci):
    s = spatial.sections(p)[0]
    start = s.table + s.cells[ci]
    pl = next(l for l in gt.Geometry(p).lists() if l.start == start)
    return [(k, len(ps)) for k, ps in pl.groups]


class ApplyTest(unittest.TestCase):
    def test_square_adds_one_box_with_invisible_carrier(self):
        out, errors = apply(two(), [{"polygon": [[100, 100], [600, 100], [600, 400], [100, 400]]}])
        self.assertEqual(errors, [])
        b = boxes(out)
        self.assertEqual(len(b), 1)
        self.assertEqual(b[0].section, 0)
        self.assertEqual(b[0].bbox, (100, 100, FLOOR_Z - blocks.DEFAULT_HEIGHT, 600, 400, FLOOR_Z))
        at = objects._poly_at(gt.Geometry(out))
        self.assertEqual({at[r].kind for r in b[0].refs}, {4})
        self.assertEqual({v[2] for r in b[0].refs for v in at[r].vertices}, {FLOOR_Z})
        self.assertEqual([n[1] for n in b[0].trees[0x40]], [0x48, 0x49, 0x4A, 0xDF])

    def test_height_and_second_section(self):
        out, errors = apply(two(), [{"polygon": [[5000, 100], [5600, 100], [5300, 400]], "height": 300}])
        self.assertEqual(errors, [])
        b = boxes(out)
        self.assertEqual((b[0].section, b[0].bbox[2]), (1, FLOOR_Z - 300))
        self.assertEqual([n[1] for n in b[0].trees[0x40]], [0x08, 0x09, 0x1E])

    def test_cells_unchanged(self):
        p = two()
        out, _ = apply(p, [{"polygon": [[100, 100], [600, 100], [600, 400], [100, 400]]}])
        self.assertEqual([s.cells for s in spatial.sections(out)], [s.cells for s in spatial.sections(p)])

    def test_l_shape_gives_two_boxes(self):
        L2 = [[100, 100], [700, 100], [700, 300], [300, 300], [300, 900], [100, 900]]
        out, errors = apply(two(), [{"polygon": L2}])
        self.assertEqual(errors, [])
        self.assertEqual(len(boxes(out)), 2)

    def test_circle_one_box(self):
        ring = [[round(2000 + 900 * math.cos(2 * math.pi * i / 64)), round(2000 + 900 * math.sin(2 * math.pi * i / 64))]
                for i in range(64)]
        out, errors = apply(two(), [{"polygon": ring}])
        self.assertEqual(errors, [])
        self.assertEqual(len(boxes(out)), 1)
        self.assertEqual(len(boxes(out)[0].trees[0x40]), 64)

    def test_block_outside_floor_rejected(self):
        _, errors = apply(two(), [{"polygon": [[100, 5000], [600, 5000], [600, 5400]]}])
        msg = " ".join(errors)
        self.assertIn("Hindernis 1", msg)
        self.assertIn("Boden", msg)

    def test_block_across_two_sections_rejected(self):
        _, errors = apply(two(), [{"polygon": [[3800, 100], [4200, 100], [4200, 400], [3800, 400]]}])
        msg = " ".join(errors)
        self.assertIn("Hindernis 1", msg)
        self.assertIn("0, 1", msg)

    def test_section_field_restricts(self):
        _, errors = apply(two(), [{"polygon": [[100, 100], [600, 100], [600, 400]], "section": 1}])
        self.assertIn("Sektion 1", " ".join(errors))

    def test_problems_prefixed(self):
        _, errors = apply(two(), [{"polygon": [[0, 0], [100, 100], [100, 0], [0, 100]]}, {"polygon": [[1, 1]]}])
        self.assertTrue(errors[0].startswith("Hindernis 1:"))
        self.assertTrue(any(e.startswith("Hindernis 2:") for e in errors))

    def test_bad_height_rejected(self):
        _, errors = apply(two(), [{"polygon": [[100, 100], [600, 100], [600, 400]], "height": 0}])
        self.assertIn("height", " ".join(errors))

    def test_block_overlapping_old_wall_builds(self):
        p = sec((0, 0, 4000, 4000), wall=(100, 100, -800, 600, 400, FLOOR_Z))
        out, errors = apply(p, [{"polygon": [[300, 200], [900, 200], [900, 500], [300, 500]]}])
        self.assertEqual(errors, [])
        self.assertEqual(len(boxes(out)), 2)

    def test_overlap_over_16_rejected(self):
        pillars = [{"polygon": [[1000 + 10 * i, 1000], [1040 + 10 * i, 1000], [1040 + 10 * i, 1040], [1000 + 10 * i, 1040]]}
                   for i in range(17)]
        _, errors = apply(two(), pillars)
        msg = " ".join(errors)
        self.assertIn("17", msg)
        self.assertIn("16", msg)
        _, errors = apply(two(), pillars[:16])
        self.assertEqual(errors, [])

    def test_too_many_objects_rejected(self):
        old = objects.MAX_OBJECTS
        objects.MAX_OBJECTS = 2                                      # section 0 holds the floor plane
        try:
            _, errors = apply(two(), [{"polygon": [[100, 100], [600, 100], [600, 400]]},
                                      {"polygon": [[1100, 100], [1600, 100], [1600, 400]]}])
        finally:
            objects.MAX_OBJECTS = old
        msg = " ".join(errors)
        self.assertIn("Hindernis 2", msg)
        self.assertIn("Grenze 2", msg)

    def test_deterministic(self):
        b = [{"polygon": [[100, 100], [700, 100], [700, 300], [300, 300], [300, 900], [100, 900]]}]
        self.assertEqual(apply(two(), b), apply(two(), b))


def poly12(verts, uv=((0, 31), (0, 0), (15, 31), (15, 0))):
    """Kind-12 textured quad (52 bytes), code 0x2C, palette 0x7FC0, page 0x0015."""
    r = bytearray(b"".join(struct.pack("<hhhH", x, y, z, 0) for x, y, z in verts))
    r += struct.pack("<hhhH", 4096, 0, 0, 0) + bytes((100, 110, 120, 0x2C))
    r += bytes(uv[0]) + struct.pack("<H", 0x7FC0) + bytes(uv[1]) + struct.pack("<H", 0x0015)
    r[6], r[7] = uv[2]
    r[14], r[15] = uv[3]
    return bytes(r)


def two_styles():
    """Lit wall in cell 0 (x 10), textured wall in cell 1 (x 3600)."""
    tex = [(3600, 500, FLOOR_Z), (3600, 500, FLOOR_Z - 400), (3600, 1500, FLOOR_Z), (3600, 1500, FLOOR_Z - 400)]
    objs = [synth.plane(FLOOR_Z, (0, 0, 4000, 4000))]
    return synth.section((2, 1, 1), {0: [synth.poly4(WALL4)], 1: [poly12(tex)]}, objects=objs, grid2=bytes(8))


class VisibleTest(unittest.TestCase):
    def test_auto_style_ignores_earlier_blocks(self):
        b = {"polygon": [[3000, 1000], [3200, 1000], [3200, 1200], [3000, 1200]]}
        a = {"polygon": [[3000, 700], [3200, 700], [3200, 900], [3000, 900]], "style": "beleuchtet"}
        alone, errors = apply(two_styles(), [b], visible=None)
        self.assertEqual(errors, [])
        both, errors = apply(two_styles(), [a, b], visible=None)
        self.assertEqual(errors, [])
        k1 = kinds_in_cell(alone, 1)
        k2 = kinds_in_cell(both, 1)
        self.assertEqual(k1[-1][0], 12)                                  # B: nearest original wall is textured
        self.assertEqual(k2[-1][0], 12)                                  # also after A's lit walls

    def test_visible_default(self):
        p = vsec()
        out, errors = apply(p, [SQ_BLOCK], visible=None)
        self.assertEqual(errors, [])
        k = kinds_in_cell(out, 0)
        self.assertEqual(k[0], (4, 1))                                   # the original wall
        self.assertEqual(sum(n for _, n in k[1:]), 4 * 1 * 1 + 1)        # 4 walls (500/300 x 754 < tile) + cap
        self.assertTrue(cells_ok(out))
        self.assertEqual(len(boxes(out)), 1)

    def test_visible_faces_match_footprint(self):
        out, _ = apply(vsec(), [SQ_BLOCK], visible=None)
        s = spatial.sections(out)[0]
        start = s.table + s.cells[0]
        pl = next(l for l in gt.Geometry(out).lists() if l.start == start)
        new = [q for _, ps in pl.groups[1:] for q in ps]
        xy = {v[:2] for q in new for v in q.vertices}
        self.assertEqual(xy, {(100, 100), (600, 100), (600, 400), (100, 400)})
        self.assertEqual({v[2] for q in new for v in q.vertices}, {FLOOR_Z, FLOOR_Z - blocks.DEFAULT_HEIGHT})

    def test_invisible_like_part4(self):
        p = vsec()
        out, errors = apply(p, [dict(SQ_BLOCK, visible=False)], visible=None)
        self.assertEqual(errors, [])
        self.assertEqual(kinds_in_cell(out, 0), kinds_in_cell(p, 0))
        self.assertEqual(spatial.sections(out)[0].cells, spatial.sections(p)[0].cells)

    def test_unknown_style(self):
        p = vsec()
        out, errors = apply(p, [dict(SQ_BLOCK, style="ffff_ffff")], visible=None)
        self.assertEqual(out, p)
        self.assertIn("Hindernis 1", errors[0])
        self.assertIn("ffff_ffff", errors[0])
        self.assertIn("beleuchtet", errors[0])                          # offers what exists

    def test_named_style(self):
        out, errors = apply(vsec(), [dict(SQ_BLOCK, style="beleuchtet")], visible=None)
        self.assertEqual(errors, [])

    def test_no_style_on_track(self):
        p = two()                                                        # no vertical walls
        out, errors = apply(p, [SQ_BLOCK], visible=None)
        self.assertEqual(out, p)
        self.assertIn("Hindernis 1", errors[0])
        self.assertIn("visible", errors[0])

    def test_too_high_visible(self):
        b = dict(SQ_BLOCK, height=blocks.MAX_VISIBLE_HEIGHT + 1)
        _, errors = apply(vsec(), [b], visible=None)
        self.assertIn(str(blocks.MAX_VISIBLE_HEIGHT), " ".join(errors))
        _, errors = apply(vsec(), [dict(b, visible=False)], visible=None)
        self.assertEqual(errors, [])

    def test_visible_not_bool(self):
        _, errors = apply(vsec(), [dict(SQ_BLOCK, visible="ja")], visible=None)
        self.assertIn("visible", " ".join(errors))

    def test_style_not_string(self):
        _, errors = apply(vsec(), [dict(SQ_BLOCK, style=3)], visible=None)
        self.assertIn("style", " ".join(errors))

    def test_two_blocks_one_cell(self):
        a = {"polygon": [[100, 100], [300, 100], [300, 300], [100, 300]]}
        b = {"polygon": [[400, 100], [600, 100], [600, 300], [400, 300]]}
        out, errors = apply(vsec(), [a, b], visible=None)
        self.assertEqual(errors, [])
        self.assertEqual(sum(n for _, n in kinds_in_cell(out, 0)[1:]), 2 * 5)
        self.assertTrue(cells_ok(out))
        at = objects._poly_at(gt.Geometry(out))
        for o in boxes(out):                                              # carriers still referenced
            self.assertEqual({v[2] for r in o.refs for v in at[r].vertices}, {FLOOR_Z})

    def test_block_in_empty_cell(self):
        b = {"polygon": [[2500, 100], [2900, 100], [2900, 400], [2500, 400]]}
        p = vsec()
        out, errors = apply(p, [b], visible=None)
        self.assertEqual(errors, [])
        self.assertEqual(spatial.sections(p)[0].cells[1], 0)
        self.assertNotEqual(spatial.sections(out)[0].cells[1], 0)
        self.assertTrue(cells_ok(out))

    def test_visible_deterministic(self):
        b = [{"polygon": [[100, 100], [700, 100], [700, 300], [300, 300], [300, 900], [100, 900]]}]
        self.assertEqual(apply(vsec(), b, visible=None), apply(vsec(), b, visible=None))


WALL20 = [(3600, 500, FLOOR_Z), (3600, 500, FLOOR_Z - 300), (3600, 1500, FLOOR_Z), (3600, 1500, FLOOR_Z - 300)]


def poly20(verts, code=0x38, rgb=(10, 20, 30)):
    r = bytearray(b"".join(struct.pack("<hhhH", x, y, z, 0x0102) for x, y, z in verts))
    r += struct.pack("<hhhH", 4096, 0, 0, 0)
    r += bytes(rgb) + bytes((code,)) + bytes(rgb) + b"\0" + bytes(rgb) + b"\0"
    return bytes(r)


def csec(lit=True, color=True):
    """Lit wall in cell 0 (optional), opaque kind-20 wall in cell 1 (optional)."""
    objs = [synth.plane(FLOOR_Z, (0, 0, 4000, 4000))]
    cells = {}
    if lit:
        cells[0] = [synth.poly4(WALL4)]
    if color:
        cells[1] = [(20, poly20(WALL20))]
    return synth.section((2, 1, 1), cells, objects=objs, grid2=bytes(8))


C_BLOCK = {"polygon": [[2500, 100], [3000, 100], [3000, 400], [2500, 400]]}


def last_group(p, ci):
    s = spatial.sections(p)[0]
    start = s.table + s.cells[ci]
    pl = next(l for l in gt.Geometry(p).lists() if l.start == start)
    return pl.groups[-1]


class ColorBlockTest(unittest.TestCase):
    def test_color_style_adds_kind20_in_cell(self):
        out, errors = apply(csec(), [dict(C_BLOCK, style="farbe:C05030")], visible=None)
        self.assertEqual(errors, [])
        kind, polys = last_group(out, 1)
        self.assertEqual(kind, 20)
        caps = [p for p in polys if p.normal == (0, 0, -4096)]
        self.assertEqual(caps[0].colors[0], (0xC0, 0x50, 0x30))
        self.assertTrue(cells_ok(out))

    def test_bad_color_message(self):
        out, errors = apply(csec(), [dict(C_BLOCK, style="farbe:xyz")], visible=None)
        self.assertEqual(len(errors), 1)
        self.assertIn("farbe:RRGGBB", errors[0])

    def test_color_without_template(self):
        out, errors = apply(csec(color=False), [dict(C_BLOCK, style="farbe:c05030")], visible=None)
        self.assertEqual(len(errors), 1)
        self.assertIn("keine Vorlage für farbige Wände", errors[0])

    def test_default_grey_without_wall_style(self):
        out, errors = apply(csec(lit=False), [C_BLOCK], visible=None)
        self.assertEqual(errors, [])
        kind, polys = last_group(out, 1)
        self.assertEqual(kind, 20)
        caps = [p for p in polys if p.normal == (0, 0, -4096)]
        self.assertEqual(caps[0].colors[0], (0xA0, 0xA0, 0xA0))

    def test_no_template_at_all_keeps_part5_message(self):
        out, errors = apply(csec(lit=False, color=False), [C_BLOCK], visible=None)
        self.assertEqual(len(errors), 1)
        self.assertIn("keine Originalwand als Vorlage", errors[0])

    def test_auto_style_unchanged_with_wall_styles(self):
        out, errors = apply(csec(), [C_BLOCK], visible=None)
        self.assertEqual(errors, [])
        kinds = [k for pl in gt.Geometry(out).lists() for k, _ in pl.groups]
        self.assertEqual(kinds.count(20), 1)                         # only the original kind-20 group

    def test_color_build_twice_identical(self):
        blks = [dict(C_BLOCK, style="farbe:c05030"),
                {"polygon": [[500, 2000], [900, 2000], [900, 2600]], "style": "farbe:00ff00", "height": 2000}]
        a, e1 = apply(csec(), blks, visible=None)
        b, e2 = apply(csec(), blks, visible=None)
        self.assertEqual((e1, e2), ([], []))
        self.assertEqual(a, b)
        self.assertTrue(cells_ok(a))


SLOT = images.Slot("a", 16, 8, page=0x19, clut=0x4036, u0=8, v0=32)
LONG = {"polygon": [[100, 100], [2148, 100], [2148, 400], [100, 400]], "style": "bild:a"}


class ImageBlockTest(unittest.TestCase):
    def build(self, p, b):
        errors = []
        out = blocks.apply(p, [b], errors, images={"a": SLOT})
        return out, errors

    def test_image_wall(self):
        out, errors = self.build(two_styles(), LONG)
        self.assertEqual(errors, [])
        new = [q for q in gt.Geometry(out).polys() if q.clut == 0x4036]
        self.assertEqual(len(new), 2 + 2 + 1 + 1 + 2)                    # 2 long walls x 2, 2 short, cap 2
        full = {(8, 39), (23, 39), (8, 32), (23, 32)}
        long_walls = [q for q in new if q.normal[2] == 0 and q.normal[0] == 0]
        self.assertEqual(len(long_walls), 4)
        for q in long_walls:
            self.assertEqual(set(q.uv), full)
        for q in new:
            self.assertEqual(q.tpage & 0x19F, 0x19)
        caps = [q for q in new if q.normal == (0, 0, -4096)]
        self.assertEqual(len(caps), 2)
        for q in caps:
            self.assertEqual(set(q.uv), full)

    def test_image_wall_blocks(self):
        sb = images.Slot("a", 128, 64, page=0x19, clut=0x4036, u0=0, v0=0, cluts=(0x4036, 0x4037), block=64)
        errors = []
        out = blocks.apply(two_styles(), [LONG], errors, images={"a": sb})
        self.assertEqual(errors, [])
        new = [q for q in gt.Geometry(out).polys() if q.clut in sb.cluts]
        for q in new:
            bx = min(u for u, _ in q.uv) // 64
            self.assertEqual(q.clut, sb.cluts[bx])
            self.assertTrue(all(64 * bx <= u <= 64 * bx + 63 for u, _ in q.uv), q.uv)
        long_walls = [q for q in new if q.normal[2] == 0 and q.normal[0] == 0]
        self.assertEqual(len(long_walls), 2 * 2 * 2)                     # 2 walls x 2 tiles x 2 blocks
        self.assertEqual({q.clut for q in long_walls}, set(sb.cluts))
        caps = [q for q in new if q.normal == (0, 0, -4096)]
        self.assertEqual(len(caps), 2 * 2)                               # 2 cap tiles x 2 blocks

    def test_image_wall_quad_only(self):
        objs = [synth.plane(FLOOR_Z, (0, 0, 4000, 4000))]
        p = synth.section((2, 1, 1), {0: [synth.poly4(WALL4)],
                                      1: [synth.poly8([(3000, 10, FLOOR_Z), (3100, 10, FLOOR_Z), (3000, 90, FLOOR_Z)])]},
                          objects=objs, grid2=bytes(8))
        out, errors = self.build(p, LONG)
        self.assertIn("keine deckende texturierte Vorlage", " ".join(errors))
        self.assertEqual(out, p)

    def test_image_unknown(self):
        _, errors = self.build(two_styles(), dict(LONG, style="bild:zz"))
        self.assertIn("Bild zz gibt es nicht", " ".join(errors))


def deck(x0, y0, x1, y1, z0, z1=None, section=0, name="deck"):
    """(entry of "befahrbar", its drive.Floor): a face from z0 at y0 to z1 at y1."""
    z1 = z0 if z1 is None else z1
    e = {"name": name, "faces": [{"v": [[x0, y0, z0], [x0, y1, z1], [x1, y1, z1], [x1, y0, z0]]}]}
    return e, drive.Floor("Befahrbar " + name, drive.faces([e])[0].ring, section, True, False, True)


class OnFloorBlocksTest(unittest.TestCase):
    """Obstacles with "boden" (stand.py)."""
    ON = {"polygon": [[100, 100], [600, 100], [600, 400], [100, 400]], "boden": "deck", "visible": False,
          "height": 300}

    def build(self, p, blks, *decks, **kw):
        errors = []
        out = blocks.apply(p, blks, errors, floors=[f for _, f in decks], source=gt.Geometry(p),
                           drive_entries=[e for e, _ in decks], **kw)
        return out, errors

    def new(self, p, out, section=None):
        return [o.bbox for o in boxes(out, section)[len(boxes(p, section)):]]

    def test_boden_skipped_without_floors(self):
        p = two()
        self.assertEqual(apply(p, [self.ON, {"boden": "deck"}, dict(self.ON, boden=5, section=0)]), (p, []))
        self.assertEqual(apply(p, [self.ON, SQ_BLOCK]), apply(p, [SQ_BLOCK]))

    def test_without_boden_same_bytes(self):
        for b in (SQ_BLOCK, dict(SQ_BLOCK, height=300, style="beleuchtet"), dict(SQ_BLOCK, boden=None)):
            p, errors = vsec(), []
            out = blocks.apply(p, [b], errors)
            self.assertEqual((errors, out != p), ([], True))
            self.assertEqual(blocks.apply(p, [b], errors, None, None, gt.Geometry(p)), out)
            self.assertEqual(self.build(p, [b], deck(0, 0, 1000, 1000, -400)), (p, []))       # only those with boden

    def test_on_slab(self):
        p = two()
        out, errors = self.build(p, [self.ON], deck(0, 0, 1000, 1000, -400))
        self.assertEqual(errors, [])
        self.assertEqual(self.new(p, out), [(100, 100, -700, 600, 400, -400)])
        o = boxes(out, 0)[-1]
        self.assertEqual(list(o.trees), [0x40])
        self.assertEqual({v[2] for v in objects._poly_at(gt.Geometry(out))[o.refs[0]].vertices}, {-400})

    def test_on_ramp(self):
        p = two()
        out, errors = self.build(p, [self.ON], deck(0, 0, 1000, 1000, -50, -550))
        self.assertEqual(errors, [])
        self.assertEqual(self.new(p, out), [(100, 100, -250 - 300, 600, 400, -100)])
        self.assertEqual({v[2] for v in objects._poly_at(gt.Geometry(out))[boxes(out)[-1].refs[0]].vertices}, {-100})

    def test_smallest_section(self):
        p = two()
        a, fa = deck(0, 0, 300, 1000, -400, section=1)
        b, fb = deck(300, 0, 1000, 1000, -400, section=0)
        c, fc = deck(1000, 0, 2000, 1000, -400, section=0, name="x")
        one = dict(a, faces=a["faces"] + b["faces"])
        out, errors = self.build(p, [self.ON], (one, fa), (c, fb), ({}, fc))
        self.assertEqual((errors, len(self.new(p, out, 0)), self.new(p, out, 1)), ([], 1, []))
        # a face it does not cover does not count
        left = dict(self.ON, polygon=[[100, 100], [300, 100], [300, 400], [100, 400]])
        out, errors = self.build(p, [left], (one, fa), (c, fb), ({}, fc))
        self.assertEqual((errors, self.new(p, out, 0), len(self.new(p, out, 1))), ([], [], 1))

    def test_boden_and_section(self):
        p = two()
        self.assertEqual(self.build(p, [dict(self.ON, section=0)], deck(0, 0, 1000, 1000, -400)), (p, [
            "Hindernis 1: boden und section gehen nicht zusammen; section weglassen."]))

    def test_numbers_count_all(self):
        p = two()
        self.assertEqual(self.build(p, [SQ_BLOCK, dict(self.ON, boden="dach")], deck(0, 0, 1000, 1000, -400)),
                         (p, ["Hindernis 2: Den Boden dach gibt es nicht."]))
        self.assertEqual(self.build(p, [5, self.ON]), (p, ["Hindernis 2: Den Boden deck gibt es nicht."]))
        self.assertEqual(self.build(p, [SQ_BLOCK, {"boden": "deck"}]),
                         (p, ["Hindernis 2: Feld polygon (Liste von [x, y]) fehlt."]))

    def test_drawn_height(self):
        # 2900 over the highest point, 3050 over the lowest
        p, b = vsec(), dict(self.ON, height=2900, visible=True)
        self.assertEqual(self.build(p, [b], deck(0, 0, 1000, 1000, -50, -550)), (p, [
            "Hindernis 1: sichtbare Hindernisse sind höchstens 3000 hoch (height 2900, an der tiefsten Stelle 3050); "
            "niedriger bauen oder visible: false."]))
        for more, d in ((dict(visible=False), deck(0, 0, 1000, 1000, -50, -550)),
                        (dict(height=2850), deck(0, 0, 1000, 1000, -50, -550)), ({}, deck(0, 0, 1000, 1000, -400))):
            self.assertEqual(self.build(p, [dict(b, **more)], d)[1], [])

    def test_top_out_of_range(self):
        out, errors = self.build(two(), [dict(self.ON, height=32500)], deck(0, 0, 1000, 1000, -400))
        self.assertEqual(errors, ["Hindernis 1: Oberkante z -32900 liegt außerhalb -32768..32767; height kleiner "
                                  "wählen."])

    def test_drawn_on_the_ramp(self):
        p = vsec()
        out, errors = self.build(p, [dict(self.ON, visible=True)], deck(0, 0, 1000, 1000, -50, -550))
        self.assertEqual(errors, [])
        old = {bytes(q.raw) for q in gt.Geometry(p).polys()}
        new = [q for q in gt.Geometry(out).polys() if bytes(q.raw) not in old and q.normal[2] == 0]
        self.assertEqual({max(z for x, y, z in q.vertices if y == edge) for q in new for edge in (100,)
                          if any(v[1] == edge for v in q.vertices)}, {-100})
        self.assertEqual({max(z for x, y, z in q.vertices if y == edge) for q in new for edge in (400,)
                          if any(v[1] == edge for v in q.vertices)}, {-250})
        self.assertEqual({min(v[2] for v in q.vertices) for q in new}, {-550})

    def test_style_from_the_source(self):
        # the walls of other obstacles are no templates
        p, blk = vsec(), dict(self.ON, visible=True)
        d = deck(0, 0, 1000, 1000, -400)
        full, errors = apply(p, [dict(SQ_BLOCK, polygon=[[1500, 100], [3500, 100], [3500, 900]], height=2000)],
                             visible=None)
        self.assertEqual(errors, [])

        def tiles(source):
            errors = []
            out = blocks.apply(full, [blk], errors, floors=[d[1]], source=source, drive_entries=[d[0]])
            self.assertEqual(errors, [])
            return len(list(gt.Geometry(out).polys())) - len(list(gt.Geometry(full).polys()))
        self.assertEqual(tiles(gt.Geometry(p)), 1 + 4 + 1)            # carrier, sides, top

    def test_too_many_objects(self):
        p = two()
        with unittest.mock.patch.object(objects, "MAX_OBJECTS", 1):
            self.assertEqual(self.build(p, [self.ON], deck(0, 0, 1000, 1000, -400)),
                             (p, ["Hindernis 1: Sektion 0 hätte 2 Objekte (Grenze 1)."]))

    def test_image_on_the_ramp_shows_once(self):
        # 1000 high at the lowest side: one row of tiles, cut at the top where the floor is higher
        p, errors = two_styles(), []
        d = deck(0, 0, 3000, 1000, -50, -550)
        out = blocks.apply(p, [dict(LONG, boden="deck", height=850)], errors, {"a": SLOT}, [d[1]],
                           gt.Geometry(p), [d[0]])
        self.assertEqual(errors, [])
        walls = [q for q in gt.Geometry(out).polys() if q.clut == 0x4036 and q.normal[2] == 0]
        self.assertEqual({(max(v[2] for v in q.vertices), min(v[2] for v in q.vertices)) for q in walls},
                         {(-100, -1100), (-250, -1100)})


if __name__ == "__main__":
    unittest.main()
