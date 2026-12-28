import json
import os
import shutil
import struct
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import (bridge, decor, drive, ground, gt, images, insert, objects, ownsection, png,  # noqa: E402
                     respawn, sections, spatial, stand, start, trackdir, visual, vram)
import synth  # noqa: E402
from test_drive import _section, level, with_body  # noqa: E402
from test_visual import poly12  # noqa: E402

TPAGE, CLUT = 8, 32 | (128 << 6)        # 4-bit page at x 512; CLUT at (512, 128): tile 0x410
SHA = "ab" * 32


def tri(x, y, z=0):
    return synth.poly8([(x, y, z), (x + 10, y, z), (x, y + 10, z)],
                       uv=((0, 129), (3, 129), (0, 130)), clut=CLUT, tpage=TPAGE)


def tri_clut(x, y, clut, uv):
    return synth.poly8([(x, y, 0), (x + 10, y, 0), (x, y + 10, 0)], uv=uv, clut=clut, tpage=TPAGE)


def own_tile():
    tile = bytearray(2048)
    for i, c in enumerate((0, 0x001F, 0x03E0, 0x7C00)):       # transparent, red, green, blue
        struct.pack_into("<H", tile, 2 * i, c)
    struct.pack_into("<H", tile, 64 * 1, 0x3211)              # y 129: indices 1,1,2,3
    struct.pack_into("<H", tile, 64 * 2, 0x1001)              # y 130: indices 1,0,0,1
    return bytes(tile)


def original():
    geo = synth.section((3, 1, 1), {0: [tri(100, 100)], 2: [tri(4200, 100)]})
    nodes = [(0, 0, 0, 1), (1000, 0, 0, 2), (1000, 1000, 0, 3), (0, 1000, 0, 0)]
    return synth.make_gt(geo=geo, nodes=nodes, vram=own_tile(), tiles=[0x410])


def walled(bbox=(100, 200, -400, 300, 900, -10)):
    """Cell 0: a footprint quad (kind 4) with its wall box and a floor plane at z -50."""
    foot = [(100, 200, -10), (100, 900, -10), (300, 200, -10), (300, 900, -10)]
    objs = [synth.plane(-50), synth.box(bbox, {0x40: synth.quad_tree(1)})]
    geo = synth.section((3, 1, 1), {0: [synth.poly4(foot)], 2: [tri(4200, 100)]}, objects=objs)
    return synth.make_gt(geo=geo, nodes=[(0, 0, 0, 0)])


class StockTest(unittest.TestCase):
    """What a circuit has to choose from: a textured triangle and a wall with a picture."""
    WALL = [(300, 200, 0), (300, 200, -400), (300, 700, 0), (300, 700, -400)]

    def track(self, code=0x2C):
        wall = poly12(self.WALL, ((0, 130), (0, 129), (3, 130), (3, 129)), code, clut=CLUT + 1, tpage=TPAGE)
        geo = synth.section((3, 1, 1), {0: [tri(100, 100)], 1: [wall], 2: [tri(4200, 100)]})
        return gt.read(synth.make_gt(geo=geo, nodes=[(0, 0, 0, 0)], vram=own_tile(), tiles=[0x410]))

    def test_textures_come_whole(self):
        # also what no face of the original shows: on a new wall the game shows it
        track, got = self.track(), trackdir.stock_textures(self.track())
        with tempfile.TemporaryDirectory() as tmp:
            trackdir.export(track, "RATMAZE1", SHA, tmp)
            with open(os.path.join(tmp, "track.json"), encoding="utf-8") as fh:
                named = json.load(fh)["textures"]
        self.assertEqual({t[0] for t in got}, set(named))
        rows = {t[0]: t[3] for t in got}["%04x_%04x" % (TPAGE, CLUT)]
        red, green, blue, clear = (255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255), (0, 0, 0, 0)
        self.assertEqual(rows, [[red, red, green, blue], [red, clear, clear, red]])
        self.assertEqual([-min(t[1:3]) for t in got], sorted(-min(t[1:3]) for t in got))

    def test_tiles_are_the_textures_an_obstacle_can_have(self):
        self.assertEqual(trackdir.stock_tiles(self.track()),
                         {"%04x_%04x" % (TPAGE, CLUT + 1): {"groesse": [.5, .4], "ecken": [[0, 1], [1, 1], [0, 0], [1, 0]]}})

    def test_what_the_game_lets_shine_through_is_not_offered(self):
        # shadows and cracks of the original: taken off what is behind them, a wall of them is as good as invisible
        self.assertEqual([t[0] for t in trackdir.stock_textures(self.track(0x2E))], ["%04x_%04x" % (TPAGE, CLUT)])


class WallsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.join(self.tmp.name, "t")
        self.orig = walled()
        trackdir.export(gt.read(self.orig), "RATMAZE1", SHA, self.dir)

    def tearDown(self):
        self.tmp.cleanup()

    def edit(self, fn):
        p = os.path.join(self.dir, "track.json")
        j = json.load(open(p))
        fn(j)
        trackdir.write_json(p, j)

    def objs(self, data):
        return objects.read(gt.read(data).geometry(1).encode())      # second entry too

    def test_export_lists_floors_and_identity(self):
        j = json.load(open(os.path.join(self.dir, "track.json")))
        self.assertEqual(j["floors"], [{"index": 0, "section": 0, "z": -50}])
        self.assertEqual(trackdir.build(self.orig, self.dir), self.orig)

    def test_poly_info_walls(self):
        self.assertEqual(trackdir.poly_info(gt.read(self.orig))["walls"], [(0, 0)])

    def test_build_floor_z(self):
        self.edit(lambda j: j["floors"][0].__setitem__("z", -450))
        self.assertEqual(objects.floors(gt.read(trackdir.build(self.orig, self.dir)).geometry(1).encode())[0]["z"], -450)

    def test_build_floor_z_must_be_whole_number(self):
        """Floats, strings and booleans in floors are errors, not silently truncated or parsed."""
        for bad in (-450.9, "-450", True):
            with self.subTest(z=bad):
                self.edit(lambda j: j["floors"][0].__setitem__("z", bad))
                with self.assertRaises(trackdir.BuildError) as cm:
                    trackdir.build(self.orig, self.dir)
                self.assertIn("ganze Zahlen", str(cm.exception.messages))

    def test_build_floors_not_a_list_or_infinite(self):
        for bad in (None, 5, [{"section": 0, "index": 0, "z": float("inf")}]):
            with self.subTest(floors=bad):
                self.edit(lambda j: j.__setitem__("floors", bad))
                with self.assertRaises(trackdir.BuildError):
                    trackdir.build(self.orig, self.dir)

    def test_build_infinite_vertex_is_build_error(self):
        self.edit(lambda j: j["lists"][0]["polys"][0]["v"][0].__setitem__(0, float("inf")))
        with self.assertRaises(trackdir.BuildError):
            trackdir.build(self.orig, self.dir)

    def test_track_json_not_an_object(self):
        with open(os.path.join(self.dir, "track.json"), "w") as fh:
            fh.write("[]")
        with self.assertRaises(trackdir.BuildError):
            trackdir.read_json(self.dir)

    def test_build_moves_wall_box(self):
        def move(j):
            p = j["lists"][0]["polys"][0]
            p["v"] = [[x - 50, y, z] for x, y, z in p["v"]]
        self.edit(move)
        self.assertEqual(self.objs(trackdir.build(self.orig, self.dir))[1].bbox, (50, 200, -400, 250, 900, -10))

    def test_build_wall_box_s16_overflow_is_build_error(self):
        orig = walled((100, 200, -400, 32600, 900, -10))            # box reaches the s16 edge
        d = os.path.join(self.tmp.name, "w")
        trackdir.export(gt.read(orig), "RATMAZE1", SHA, d)
        p = os.path.join(d, "track.json")
        j = json.load(open(p))
        q = j["lists"][0]["polys"][0]
        q["v"] = [[x + 345, y, z] for x, y, z in q["v"]]           # footprint stays in its cell
        trackdir.write_json(p, j)
        with self.assertRaises(trackdir.BuildError) as cm:
            trackdir.build(orig, d)
        self.assertIn("32945", str(cm.exception.messages))

    def test_build_rejects_nonconvex_wall(self):
        self.edit(lambda j: j["lists"][0]["polys"][0]["v"].__setitem__(0, [400, 500, -10]))
        with self.assertRaises(trackdir.BuildError) as cm:
            trackdir.build(self.orig, self.dir)
        self.assertIn("konvex", str(cm.exception.messages))


class TrackDirTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.join(self.tmp.name, "t")
        self.orig = original()
        trackdir.export(gt.read(self.orig), "RATMAZE1", SHA, self.dir)

    def tearDown(self):
        self.tmp.cleanup()

    def edit(self, fn):
        p = os.path.join(self.dir, "track.json")
        j = json.load(open(p))
        fn(j)
        trackdir.write_json(p, j)

    def test_poly_info_textures(self):
        info = trackdir.poly_info(gt.read(self.orig))
        name = "%04x_%04x" % (TPAGE, CLUT)
        self.assertEqual(info["textures"], {(0, 0): name, (1, 0): name})
        self.assertEqual(info["walls"], [])

    def test_export_writes_folder(self):
        j = json.load(open(os.path.join(self.dir, "track.json")))
        self.assertEqual((j["format"], j["track"], j["disc_sha256"]), (1, "RATMAZE1", SHA))
        self.assertEqual(len(j["lists"]), 2)
        self.assertEqual(list(j["textures"]), ["0008_2020"])
        self.assertTrue(os.path.exists(os.path.join(self.dir, j["textures"]["0008_2020"]["file"])))

    def test_export_build_identity(self):
        self.assertEqual(trackdir.build(self.orig, self.dir), self.orig)

    def test_build_deterministic(self):
        self.edit(lambda j: j["lists"][0]["polys"][0]["v"][0].__setitem__(2, 77))
        self.assertEqual(trackdir.build(self.orig, self.dir), trackdir.build(self.orig, self.dir))

    def test_json_has_no_floats(self):
        text = open(os.path.join(self.dir, "track.json")).read()
        self.assertNotRegex(text, r"\d\.\d|e[+-]\d")

    def test_build_moved_vertex(self):
        def move(j):
            p = j["lists"][0]["polys"][0]
            p["v"] = [[x + 20, y, z] for x, y, z in p["v"]]          # moved only: normal kept
            q = j["lists"][1]["polys"][0]
            q["v"][2] = [4200, 100, 10]                              # turned: normal recomputed
        self.edit(move)
        t = gt.read(trackdir.build(self.orig, self.dir))
        for e in (0, 1):
            a, b = t.geometry(e).polys()
            self.assertEqual(a.vertices[0], (120, 100, 0))
            self.assertEqual(a.normal, (0, 0, 4096))
            self.assertEqual(b.vertices[2], (4200, 100, 10))
            self.assertEqual(b.normal, (0, 4096, 0))
        idx = spatial.decode(t.geometry(0))
        self.assertEqual([c != 0 for c in idx.sections[0].cells], [True, False, True])

    def test_build_malformed_corner_entries(self):
        cases = [("v", [100, 100]), ("uv", [0, 129, 7]), ("rgb", [1, 2])]
        for field, bad in cases:
            with self.subTest(field=field):
                trackdir.export(gt.read(self.orig), "RATMAZE1", SHA, self.dir + field)
                p = os.path.join(self.dir + field, "track.json")
                j = json.load(open(p))
                poly = j["lists"][0]["polys"][0]
                self.assertTrue(poly[field])
                poly[field][0] = bad
                trackdir.write_json(p, j)
                with self.assertRaises(trackdir.BuildError) as cm:
                    trackdir.build(self.orig, self.dir + field)
                self.assertIn("Liste 1, Polygon 1", str(cm.exception.messages))

    def test_build_malformed_list_structure(self):
        """Wrong JSON types in lists/polys are build errors, never a traceback."""
        cases = [
            lambda j: j.__setitem__("lists", 5),
            lambda j: j["lists"].__setitem__(0, [1]),
            lambda j: j["lists"][0].__setitem__("polys", 5),
            lambda j: j["lists"][0]["polys"].__setitem__(0, 5),
            lambda j: j["lists"][0]["polys"][0].__setitem__("v", 5),
            lambda j: j["lists"][0]["polys"][0].__setitem__("uv", 5),
            lambda j: j["lists"][0]["polys"][0].__setitem__("rgb", 5),
        ]
        for i, fn in enumerate(cases):
            with self.subTest(case=i):
                d = self.dir + "s%d" % i
                trackdir.export(gt.read(self.orig), "RATMAZE1", SHA, d)
                p = os.path.join(d, "track.json")
                j = json.load(open(p))
                fn(j)
                with open(p, "w") as fh:
                    json.dump(j, fh)
                with self.assertRaises(trackdir.BuildError):
                    trackdir.build(self.orig, d)

    def test_build_s16_overflow(self):
        self.edit(lambda j: j["lists"][1]["polys"][0]["v"][0].__setitem__(0, 40000))
        with self.assertRaises(trackdir.BuildError) as cm:
            trackdir.build(self.orig, self.dir)
        msg = "\n".join(cm.exception.messages)
        self.assertIn("40000", msg)
        self.assertIn("Liste 2", msg)
        self.assertIn("Polygon 1", msg)

    def test_build_cell_collision_message(self):
        def move(j):
            p = j["lists"][1]["polys"][0]
            p["v"] = [[x - 4100, y, z] for x, y, z in p["v"]]
        self.edit(move)
        with self.assertRaises(trackdir.BuildError) as cm:
            trackdir.build(self.orig, self.dir)
        self.assertIn("Zelle", "\n".join(cm.exception.messages))

    def test_build_poly_count_changed(self):
        self.edit(lambda j: j["lists"][1]["polys"].append(j["lists"][1]["polys"][0]))
        with self.assertRaises(trackdir.BuildError) as cm:
            trackdir.build(self.orig, self.dir)
        self.assertIn("Polygone", "\n".join(cm.exception.messages))

    def test_build_wrong_track(self):
        self.edit(lambda j: j.__setitem__("format", 2))
        with self.assertRaises(trackdir.BuildError):
            trackdir.build(self.orig, self.dir)

    def test_build_racing_line_moved(self):
        self.edit(lambda j: j["racing_line"][1].__setitem__("x", 2000))
        ns = gt.read(trackdir.build(self.orig, self.dir)).racing_line(1)
        self.assertEqual(ns[1].x, 2000)
        self.assertEqual([n.distance for n in ns], [5414, 2000, 3414, 4414])

    def test_export_line_new_format(self):
        j = json.load(open(os.path.join(self.dir, "track.json")))
        self.assertEqual(j["racing_line"][1], {"id": 1, "x": 1000, "y": 0, "z": 0})
        self.assertNotIn("next", j["racing_line"][0])

    def test_build_line_insert_both_entries(self):
        self.edit(lambda j: j["racing_line"].insert(1, {"x": 500, "y": 0, "z": 0}))
        t = gt.read(trackdir.build(self.orig, self.dir))
        for e in (0, 1):
            ns = t.racing_line(e)
            self.assertEqual([(n.x, n.next) for n in ns], [(0, 1), (500, 2), (1000, 3), (1000, 4), (0, 0)])
            self.assertEqual(ns[0].distance, 4000)

    def test_build_line_old_format_moved(self):
        self.edit(lambda j: j.__setitem__("racing_line", [
            {"x": 0, "y": 0, "z": 0, "next": 1}, {"x": 2000, "y": 0, "z": 0, "next": 2},
            {"x": 1000, "y": 1000, "z": 0, "next": 3}, {"x": 0, "y": 1000, "z": 0, "next": 0}]))
        self.assertEqual(gt.read(trackdir.build(self.orig, self.dir)).racing_line(0)[1].x, 2000)

    def test_build_line_error_is_build_error(self):
        self.edit(lambda j: j["racing_line"].pop(0))
        with self.assertRaises(trackdir.BuildError) as cm:
            trackdir.build(self.orig, self.dir)
        self.assertIn("Ideallinie: Punkt 0", "\n".join(cm.exception.messages))

    def test_build_texture_edit(self):
        j = json.load(open(os.path.join(self.dir, "track.json")))
        tex = j["textures"]["0008_2020"]
        path = os.path.join(self.dir, tex["file"])
        w, h, rows = png.read(path)
        rows[0][0] = (0, 0, 250, 255)                                # red -> blue
        png.write(path, w, h, rows)
        t = gt.read(trackdir.build(self.orig, self.dir))
        v = vram.Vram.from_track(t)
        self.assertEqual(v.read_texture((TPAGE, CLUT), tuple(tex["rect"]))[0][0], (0, 0, 255, 255))
        self.assertEqual(t.container["blocks"][0][0], t.container["blocks"][1][0])

    def test_build_malformed_texture_entries(self):
        """Broken textures entries are build errors naming the texture, never a traceback."""
        cases = [
            lambda t: t["0008_2020"].__setitem__("rect", [0, 129]),
            lambda t: t["0008_2020"].__setitem__("rect", 5),
            lambda t: t["0008_2020"].__setitem__("rect", ["a", "b", "c", "d"]),
            lambda t: t["0008_2020"].__setitem__("rect", [0, 129, 4, 2, 9]),
            lambda t: t["0008_2020"].__setitem__("file", 5),
            lambda t: t.__setitem__("0008_2020", [1]),
            lambda t: t.__setitem__("0000_0000_0000", t.pop("0008_2020")),
            lambda t: t.__setitem__("8_2020", t.pop("0008_2020")),
        ]
        for i, fn in enumerate(cases):
            with self.subTest(case=i):
                trackdir.export(gt.read(self.orig), "RATMAZE1", SHA, self.dir)
                self.edit(lambda j: fn(j["textures"]))
                with self.assertRaises(trackdir.BuildError) as cm:
                    trackdir.build(self.orig, self.dir)
                self.assertIn("Textur", str(cm.exception.messages))

    def test_build_textures_not_a_mapping(self):
        self.edit(lambda j: j.__setitem__("textures", []))
        with self.assertRaises(trackdir.BuildError):
            trackdir.build(self.orig, self.dir)

    def test_build_texture_overlapping_palette_keeps_palette(self):
        def widen(j):
            for lst in j["lists"]:
                for p in lst["polys"]:
                    p["uv"][0] = [0, 128]                    # UV box now covers the CLUT row
        self.edit(widen)
        t = gt.read(trackdir.build(self.orig, self.dir))
        folder = os.path.join(self.tmp.name, "t2")
        trackdir.export(t, "RATMAZE1", SHA, folder)
        tex = json.load(open(os.path.join(folder, "track.json")))["textures"]["0008_2020"]
        self.assertEqual(tex["rect"], [0, 128, 4, 3])
        path = os.path.join(folder, tex["file"])
        png.write(path, 4, 3, [[(0, 0, 250, 255)] * 4] * 3)
        t2 = gt.read(trackdir.build(trackdir_bytes := gt.write(t), folder))
        clut = vram.Vram.from_track(t2).data[(128 * 1024 + 512) * 2:(128 * 1024 + 516) * 2]
        self.assertEqual(struct.unpack("<4H", clut), (0, 0x001F, 0x03E0, 0x7C00))
        self.assertTrue(trackdir_bytes)

    def test_build_uv_only_keeps_texels(self):
        def uv(j):
            j["lists"][0]["polys"][0]["uv"][2] = [3, 130]             # now covers (3,130), PNG untouched
        self.edit(uv)
        before = vram.Vram.from_track(gt.read(self.orig)).data
        after = vram.Vram.from_track(gt.read(trackdir.build(self.orig, self.dir))).data
        self.assertEqual(after, before)

    def test_export_marks_uncovered_transparent(self):
        j = json.load(open(os.path.join(self.dir, "track.json")))
        tex = j["textures"]["0008_2020"]
        _, _, rows = png.read(os.path.join(self.dir, tex["file"]))
        self.assertEqual(tex["rect"], [0, 129, 4, 2])
        self.assertEqual(rows[1][3], (0, 0, 0, 0))                   # (3,130) outside the UV triangle

    def test_texture_shared_texel_conflict(self):
        clut2 = 32 | (131 << 6)
        uv = ((0, 129), (3, 129), (0, 130))
        geo = synth.section((3, 1, 1), {0: [tri(100, 100)], 2: [tri_clut(4200, 100, clut2, uv)]})
        o = bytearray(original())
        old = synth.section((3, 1, 1), {0: [tri(100, 100)], 2: [tri(4200, 100)]})
        o = bytes(o).replace(old, geo)
        folder = os.path.join(self.tmp.name, "c")
        trackdir.export(gt.read(o), "RATMAZE1", SHA, folder)
        tex = json.load(open(os.path.join(folder, "track.json")))["textures"]["0008_2020"]
        path = os.path.join(folder, tex["file"])
        w, h, rows = png.read(path)
        rows[0][0] = (0, 0, 250, 255)
        png.write(path, w, h, rows)
        with self.assertRaises(trackdir.BuildError) as cm:
            trackdir.build(o, folder)
        self.assertIn("20e0", "\n".join(cm.exception.messages))



def floored():
    """Like walled(), with a floor plane over x/y 0..6000 in section 0."""
    foot = [(100, 200, -10), (100, 900, -10), (300, 200, -10), (300, 900, -10)]
    objs = [synth.plane(-50, (0, 0, 6000, 6000)), synth.box((100, 200, -400, 300, 900, -10), {0x40: synth.quad_tree(1)})]
    geo = synth.section((3, 1, 1), {0: [synth.poly4(foot)], 2: [tri(4200, 100)]}, objects=objs)
    return synth.make_gt(geo=geo, nodes=[(0, 0, 0, 0)])


BLOCK = {"polygon": [[1000, 1000], [1600, 1000], [1600, 1400], [1000, 1400]], "visible": False}
VBLOCK = {"polygon": [[350, 200], [900, 200], [900, 900], [350, 900]]}       # next to the wall at x 300


def vwalled():
    """floored() plus a vertical lit wall over the old wall's edge x = 300 (the style)."""
    foot = [(100, 200, -10), (100, 900, -10), (300, 200, -10), (300, 900, -10)]
    side = [(300, 200, -10), (300, 200, -400), (300, 900, -10), (300, 900, -400)]
    objs = [synth.plane(-50, (0, 0, 6000, 6000)), synth.box((100, 200, -400, 300, 900, -10), {0x40: synth.quad_tree(1)})]
    geo = synth.section((3, 1, 1), {0: [synth.poly4(foot), synth.poly4(side)], 2: [tri(4200, 100)]}, objects=objs)
    return synth.make_gt(geo=geo, nodes=[(0, 0, 0, 0)])


class BlocksBuildTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.join(self.tmp.name, "t")
        self.orig = floored()
        trackdir.export(gt.read(self.orig), "RATMAZE1", SHA, self.dir)

    def tearDown(self):
        self.tmp.cleanup()

    def set_blocks(self, b):
        p = os.path.join(self.dir, "track.json")
        j = json.load(open(p))
        j["blocks"] = b
        trackdir.write_json(p, j)

    def test_export_writes_empty_blocks(self):
        self.assertEqual(json.load(open(os.path.join(self.dir, "track.json")))["blocks"], [])

    def test_build_without_blocks_identical(self):
        self.assertEqual(trackdir.build(self.orig, self.dir), self.orig)

    def test_missing_blocks_key_is_empty(self):
        p = os.path.join(self.dir, "track.json")
        j = json.load(open(p))
        del j["blocks"]
        trackdir.write_json(p, j)
        self.assertEqual(trackdir.build(self.orig, self.dir), self.orig)

    def test_build_with_block_adds_box_in_both_entries(self):
        self.set_blocks([BLOCK])
        out = trackdir.build(self.orig, self.dir)
        t = gt.read(out)
        self.assertGreater(len(t.chunk(0, 0).payload), len(gt.read(self.orig).chunk(0, 0).payload))
        for e in range(2):
            p = t.chunk(e, 0).payload
            b = [o for o in objects.read(p) if o.type == 1]
            self.assertEqual(len(b), 2)
            self.assertEqual(b[-1].bbox, (1000, 1000, -50 - 754, 1600, 1400, -50))
            at = objects._poly_at(gt.Geometry(p))
            self.assertEqual(at[b[-1].refs[0]].kind, 4)

    def test_build_twice_identical(self):
        self.set_blocks([BLOCK])
        self.assertEqual(trackdir.build(self.orig, self.dir), trackdir.build(self.orig, self.dir))

    def test_block_error_is_build_error(self):
        self.set_blocks([{"polygon": [[9000, 9000], [9600, 9000], [9600, 9400]]}])
        with self.assertRaises(trackdir.BuildError) as cm:
            trackdir.build(self.orig, self.dir)
        self.assertIn("Hindernis 1", str(cm.exception))

    def test_visible_block_twice_identical_and_walls_kept(self):
        orig = vwalled()
        folder = os.path.join(self.tmp.name, "v")
        trackdir.export(gt.read(orig), "RATMAZE1", SHA, folder)
        p = os.path.join(folder, "track.json")
        j = json.load(open(p))
        j["blocks"] = [VBLOCK]
        trackdir.write_json(p, j)
        a = trackdir.build(orig, folder)
        self.assertEqual(a, trackdir.build(orig, folder))
        before = trackdir.poly_info(gt.read(orig))["walls"]
        after = trackdir.poly_info(gt.read(a))["walls"]
        self.assertEqual(after[:len(before)], before)
        self.assertEqual(len(after) - len(before), 1)                    # one carrier quad, no visible faces

    def test_poly_info_lists_wall_styles(self):
        self.assertEqual(trackdir.poly_info(gt.read(vwalled()))["styles"], ["beleuchtet"])
        self.assertEqual(trackdir.poly_info(gt.read(self.orig))["styles"], [])

    def test_poly_info_color_flag(self):
        self.assertFalse(trackdir.poly_info(gt.read(vwalled()))["color"])
        side = [(300, 200, -10), (300, 200, -400), (300, 900, -10), (300, 900, -400)]
        r = bytearray(b"".join(struct.pack("<hhhH", x, y, z, 0) for x, y, z in side))
        r += struct.pack("<hhhH", 4096, 0, 0, 0) + bytes((9, 9, 9, 0x38)) + bytes((9, 9, 9, 0)) * 2
        geo = synth.section((3, 1, 1), {0: [(20, bytes(r))], 2: [tri(4200, 100)]},
                            objects=[synth.plane(-50, (0, 0, 6000, 6000))])
        self.assertTrue(trackdir.poly_info(gt.read(synth.make_gt(geo=geo, nodes=[(0, 0, 0, 0)])))["color"])

    def test_block_json_one_per_line(self):
        self.set_blocks([BLOCK, BLOCK])
        text = open(os.path.join(self.dir, "track.json")).read()
        self.assertIn('"blocks":[\n', text)

def started():
    """A circuit with a floor plane, a two-point line and chunk 11 (start anchor 9293, 10240)."""
    plane = synth.plane(-4194, rect=(8000, 9000, 4000, 3000))
    geo = synth.section((3, 1, 1), {0: [tri(100, 100)], 2: [tri(4200, 100)]}, objects=[plane])
    nodes = [(9478, 10252, -4194, 1), (11534, 10248, -4194, 0)]
    return synth.make_gt(geo=geo, nodes=nodes, extra_chunks=[synth.start_chunk()])


def around(fork=False):
    """A circuit whose line goes round a level plane of 10000 by 4000."""
    geo = synth.section((3, 1, 1), {0: [synth.poly4([(4000, 2000, 0), (4200, 2000, 0), (4000, 2200, 0), (4200, 2200, 0)])]},
                        objects=[synth.plane(0, rect=(0, 0, 10000, 4000))])
    geo = bytearray(geo)
    struct.pack_into("<hh", geo, 0x94, 10000, 4000)
    out = synth.make_gt(geo=bytes(geo), nodes=[(1000, 1000, 0, 1), (9000, 1000, 0, 2), (9000, 3000, 0, 3), (1000, 3000, 0, 0)])
    if not fork:
        return out
    t = gt.read(out)
    for e in range(len(t.entries)):
        c = t.chunk(e, 9)
        c.payload = c.payload[:10] + struct.pack("<h", 2) + c.payload[12:]
    return gt.write(t)


class AutomaticLineTest(unittest.TestCase):
    """"linie": "auto" of a circuit of the game: the build lays its line round the obstacles."""
    def block(self, x0=4900, y0=900, x1=5100, y1=1200):
        return {"polygon": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], "height": 300, "visible": False, "bodenhoehe": 0}

    def build(self, orig, *entries, **more):
        with tempfile.TemporaryDirectory() as d:
            trackdir.export(gt.read(orig), "RATMAZE1", SHA, d)
            j = trackdir.read_json(d)
            j.update(blocks=list(entries), **more)
            trackdir.write_json(os.path.join(d, "track.json"), j)
            hints = []
            return gt.read(trackdir.build(orig, d, hints)).racing_line(0), hints, j

    def test_it_goes_round(self):
        nodes, _, j = self.build(around(), self.block(), linie="auto")
        self.assertGreater(len(nodes), 4)
        self.assertFalse(any(4900 <= n.x <= 5100 and 900 <= n.y <= 1200 for n in nodes))
        self.assertEqual(len(self.build(around(), self.block())[0]), 4)              # without the field as ever
        got = trackdir.detour(around(), j)
        self.assertEqual((len(got["linie"]), got["teile"], got["fehler"]), (len(nodes), [], []))

    def test_nothing_in_the_way(self):
        self.assertEqual([(n.x, n.y) for n in self.build(around(), linie="auto")[0]],
                         [(n.x, n.y) for n in gt.read(around()).racing_line(0)])

    def test_no_way_is_a_hint_and_the_others_are_still_gone_round(self):
        wall = self.block(6900, 0, 7100, 4000)
        nodes, hints, j = self.build(around(), wall, self.block(), linie="auto")
        self.assertGreater(len(nodes), 4)
        self.assertTrue(any("Hindernis 1" in h and "Ausweichen" in h for h in hints), hints)
        self.assertFalse(any("Hindernis 2 " in h for h in hints), hints)
        self.assertTrue(any("Hindernis 1" in m for m in trackdir.detour(around(), j)["fehler"]))
        # what the build says about the way round, the editor says as well
        def rerouted(orig, j, hints=None, left=None):
            hints.append("Hinweis: Der Umweg")
            return [], [{"x": 0, "y": 0, "z": 0}]
        with mock.patch.object(trackdir.line, "rerouted", rerouted):
            self.assertEqual(trackdir.detour(around(), j)["fehler"], ["Der Umweg"])
        nodes, hints, _ = self.build(around(), wall, linie="auto")
        self.assertEqual(len(nodes), 4)

    def test_a_line_with_a_fork_stays(self):
        nodes, hints, _ = self.build(around(True), self.block(), linie="auto")
        self.assertEqual(len(nodes), 4)
        self.assertTrue(any("gegabelte Fahrlinie" in h for h in hints), hints)

    def test_only_auto(self):
        with self.assertRaises(trackdir.BuildError) as c:
            self.build(around(), linie="immer")
        self.assertIn("linie", c.exception.messages[0])


class ExchangeTest(unittest.TestCase):
    """"tausch": a texture of the circuit shows an own picture everywhere, with colours of its own."""
    NAME = "%04x_%04x" % (TPAGE, CLUT)

    def track(self):
        # two triangles with the same texture, one with another palette
        geo = synth.section((3, 1, 1), {0: [tri(100, 100), tri(200, 100)], 2: [tri_clut(4200, 100, CLUT + 1, ((0, 129), (3, 129), (0, 130)))]})
        return synth.make_gt(geo=geo, nodes=[(0, 0, 0, 1), (1000, 0, 0, 2), (1000, 1000, 0, 3), (0, 1000, 0, 0)],
                             vram=own_tile(), tiles=[0x410])

    def build(self, **more):
        with tempfile.TemporaryDirectory() as d:
            trackdir.export(gt.read(self.track()), "RATMAZE1", SHA, d)
            os.makedirs(os.path.join(d, "textures", "eigene"))
            png.write(os.path.join(d, "textures/eigene/a.png"), 64, 64, [[(x * 4, 200, 0, 255) for x in range(64)]] * 64)
            j = trackdir.read_json(d)
            j.update(images={"a": {"file": "textures/eigene/a.png", "size": [64, 64]}}, **more)
            trackdir.write_json(os.path.join(d, "track.json"), j)
            return trackdir.build(self.track(), d)

    def test_every_face_of_it_shows_the_picture(self):
        before, out = gt.read(self.track()), gt.read(self.build(tausch={self.NAME: "bild:a"}))
        for e in range(2):
            old, new = list(before.geometry(e).polys()), list(out.geometry(e).polys())
            self.assertEqual(len(new), 3)
            for p, q in zip(old[:2], new):
                self.assertNotEqual((p.tpage, p.clut), (q.tpage, q.clut))
                self.assertEqual((p.vertices, p.normal, p.colors), (q.vertices, q.normal, q.colors))
                us, vs = zip(*q.uv)
                self.assertEqual((max(us) - min(us), max(vs) - min(vs)), (63, 63))          # corner to corner
                self.assertEqual([u == min(us) for u, _ in q.uv], [u == 0 for u, _ in p.uv])
            self.assertEqual(old[2].raw, new[2].raw)
        self.assertGreater(len(out.container["tiles"]), len(before.container["tiles"]))

    def test_nothing_exchanged_nothing_changed(self):
        self.assertEqual(self.build(tausch={}), self.track())
        self.assertEqual(self.build(), self.track())

    def test_what_is_built_with_the_texture_keeps_it(self):
        deco = [{"name": "d", "faces": [{"v": [[300, 100, 0], [600, 100, 0], [600, 400, 0], [300, 400, 0]], "style": self.NAME}]}]
        keys = [(p.tpage, p.clut) for p in gt.read(self.build(tausch={self.NAME: "bild:a"}, decor=deco)).geometry(0).polys()]
        self.assertEqual(keys.count((TPAGE, CLUT)), len(keys) - 3)
        self.assertGreater(keys.count((TPAGE, CLUT)), 0)

    def test_what_does_not_go(self):
        for tausch, text in (({"0001_0001": "bild:a"}, "Textur 0001_0001 gibt es auf dieser Strecke nicht."),
                             ({self.NAME: "bild:b"}, "Bild b"), ({self.NAME: "farbe:ff0000"}, "tausch"), ([], "tausch"), ({"x": 5}, "tausch")):
            with self.assertRaises(trackdir.BuildError) as c:
                self.build(tausch=tausch)
            self.assertIn(text, c.exception.messages[0])

    def test_exchangeable(self):
        got = trackdir.exchangeable(gt.read(self.track()))
        self.assertEqual({k: v[2] for k, v in got.items()}, {self.NAME: 2, "%04x_%04x" % (TPAGE, CLUT + 1): 1})
        self.assertEqual(next(iter(got)), self.NAME)                     # the largest area first
        shining = gt.read(self.track())
        geo = shining.geometry(0)
        p = next(iter(geo.polys()))
        p.raw[8 * p.nv + 8 + 3] |= 2
        shining.set_geometry(0, geo)
        self.assertNotIn(self.NAME, trackdir.exchangeable(shining))


class GroundPayloadTest(unittest.TestCase):
    """The heights of the original ground as the build will have them, for Blender."""
    def setUp(self):
        self.track = gt.read(walled())
        with tempfile.TemporaryDirectory() as d:
            trackdir.export(self.track, "RATMAZE1", SHA, os.path.join(d, "t"))
            self.j = trackdir.read_json(os.path.join(d, "t"))

    def heights(self):
        before = self.track.chunk(0, 0).payload
        out = trackdir.ground_payload(self.track, self.j)
        self.assertEqual(self.track.chunk(0, 0).payload, before)
        return [f["z"] for f in trackdir.objects.floors(out)], gt.Geometry(out).polys()[0].vertices[0][2]

    def test_unchanged(self):
        self.assertEqual(trackdir.ground_payload(self.track, self.j), self.track.chunk(0, 0).payload)

    def test_floor_lowered_with_its_walls(self):
        self.j["floors"][0]["z"] = 250
        for v in self.j["lists"][0]["polys"][0]["v"]:
            v[2] += 300
        self.assertEqual(self.heights(), ([250], 290))

    def test_floor_the_build_refuses(self):
        self.j["floors"][0]["z"] = 250                  # its wall stayed behind: still the height asked for
        self.assertEqual(self.heights(), ([250], -10))
        self.j["lists"].pop()
        self.assertEqual(self.heights(), ([250], -10))


class StartBuildTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.join(self.tmp.name, "t")
        self.orig = started()
        trackdir.export(gt.read(self.orig), "RATMAZE1", SHA, self.dir)

    def tearDown(self):
        self.tmp.cleanup()

    def edit(self, fn):
        p = os.path.join(self.dir, "track.json")
        j = json.load(open(p))
        fn(j)
        trackdir.write_json(p, j)

    def test_export_writes_start(self):
        j = json.load(open(os.path.join(self.dir, "track.json")))
        self.assertEqual(j["start"], {"x": 9293, "y": 10240, "z": -4194, "angle": 0.0})

    def test_export_without_chunk11_has_no_start(self):
        d = os.path.join(self.tmp.name, "u")
        trackdir.export(gt.read(original()), "A", SHA, d)
        self.assertNotIn("start", json.load(open(os.path.join(d, "track.json"))))

    def test_build_unchanged(self):
        self.assertEqual(trackdir.build(self.orig, self.dir), self.orig)

    def test_build_without_start_unchanged(self):
        self.edit(lambda j: j.pop("start"))
        self.assertEqual(trackdir.build(self.orig, self.dir), self.orig)

    def test_build_start_moved(self):
        self.edit(lambda j: j["start"].update(x=9800, angle=90))
        t = gt.read(trackdir.build(self.orig, self.dir))
        for e in (0, 1):
            self.assertEqual(struct.unpack_from("<6h", t.chunk(e, 11).payload, 0), (9800, 10240, -4194, 0, 4096, 0))

    def test_build_start_in_block_fails(self):
        x, y = start.slots({"x": 9293, "y": 10240, "z": -4194, "angle": 0})[0]
        self.edit(lambda j: j["blocks"].append(
            {"polygon": [[x - 60, y - 60], [x + 60, y - 60], [x + 60, y + 60], [x - 60, y + 60]], "visible": False}))
        with self.assertRaises(trackdir.BuildError) as c:
            trackdir.build(self.orig, self.dir)
        self.assertIn("Startplatz", " ".join(c.exception.messages))

    def test_build_start_invalid(self):
        for bad in (5, {"x": 1}, {"x": True, "y": 0, "z": 0, "angle": 0}):
            self.edit(lambda j: j.update(start=bad))
            with self.assertRaises(trackdir.BuildError) as c:
                trackdir.build(self.orig, self.dir)
            self.assertTrue(c.exception.messages[0].startswith("Startplatz: "), c.exception.messages)

    def test_build_start_without_chunk11(self):
        d = os.path.join(self.tmp.name, "u")
        orig = original()
        trackdir.export(gt.read(orig), "A", SHA, d)
        p = os.path.join(d, "track.json")
        j = json.load(open(p))
        j["start"] = {"x": 0, "y": 0, "z": 0, "angle": 0}
        trackdir.write_json(p, j)
        with self.assertRaises(trackdir.BuildError) as c:
            trackdir.build(orig, d)
        self.assertIn("Startplatz", " ".join(c.exception.messages))


class DecorBuildTest(unittest.TestCase):
    TEX = "%04x_%04x" % (TPAGE, CLUT)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.join(self.tmp.name, "t")
        self.orig = original()
        trackdir.export(gt.read(self.orig), "T", SHA, self.dir)

    def tearDown(self):
        self.tmp.cleanup()

    def edit(self, fn):
        p = os.path.join(self.dir, "track.json")
        j = json.load(open(p))
        fn(j)
        trackdir.write_json(p, j)

    def board(self):
        return [{"name": "brett", "faces": [{"v": [[300, 300, 0], [700, 300, 0], [700, 700, 0], [300, 700, 0]],
                                             "style": self.TEX}]}]

    def test_export_writes_empty_decor(self):
        self.assertEqual(json.load(open(os.path.join(self.dir, "track.json")))["decor"], [])

    def test_build_without_decor_identical(self):
        self.assertEqual(trackdir.build(self.orig, self.dir), self.orig)
        self.edit(lambda j: j.pop("decor"))
        self.assertEqual(trackdir.build(self.orig, self.dir), self.orig)

    def test_build_decor_in_both_entries(self):
        self.edit(lambda j: j.update(decor=self.board()))
        t = gt.read(trackdir.build(self.orig, self.dir))
        n0 = len(gt.read(self.orig).geometry(0).polys())
        for e in (0, 1):
            self.assertEqual(len(t.geometry(e).polys()), n0 + 4)     # triangle template: 2 x 2 windings

    def test_build_decor_twice_identical(self):
        self.edit(lambda j: j.update(decor=self.board()))
        self.assertEqual(trackdir.build(self.orig, self.dir), trackdir.build(self.orig, self.dir))

    def test_build_decor_invalid(self):
        good = [[0, 0, 0], [100, 0, 0], [100, 100, 0]]
        for bad in (5, [5], [{"faces": 5}], [{"faces": [{"v": good[:2]}]}],
                    [{"faces": [{"v": good + [[0, 100, 0], [0, 50, 0]]}]}],
                    [{"faces": [{"v": [[True, 0, 0]] + good[1:]}]}],
                    [{"faces": [{"v": good, "style": 3}]}],
                    [{"faces": [{"v": good, "style": self.TEX, "uv": [[0, 0]]}]}]):
            self.edit(lambda j: j.update(decor=bad))
            with self.assertRaises(trackdir.BuildError) as c:
                trackdir.build(self.orig, self.dir)
            self.assertTrue(any(m.startswith("Deko") or m.startswith("decor") for m in c.exception.messages),
                            (bad, c.exception.messages))


def drivable():
    """original() with invisible templates (kinds 0 and 4), a floor plane at z 0, a second grid, three materials and one pattern."""
    cells = {0: [tri(100, 100)], 1: [synth.poly0([(2100, 100, 0), (2200, 100, 0), (2100, 200, 0)])],
             2: [tri(4200, 100)],
             3: [synth.poly4([(100, 2100, 0), (300, 2100, 0), (100, 2300, 0), (300, 2300, 0)])]}
    geo = bytearray(synth.section((3, 2, 1), cells, objects=[synth.plane(0, (0, 0, 6000, 4000))], grid2=bytes(48)))
    struct.pack_into("<4H", geo, 0xB0, 2048, 2048, 3, 2)      # second grid: 3 x 2 cells of 2048
    for k in range(8):                                        # section corners: 0-3 upper, 4-7 lower
        struct.pack_into("<hhh", geo, 0x5C + 8 * k, 6144 * (k & 1), 2048 * (k & 2), -1000 if k < 4 else 0)
    nodes = [(0, 0, 0, 1), (1000, 0, 0, 2), (1000, 1000, 0, 3), (0, 1000, 0, 0)]
    return synth.make_gt(geo=bytes(geo), nodes=nodes, vram=own_tile(), tiles=[0x410],
                         extra_chunks=[synth.chunk(14, 3, bytes(48)), synth.chunk(20, 1, bytes(64))])


class DriveBuildTest(unittest.TestCase):
    # seen from above both turn clockwise in the game's x/y, as Blender exports them
    PLATEAU = {"name": "plateau", "faces": [{"v": [[1000, 1000, -60], [1000, 1500, -60], [1500, 1500, -60],
                                                   [1500, 1000, -60]], "style": "bild:a"}]}
    RAMP = {"name": "rampe", "faces": [{"v": [[500, 1000, 0], [500, 1500, 0], [1000, 1500, -60],
                                              [1000, 1000, -60]], "style": "bild:a"}],
            "spezial": "schanze", "material": 2}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.join(self.tmp.name, "t")
        self.orig = drivable()
        trackdir.export(gt.read(self.orig), "RATMAZE1", SHA, self.dir)
        os.makedirs(os.path.join(self.dir, "textures", "eigene"))
        png.write(os.path.join(self.dir, "textures", "eigene", "a.png"), 64, 64, [[(255, 0, 0, 255)] * 64] * 64)

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, *entries, **kw):
        """Built track with these "befahrbar" entries (or befahrbar=... as it is)."""
        p = os.path.join(self.dir, "track.json")
        j = json.load(open(p))
        j["images"] = {"a": {"file": "textures/eigene/a.png", "size": [64, 64]}}
        j["befahrbar"] = list(entries)
        j.update(kw)
        trackdir.write_json(p, j)
        return gt.read(trackdir.build(self.orig, self.dir))

    def errors(self, *entries, **kw):
        with self.assertRaises(trackdir.BuildError) as c:
            self.build(*entries, **kw)
        return c.exception.messages

    def drawn(self, t, e=0):
        """Drawn polygons beyond the original's (the carriers are kinds 0 and 4)."""
        def count(x):
            return sum(p.kind not in (0, 4) for p in x.geometry(e).polys())
        return count(t) - count(gt.read(self.orig))

    def floors(self, t, e):
        p = t.chunk(e, 0).payload
        at = objects._poly_at(gt.Geometry(p))
        return [(o.bbox, at[o.refs[0]].surface_flags) for o in objects.read(p) if o.type == 1]

    def tiles(self, t):
        return len(vram._entry_tiles(t.container)[0])

    def test_build_without_befahrbar_identical(self):
        self.assertEqual(trackdir.build(self.orig, self.dir), self.orig)
        for none in ([], None):
            self.assertEqual(gt.write(self.build(befahrbar=none)), self.orig)

    def test_build_befahrbar(self):
        t = self.build(self.PLATEAU, self.RAMP)
        for e in range(2):
            self.assertEqual(self.floors(t, e), [((1000, 1000, -60, 1500, 1500, 0), 0xC000),
                                                 ((500, 1000, -60, 1000, 1500, 0), 0xC000 | 2 << 6 | 45)])
            self.assertEqual(self.drawn(t, e), 8)                # triangle template: 2 faces x 2 x 2 windings
        self.assertGreater(self.tiles(t), self.tiles(gt.read(self.orig)))
        self.assertEqual(gt.write(t), gt.write(self.build(self.PLATEAU, self.RAMP)))

    def test_build_befahrbar_invisible(self):
        t = self.build(dict(self.PLATEAU, visible=False), dict(self.RAMP, visible=False))
        self.assertEqual([len(self.floors(t, e)) for e in range(2)], [2, 2])
        self.assertEqual((self.drawn(t), self.tiles(t)), (0, self.tiles(gt.read(self.orig))))

    def test_build_befahrbar_draws_all_faces(self):
        side = {"v": [[1000, 1000, 0], [1000, 1000, -60], [1500, 1000, -60], [1500, 1000, 0]], "style": "bild:a"}
        t = self.build(dict(self.PLATEAU, faces=self.PLATEAU["faces"] + [side]))
        self.assertEqual((len(self.floors(t, 0)), self.drawn(t)), (1, 8))

    def test_build_befahrbar_drawn_like_decor(self):
        face = [{"name": "x", "faces": self.PLATEAU["faces"]}]
        a = self.build(dict(self.PLATEAU, visible=False), decor=face)
        self.assertEqual(gt.write(a), gt.write(self.build(self.PLATEAU, decor=[])))

    def test_build_befahrbar_concave_drawn_as_driven(self):
        v = [[1000, 1900, -60], [1300, 1300, -60], [1900, 1000, -60], [1000, 1000, -60]]     # reflex corner b
        t = self.build({"name": "winkel", "faces": [{"v": v, "style": "bild:a"}]})
        for e in range(2):
            new = {frozenset(p.vertices) for p in t.geometry(e).polys() if p.kind not in (0, 4)}
            new -= {frozenset(p.vertices) for p in gt.read(self.orig).geometry(e).polys()}
            a, b, c, d = (tuple(p) for p in v)
            self.assertEqual(new, {frozenset((a, b, d)), frozenset((b, c, d))})

    def test_build_befahrbar_messages(self):
        f = self.PLATEAU["faces"][0]
        bad = dict(self.PLATEAU, faces=[f, dict(f, style="nix")])
        bad["faces"][1]["v"] = [[x + 500, y, z] for x, y, z in f["v"]]
        deco = {"name": "d", "faces": [dict(f, style="nix")]}
        got = self.errors(self.RAMP, bad, decor=[deco])
        self.assertEqual([m.split(": ")[0] for m in got], ["Deko d, Fläche 1", "Befahrbar plateau, Fläche 2"])
        self.assertTrue(all("Stil nix gibt es auf dieser Strecke nicht" in m for m in got), got)
        nameless = {"faces": [dict(f, style="nix")]}
        self.assertTrue(self.errors(self.RAMP, nameless, decor=[])[0].startswith("Befahrbar 2, Fläche 1: "))
        self.assertEqual(self.errors(dict(self.PLATEAU, material=3)),
                         ["Befahrbar plateau: material 3 gibt es nicht (Strecke hat 0 bis 2)."])
        self.assertEqual(self.errors(self.PLATEAU, decor=5), ["decor muss eine Liste sein."])

    def test_build_befahrbar_malformed(self):
        v = self.PLATEAU["faces"][0]["v"]
        self.assertEqual(self.errors(befahrbar={"a": 1}), ["befahrbar muss eine Liste sein."])
        for bad in (5, 0, "x", {}, False, [5], [None], [{}], [{"faces": 5}], [{"faces": []}], [{"faces": [5]}],
                    [{"faces": [{"v": 5}]}], [{"name": 7, "faces": [{"v": v[:2]}]}],
                    [{"faces": [{"v": v, "style": 3}]}], [{"faces": [{"v": v, "style": ["bild:a"]}]}],
                    [{"faces": [{"v": v, "uv": 3, "style": "bild:a"}]}], [{"faces": [{"v": v}], "visible": "ja"}],
                    [{"faces": [{"v": v}], "visible": None}], [{"faces": [{"v": v}], "spezial": []}],
                    [{"faces": [{"v": v}], "material": "1"}], [{"faces": [{"v": v}], "section": 1.5}]):
            got = self.errors(befahrbar=bad)
            self.assertTrue(got and all(m.startswith(("Befahrbar", "befahrbar")) for m in got), (bad, got))
            drive.drawn(bad)                                     # no traceback on its own either

    def test_entries_not_changed(self):
        es = [dict(self.PLATEAU), dict(self.RAMP)]
        keep = json.dumps(es)
        self.assertEqual([(w, d is e) for (w, d), e in zip(drive.drawn(es), es)],
                         [("Befahrbar plateau", True), ("Befahrbar rampe", True)])
        self.assertEqual(json.dumps(es), keep)


def crossing(*sections):
    """drivable() with a line that goes out along y 1000 (nodes 0-1-2) and back along y 3000 (3-4-5); the cells
    of the second grid name it, all with bit 5. sections: the nodes they name, for as many sections one over
    the other."""
    geo = b""
    for cells in sections or [(1, 1, 2, 5, 4, 4)]:
        sec = bytearray(gt.read(drivable()).chunk(0, 0).payload)
        at = struct.unpack_from("<I", sec, 0xB8)[0]
        for k, node in enumerate(cells):
            sec[at + 8 * k], sec[at + 8 * k + 2] = 0x20, node
        geo += sec
    points = [(0, 1000), (3000, 1000), (6000, 1000), (6000, 3000), (3000, 3000), (0, 3000)]
    return synth.make_gt(geo=geo, nodes=[(x, y, 0, (i + 1) % 6) for i, (x, y) in enumerate(points)],
                         vram=own_tile(), tiles=[0x410],
                         extra_chunks=[synth.chunk(14, 3, bytes(48)), synth.chunk(20, 1, bytes(64))])


def three_roads():
    """drivable() with a line that goes out along y 600 (nodes 0-1-2), back along y 3400 (3-4-5) and out again
    between them, along y 2000 (6-7). The cells of the second grid, 1024 long in y, name it with bit 5."""
    pay = bytearray(gt.read(drivable()).chunk(0, 0).payload)
    at = struct.unpack_from("<I", pay, 0xB8)[0]
    pay = pay[:at] + b"".join(bytes([0x20, 0, node, 0, 0, 0, 0, 0]) for node in
                              (1, 1, 2, 7, 7, 7, 7, 7, 7, 5, 4, 3)) + pay[at + 48:]
    struct.pack_into("<4H", pay, 0xB0, 2048, 1024, 3, 4)
    struct.pack_into("<I", pay, 0, len(pay) if struct.unpack_from("<I", pay, 0)[0] else 0)
    points = [(0, 600), (2500, 600), (5500, 600), (5500, 3400), (2500, 3400), (0, 3400), (0, 2000), (4500, 2000)]
    return synth.make_gt(geo=bytes(pay), nodes=[(x, y, 0, (i + 1) % 8) for i, (x, y) in enumerate(points)],
                         vram=own_tile(), tiles=[0x410],
                         extra_chunks=[synth.chunk(14, 3, bytes(48)), synth.chunk(20, 1, bytes(64))])


def renamed(points, cells):
    """three_roads() with another line of 8 nodes at the points and its 3 x 4 cells naming the nodes cells."""
    t = gt.read(three_roads())
    nodes = t.racing_line(0)
    for n, at in zip(nodes, points):
        n.x, n.y = at
    t.set_racing_line(nodes)
    for e in range(2):
        pay = bytearray(t.chunk(e, 0).payload)
        at = struct.unpack_from("<I", pay, 0xB8)[0]
        for k, node in enumerate(cells):
            pay[at + 8 * k + 2] = node
        t.chunk(e, 0).payload = bytes(pay)
    return gt.write(t)


class BridgeBuildTest(unittest.TestCase):
    """Folder to .GT with entries that are open below."""
    KILLED = ("Befahrbar %s: Das Spiel wertet die Fahrt über diese Brücke als Abkürzung und die Figur scheidet aus; "
              "meist führt sie über einen anderen Teil der Strecke. Brücke verschieben oder Rampen feiner teilen.")
    STRAYS = ("Befahrbar %s: Die Figur scheidet auf dieser Brücke trotz eigenem Abschnitt aus. Meist hat die Fahrlinie "
              "dort zu viele Punkte: weiter auseinander setzen oder einige löschen; bei einem Umweg die Füße näher "
              "zusammen. Sonst stoßen an einem Fuß zwei Straßen aneinander: Fuß verschieben oder schmaler bauen.")
    SHORTCUT = ("Befahrbar %s: Diese Brücke ist eine Abkürzung: Ihre Auffahrten bei (%d, %d) und (%d, %d) verbinden Punkt "
                "%d und Punkt %d der Fahrlinie und lassen das Stück dazwischen aus. Fahrlinie über die Brücke legen oder "
                "die Brücke auf die eigene Straße zurückführen. Streift die Brücke dort nur eine erhöhte Fläche, höher "
                "oder daneben bauen.")
    SAME_POINT = ("Befahrbar %s: Diese Brücke ist eine Abkürzung: Ihre Auffahrten bei (%d, %d) und (%d, %d) gehören beide "
                  "zu Punkt %d der Fahrlinie, aber über die Brücke ist der Weg viel kürzer als auf der Linie. Fahrlinie "
                  "über die Brücke legen oder die Brücke verschieben. Streift die Brücke dort nur eine erhöhte Fläche, "
                  "höher oder daneben bauen.")
    ONE_FOOT = " Beide Stellen liegen am selben Fuß: Fuß verschieben oder schmaler bauen."
    BY_HAND = "Befahrbar %s: Diese Brücke braucht einen eigenen Streckenabschnitt; dafür section weglassen."
    CROSSING = ("Befahrbar %s: Die Brücke kreuzt einen anderen Teil der Strecke und bekommt einen eigenen Abschnitt. "
                "Wer von ihr auf die fremde Straße fällt, scheidet aus.")
    NOT_HELD = ("Befahrbar %s: keine Sektion trägt die ganze Fläche (die Figur hätte keinen Halt); Fläche teilen oder "
                "verschieben.")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.export(crossing())
        self.line = trackdir.read_json(self.dir)["racing_line"]

    def tearDown(self):
        self.tmp.cleanup()

    def export(self, orig):
        self.orig, self.dir = orig, tempfile.mkdtemp(dir=self.tmp.name)
        trackdir.export(gt.read(orig), "RATMAZE1", SHA, self.dir)

    def build(self, entries, hints=None, **kw):
        j = trackdir.read_json(self.dir)
        j.update(befahrbar=entries, **kw)
        trackdir.write_json(os.path.join(self.dir, "track.json"), j)
        try:
            return gt.read(trackdir.build(self.orig, self.dir, hints))
        except trackdir.BuildError as e:
            return e.messages

    @staticmethod
    def face(x0, y0, x1, y1, *z):
        return {"v": [[x, y, h] for (x, y), h in zip(((x0, y0), (x0, y1), (x1, y1), (x1, y0)), z)]}

    def along(self, **kw):
        """Ramp, plate and ramp along the first road."""
        faces = [self.face(500, 700, 1500, 1200, 0, 0, -400, -400), self.face(1500, 700, 3000, 1200, *[-400] * 4),
                 self.face(3000, 700, 4000, 1200, -400, -400, 0, 0)]
        return [dict({"name": "längs", "visible": False, "offen": True, "faces": faces}, **kw)]

    def across(self, **kw):
        """Ramp from the first road and plate over the second one."""
        return [{"name": "rampe", "visible": False, "faces": [self.face(2200, 700, 2800, 1700, 0, -400, -400, 0)]},
                dict({"name": "quer", "visible": False, "offen": True,
                      "faces": [self.face(2200, 1700, 2800, 2600, *[-400] * 4),
                                self.face(2200, 2600, 2800, 3500, *[-400] * 4)]}, **kw)]

    def slabs(self, t):
        return [[0x40 in o.trees for o in objects.read(t.chunk(e, 0).payload) if o.type == 1] for e in range(2)]

    def test_along_the_line(self):
        t = self.build(self.along())
        self.assertEqual(self.slabs(t), [[False, True, False]] * 2)
        self.assertEqual(gt.write(t), gt.write(self.build(self.along())))

    # ---- a section of their own ----

    def own(self, t):
        """For both entries: how many sections more the track has than the original, by the chunk's count."""
        old = gt.read(self.orig)
        for e in range(2):
            self.assertEqual(t.chunk(e, 0).count - old.chunk(e, 0).count,
                             len(self.secs(t, e)) - len(self.secs(old, e)))
        return [t.chunk(e, 0).count - old.chunk(e, 0).count for e in range(2)]

    @staticmethod
    def secs(t, e=0):
        return spatial.sections(t.chunk(e, 0).payload)

    def held_by(self, t, entries, e=0):
        """The section of every face of the entries, from the built objects."""
        at = {o.bbox[:2] + o.bbox[3:5]: o.section for o in objects.read(t.chunk(e, 0).payload) if o.type == 1}
        return [at[tuple(f(v[k] for v in face.ring) for f in (min, max) for k in (0, 1))]
                for face in drive.faces(entries)]

    def killed(self, t, entries):
        """bridge.verdict of both entries of the built track: its grids and line, the ground of the original."""
        out = set()
        for e in range(2):
            track = sections._Track(t.chunk(e, 0).payload, t.chunk(e, 20).payload, t.racing_line(e))
            track.ground = ground.Ground(gt.read(self.orig).chunk(e, 0).payload)
            out |= bridge.verdict(track, drive.faces(entries), self.held_by(t, entries, e))[0]
        return out

    def crosses(self, entries, own=1, **kw):
        """Builds the entries, checks the number of new sections and that nobody is eliminated; the track."""
        hints = []
        t = self.build(entries, hints, **kw)
        self.assertIsInstance(t, gt.Track, t)
        self.assertEqual(self.own(t), [own] * 2)
        self.assertEqual(self.killed(t, entries), set())
        self.assertEqual(len(set(hints)), len(hints))
        self.said = [h for h in hints if "eigenen Abschnitt" in h]
        return t

    def lane(self, x0, x1, *profile):
        """Faces from x0 to x1 along y through the profile [(y, z)]."""
        return [self.face(x0, a, x1, b, za, zb, zb, za) for (a, za), (b, zb) in zip(profile, profile[1:])]

    def bridge(self, faces, name="quer", **kw):
        return dict({"name": name, "visible": False, "offen": True, "faces": faces}, **kw)

    def left(self, entries, dx=-2100):
        return [dict(e, name=e["name"] + " 2", faces=[{"v": [[x + dx, y, z] for x, y, z in f["v"]]}
                                                      for f in e["faces"]]) for e in entries]

    def test_dead_end_over_another_road(self):
        # one way up only: no shortcut. The solid ramp keeps the section of its road
        t = self.crosses(self.across())
        self.assertEqual(self.held_by(t, self.across()), [0, 1, 1])
        self.assertEqual(self.said, [self.CROSSING % "quer"])
        self.assertEqual(gt.write(t), gt.write(self.build(self.across())))
        second = dict(self.across()[1], name="weiter", faces=[self.face(2200, 3500, 2800, 3900, *[-400] * 4)])
        self.crosses(self.across() + [second])
        self.assertEqual(self.said, [self.CROSSING % "quer", self.CROSSING % "weiter"])

    def test_crossing_with_section(self):
        self.assertEqual(self.build(self.across(section=0)), [self.BY_HAND % "quer"])
        # one entry by hand, the other not
        ramp, plate = self.across()
        near, far = (dict(plate, name=n, faces=[f]) for n, f in zip(("nah", "fern"), plate["faces"]))
        self.assertEqual(self.build([ramp, dict(near, section=0), far]), [self.BY_HAND % "nah"])
        end = dict(plate, name="ende", section=0, faces=[self.face(2200, 3500, 2800, 3900, *[-400] * 4)])
        self.assertEqual(self.build([ramp, plate, end]), [self.BY_HAND % "quer"])

    def test_detour(self):
        es = [self.bridge(self.lane(300, 900, (400, 0), (1400, -400), (2500, -400), (3400, -400)) +
                          self.lane(1400, 2000, (400, 0), (1400, -400), (2500, -400), (3400, -400)) +
                          [self.face(300, 3400, 2000, 3900, *[-400] * 4)])]
        t = self.crosses(es)
        self.assertEqual(self.held_by(t, es), [1] * 7)

    def test_connection_refused(self):
        es = [self.bridge(self.lane(2200, 2800, (300, 0), (1300, -400), (2700, -400), (3700, 0)))]
        hints = []
        self.assertEqual(self.build(es, hints), [self.SHORTCUT % ("quer", 2500, 300, 2500, 3700, 2, 5)])
        self.assertEqual(hints, [])

    def test_connection_with_the_line(self):
        # the road between stays on the line; without its own section the figure is eliminated over it
        self.export(three_roads())
        line = trackdir.read_json(self.dir)["racing_line"]
        es = [self.bridge(self.lane(2200, 2800, (300, 0), (1100, -400), (2900, -400), (3700, 0)))]
        self.assertEqual(self.build(es), [self.SHORTCUT % ("quer", 2500, 300, 2500, 3700, 2, 5)])
        over = [{"x": 2500, "y": y, "z": -400} for y in (1100, 2900)]
        t = self.crosses(es, racing_line=line[:2] + over + line[4:])
        self.assertEqual(self.said, [self.CROSSING % "quer"])
        for e in range(2):
            s, pay = self.secs(t, e)[-1], t.chunk(e, 0).payload
            nx, ny, at = struct.unpack_from("<2HI", pay, s.offset + 0xB4)
            named = [pay[s.offset + at + 8 * k + 2] for k in range(nx * ny)]
            self.assertLessEqual({2, 3}, set(named))
            self.assertLessEqual(max(named), 7)                             # none is left without a node

    def test_solid_ramp(self):
        # a solid face beside the plate stands on the other road's cells
        ramp, plate = self.across()
        beside = {"name": "seite", "visible": False, "faces": [self.face(1200, 2600, 2200, 3500, *[-400] * 4)]}
        self.assertEqual(self.build([ramp, plate, beside]), [
            "Befahrbar quer: Auf Befahrbar seite scheidet die Figur aus; für eine Kreuzung müssen auch die Rampen "
            "unten offen sein."])

    def test_two_crossings(self):
        es = self.across() + self.left(self.across())
        t = self.crosses(es, own=2)
        self.assertEqual(self.held_by(t, es), [0, 1, 1, 0, 2, 2])
        self.assertEqual(self.said, [self.CROSSING % "quer", self.CROSSING % "quer 2"])

    # ---- one bridge over another ----

    ROOM = "Befahrbar %s: Über %s sind nur %d Einheiten Platz, nötig sind 246; höher legen oder dicke verringern."

    def bodies(self, t, e=0):
        """{(lowest x, lowest y): (highest z, lowest z, whether open below)} of the floors built."""
        return {o.bbox[:2]: (o.bbox[2], o.bbox[5], 0x40 in o.trees)
                for o in objects.read(t.chunk(e, 0).payload) if o.type == 1}

    def test_bridge_over_bridge(self):
        over = self.bridge(self.lane(2000, 2600, (100, 0), (700, -746), (1200, -746), (1900, 0)), "oben")
        es = self.along() + [over]
        t = self.crosses(es, own=0)
        for e in range(2):
            got = self.bodies(t, e)
            self.assertEqual(len(got), 6)
            self.assertEqual((got[1500, 700], got[2000, 700]), ((-400, -300, True), (-746, -646, True)))
        self.assertEqual(gt.write(t), gt.write(self.build(es)))
        self.crosses(es[::-1], own=0)
        low = self.bridge(self.lane(2000, 2600, (100, 0), (700, -745), (1200, -745), (1900, 0)), "oben")
        for entries in (self.along() + [low], [low] + self.along()):
            self.assertEqual(self.build(entries), [self.ROOM % ("oben", "längs", 245)])

    def test_bridge_over_bridge_and_another_road(self):
        # the upper one gets a section of its own, the lower one stays in that of its road
        ramp = {"name": "rampe", "visible": False, "faces": self.lane(2200, 2800, (100, 0), (700, -800))}
        over = self.bridge(self.lane(2200, 2800, (700, -800), (1200, -800), (2600, -800), (3500, -800)))
        es = self.along() + [ramp, over]
        t = self.crosses(es)
        self.assertEqual(self.held_by(t, es), [0, 0, 0, 0, 1, 1, 1])
        self.assertEqual(self.bodies(t)[2200, 700], (-800, -700, True))
        self.crosses(es[::-1])

    def test_both_bridges_with_a_section(self):
        # both leave their roads for the other one, one over the other
        low = self.bridge(self.lane(2200, 2800, (700, 0), (1700, -400), (2600, -400), (3500, -400)), "unten")
        ramp = self.bridge([self.face(700, 2600, 1700, 3100, 0, 0, -900, -900)], "auf")
        high = self.bridge([self.face(1700, 2600, 3200, 3100, *[-900] * 4)], "oben")
        far = self.bridge([self.face(1700, 1400, 2150, 2600, *[-900] * 4)], "weiter")
        es = [low, ramp, high, far]
        t = self.crosses(es, own=2)
        self.assertEqual([self.held_by(t, es)[k] for k in (0, 1, 2)], [1] * 3)
        self.assertEqual(self.held_by(t, es)[3:], [2] * 3)

    def test_overlap_is_not_forgotten(self):
        # no section holds the bridge: the first run ends before the overlap can be judged
        over = self.bridge(self.lane(2200, 2800, *self.BEYOND))
        rounds, real = [], trackdir._build

        def build(*args):
            rounds.append(len(args[2]))
            return real(*args)
        for z, want in ((-54, None), (-55, [self.ROOM % ("quer", "klotz", 245)])):
            under = {"name": "klotz", "visible": False, "faces": [self.face(2300, 3750, 2700, 4000, *[z] * 4)]}
            for es in ([over, under], [under, over]):
                rounds.clear()
                with mock.patch.object(trackdir, "_build", build):
                    got = self.build(es)
                self.assertEqual(rounds, [0, 1])
                if want:
                    self.assertEqual(got, want)
                else:
                    self.assertIsInstance(got, gt.Track, got)

    # up from the second road and out over the end of the grid
    BEYOND = [(2700, 0), (3700, -400), (4300, -400)]

    def test_one_after_the_other(self):
        # the second bridge is held by no section, so the first run ends before anybody drives over the first
        es = self.across() + [self.bridge(self.lane(4600, 5200, *self.BEYOND), "rand")]
        rounds, real = [], trackdir._build

        def build(*args):
            rounds.append(len(args[2]))
            return real(*args)
        with mock.patch.object(trackdir, "_build", build):
            t = self.crosses(es, own=2)
        self.assertEqual(rounds, [0, 1, 2])
        self.assertEqual(self.held_by(t, es), [0, 1, 1, 2, 2])              # in the order of track.json

    def test_not_held(self):
        es = [self.bridge(self.lane(2200, 2800, *self.BEYOND))]
        self.crosses(es)
        self.assertEqual(self.said, [self.CROSSING % "quer"])
        self.assertEqual(self.build([dict(es[0], faces=es[0]["faces"][1:])]), [self.NOT_HELD % "quer"])
        self.assertEqual(self.build([dict(es[0], section=0)]), [
            "Befahrbar quer: Sektion 0 hat hier kein Bodenraster (die Figur hätte keinen Halt); andere section angeben "
            "oder Fläche verschieben."])
        self.assertEqual(self.build([dict(es[0], offen=False)]), [self.NOT_HELD % "quer"])
        out = es[0]["faces"] + [self.face(2200, 9000, 2800, 9500, *[-400] * 4)]
        self.assertEqual(self.build([dict(es[0], faces=out)]), ["Befahrbar quer: liegt außerhalb der Strecke."])

    def test_not_held_with_section_beside(self):
        # part of the bridge has its section by hand: that one has to go, but only where a section would help
        up, plate = self.lane(2200, 2800, *self.BEYOND)
        es = [self.bridge([up], "rampe", section=0), self.bridge([plate], "platte")]
        self.assertEqual(self.build(es), [self.BY_HAND % "rampe"])
        flat = self.bridge([self.face(2200, 2700, 2800, 3700, *[-400] * 4)], "rampe", section=0)
        self.assertEqual(self.build([flat, es[1]]), [self.NOT_HELD % "platte"])

    def change(self, fn):
        """Exports crossing() with fn(cells of the second grid, entry) applied to each entry: 8 bytes per cell."""
        t = gt.read(crossing())
        for e in range(2):
            pay = bytearray(t.chunk(e, 0).payload)
            at, = struct.unpack_from("<I", pay, 0xB8)
            cells = pay[at:at + 48]
            fn(cells, e)
            pay[at:at + 48] = cells
            t.chunk(e, 0).payload = bytes(pay)
        self.export(gt.write(t))

    def test_way_up_in_one_entry_only(self):
        # the ground under the ramp names a node far away in one entry: no label can be found there
        for bad in range(2):
            self.change(lambda cells, e: cells.__setitem__(8 + 2, 4 if e == bad else 1))
            self.assertEqual(self.build(self.across()), [self.KILLED % "quer"], bad)

    def test_one_shortcut_one_message(self):
        # the entries of the file name different nodes at the far end
        es = [self.bridge(self.lane(2200, 2800, (300, 0), (1300, -400), (2700, -400), (3700, 0)))]
        self.change(lambda cells, e: cells.__setitem__(8 * 4 + 2, 4 + e))
        self.assertEqual(self.build(es), [self.SHORTCUT % ("quer", 2500, 300, 2500, 3700, 2, 5)])

    def test_shortcut_between_ways_up_at_one_point(self):
        # a sharp bend at node 1: the line comes back over the last row of the cells
        self.export(renamed([(0, 600), (6000, 2000), (0, 3400), (0, 5000), (-500, 5000), (-1000, 5000), (-1000, 2000),
                             (-500, 600)], (1, 1, 1, 7, 7, 7, 7, 7, 7, 1, 1, 1)))
        es = [self.bridge(self.lane(2200, 2800, (300, 0), (1100, -400), (2900, -400), (3700, 0)))]
        self.assertEqual(self.build(es), [self.SAME_POINT % ("quer", 2500, 300, 2500, 3700, 2)])

    def test_shortcut_at_one_foot(self):
        # two ways up at one place: only there moving the foot helps
        a = trackdir.crossing.Way(0, (2500, 300), 0, 1, 0)
        for b, more in ((a._replace(node=4, point=(2600, 300)), self.ONE_FOOT), (a._replace(node=4, place=1), "")):
            said = trackdir._shortcut("Befahrbar quer", gt.read(crossing()).racing_line(0), a, b)
            self.assertEqual(said.endswith(self.ONE_FOOT), bool(more), said)
            self.assertTrue(said.startswith(self.SHORTCUT.split(" Streift")[0] % ("quer", 2500, 300, *b.point, 2, 5)))

    def test_eliminated_in_its_own_section(self):
        # the foot stands on the nodes 1 and 3, both in the first cell of the new section
        self.export(renamed([(0, 600), (1950, 600), (2050, 600), (2150, 600), (5500, 600), (5500, 3400), (0, 3400),
                             (0, 2000)], (1, 3, 4, 6, 6, 6, 6, 6, 6, 6, 6, 6)))
        self.assertEqual(self.build([self.bridge(self.lane(1600, 2200, (300, 0), (1100, -400), (2900, -400)))]),
                         [self.STRAYS % "quer"])

    def test_camera_of_the_first_way_up(self):
        def fn(cells, e):
            for k in range(6):
                cells[8 * k + 4], cells[8 * k + 7] = 10 + k, 20 + k
        self.change(fn)
        lanes = [self.lane(x, x + 600, (400, 0), (1400, -400), (3400, -400)) for x in (2200, 300)]
        t = self.crosses([self.bridge(lanes[0] + lanes[1] + [self.face(300, 3400, 2800, 3900, *[-400] * 4)])])
        pay, s = t.chunk(0, 0).payload, self.secs(t)[-1]
        nx, ny, at = struct.unpack_from("<2HI", pay, s.offset + 0xB4)
        self.assertEqual({(pay[s.offset + at + 8 * k + 4], pay[s.offset + at + 8 * k + 7]) for k in range(nx * ny)},
                         {(11, 21)})

    def test_drawn_where_no_section_draws(self):
        # the middle of the plate lies in no grid for drawing until it has a section of its own
        up, plate = self.lane(2200, 2800, (2700, 0), (3700, -400), (4500, -400))
        es = [self.bridge([up], "rampe"), self.bridge([dict(plate, style=DecorBuildTest.TEX)], visible=True)]
        self.crosses(es)

    def test_sides_where_no_section_draws(self):
        # its middle lies behind the end of the grid of the track, that of the other side does not
        up, plate = self.lane(2200, 2800, *self.BEYOND)
        far, near = ({"v": [[2200, a, -400], [2200, b, -400], [2200, b, -300], [2200, a, -300]]}
                     for a, b in ((3900, 4300), (3700, 3900)))
        es = [self.bridge([up], "rampe"),
              self.bridge([dict(f, style=DecorBuildTest.TEX) for f in (plate, far, near)], visible=True)]
        t = self.crosses(es)
        for e in range(2):
            pay = t.chunk(e, 0).payload
            shown = [[set(p.vertices) for pl in gt.Geometry(pay).lists() if pl.start in s.list_starts()
                      for _, g in pl.groups for p in g] for s in spatial.sections(pay)]
            for side, section in ((far, 1), (near, 0)):
                flank = {tuple(v) for v in side["v"]}
                self.assertEqual([sum(v <= flank and len(v) == 3 for v in part) for part in shown],
                                 [4 * (section == k) for k in range(2)])

    # ---- obstacles on the floors ----

    @staticmethod
    def box_on(x0, y0, x1, y1, boden="quer", **kw):
        return dict({"polygon": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], "boden": boden, "height": 300,
                     "visible": False}, **kw)

    def walls(self, t):
        """For both entries: {section: [box]} of the objects that are walls only."""
        out = []
        for e in range(2):
            out.append({})
            for o in objects.read(t.chunk(e, 0).payload):
                if list(o.trees) == [0x40]:
                    out[-1].setdefault(o.section, []).append(o.bbox)
        return out

    def test_obstacle_on_a_bridge(self):
        on = [self.box_on(1700, 800, 2000, 1100, "längs"), self.box_on(800, 800, 1000, 1100, "längs", height=200)]
        t = self.build(self.along(), blocks=on)
        self.assertIsInstance(t, gt.Track, t)
        self.assertEqual(self.own(t), [0, 0])
        self.assertEqual(self.walls(t), [{0: [(1700, 800, -700, 2000, 1100, -400),
                                              (800, 800, -400, 1000, 1100, -120)]}] * 2)
        self.assertEqual(self.slabs(t), [[False, True, False, True, True]] * 2)     # behind the floors
        self.assertEqual(gt.write(t), gt.write(self.build(self.along(), blocks=on)))

    def test_obstacle_beside_one_on_the_ground(self):
        # that one stays in front of the floors, as without the other
        ground = {"polygon": [[4500, 800], [4800, 800], [4800, 1100], [4500, 1100]], "visible": False}
        t = self.build(self.along(), blocks=[self.box_on(1700, 800, 2000, 1100, "längs"), ground])
        self.assertEqual(self.slabs(t), [[True, False, True, False, True]] * 2)
        self.assertEqual(self.walls(t)[0], {0: [(4500, 800, -754, 4800, 1100, 0), (1700, 800, -700, 2000, 1100, -400)]})
        alone = self.build(self.along(), blocks=[ground])
        for e in range(2):
            self.assertEqual([o.bbox for o in objects.read(t.chunk(e, 0).payload)][:-1],
                             [o.bbox for o in objects.read(alone.chunk(e, 0).payload)])

    def test_obstacle_on_a_crossing(self):
        # the first run puts it into the section of the road, the second one into that of the bridge
        rounds, real = [], trackdir._build

        def build(*args):
            rounds.append(len(args[2]))
            return real(*args)
        with mock.patch.object(trackdir, "_build", build):
            t = self.crosses(self.across(), blocks=[self.box_on(2300, 2500, 2600, 2700)])
        self.assertEqual(rounds, [0, 1])
        self.assertEqual(self.walls(t), [{1: [(2300, 2500, -700, 2600, 2700, -400)]}] * 2)

    def test_obstacle_on_a_bridge_no_section_holds(self):
        # the first run builds no floors
        es = [self.bridge(self.lane(2200, 2800, *self.BEYOND))]
        t = self.crosses(es, blocks=[self.box_on(2300, 3800, 2600, 4100)])
        self.assertEqual(self.walls(t), [{1: [(2300, 3800, -700, 2600, 4100, -400)]}] * 2)

    def test_obstacle_too_much_for_the_section_of_the_road_only(self):
        # what does not fit there does in the bridge's own section
        on, real = [self.box_on(2300, 2500, 2600, 2700)], trackdir.blocks._max_overlap

        def crowded(rects, new):
            return (99, (0, 0)) if len(rects) > 3 else real(rects, new)     # of the road: with the solid ramp
        with mock.patch.object(trackdir.blocks, "_max_overlap", crowded):
            t = self.crosses(self.across(), blocks=on)
            self.assertEqual(self.walls(t), [{1: [(2300, 2500, -700, 2600, 2700, -400)]}] * 2)
            hints = []
            self.assertEqual([m[:46] for m in self.build(self.along(), hints, blocks=[
                self.box_on(1700, 800, 2000, 1100, "längs")])], ["Sektion 0: Bei (0, 0) liegen 99 Wand-Vorfilter"])
            self.assertEqual(hints, [])

    def test_obstacle_messages(self):
        text = ["Hindernis 2: Den Boden deck gibt es nicht."]
        ground = {"polygon": [[4500, 800], [4800, 800], [4800, 1100], [4500, 1100]], "visible": False}
        for none in (self.along(), [], None):
            self.assertEqual(self.build(none, blocks=[ground, self.box_on(1700, 800, 2000, 1100, "deck")]), text)
        self.assertEqual(self.build(self.across(), blocks=[self.box_on(2300, 1600, 2600, 1800)]), [
            "Hindernis 1: liegt nicht ganz auf quer; verschieben oder kleiner machen."])

    def test_obstacle_messages_with_others(self):
        # what does not depend on the section comes with the other errors of the build
        bad = [self.box_on(2300, 2500, 2600, 2700, "deck"), self.box_on(2300, 2500, 2600, 2700, section=0),
               self.box_on(2300, 1600, 2600, 1800), {"boden": "quer"}]
        text = ["Hindernis 1: Den Boden deck gibt es nicht.",
                "Hindernis 2: boden und section gehen nicht zusammen; section weglassen.",
                "Hindernis 3: liegt nicht ganz auf quer; verschieben oder kleiner machen.",
                "Hindernis 4: Feld polygon (Liste von [x, y]) fehlt."]
        self.assertEqual(self.build(self.across(), blocks=bad), text)
        ground = {"polygon": [[0, 0], [9000, 0], [0, 9000]], "visible": False}
        solid = {"name": "klotz", "visible": False, "material": 9,
                 "faces": [self.face(4300, 700, 5000, 1200, *[-60] * 4)]}
        for entries, kw, other in (
                (self.across(), dict(blocks=bad + [ground]),
                 "Hindernis 5: liegt auf keiner waagrechten Bodenebene (oder ragt über ihren Rand)."),
                (self.across() + [solid], dict(blocks=bad),
                 "Befahrbar klotz: material 9 gibt es nicht (Strecke hat 0 bis 2)."),
                (self.across(), dict(blocks=bad, decor=5), "decor muss eine Liste sein.")):
            hints = []
            self.assertEqual(sorted(self.build(entries, hints, **dict({"decor": []}, **kw))), sorted(text + [other]))
            self.assertEqual(hints, [])

    def test_obstacle_on_a_bad_entry(self):
        # what is wrong with the entry says nothing about the obstacle
        ramp, plate = self.across()
        for wrong in (dict(plate, dicke=5), dict(plate, faces=[{"v": [[0, 0, 0]]}]), dict(plate, faces=None)):
            messages = self.build([ramp, wrong], blocks=[self.box_on(2300, 2500, 2600, 2700)])
            self.assertEqual([m for m in messages if m.startswith("Hindernis")], [])
        self.assertEqual(self.build(5, blocks=[self.box_on(2300, 2500, 2600, 2700)]),
                         ["befahrbar muss eine Liste sein."])

    def test_obstacle_drawn(self):
        # in the bridge's own section, in the style of the track's wall and not of the other obstacle
        wall = gt.Poly(4, synth.poly4([(5000, 100, 0), (5000, 100, -400), (5000, 300, 0), (5000, 300, -400)]))
        t = gt.read(self.orig)
        for e in range(2):
            t.chunk(e, 0).payload = insert.add_to_cell(t.chunk(e, 0).payload, 0, [wall])[0]
        self.export(gt.write(t))
        big = {"polygon": [[3500, 300], [5500, 300], [5500, 600], [3500, 600]], "height": 2000}
        t = self.crosses(self.across(), blocks=[self.box_on(2300, 2500, 2500, 2700, visible=True), big])
        for e in range(2):
            pay = t.chunk(e, 0).payload
            starts = self.secs(t, e)[-1].list_starts()
            shown = [p for pl in gt.Geometry(pay).lists() if pl.start in starts for _, g in pl.groups for p in g
                     if len(set(p.vertices)) > 1]
            self.assertEqual(len(shown), 5)                             # tiles of 200 x 400: one for each side, the top
            self.assertEqual({v[2] for p in shown for v in p.vertices}, {-400, -700})

    # ---- walls end below the floors above them ----

    def limited(self, entries, **kw):
        """(track, the same built without that step, hints)."""
        hints = []
        t = self.build(entries, hints, **kw)
        self.assertIsInstance(t, gt.Track, t)
        with mock.patch.object(trackdir.limit, "apply", lambda payload, *_: (payload, [])):
            return t, self.build(entries, **kw), hints

    @staticmethod
    def on_ground(x0, y0, x1, y1, **kw):
        return dict({"polygon": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], "height": 200, "visible": False}, **kw)

    def test_nothing_above_no_change(self):
        for entries, boxes in (([], [self.on_ground(1700, 800, 2000, 1100)]), (self.along(), []),
                               (self.along(), [self.on_ground(4500, 800, 4800, 1100),
                                               self.box_on(1700, 800, 2000, 1100, "längs")])):
            t, bare, _ = self.limited(entries, blocks=boxes)
            self.assertEqual(gt.write(t), gt.write(bare))

    def test_obstacle_below_a_bridge(self):
        boxes = [self.on_ground(1700, 800, 2000, 1100), self.box_on(1700, 800, 2000, 1100, "längs")]
        t, bare, hints = self.limited(self.along(), blocks=boxes)
        self.assertEqual(self.walls(bare), [{0: [(1700, 800, -200, 2000, 1100, 0),
                                             (1700, 800, -700, 2000, 1100, -400)]}] * 2)
        self.assertEqual(self.walls(t), [{0: [(1700, 800, 1660, 2000, 1100, 0),
                                             (1700, 800, -700, 2000, 1100, -400)]}] * 2)
        self.assertEqual([h for h in hints if h.startswith("Hindernis")], [])
        for e in range(2):
            a, b = (x.chunk(e, 0).payload for x in (bare, t))
            self.assertEqual((len(a), sum(p != q for p, q in zip(a, b))), (len(b), 2))
        self.assertEqual(gt.write(t), gt.write(self.build(self.along(), blocks=boxes)))

    def test_obstacle_below_a_crossing(self):
        # the sections of their own come after those of the original; the drawn and the other things stay
        boxes = [self.on_ground(2300, 2700, 2600, 3000, visible=True),
                 self.box_on(2300, 2500, 2600, 2700)]
        wall = gt.Poly(4, synth.poly4([(5000, 100, 0), (5000, 100, -400), (5000, 300, 0), (5000, 300, -400)]))
        t = gt.read(self.orig)
        for e in range(2):
            t.chunk(e, 0).payload = insert.add_to_cell(t.chunk(e, 0).payload, 0, [wall])[0]
        self.export(gt.write(t))
        t = self.crosses(self.across(), blocks=boxes)
        self.assertEqual(self.walls(t), [{0: [(2300, 2700, 1660, 2600, 3000, 0)],
                                          1: [(2300, 2500, -700, 2600, 2700, -400)]}] * 2)

    def test_obstacle_through_a_bridge(self):
        # once for both entries of the file, and only for a track that is built
        boxes = [self.on_ground(1700, 800, 2000, 1100, height=500)]
        t, bare, hints = self.limited(self.along(), blocks=boxes)
        self.assertEqual(gt.write(t), gt.write(bare))
        text = "Hindernis 1 ragt durch längs und sperrt auch oben."
        self.assertEqual(hints.count(text), 1)
        hints = []
        self.assertIsInstance(self.build(self.along(), hints, blocks=boxes + [self.box_on(0, 0, 9, 9)]), list)
        self.assertEqual(hints, [])

    def test_obstacle_sticks_out(self):
        # once for both entries; the hint changes nothing in the track
        boxes, hints = [self.on_ground(1700, 1100, 2000, 1400)], []
        t = self.build(self.along(), hints, blocks=boxes)
        self.assertEqual([h for h in hints if h.startswith("Hindernis")], [
            "Hindernis 1 ragt unter längs hervor: Daneben kann man es überspringen. In zwei Hindernisse teilen, eines "
            "darunter und eines daneben."])
        self.assertEqual(self.walls(t), [{0: [(1700, 1100, 1660, 2000, 1400, 0)]}] * 2)

    def test_read_agrees_with_the_build(self):
        boxes = [self.on_ground(1700, 800, 2000, 1100), self.box_on(1700, 800, 2000, 1100, "längs"),
                 self.on_ground(3500, 1500, 3800, 1800), self.box_on(800, 800, 1000, 1100, "längs", height=100),
                 self.on_ground(800, 1000, 900, 1400, height=10)]
        t = self.build(self.along(), blocks=boxes)
        built = sorted(b for section in self.walls(t)[0].values() for b in section)
        stands = stand.read(self.orig, trackdir.read_json(self.dir))
        self.assertEqual(sorted((s.reach + 1960, s.low) for s in stands), sorted((b[2], b[5]) for b in built))

    def test_too_many_sections(self):
        for more, own in ((ownsection.MOST - 2, 1), (ownsection.MOST - 1, 0)):
            t = gt.read(crossing())
            for e in range(2):
                t.chunk(e, 0).payload = t.chunk(e, 0).payload + _section(20000, planes=()) * more
                t.chunk(e, 0).count = 1 + more
            self.export(gt.write(t))
            if own:
                self.crosses(self.across())
                continue
            self.assertEqual(self.build(self.across()), [
                "Befahrbar quer: Die Strecke hätte mehr als 56 Abschnitte; weniger Kreuzungen bauen."])
            # no section helps a bridge without a way up
            alone = [self.bridge(self.lane(2200, 2800, *self.BEYOND)[1:])]
            self.assertEqual(self.build(alone), [self.NOT_HELD % "quer"])

    def test_no_triangle(self):
        with mock.patch.object(drive, "_templates", lambda payload: {}):
            self.assertEqual(self.build(self.across()),
                             ["Befahrbar: Die Strecke hat kein unsichtbares Dreieck als Vorlage."])

    def test_other_errors_first(self):
        solid = {"name": "klotz", "visible": False, "faces": [self.face(4300, 700, 5000, 1200, *[-60] * 4)]}
        for crossed in (self.across(), [self.bridge(self.lane(2200, 2800, *self.BEYOND))]):
            self.assertEqual(self.build(crossed + [dict(solid, material=9)], decor=[]),
                             ["Befahrbar klotz: material 9 gibt es nicht (Strecke hat 0 bis 2)."])
            self.assertEqual(self.build(crossed + [solid], decor=5), ["decor muss eine Liste sein."])
        both = self.across() + self.left(self.across(section=0))
        self.assertEqual(self.build(both, decor=[]), [self.BY_HAND % "quer 2"])

    def test_others_stay(self):
        # over the first road, in the first of two sections by the choice of the build
        self.export(crossing((1, 1, 2, 5, 4, 4), (1, 1, 2, 5, 4, 4)))
        other = [self.bridge(self.lane(4600, 5200, (300, 0), (900, -400), (1500, 0)), "andere")]
        alone, t = self.build(other), self.crosses(self.across() + other)
        for e in range(2):
            self.assertEqual(self.held_by(t, self.across() + other, e)[3:], self.held_by(alone, other, e))
        self.assertEqual(self.said, [self.CROSSING % "quer"])

    def test_visible_in_its_own_section(self):
        ramp, plate = self.across()
        style = {"style": DecorBuildTest.TEX}
        side = {"v": [[2200, 1700, -400], [2200, 2600, -400], [2200, 2600, -300], [2200, 1700, -300]]}
        tops = [set(map(tuple, f["v"])) for f in plate["faces"]]
        plate = dict(plate, faces=[dict(f, **style) for f in [side] + plate["faces"]])
        seen = {}
        for visible in (True, False):
            t = self.build([ramp, dict(plate, visible=visible)])
            self.assertIsInstance(t, gt.Track, t)
            for e in range(2):
                pay = t.chunk(e, 0).payload
                shown = {i: [set(p.vertices) for pl in gt.Geometry(pay).lists() if pl.start in s.list_starts()
                             for _, g in pl.groups for p in g] for i, s in enumerate(spatial.sections(pay))}
                seen[visible] = shown
                # beside the triangle without an area
                self.assertEqual([v for v in shown[1] if len(v) == 1], [{(2800, 2600, -400)}])
                self.assertEqual(len(shown[1]), 9 if visible else 1)        # 2 faces x 2 windings x 2 triangles
                self.assertTrue(all(any(v <= top for top in tops) for v in shown[1]), shown[1])
        flank = {tuple(v) for v in side["v"]}
        self.assertEqual(len([v for v in seen[True][0] if v <= flank]), 4)
        self.assertEqual([v for v in seen[False][0] if v <= flank], [])

    def test_decor_stays_out_of_it(self):
        # it hangs over the bridge, where only the new section holds its height
        board = [{"name": "brett", "faces": [{"v": [[2300, 2000, -390], [2600, 2000, -390], [2600, 2300, -390]],
                                              "style": DecorBuildTest.TEX}]}]
        t = self.build(self.across(), decor=board)
        pay = t.chunk(0, 0).payload
        own = self.secs(t)[-1].list_starts()
        self.assertEqual([[p.kind for _, g in pl.groups for p in g] for pl in gt.Geometry(pay).lists()
                          if pl.start in own], [[0]])

    def test_original_section_sizes(self):
        # a last section that holds the size 0 gets its real one
        t = gt.read(crossing())
        for e in range(2):
            struct.pack_into("<I", pay := bytearray(t.chunk(e, 0).payload), 0, 0)
            t.chunk(e, 0).payload = bytes(pay)
        self.export(gt.write(t))
        self.crosses(self.across())

    def test_solid_crossing_is_a_hint_at_most(self):
        hints = []
        t = self.build(self.across(offen=False), hints)
        self.assertEqual(self.slabs(t), [[False] * 3] * 2)
        self.assertFalse([h for h in hints if "Brücke" in h], hints)

    def test_only_one_entry_needs_it(self):
        t = gt.read(crossing())
        good = bytearray(t.chunk(0, 0).payload)
        at = struct.unpack_from("<I", good, 0xB8)[0]
        for k in range(6):
            good[at + 8 * k] = 0                                            # no bit 5
            good[at + 8 * k + 4], good[at + 8 * k + 7] = 5, 9
        for e in range(2):
            t = gt.read(crossing())
            t.chunk(e, 0).payload = bytes(good)
            self.orig = gt.write(t)
            built = self.crosses(self.across(dicke=50))
            self.assertEqual(self.said, [self.CROSSING % "quer"], e)
            for k in range(2):                                              # camera and material of its own entry
                pay, s = built.chunk(k, 0).payload, self.secs(built, k)[-1]
                cell = s.offset + struct.unpack_from("<I", pay, s.offset + 0xB8)[0]
                self.assertEqual((pay[cell + 4], pay[cell + 7]), (5, 9) if k == e else (0, 0))

    def test_new_line_makes_it_bad(self):
        # five nodes more on the first stretch: the first cell names 2, the next one 6
        line = self.line[:1] + self.MORE + self.line[1:]
        self.assertEqual(self.own(self.build(self.along())), [0, 0])
        self.crosses(self.along(), racing_line=line)
        self.assertIsInstance(self.build(self.along(offen=False), racing_line=line), gt.Track)

    def test_new_line_makes_it_good(self):
        # without the nodes 2 and 3 the line goes over the bridge, from 1 to 4
        line = self.line[:2] + self.line[4:]
        self.assertEqual(self.slabs(self.build(self.across(), racing_line=line)), [[False, True, True]] * 2)

    def test_new_nodes_make_it_good(self):
        # the ramp stands on 0. Without the nodes 2 and 3 the plate's cell names 3, now the last node before 0
        self.export(crossing((0, 0, 2, 5, 5, 4)))
        line = self.line[:2] + self.line[4:]
        self.assertEqual(self.slabs(self.build(self.across(), racing_line=line)), [[False, True, True]] * 2)

    def test_new_nodes_make_it_bad(self):
        # one node more: the plate's cell names 5, which is no longer the last one
        self.export(crossing((0, 0, 2, 4, 4, 4)))
        line = self.line[:1] + [{"x": 1500, "y": 1000, "z": 0}] + self.line[1:]
        self.crosses(self.across(), racing_line=line)

    def test_every_bad_entry_is_named(self):
        es = [self.bridge(self.lane(2200, 2800, (300, 0), (1300, -400), (2700, -400), (3700, 0)))]
        self.assertEqual(self.build(es + self.left(es, -900)),
                         [self.SHORTCUT % ("quer", 2500, 300, 2500, 3700, 2, 5),
                          self.SHORTCUT % ("quer 2", 1600, 300, 1600, 3700, 2, 6)])

    def solid_shortcut(self, node, line):
        """Whether a solid face gets the hint about shortcuts; nothing is open below. The ground, section 0, names
        the node 1 there, the face's section 1 the given one."""
        self.export(crossing((1, 1, 1, 5, 4, 4), (1, 1, node, 5, 4, 4)))
        solid = {"name": "klotz", "visible": False, "section": 1,
                 "faces": [self.face(4300, 700, 5000, 1200, *[-60] * 4)]}
        hints = []
        self.assertIsInstance(self.build([solid], hints, racing_line=line), gt.Track)
        return [h.split(":")[0] for h in hints if "Abkürzung" in h] == ["Befahrbar klotz"]

    def test_new_line_brings_a_solid_hint(self):
        self.assertFalse(self.solid_shortcut(2, self.line))
        more = self.line[:2] + [{"x": 4500, "y": 1000, "z": 0}] + self.line[2:]
        with mock.patch.object(trackdir.laps, "mend", return_value={}):
            self.assertTrue(self.solid_shortcut(2, more))                   # 1 and 3 now
        self.assertFalse(self.solid_shortcut(2, more))                      # the ground names the new node 2

    def test_new_line_takes_a_solid_hint_away(self):
        self.assertTrue(self.solid_shortcut(3, self.line))
        self.assertFalse(self.solid_shortcut(3, self.line[:2] + self.line[3:]))         # 1 and 2 now

    def test_original_over_the_bridge(self):
        """Both entries of the file have it: one message."""
        for under, entries, want in ((-500, self.along(), "Über der Brücke ist zu wenig Platz"),
                                     (0, self.along(), "Auf der Brücke steht ein Hindernis im Weg."),
                                     (-500, self.along(offen=False), None)):
            t = gt.read(crossing())
            for e in range(2):
                pay = t.chunk(e, 0).payload
                t.chunk(e, 0).payload = with_body(pay, level(1600, 800, 2900, 3400, under), high=-900)
            self.export(gt.write(t))
            hints = []
            got = self.build(entries, hints)
            said = [m for m in (got if isinstance(got, list) else []) + hints if "Auf der" in m or "Über der" in m]
            self.assertEqual([m.split(": ")[1].split(";")[0] for m in said], [want] if want else [])
            self.assertEqual(isinstance(got, list), bool(want and "Platz" in want))

    def test_hints_once(self):
        hints = []
        plate = self.along()[0]["faces"][1:2]
        low = [self.face(100, 3000, 600, 3500, *[-60] * 4)]
        t = self.build([dict(self.along()[0], faces=plate, dicke=50), dict(self.across()[1], name="tief", faces=low)],
                       hints)
        self.assertIsInstance(t, gt.Track)
        self.assertEqual(len(set(hints)), len(hints), hints)
        self.assertEqual([[h.split(" ")[1][:-1] for h in hints if word in h] for word in
                          ("dicke unter 100", "keine Auffahrt", "Unter keiner Fläche", "Kante")],
                         [["längs"], ["längs"], ["tief"], []], hints)

    MORE = [{"x": x, "y": 1000, "z": 0} for x in (800, 1200, 1600, 2000, 2400)]

    def test_hints_with_the_new_line(self):
        # a solid ramp from the first cell into the next one, where the new line eliminates (as above)
        es = [{"name": "rampe", "visible": False, "faces": [self.face(500, 700, 2500, 1200, 0, 0, -400, -400)]},
              dict(self.along()[0], faces=[self.face(2500, 700, 3500, 1200, *[-400] * 4)])]
        for line, want in ((self.line, []), (self.line[:1] + self.MORE + self.line[1:], [
                "Befahrbar rampe: Das Spiel kann die Fahrt über diese Fläche als Abkürzung werten, die Figur scheidet "
                "dann aus; Fläche verschieben oder teilen.",
                "Befahrbar längs: Vor dieser Brücke kann die Figur auf Befahrbar rampe ausscheiden; die Flächen "
                "dahinter sind nicht geprüft."])):
            hints = []
            self.assertIsInstance(self.build(es, hints, racing_line=line), gt.Track)
            self.assertEqual([h for h in hints if "Fahrlinie, " not in h], want)
        self.assertNotEqual(hints, want)            # the six nodes in two cells are more than these can name

    def test_failed_build_gives_no_hints(self):
        hints = []
        self.assertIsInstance(self.build(self.across(section=0, dicke=50), hints), list)
        self.assertEqual(hints, [])


class RespawnBuildTest(unittest.TestCase):
    """Chunk 11 behind its entry 0 follows a changed racing line (respawn.py)."""
    POINTS = [(300, 1000, 16000), (3000, 1000, 2700), (5000, 1000, 4700), (5000, 3000, 6700), (3000, 3000, 8700),
              (300, 3000, 11400)]

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.join(self.tmp.name, "t")
        rows = [(400, 1000, 4096, 100), (2500, 1000, 4096, 2200), (4400, 3000, -4096, 7300), (1500, 3000, -4096, 10200),
                (600, 3000, -4096, 11100)]
        entries = b"".join(struct.pack("<6hIhH", x, y, 0, dx, 0, 0, 3 << 24 | (0 if i == 0 else d), 300, 0xCDCD)
                           for i, (x, y, dx, d) in enumerate(rows))
        nodes = [(x, y, 0, (i + 1) % 6, 13400 if i == 0 else d) for i, (x, y, d) in enumerate(self.POINTS)]
        geo = gt.read(crossing()).chunk(0, 0).payload
        self.orig = synth.make_gt(geo=geo, nodes=nodes, vram=own_tile(), tiles=[0x410], extra_chunks=[
            synth.chunk(11, len(rows), entries), synth.chunk(14, 3, bytes(48)), synth.chunk(20, 1, bytes(64))])
        trackdir.export(gt.read(self.orig), "RATMAZE1", SHA, self.dir)

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, hints=None, **kw):
        j = trackdir.read_json(self.dir)
        j.update(kw)
        trackdir.write_json(os.path.join(self.dir, "track.json"), j)
        return trackdir.build(self.orig, self.dir, hints)

    def line(self):
        return trackdir.read_json(self.dir)["racing_line"]

    @staticmethod
    def rows(data, e=0):
        return [struct.unpack("<6hIhH", row) for row in
                struct.iter_unpack("20s", gt.read(data).chunk(e, 11).payload) for row in row]

    def test_line_unchanged(self):
        self.assertEqual(self.build(), self.orig)
        block = {"polygon": [[3400, 1800], [3600, 1800], [3600, 2000], [3400, 2000]], "visible": False}
        for change in ({"blocks": [block]}, {"befahrbar": [{"name": "a", "visible": False, "faces": [
                {"v": [[1000, 1800, -60], [1000, 2200, -60], [1500, 2200, -60], [1500, 1800, -60]]}]}]}):
            built = self.build(**change)
            self.assertNotEqual(built, self.orig)
            self.assertEqual(self.rows(built), self.rows(self.orig))

    def test_line_changed(self):
        # without the way over x 5000 the lap is 4000 shorter
        line = self.line()
        built = self.build(racing_line=line[:2] + line[4:])
        lap = gt.read(built).racing_line(0)[0].distance
        old, new = self.rows(self.orig), self.rows(built)
        self.assertEqual(self.rows(built, 1), new)
        self.assertEqual(new[0], old[0])
        self.assertEqual([r[:6] for r in new[3:]], [r[:6] for r in old[3:]])
        self.assertEqual([(r[6] & 0xFFFFFF) - (q[6] & 0xFFFFFF) for q, r in zip(old, new)][3:], [lap - 13400] * 2)
        self.assertLessEqual(new[2][0], 3000)
        t, u = gt.read(built), gt.read(self.orig)
        self.assertEqual([c.type for c in t.entries[0]], [c.type for c in u.entries[0]])

    BLOCK = {"polygon": [[2300, 600], [2700, 600], [2700, 1400], [2300, 1400]], "visible": False}

    def test_own_things_on_the_places(self):
        line, hints = self.line(), []
        built = self.build(hints, blocks=[self.BLOCK])                          # the line runs through it: a hint too
        self.assertEqual(self.rows(built), self.rows(self.orig))
        self.assertEqual(len([h for h in hints if "Rücksetzort 1 (2500, 1000)" in h]), 1, hints)
        self.build(None, blocks=[self.BLOCK])
        short = line[:2] + line[4:]
        self.assertEqual(self.rows(self.build(racing_line=short, blocks=[]))[1][0], 2500)
        self.assertFalse(2300 <= self.rows(self.build(racing_line=short, blocks=[self.BLOCK]))[1][0] <= 2700)

    def test_places_below_a_bridge(self):
        # places on the road below: the obstacle on the bridge is none for them, the one on the ground is
        def face(x0, x1, *z):
            return {"v": [[x, y, h] for (x, y), h in zip(((x0, 700), (x0, 1300), (x1, 1300), (x1, 700)), z)]}
        deck = [{"name": "deck", "visible": False, "offen": True, "faces": [
            face(800, 1800, 0, 0, -600, -600), face(1800, 3200, *[-600] * 4), face(3200, 4200, -600, -600, 0, 0)]}]
        box = {"polygon": [[2300, 800], [2700, 800], [2700, 1200], [2300, 1200]], "height": 200, "visible": False}
        for boden, count in (({"boden": "deck"}, 0), ({}, 1)):
            hints = []
            built = self.build(hints, befahrbar=deck, blocks=[dict(box, **boden)])
            self.assertEqual(self.rows(built), self.rows(self.orig))
            self.assertEqual(len([h for h in hints if "Rücksetzort 1 (2500, 1000)" in h]), count, hints)

    def test_no_place_is_a_hint(self):
        line, hints = self.line(), []
        wide = {"polygon": [[2100, 300], [3700, 300], [3700, 3500], [2100, 3500]], "visible": False}
        self.build(hints, racing_line=line[:2] + line[4:], blocks=[wide])
        self.assertTrue([h for h in hints if h.startswith("Hinweis: Rücksetzort")], hints)

    def test_every_entry_of_the_file_is_looked_at(self):
        # the ground is deadly under entry 1 of chunk 11 in the second one only
        t = gt.read(self.orig)
        pay = bytearray(t.chunk(1, 0).payload)
        t.chunk(1, 20).payload = bytes(64) + b"\x01" * 64
        t.chunk(1, 20).count = 2
        at = struct.unpack_from("<I", pay, 0xB8)[0]
        for k in range(6):
            pay[at + 8 * k + 3] = 1
        t.chunk(1, 0).payload = bytes(pay)
        line = self.line()
        line = line[:2] + line[4:]
        with mock.patch.object(respawn, "adapt", wraps=respawn.adapt) as spy:
            self.orig = gt.write(t)
            self.build(racing_line=line)
        self.assertEqual([p.track.patterns[64:65] for p in spy.call_args[0][2]], [b"", b"\x01"])

    def test_moved_start_stays_with_a_changed_line(self):
        line = self.line()
        built = self.build(racing_line=line[:2] + line[4:], start={"x": 700, "y": 1000, "z": 0, "angle": 0})
        self.assertEqual(self.rows(built)[0][:6], (700, 1000, 0, 4096, 0, 0))
        self.assertEqual(self.rows(built)[0][6], 3 << 24)

    def test_line_without_chunk11(self):
        t = gt.read(self.orig)
        for e in range(2):
            t.entries[e][:] = [c for c in t.entries[e] if c.type != 11]
        self.orig = gt.write(t)
        shutil.rmtree(self.dir)
        trackdir.export(gt.read(self.orig), "RATMAZE1", SHA, self.dir)
        line = self.line()
        self.assertIsNotNone(self.build(racing_line=line[:2] + line[4:]))


class ImagesTest(unittest.TestCase):
    FACE = [[300, 300, 0], [700, 300, 0], [700, 700, 0], [300, 700, 0]]

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.join(self.tmp.name, "t")
        self.orig = original()
        trackdir.export(gt.read(self.orig), "RATMAZE1", SHA, self.dir)
        os.makedirs(os.path.join(self.dir, "textures", "eigene"))
        png.write(os.path.join(self.dir, "textures", "eigene", "a.png"), 300, 40,
                  [[(255, 0, 0, 255)] * 150 + [(0, 0, 255, 255)] * 150] * 40)

    def tearDown(self):
        self.tmp.cleanup()

    def edit(self, fn, track=None):
        p = os.path.join(self.dir, "track.json")
        j = json.load(open(p))
        fn(j)
        trackdir.write_json(p, j)

    def use(self, j, faces=1, size=(256, 34)):
        j["images"] = {"a": {"file": "textures/eigene/a.png", "size": list(size)}}
        j["decor"] = [{"name": "d%d" % i, "faces": [{"v": self.FACE, "style": "bild:a"}]} for i in range(faces)]

    def test_images_absent_identical(self):
        self.assertEqual(trackdir.build(self.orig, self.dir), self.orig)
        self.edit(lambda j: j.update(images={}))
        self.assertEqual(trackdir.build(self.orig, self.dir), self.orig)

    def test_images_unused_cost_nothing(self):
        self.edit(lambda j: j.update(images={"a": {"file": "textures/eigene/a.png", "size": [256, 34]}}))
        self.assertEqual(trackdir.build(self.orig, self.dir), self.orig)

    def test_images_build_256(self):
        def fn(j):
            self.use(j)
            j["images"]["a"]["farben"] = 256
        self.edit(fn)
        t = gt.read(trackdir.build(self.orig, self.dir))
        per = vram._entry_tiles(t.container)
        self.assertEqual(len(per[0]), 1 + 8 + 8)                 # own + 256 x 34 at 8 bit (4 x 2) + strip
        new = [p for p in t.geometry(0).polys() if p.clut is not None and p.clut != CLUT]
        self.assertTrue(new and all(p.tpage & 0x180 == 0x080 for p in new))

    def test_images_build_blocks(self):
        def fn(j):
            self.use(j)
            j["images"]["a"]["bloecke"] = True
        self.edit(fn)
        t = gt.read(trackdir.build(self.orig, self.dir))
        per = vram._entry_tiles(t.container)
        self.assertEqual(len(per[0]), 1 + 4 + 1)                 # own + 256 x 34 (2 x 2) + palettes (4 blocks)
        new = [p for p in t.geometry(0).polys() if p.clut is not None and p.clut != CLUT]
        self.assertEqual(len({p.clut for p in new}), 4)
        self.assertTrue(len(new) > 4)

    def test_images_build(self):
        self.edit(lambda j: self.use(j, faces=2))
        t = gt.read(trackdir.build(self.orig, self.dir))
        per = vram._entry_tiles(t.container)
        self.assertEqual(per[0], per[1])
        self.assertEqual(per[0][0], 0x410)
        self.assertEqual(len(per[0]), 1 + 4 + 1)                 # own + 256 x 34 (2 x 2 tiles) + palette
        new = [p for p in t.geometry(0).polys() if p.clut is not None and p.clut != CLUT]
        self.assertEqual(len(new), 8)                            # 2 faces, triangle template: 2 x 2 windings
        self.assertEqual(len({p.clut for p in new}), 1)
        self.assertEqual(len({p.tpage for p in new}), 1)
        v = vram.Vram.from_container(t.container, 1)
        clut = new[0].clut
        cx, cy = (clut & 63) * 16, clut >> 6
        self.assertEqual(v._hw(cx, cy), 0)
        self.assertEqual({v._hw(cx + 1, cy), v._hw(cx + 2, cy)}, {0x001F, 0x7C00})

    def test_images_no_room(self):
        geo = synth.section((3, 1, 1), {0: [tri(100, 100)], 2: [tri(4200, 100)]})
        full = sorted(images.ORIGINAL_TILES)
        orig = synth.make_gt(geo=geo, nodes=[(0, 0, 0, 0)], vram=bytes(2048 * len(full)), tiles=full)
        trackdir.export(gt.read(orig), "DOMESTIC", SHA, os.path.join(self.tmp.name, "u"))
        self.dir = os.path.join(self.tmp.name, "u")
        os.makedirs(os.path.join(self.dir, "textures", "eigene"))
        png.write(os.path.join(self.dir, "textures", "eigene", "a.png"), 4, 4, [[(1, 2, 3, 255)] * 4] * 4)
        self.edit(lambda j: self.use(j, size=(4, 4)))
        with self.assertRaises(trackdir.BuildError) as c:
            trackdir.build(orig, self.dir)
        self.assertIn("Kacheln fehlen", " ".join(c.exception.messages))

    def test_images_bad_entry_is_build_error(self):
        self.edit(lambda j: self.use(j, size=(10, 10)))
        with self.assertRaises(trackdir.BuildError) as c:
            trackdir.build(self.orig, self.dir)
        self.assertIn("neu exportieren", " ".join(c.exception.messages))


if __name__ == "__main__":
    unittest.main()
