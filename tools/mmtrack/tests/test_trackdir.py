import json
import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import decor, drive, gt, images, objects, png, spatial, start, trackdir, vram  # noqa: E402
import synth  # noqa: E402
from test_drive import level, with_body  # noqa: E402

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


class BridgeBuildTest(unittest.TestCase):
    """Folder to .GT with entries that are open below."""
    KILLED = ("Befahrbar %s: Die Brücke führt über einen anderen Teil der Strecke; das Spiel wertet das als Abkürzung "
              "und die Figur scheidet aus. Brücke verschieben oder massiv über den eigenen Streckenteil führen.")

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

    def test_crossing_refused(self):
        for kw in ({}, {"section": 0}):
            self.assertEqual(self.build(self.across(**kw)), [self.KILLED % "quer"])
        second = dict(self.across()[1], name="weiter", faces=[self.face(2200, 3500, 2800, 3900, *[-400] * 4)])
        self.assertEqual(self.build(self.across() + [second]), [self.KILLED % "quer"])        # nobody gets there

    def test_solid_crossing_is_a_hint_at_most(self):
        hints = []
        t = self.build(self.across(offen=False), hints)
        self.assertEqual(self.slabs(t), [[False] * 3] * 2)
        self.assertFalse([h for h in hints if "Brücke" in h], hints)

    def test_only_one_entry_of_the_file_refuses(self):
        t = gt.read(crossing())
        good = bytearray(t.chunk(0, 0).payload)
        at = struct.unpack_from("<I", good, 0xB8)[0]
        for k in range(6):
            good[at + 8 * k] = 0                                            # no bit 5
        for e in range(2):
            t = gt.read(crossing())
            t.chunk(e, 0).payload = bytes(good)
            self.orig = gt.write(t)
            hints = []                                                      # and none from the other one
            self.assertEqual(self.build(self.across(dicke=50), hints), [self.KILLED % "quer"], e)
            self.assertEqual(hints, [])

    def test_new_line_makes_it_bad(self):
        # five nodes more on the first stretch: the first cell names 2, the next one 6
        line = self.line[:1] + self.MORE + self.line[1:]
        self.assertEqual(self.build(self.along(), racing_line=line), [self.KILLED % "längs"])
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
        self.assertEqual(self.build(self.across(), racing_line=line), [self.KILLED % "quer"])

    def test_every_bad_entry_is_named(self):
        ramp, plate = self.across()
        left = [dict(e, name=e["name"] + " 2", faces=[{"v": [[x - 2100, y, z] for x, y, z in f["v"]]}
                                                      for f in e["faces"]]) for e in (ramp, plate)]
        self.assertEqual(self.build([ramp, plate] + left), [self.KILLED % "quer", self.KILLED % "quer 2"])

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
        self.assertTrue(self.solid_shortcut(2, more))                       # 1 and 3 now

    def test_new_line_takes_a_solid_hint_away(self):
        self.assertTrue(self.solid_shortcut(3, self.line))
        self.assertFalse(self.solid_shortcut(3, self.line[:2] + self.line[3:]))         # 1 and 2 now

    def test_original_over_the_bridge(self):
        """Both entries of the file have it: one message."""
        for under, entries, want in ((-500, self.along(), "Über der Brücke ist zu wenig Platz"),
                                     (0, self.along(), "Auf der Brücke steht ein Hindernis der Strecke im Weg."),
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
            self.assertEqual(hints, want)

    def test_failed_build_gives_no_hints(self):
        hints = []
        self.build(self.across(), hints)
        self.assertEqual(hints, [])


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
