"""convert.py without Blender: python3 -m unittest discover -s tools/blender/tests"""
import copy
import math
import os
import struct
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mmtrack_blender import convert  # noqa: E402


def f32(x):
    """What Blender keeps: float32."""
    return struct.unpack("<f", struct.pack("<f", x))[0]


def blenderize(meshes):
    """Round every float through float32, as bpy stores it."""
    for m in meshes:
        m.verts = [tuple(f32(c) for c in v) for v in m.verts]
        m.uv = [None if f is None else [tuple(f32(c) for c in uv) for uv in f] for f in m.uv]
        m.color = [[tuple(f32(c) for c in col) for col in f] for f in m.color]
    return meshes


def track():
    return {
        "format": 1, "track": "T", "disc_sha256": "ab" * 32,
        "floors": [{"section": 1, "index": 0, "z": -4194}],
        "racing_line": [{"x": 0, "y": 0, "z": -10, "next": 1}, {"x": 500, "y": 0, "z": -10, "next": 0}],
        "textures": {"0008_21a0": {"file": "textures/0008_21a0.png", "rect": [0, 128, 128, 128]}},
        "lists": [
            {"start": 100, "polys": [
                {"kind": 4, "rgb": None, "uv": None,
                 "v": [[15122, 8348, -4194], [15122, 10527, -4194], [15286, 8348, -4194], [15286, 10527, -4194]]},
                {"kind": 12, "rgb": [[10, 20, 30]], "uv": [[0, 128], [127, 128], [0, 255]],
                 "v": [[15122, 8348, -4194], [15200, 8348, -4194], [15122, 8400, -4300]]}]},
            {"start": 300, "polys": [
                {"kind": 16, "rgb": [[1, 2, 3], [4, 5, 6]], "uv": None,
                 "v": [[-32768, 32767, 0], [32767, -32768, 1], [5, 5, 5]]},
                {"kind": 8, "rgb": [[60, 64, 92]], "uv": [[79, 208], [64, 208], [64, 208]],
                 "v": [[7543, 3129, -5401], [7660, 3088, -5449], [7543, 3129, -5401]]}]}]}


WALLS = [(0, 0)]
TEX = {(0, 1): "0008_21a0", (1, 1): "0009_22a0"}


class ConvertTest(unittest.TestCase):
    def setUp(self):
        self.j = track()
        self.m = blenderize(convert.to_meshes(self.j, WALLS, TEX))

    def back(self, **kw):
        return convert.from_meshes(self.j, self.m, TEX, **kw)

    def test_roundtrip_identity(self):
        self.assertEqual(self.back(), self.j)
        self.assertEqual([m.name for m in self.m], ["mm_list_000", "mm_list_001"])

    def test_face_deleted_raises(self):
        m = self.m[0]
        for a in ("faces", "poly", "wall", "uv", "color", "material"):
            getattr(m, a).pop()
        with self.assertRaises(convert.ConvertError) as e:
            self.back()
        self.assertIn("mm_list_000", str(e.exception))

    def test_face_added_raises(self):
        m = self.m[1]
        m.faces.append([0, 1, 2]); m.poly.append(1); m.wall.append(0)
        m.uv.append(None); m.color.append([(0, 0, 0, 1)] * 3); m.material.append(m.material[0])
        with self.assertRaises(convert.ConvertError):
            self.back()

    def test_renamed_object_raises(self):
        self.m[1].name = "Cube"
        with self.assertRaises(convert.ConvertError) as e:
            self.back()
        self.assertIn("mm_list_001", str(e.exception))

    def test_poly_index_mixed_up_raises(self):
        self.m[0].poly = [1, 1]
        with self.assertRaises(convert.ConvertError):
            self.back()

    def test_coordinate_roundtrip_exact(self):
        j = self.back()
        self.assertEqual(j["lists"][1]["polys"][0]["v"], [[-32768, 32767, 0], [32767, -32768, 1], [5, 5, 5]])

    def test_moved_shared_vertex_moves_both_polys(self):
        m = self.m[0]
        corner = m.faces[0][0]                     # (15122, 8348, -4194), shared with poly 1
        x, y, z = m.verts[corner]
        m.verts[corner] = (x - 0.5, y, z)          # 500 game units
        j = self.back()
        self.assertEqual(j["lists"][0]["polys"][0]["v"][0], [14622, 8348, -4194])
        self.assertEqual(j["lists"][0]["polys"][1]["v"][0], [14622, 8348, -4194])

    def test_degenerate_poly_keeps_repeated_corner(self):
        f = self.m[1].faces[1]
        self.assertEqual(len(set(f)), 3)           # Blender needs distinct face vertices
        self.assertEqual(self.back()["lists"][1]["polys"][1]["v"][2], [7543, 3129, -5401])

    def test_quad_face_is_a_ring(self):
        m = self.m[0]
        ring = [tuple(round(c * 1000) for c in m.verts[i]) for i in m.faces[0]]
        # game order 0-1-3-2, Blender (x, -y, -z) / 1000
        self.assertEqual(ring, [(15122, -8348, 4194), (15122, -10527, 4194), (15286, -10527, 4194), (15286, -8348, 4194)])

    def test_uv_and_colour_edit(self):
        m = self.m[0]
        uv = m.uv[1]
        m.uv[1] = [uv[0], uv[1], (uv[2][0], f32(uv[2][1] + 10 / 128))]   # 10 texels up in the image
        m.color[1] = [(f32(200 / 255), f32(100 / 255), 0.0, 1.0)] + m.color[1][1:]
        p = self.back()["lists"][0]["polys"][1]
        self.assertEqual(p["uv"], [[0, 128], [127, 128], [0, 245]])
        self.assertEqual(p["rgb"], [[200, 100, 0]])

    def test_wall_flag_and_floor_z(self):
        self.assertEqual(self.m[0].wall, [1, 0])
        self.assertEqual(self.m[1].wall, [0, 0])
        fl = convert.floor_empties(self.j)
        self.assertEqual([(f.name, f.z) for f in fl], [("mm_floor_s1_o0", -4194)])
        j = self.back(floors={"mm_floor_s1_o0": -4394})
        self.assertEqual(j["floors"], [{"section": 1, "index": 0, "z": -4394}])
        with self.assertRaises(convert.ConvertError):
            self.back(floors={"mm_floor_s9_o0": 1})
        with self.assertRaises(convert.ConvertError):
            self.back(floors={"mm_floor_s1_o0": 1.5})

    def test_materials(self):
        self.assertEqual(self.m[0].material, ["mm_untextured", "mm_tex_0008_21a0"])
        self.assertEqual(self.m[1].material, ["mm_untextured", "mm_tex_0009_22a0"])

    def test_material_changed_raises(self):
        self.m[0].material[1] = "mm_untextured"
        with self.assertRaises(convert.ConvertError) as e:
            self.back()
        self.assertIn("Material", str(e.exception))

    def test_racing_line(self):
        pts = convert.racing_points(self.j)
        self.assertEqual(pts, [(0.0, 0.0, 0.01), (0.5, 0.0, 0.01)])
        j = self.back(racing=[(0.0, -0.25, 0.01), (0.5, 0.0, 0.01)])       # old .blend: index order
        self.assertEqual(j["racing_line"][0], {"x": 0, "y": 250, "z": -10, "next": 1})
        j = self.back(racing=[(0.0, -0.25, 0.01), (0.5, 0.0, 0.01)], known=[[0, 0, 0, -10], [1, 500, 0, -10]])
        self.assertEqual(j["racing_line"], [{"id": 0, "x": 0, "y": 250, "z": -10},
                                            {"id": 1, "x": 500, "y": 0, "z": -10}])

    def test_from_meshes_other_count(self):
        j = self.back(racing=[(0.0, 0.0, 0.01), (0.25, 0.0, 0.01), (0.5, 0.0, 0.01)],
                      known=[[0, 0, 0, -10], [1, 500, 0, -10]])
        self.assertEqual(j["racing_line"], [{"id": 0, "x": 0, "y": 0, "z": -10}, {"x": 250, "y": 0, "z": -10},
                                            {"id": 1, "x": 500, "y": 0, "z": -10}])

    def test_from_meshes_known_ids(self):
        known = [[0, 0, 0, -10], [1, 500, 0, -10], [7, 900, 0, -10]]
        j = self.back(racing=[(0.0, 0.0, 0.01), (0.9, 0.0, 0.01)], known=known)
        self.assertEqual([e.get("id") for e in j["racing_line"]], [0, 7])

    def test_from_meshes_known_ids_with_floors(self):
        known = [[0, 0, 0, -10], [7, 900, 0, -10]]
        j = self.back(racing=[(0.0, 0.0, 0.01), (0.9, 0.0, 0.01)], known=known,
                      floors={"mm_floor_s1_o0": -4194})
        self.assertEqual([e.get("id") for e in j["racing_line"]], [0, 7])

    def test_input_not_modified(self):
        before = copy.deepcopy(self.j)
        self.m[0].verts[0] = (0.0, 0.0, 0.0)
        self.back()
        self.assertEqual(self.j, before)


OLD6 = {"racing_line": [{"x": 0, "y": 0, "z": 0, "next": 1}, {"x": 1000, "y": 0, "z": 0, "next": 2},
                         {"x": 2000, "y": 0, "z": 0, "next": 5}, {"x": 3000, "y": 1000, "z": 0, "next": 4},
                         {"x": 0, "y": 1000, "z": 0, "next": 0}, {"x": 3000, "y": 0, "z": 0, "next": 3}]}


def bl(x, y, z=0):
    return tuple(f32(c) for c in convert.to_blender((x, y, z)))


class RacingTest(unittest.TestCase):
    KNOWN = [[0, 0, 0, 0], [1, 1000, 0, 0], [2, 2000, 0, 0], [5, 3000, 0, 0]]

    def test_racing_points_driving_order(self):
        self.assertEqual(convert.racing_points(OLD6), [convert.to_blender(p) for p in
                         [(0, 0, 0), (1000, 0, 0), (2000, 0, 0), (3000, 0, 0), (3000, 1000, 0), (0, 1000, 0)]])

    def test_racing_points_new_format_listed(self):
        j = {"racing_line": [{"id": 0, "x": 0, "y": 0, "z": 0}, {"x": 5, "y": 0, "z": 0}, {"id": 3, "x": 9, "y": 0, "z": 0}]}
        self.assertEqual(len(convert.racing_points(j)), 3)

    def test_racing_ids(self):
        self.assertEqual(convert.racing_ids(OLD6)[:4], [[0, 0, 0, 0], [1, 1000, 0, 0], [2, 2000, 0, 0], [5, 3000, 0, 0]])
        j = {"racing_line": [{"id": 0, "x": 0, "y": 0, "z": 0}, {"x": 5, "y": 0, "z": 0}, {"id": 3, "x": 9, "y": 0, "z": 0}]}
        self.assertEqual(convert.racing_ids(j), [[0, 0, 0, 0], [3, 9, 0, 0]])

    def test_old_blend_without_ids_keeps_numbers(self):
        # part 1-6 import: curve in list order, no mm_line_ids
        pts = [convert.to_blender((e["x"], e["y"], e["z"])) for e in OLD6["racing_line"]]
        out = convert.racing_from_curve(OLD6, pts, None)
        self.assertEqual([e["next"] for e in out], [1, 2, 5, 4, 0, 3])

    def test_old_blend_other_count_refused(self):
        pts = [convert.to_blender((e["x"], e["y"], e["z"])) for e in OLD6["racing_line"]][:5]
        with self.assertRaises(convert.ConvertError) as c:
            convert.racing_from_curve(OLD6, pts, None)
        self.assertIn("neu importieren", " ".join(c.exception.messages))

    def test_line_with_a_fork_comes_back_in_driving_order(self):
        """RATMAZE2, whose numbers do not follow the driving order: line.nodes gives every point its number back."""
        from mmtrack import gt, line
        orig = [gt.RacingNode(e["x"], e["y"], e["z"], 1, e["next"], -1, 0, 4096, 4096) for e in OLD6["racing_line"]]
        orig[1].b = 2
        self.assertEqual(line.to_json(orig), OLD6["racing_line"])           # the format of tracks with a fork
        pts = [tuple(f32(c) for c in p) for p in convert.racing_points(OLD6)]
        back = convert.racing_from_curve(OLD6, pts, convert.racing_ids(OLD6))
        self.assertEqual([e["id"] for e in back], [0, 1, 2, 5, 3, 4])
        self.assertIsNone(line.nodes(back, orig))
        pts[3] = bl(3300, 0)
        nodes, _ = line.nodes(convert.racing_from_curve(OLD6, pts, convert.racing_ids(OLD6)), orig)
        self.assertEqual([n.x for n in nodes], [0, 1000, 2000, 3000, 0, 3300])
        self.assertEqual([(n.next, n.b) for n in nodes], [(n.next, n.b) for n in orig])

    def test_racing_entries_insert(self):
        pts = [bl(0, 0), bl(1000, 0), bl(1500, 0), bl(2000, 0), bl(3000, 0)]
        self.assertEqual([e.get("id") for e in convert.racing_entries(pts, self.KNOWN)], [0, 1, None, 2, 5])

    def test_racing_entries_delete(self):
        pts = [bl(0, 0), bl(2000, 0), bl(3000, 0)]
        self.assertEqual([e.get("id") for e in convert.racing_entries(pts, self.KNOWN)], [0, 2, 5])

    def test_racing_entries_first_is_id0(self):
        pts = [bl(100, 50), bl(1000, 0), bl(2000, 0)]
        out = convert.racing_entries(pts, self.KNOWN)
        self.assertEqual(out[0], {"id": 0, "x": 100, "y": 50, "z": 0})

    def test_racing_entries_moved_loses_id(self):
        pts = [bl(0, 0), bl(1001, 0), bl(2000, 0)]
        self.assertEqual([e.get("id") for e in convert.racing_entries(pts, self.KNOWN)], [0, None, 2])

    def test_racing_entries_duplicate_position_once(self):
        pts = [bl(0, 0), bl(1000, 0), bl(1000, 0)]
        self.assertEqual([e.get("id") for e in convert.racing_entries(pts, self.KNOWN)], [0, 1, None])


class StartTest(unittest.TestCase):
    def test_start_roundtrip(self):
        for s in ({"x": 9293, "y": 10240, "z": -4194, "angle": 0.0},
                  {"x": -500, "y": 7, "z": 12, "angle": 174.4},
                  {"x": 1, "y": 2, "z": 3, "angle": 270.0}):
            loc, rot = convert.start_pose({"start": s})
            loc = tuple(f32(c) for c in loc)
            errors = []
            self.assertEqual(convert.start_from_pose(loc, f32(rot), errors), s)
            self.assertEqual(errors, [])

    def test_start_pose_flips_y(self):
        loc, rot = convert.start_pose({"start": {"x": 1000, "y": 2000, "z": -3000, "angle": 90}})
        self.assertEqual(loc, (1.0, -2.0, 3.0))
        self.assertAlmostEqual(rot, -math.pi / 2)

    def test_start_pose_none_without_start(self):
        self.assertIsNone(convert.start_pose({}))

    def test_offsets_match_mmtrack(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
        from mmtrack import start
        self.assertEqual(convert.SLOT_OFFSETS, start.OFFSETS)

    def test_slot_locals(self):
        self.assertEqual(convert.slot_locals()[0], (0.014, 0.249, 0.0))

    def test_from_meshes_start_none_keeps(self):
        j = dict(track(), start={"x": 1, "y": 2, "z": 3, "angle": 4.0})
        self.assertEqual(convert.from_meshes(j, blenderize(convert.to_meshes(j, set(), {})))["start"], j["start"])

    def test_from_meshes_start_set(self):
        j = dict(track(), start={"x": 1, "y": 2, "z": 3, "angle": 4.0})
        out = convert.from_meshes(j, blenderize(convert.to_meshes(j, set(), {})),
                                  start=((2.0, -2.0, -3.0), -math.radians(90)))
        self.assertEqual(out["start"], {"x": 2000, "y": 2000, "z": 3000, "angle": 90.0})


DECOR = [{"name": "bogen", "faces": [
    {"v": [[0, 0, -100], [400, 0, -100], [400, 400, -100], [0, 400, -100]], "style": "0008_21a0",
     "uv": [[0, 128], [63, 128], [63, 191], [0, 191]]},
    {"v": [[0, 0, -100], [400, 0, -100], [400, 0, -500]], "style": "farbe:c05030"},
    {"v": [[0, 400, -100], [400, 400, -100], [400, 400, -500]], "style": "beleuchtet"},
    {"v": [[0, 0, -500], [0, 400, -500], [0, 400, -900]]},
    {"v": [[100, 0, -100], [500, 0, -100], [500, 400, -100], [100, 400, -100]], "style": "0008_21a0"}]}]


DRIVE = [{"name": "rampe", "faces": [
    {"v": [[0, 0, -100], [400, 0, -100], [400, 400, -300], [0, 400, -300]], "style": "0008_21a0",
     "uv": [[0, 128], [63, 128], [63, 191], [0, 191]]},
    {"v": [[400, 0, -100], [800, 0, -100], [800, 400, -100]], "style": "farbe:c05030"}],
    "visible": False, "spezial": "schanze", "material": 3}]


class DriveTest(unittest.TestCase):
    def setUp(self):
        self.j = dict(track(), befahrbar=copy.deepcopy(DRIVE))

    def test_drive_roundtrip(self):
        ms = blenderize(convert.drive_to_meshes(self.j))
        self.assertEqual([m.name for m in ms], ["mm_drive_rampe"])
        props = convert.drive_props(self.j)
        self.assertEqual(props, {"mm_drive_rampe": {"spezial": "schanze", "material": 3, "visible": False}})
        self.assertEqual(convert.drive_from_meshes(self.j, ms, props), DRIVE)

    def test_drive_roundtrip_every_special(self):
        for s in ("normal", "schanze", "schanze2", "schanze3", "toedlich"):
            j = dict(self.j, befahrbar=[dict(DRIVE[0], spezial=s)])
            ms = blenderize(convert.drive_to_meshes(j))
            self.assertEqual(convert.drive_from_meshes(j, ms, convert.drive_props(j)), j["befahrbar"])

    def test_drive_special_as_in_the_build(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
        from mmtrack import drive
        self.assertEqual(sorted(convert.DRIVE_SPECIAL), sorted(drive.SPEZIAL))

    def test_drive_props_bad_values(self):
        for bad in ({"spezial": "schanzee"}, {"spezial": 5}, {"spezial": None}, {"spezial": []}, {"material": "2"},
                    {"material": -1}, {"material": True}, {"material": 1.5}, {"material": None}, {"material": 2 ** 31}):
            j = dict(self.j, befahrbar=[dict(DRIVE[0], name="gut"), dict(DRIVE[0], **bad)])
            with self.assertRaises(convert.ConvertError) as c:
                convert.drive_props(j)
            self.assertEqual(len(c.exception.messages), 1)
            self.assertTrue(c.exception.messages[0].startswith("mm_drive_rampe: "), c.exception.messages)
        with self.assertRaises(convert.ConvertError) as c:
            convert.drive_props(dict(self.j, befahrbar=[dict(DRIVE[0], spezial="x", material=-1)]))
        self.assertEqual(len(c.exception.messages), 2)

    def test_drive_defaults(self):
        j = dict(track(), befahrbar=[{"faces": copy.deepcopy(DRIVE[0]["faces"])}])
        ms = blenderize(convert.drive_to_meshes(j))
        self.assertEqual(ms[0].name, "mm_drive_000")
        out = convert.drive_from_meshes(j, ms, convert.drive_props(j))
        self.assertEqual((out[0]["visible"], out[0]["spezial"], out[0]["material"]), (True, "normal", 0))
        out = convert.drive_from_meshes(j, ms, {})
        self.assertEqual((out[0]["visible"], out[0]["spezial"], out[0]["material"]), (True, "normal", 0))

    def test_drive_bad_props(self):
        ms = convert.drive_to_meshes(self.j)
        for bad in ({"spezial": "schanzee"}, {"material": -1}, {"material": True}, {"material": 1.5}):
            with self.assertRaises(convert.ConvertError) as c:
                convert.drive_from_meshes(self.j, ms, {"mm_drive_rampe": bad})
            self.assertIn("mm_drive_rampe", " ".join(c.exception.messages))

    def test_drive_section_roundtrip(self):
        for n in (0, 4):
            j = dict(self.j, befahrbar=[dict(DRIVE[0], section=n), dict(DRIVE[0], name="zwei")])
            ms = blenderize(convert.drive_to_meshes(j))
            self.assertEqual(convert.drive_from_meshes(j, ms, convert.drive_props(j)), j["befahrbar"])

    def test_drive_section_only_when_set(self):
        j = dict(self.j, befahrbar=[dict(DRIVE[0], section=None)])          # null: as without it, like the build
        props = convert.drive_props(j)
        self.assertNotIn("section", props["mm_drive_rampe"])
        self.assertNotIn("section", convert.drive_from_meshes(j, convert.drive_to_meshes(j), props)[0])

    def test_drive_bad_section(self):
        for bad in (True, False, 1.5, 1.0, "1", [], -1, 2 ** 31):
            j = dict(self.j, befahrbar=[dict(DRIVE[0], section=bad)])
            with self.assertRaises(convert.ConvertError) as c:
                convert.drive_props(j)
            self.assertEqual(c.exception.messages, ["mm_drive_rampe: section muss eine ganze Zahl ab 0 sein, die Nummer "
                                                    "einer Sektion, oder fehlen (%r)." % (bad,)])

    def test_drive_section_from_object(self):
        ms = convert.drive_to_meshes(self.j)
        out = convert.drive_from_meshes(self.j, ms, {"mm_drive_rampe": {"section": 2.0}})   # added in Blender: float
        self.assertEqual((out[0]["section"], type(out[0]["section"])), (2, int))
        for bad in (True, False, 1.5, "1", -1, float("nan")):
            with self.assertRaises(convert.ConvertError) as c:
                convert.drive_from_meshes(self.j, ms, {"mm_drive_rampe": {"section": bad}})
            self.assertEqual(c.exception.messages, ["mm_drive_rampe: mm_section muss eine ganze Zahl ab 0 sein (%r)." % bad])

    def test_drive_open_roundtrip(self):
        j = dict(self.j, befahrbar=[dict(DRIVE[0], offen=True, dicke=150), dict(DRIVE[0], name="zwei", section=2, offen=True, dicke=20),
                                    dict(DRIVE[0], name="drei")])
        props = convert.drive_props(j)
        self.assertEqual((props["mm_drive_rampe"]["offen"], props["mm_drive_rampe"]["dicke"]), (True, 150))
        self.assertFalse({"offen", "dicke"} & set(props["mm_drive_drei"]))
        out = convert.drive_from_meshes(j, blenderize(convert.drive_to_meshes(j)), props)
        by = {d["name"]: d for d in out}
        self.assertEqual([by[d["name"]] for d in j["befahrbar"]], j["befahrbar"])
        self.assertIs(by["rampe"]["offen"], True)

    def test_drive_open_default_thickness(self):
        j = dict(self.j, befahrbar=[dict(DRIVE[0], offen=True)])
        self.assertEqual(convert.drive_props(j)["mm_drive_rampe"]["dicke"], 100)
        out = convert.drive_from_meshes(j, convert.drive_to_meshes(j), {"mm_drive_rampe": {"offen": 1}})
        self.assertEqual((out[0]["offen"], out[0]["dicke"]), (True, 100))

    def test_drive_closed_writes_neither(self):
        j = dict(self.j, befahrbar=[dict(DRIVE[0], offen=False, dicke=150)])
        props = convert.drive_props(j)
        self.assertEqual(props["mm_drive_rampe"]["dicke"], 150)             # kept on the object for switching on
        ms = convert.drive_to_meshes(j)
        self.assertEqual(convert.drive_from_meshes(j, ms, props), DRIVE)
        for off in (None, 0, 0.0, False):
            for dicke in (None, 150, True, "x", 19, float("nan")):          # off: not checked, not written
                out = convert.drive_from_meshes(j, ms, {"mm_drive_rampe": {"offen": off, "dicke": dicke}})
                self.assertFalse({"offen", "dicke"} & set(out[0]))

    def test_drive_bad_open_in_the_json(self):
        for bad in (1, 0, 1.0, "ja", None, []):
            with self.assertRaises(convert.ConvertError) as c:
                convert.drive_props(dict(self.j, befahrbar=[dict(DRIVE[0], offen=bad)]))
            self.assertEqual(c.exception.messages, ["Befahrbar rampe: offen muss true oder false sein."])
        for offen in ({"offen": True}, {"offen": False}, {}):               # checked without "offen", too
            for bad in (True, False, "100", 19, 1001, 100.0, 100.5, None, []):
                with self.assertRaises(convert.ConvertError) as c:
                    convert.drive_props(dict(self.j, befahrbar=[dict(DRIVE[0], dicke=bad, **offen)]))
                self.assertEqual(c.exception.messages,
                                 ["Befahrbar rampe: dicke muss eine ganze Zahl von 20 bis 1000 sein."])
        with self.assertRaises(convert.ConvertError) as c:
            convert.drive_props(dict(self.j, befahrbar=[dict(DRIVE[0], offen="ja", dicke=19)]))
        self.assertEqual(len(c.exception.messages), 2)

    def test_drive_bad_open_named_as_in_the_build(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
        from mmtrack import drive
        for name in ({}, {"name": None}, {"name": 5}, {"name": ""}, {"name": "x"}):
            d = dict({"faces": DRIVE[0]["faces"], "offen": 1, "dicke": 19}, **name)
            with self.assertRaises(convert.ConvertError) as c:
                convert.drive_props(dict(self.j, befahrbar=[DRIVE[0], d]))
            where = drive._where(2, d)
            self.assertEqual(c.exception.messages, [where + ": offen muss true oder false sein.",
                                                    where + ": dicke muss eine ganze Zahl von 20 bis 1000 sein."])
        self.assertEqual(drive._where(2, {}), "Befahrbar 2")

    def test_drive_open_from_object(self):
        ms = convert.drive_to_meshes(self.j)

        def export(**p):
            return convert.drive_from_meshes(self.j, ms, {"mm_drive_rampe": p})[0]
        for on in (1, 1.0, True):
            for dicke, want in ((20, 20), (150.0, 150), (100.0, 100), (1000, 1000)):
                e = export(offen=on, dicke=dicke)
                self.assertIs(e["offen"], True)
                self.assertEqual((e["dicke"], type(e["dicke"])), (want, int))
        for bad in (2, -1, 0.5, "ja", "1", "", [], float("nan")):
            with self.assertRaises(convert.ConvertError) as c:
                export(offen=bad)
            self.assertEqual(c.exception.messages, ["mm_drive_rampe: mm_offen muss 0 oder 1 sein (%r)." % (bad,)])
        for bad in (True, False, "100", 19, 19.0, 1001, 100.5, [], float("nan"), float("inf")):
            with self.assertRaises(convert.ConvertError) as c:
                export(offen=1, dicke=bad)
            self.assertEqual(c.exception.messages,
                             ["mm_drive_rampe: mm_dicke muss eine ganze Zahl von 20 bis 1000 sein (%r)." % (bad,)])

    def test_drive_same_names(self):
        es = [dict(DRIVE[0], name=n, material=i, section=i) for i, n in enumerate(("a", "a.001", "a", "a"))]
        j = dict(self.j, befahrbar=es)
        ms, props = convert.drive_to_meshes(j), convert.drive_props(j)
        names = ["mm_drive_a", "mm_drive_a.001", "mm_drive_a.002", "mm_drive_a.003"]
        self.assertEqual([m.name for m in ms], names)
        self.assertEqual([props[n]["material"] for n in names], [0, 1, 2, 3])
        out = convert.drive_from_meshes(j, ms, props)
        self.assertEqual(out, [dict(e, name=n) for e, n in zip(es, ("a", "a.001", "a.002", "a.003"))])
        j = dict(j, befahrbar=out)                                          # and then stays as it is
        self.assertEqual(convert.drive_from_meshes(j, convert.drive_to_meshes(j), convert.drive_props(j)), out)

    def test_drive_name_like_a_missing_one(self):
        j = dict(self.j, befahrbar=[dict(DRIVE[0], name="001"), dict(DRIVE[0], name="")])
        self.assertEqual([m.name for m in convert.drive_to_meshes(j)], ["mm_drive_001", "mm_drive_001.001"])
        self.assertEqual(len(convert.drive_props(j)), 2)

    def test_drive_same_name_in_messages(self):
        j = dict(self.j, befahrbar=[DRIVE[0], dict(DRIVE[0], spezial="x")])
        with self.assertRaises(convert.ConvertError) as c:
            convert.drive_props(j)
        self.assertTrue(c.exception.messages[0].startswith("mm_drive_rampe: "))   # as in track.json

    def test_drive_unprefixed_object_of_the_same_name(self):
        """Renamed in Blender: "aplateau" beside "mm_drive_aplateau"; the prefixed one keeps the name."""
        a = convert.drive_to_meshes(dict(self.j, befahrbar=[dict(DRIVE[0], name="aplateau")]))[0]
        b = copy.deepcopy(a)
        b.name = "aplateau"
        out = convert.drive_from_meshes(self.j, [a, b], {a.name: {"material": 1}, b.name: {"material": 2}})
        self.assertEqual([(d["name"], d["material"]) for d in out], [("aplateau.001", 2), ("aplateau", 1)])

    def test_from_meshes_drive_none_keeps(self):
        out = convert.from_meshes(self.j, blenderize(convert.to_meshes(self.j, set(), {})))
        self.assertEqual(out["befahrbar"], DRIVE)

    def test_from_meshes_drive_set(self):
        ms = blenderize(convert.drive_to_meshes(self.j))
        out = convert.from_meshes(self.j, blenderize(convert.to_meshes(self.j, set(), {})), drive=(ms, convert.drive_props(self.j)))
        self.assertEqual(out["befahrbar"], DRIVE)
        out = convert.from_meshes(self.j, blenderize(convert.to_meshes(self.j, set(), {})), drive=([], {}))
        self.assertEqual(out["befahrbar"], [])

    def test_from_meshes_empty_drive_no_key(self):
        j = track()
        out = convert.from_meshes(j, blenderize(convert.to_meshes(j, set(), {})), drive=([], {}))
        self.assertNotIn("befahrbar", out)


class UniqueNamesTest(unittest.TestCase):
    def test_unique_names_stay(self):
        for names in ([], ["b", "a", "a.001", "A"], ["x" * 300, "ä"]):
            self.assertEqual(convert.unique_names(names), names)

    def test_number_free_in_the_whole_list(self):
        self.assertEqual(convert.unique_names(["a", "a", "a.001", "a"]), ["a", "a.002", "a.001", "a.003"])
        self.assertEqual(convert.unique_names(["a.001", "a.001"]), ["a.001", "a.002"])

    def test_limit_in_bytes(self):
        u = "ä" * 40                                                        # 80 bytes
        got = convert.unique_names([u, u, "x" * 63, "x" * 64], 63)
        self.assertEqual(got, ["ä" * 31, "ä" * 29 + ".001", "x" * 63, "x" * 59 + ".001"])
        self.assertTrue(all(len(n.encode()) <= 63 for n in got))

    def test_name_that_fits_keeps_it(self):
        self.assertEqual(convert.unique_names(["x" * 70, "x" * 63], 63), ["x" * 59 + ".001", "x" * 63])


class DecorTest(unittest.TestCase):
    def setUp(self):
        self.j = dict(track(), decor=copy.deepcopy(DECOR))

    def test_decor_same_names(self):
        es = [dict(DECOR[0], faces=[f]) for f in DECOR[0]["faces"][:3]]
        ms = blenderize(convert.decor_to_meshes(dict(self.j, decor=es)))
        self.assertEqual([m.name for m in ms], ["mm_decor_bogen", "mm_decor_bogen.001", "mm_decor_bogen.002"])
        self.assertEqual(convert.decor_from_meshes(self.j, ms),
                         [dict(e, name=n) for e, n in zip(es, ("bogen", "bogen.001", "bogen.002"))])

    def test_decor_unprefixed_object_of_the_same_name(self):
        a = convert.decor_to_meshes(self.j)[0]
        b = copy.deepcopy(a)
        b.name = "bogen"
        self.assertEqual([d["name"] for d in convert.decor_from_meshes(self.j, [a, b])], ["bogen.001", "bogen"])

    def test_long_names_same_for_mesh_and_props(self):
        j = dict(self.j, befahrbar=[dict(DRIVE[0], name="x" * 80, material=i) for i in range(2)])
        for limit in (63, 255):
            names = [m.name for m in convert.drive_to_meshes(j, limit)]
            self.assertEqual(names, list(convert.drive_props(j, limit)))
            self.assertEqual(len(set(names)), 2)
            self.assertTrue(all(len(n) <= limit for n in names))

    def test_decor_roundtrip(self):
        ms = blenderize(convert.decor_to_meshes(self.j))
        self.assertEqual([m.name for m in ms], ["mm_decor_bogen"])
        self.assertEqual(convert.decor_from_meshes(self.j, ms), DECOR)

    def test_decor_material_styles(self):
        m = convert.decor_to_meshes(self.j)[0]
        self.assertEqual(m.material, ["mm_tex_0008_21a0", "mm_farbe_c05030", "mm_beleuchtet", None,
                                      "mm_tex_0008_21a0"])

    def test_decor_default_uv_stays_implicit(self):
        m = convert.decor_to_meshes(self.j)[0]
        self.assertIsNotNone(m.uv[4])            # the rect laid once, so Blender shows it
        self.assertNotIn("uv", convert.decor_from_meshes(self.j, [m])[0]["faces"][4])

    def test_decor_unknown_material_error(self):
        m = convert.decor_to_meshes(self.j)[0]
        m.material[1] = "Material.001"
        with self.assertRaises(convert.ConvertError) as c:
            convert.decor_from_meshes(self.j, [m])
        self.assertIn("Material.001", " ".join(c.exception.messages))

    def test_decor_ngon_and_nonplanar_split(self):
        m = convert.MeshData("mm_decor_x")
        m.verts = [convert.to_blender(p) for p in
                   [(0, 0, 0), (400, 0, 0), (500, 300, 0), (200, 500, 0), (-100, 300, 0),
                    (0, 0, -1000), (400, 0, -1000), (400, 400, -1200), (0, 400, -1000)]]
        m.faces = [[0, 1, 2, 3, 4], [5, 6, 7, 8]]
        m.uv = [None, None]
        m.material = [None, None]
        faces = convert.decor_from_meshes({}, [m])[0]["faces"]
        self.assertEqual([len(f["v"]) for f in faces], [3, 3, 3, 3, 3])
        self.assertEqual(faces[0]["v"], [[0, 0, 0], [400, 0, 0], [500, 300, 0]])

    def test_decor_unit_square_uv_inside_rect(self):
        m = convert.decor_to_meshes(self.j)[0]
        m.uv[0] = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        uv = convert.decor_from_meshes(self.j, [m])[0]["faces"][0].get("uv")
        u0, v0, w, h = self.j["textures"]["0008_21a0"]["rect"]
        self.assertTrue(uv is None or all(u0 <= u < u0 + w and v0 <= v < v0 + h for u, v in uv), uv)

    def test_from_meshes_decor_none_keeps(self):
        out = convert.from_meshes(self.j, blenderize(convert.to_meshes(self.j, set(), {})))
        self.assertEqual(out["decor"], DECOR)

    def test_from_meshes_decor_set(self):
        out = convert.from_meshes(self.j, blenderize(convert.to_meshes(self.j, set(), {})), decor=[])
        self.assertEqual(out["decor"], [])


def block_tuples(meshes, height=None):
    """MeshData of blocks -> what ops.collect hands to convert (name, verts, faces, height)."""
    return [(m.name, [tuple(f32(c) for c in v) for v in m.verts], m.faces, height) for m in meshes]


class BlocksTest(unittest.TestCase):
    def test_blocks_roundtrip(self):
        j = track()
        j["blocks"] = [{"polygon": [[0, 0], [1000, 0], [1000, 500], [0, 500]], "height": 900}]
        meshes = convert.blocks_to_meshes(j)
        self.assertEqual([m.name for m in meshes], ["mm_block_000"])
        self.assertEqual(convert.blocks_from_meshes(block_tuples(meshes, 900)), j["blocks"])

    def test_block_without_height_has_no_height(self):
        j = track()
        j["blocks"] = [{"polygon": [[0, 0], [1000, 0], [1000, 500]]}]
        self.assertEqual(convert.blocks_from_meshes(block_tuples(convert.blocks_to_meshes(j))), j["blocks"])

    def test_block_z_on_section_floor(self):
        j = track()
        j["blocks"] = [{"polygon": [[0, 0], [1000, 0], [1000, 500]], "section": 1}]
        m = convert.blocks_to_meshes(j)[0]
        self.assertEqual(min(v[2] for v in m.verts), 4.194)               # the solid stands on the floor

    def test_two_faces_two_blocks(self):
        verts = [(0, 0, 0), (1, 0, 0), (1, -1, 0), (3, 0, 0), (4, 0, 0), (4, -1, 0)]
        got = convert.blocks_from_meshes([("Plane", verts, [[0, 1, 2], [3, 4, 5]], None)])
        self.assertEqual(got, [{"polygon": [[0, 0], [1000, 0], [1000, 1000]]},
                               {"polygon": [[3000, 0], [4000, 0], [4000, 1000]]}])

    def test_height_not_int_rejected(self):
        with self.assertRaises(convert.ConvertError) as cm:
            convert.blocks_from_meshes([("Plane", [(0, 0, 0), (1, 0, 0), (1, 1, 0)], [[0, 1, 2]], 1.5)])
        self.assertIn("mm_height", str(cm.exception))

    def test_cube_gives_one_block(self):
        # a solid drawn as obstacle: side faces have no area in x/y, top and bottom are the same footprint
        v = [(x, y, z) for z in (0, 1) for y in (0, -1) for x in (0, 1)]
        faces = [[0, 1, 3, 2], [4, 5, 7, 6], [0, 1, 5, 4], [2, 3, 7, 6], [0, 2, 6, 4], [1, 3, 7, 5]]
        got = convert.blocks_from_meshes([("Wuerfel", v, faces, None)])
        self.assertEqual(got, [{"polygon": [[0, 0], [1000, 0], [1000, 1000], [0, 1000]]}])

    def test_whole_float_height_accepted(self):
        got = convert.blocks_from_meshes([("Plane", [(0, 0, 0), (1, 0, 0), (1, 1, 0)], [[0, 1, 2]], 754.0)])
        self.assertEqual(got[0]["height"], 754)
        self.assertIs(type(got[0]["height"]), int)

    def test_from_meshes_takes_blocks(self):
        j = track()
        meshes = blenderize(convert.to_meshes(j, [], {}))
        new = convert.from_meshes(j, meshes, blocks=[("Hindernis", [(0, 0, 0), (1, 0, 0), (1, -1, 0)], [[0, 1, 2]], 300)])
        self.assertEqual(new["blocks"], [{"polygon": [[0, 0], [1000, 0], [1000, 1000]], "height": 300}])

    def test_block_style_roundtrip(self):
        j = track()
        j["blocks"] = [{"polygon": [[0, 0], [1000, 0], [1000, 500]], "style": "0015_7fc0"}]
        t = [m + ("0015_7fc0", None) for m in block_tuples(convert.blocks_to_meshes(j))]
        self.assertEqual(convert.blocks_from_meshes(t), j["blocks"])

    def test_color_style_roundtrip(self):
        j = track()
        j["blocks"] = [{"polygon": [[0, 0], [1000, 0], [1000, 500]], "style": "farbe:c05030"}]
        t = [m + ("farbe:c05030", None) for m in block_tuples(convert.blocks_to_meshes(j))]
        self.assertEqual(convert.blocks_from_meshes(t), j["blocks"])

    def test_color_preview(self):
        name, rgba = convert.color_preview("farbe:FF8000")
        self.assertEqual(name, "mm_farbe_ff8000")
        self.assertEqual(rgba[0], 1.0)
        self.assertAlmostEqual(rgba[1], ((128 / 255 + 0.055) / 1.055) ** 2.4, places=6)   # sRGB -> linear
        self.assertEqual(rgba[2], 0.0)
        self.assertEqual(rgba[3], 1.0)
        self.assertIsNone(convert.color_preview("beleuchtet"))
        self.assertIsNone(convert.color_preview("farbe:zz"))

    def test_color_style_name(self):
        self.assertEqual(convert.color_style((0.7529, 0.3137, 0.0)), "farbe:c05000")
        self.assertEqual(convert.color_style((1.2, -0.1, 0.5)), "farbe:ff0080")

    def test_invisible_roundtrip(self):
        j = track()
        j["blocks"] = [{"polygon": [[0, 0], [1000, 0], [1000, 500]], "visible": False}]
        meshes = convert.blocks_to_meshes(j)
        self.assertEqual(len(meshes[0].faces), 1)                         # invisible: flat footprint
        t = [m + (None, 0) for m in block_tuples(meshes)]
        self.assertEqual(convert.blocks_from_meshes(t), j["blocks"])

    def test_visible_flag_one_is_default(self):
        t = [("P", [(0, 0, 0), (1, 0, 0), (1, -1, 0)], [[0, 1, 2]], None, None, 1)]
        self.assertEqual(convert.blocks_from_meshes(t), [{"polygon": [[0, 0], [1000, 0], [1000, 1000]]}])

    def test_bad_visible_and_style_rejected(self):
        for extra, word in (((None, 2), "mm_visible"), ((5, None), "mm_style")):
            with self.assertRaises(convert.ConvertError) as cm:
                convert.blocks_from_meshes([("P", [(0, 0, 0), (1, 0, 0), (1, -1, 0)], [[0, 1, 2]], None) + extra])
            self.assertIn(word, str(cm.exception))

    def test_preview_solid_exports_footprint(self):
        j = track()
        ring = [[0, 0], [1000, 0], [1000, 500], [0, 500]]
        j["blocks"] = [{"polygon": ring, "height": 900}]
        m = convert.blocks_to_meshes(j)[0]
        self.assertEqual(len(m.verts), 8)
        self.assertEqual(len(m.faces), 4 + 2)                             # sides, bottom, top
        zs = sorted({round(v[2], 3) for v in m.verts})
        self.assertEqual(round(zs[1] - zs[0], 3), 0.9)
        self.assertEqual(convert.blocks_from_meshes(block_tuples([m], 900)), j["blocks"])

    def test_solid_with_moved_top_corner_rejected(self):
        j = track()
        j["blocks"] = [{"polygon": [[0, 0], [1000, 0], [1000, 500], [0, 500]]}]
        m = convert.blocks_to_meshes(j)[0]
        x, y, z = m.verts[1]
        m.verts[1] = (x + 0.5, y, z)                                     # top corner only
        with self.assertRaises(convert.ConvertError) as cm:
            convert.blocks_from_meshes(block_tuples([m]))
        self.assertIn("Ober- und Unterseite", str(cm.exception))

    def test_import_bad_height_type_does_not_crash(self):
        j = track()
        j["blocks"] = [{"polygon": [[0, 0], [1000, 0], [1000, 500]], "height": "754"}]
        m = convert.blocks_to_meshes(j)[0]
        self.assertEqual(len(m.faces), 1 + 1 + 3)

    def test_unknown_mesh_hints_mm_block(self):
        j = track()
        meshes = blenderize(convert.to_meshes(j, [], {})) + [convert.MeshData("Plane")]
        with self.assertRaises(convert.ConvertError) as cm:
            convert.from_meshes(j, meshes)
        self.assertIn("mm_block", str(cm.exception))


def on_ground(*planes):
    """What ops gives assign_floors for the original ground: (x, y) -> heights. planes: (z, x0, y0, x1, y1)."""
    return lambda x, y: [z for z, x0, y0, x1, y1 in planes if x0 <= x <= x1 and y0 <= y <= y1]


def deck(name, x0, y0, x1, y1, z0, z1=None):
    """A "befahrbar" entry of one face, seen from above as Blender exports it; z0 at y0, z1 at y1."""
    z1 = z0 if z1 is None else z1
    return {"name": name, "faces": [{"v": [[x0, y0, z0], [x0, y1, z1], [x1, y1, z1], [x1, y0, z0]]}]}


def rect(x0, y0, x1, y1, **kw):
    return dict({"polygon": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]}, **kw)


class StandTest(unittest.TestCase):
    """Which own floor an obstacle stands on (assign_floors) and where the import puts it."""
    GROUND = staticmethod(on_ground((0, -5000, -5000, 5000, 5000)))
    PLATE = deck("platte", 0, 0, 1000, 1000, -1000)
    RAMP = deck("rampe", 0, 1000, 1000, 2000, -1000, -350)        # 33 degrees

    def setUp(self):
        _core_images()                                            # puts mmtrack on sys.path

    def boden(self, block, foot, *entries, floors=GROUND):
        """The "boden" given to the block with its lower edge at this height (or these, one per corner)."""
        foot = foot if isinstance(foot, list) else [foot] * len(block["polygon"])
        said = convert.assign_floors([block], [foot], list(entries), floors)
        self.assertEqual(said, ["Hindernis 1: steht auf %s." % block["boden"]] if "boden" in block else [])
        return block.get("boden")

    def test_on_the_plate(self):
        for foot, want in ((-1000, "platte"), (-1100, "platte"), (-1101, None), (-900, "platte"), (-899, None)):
            self.assertEqual(self.boden(rect(100, 100, 400, 400), foot, self.PLATE), want, foot)

    def test_under_the_bridge_and_beside_it(self):
        self.assertIsNone(self.boden(rect(100, 100, 400, 400), 0, self.PLATE))
        self.assertIsNone(self.boden(rect(1000, 100, 1400, 400), -1000, self.PLATE))      # shares an edge only
        self.assertIsNone(self.boden(rect(998, 100, 1400, 400), -1000, self.PLATE))       # as for the build

    def test_level_edge_on_a_ramp(self):
        for foot in (-1000, -700, -350, -250):
            self.assertEqual(self.boden(rect(100, 1000, 400, 2000), foot, self.PLATE, self.RAMP), "rampe", foot)
        self.assertIsNone(self.boden(rect(100, 1000, 400, 2000), -249, self.PLATE, self.RAMP))

    def test_low_plateau(self):
        low = deck("flach", 0, 0, 1000, 1000, -50)
        for foot, want in ((0, None), (-25, None), (-26, "flach"), (-50, "flach")):       # a tie: the original ground
            self.assertEqual(self.boden(rect(100, 100, 400, 400), foot, low), want, foot)

    def test_foot_of_a_ramp(self):
        ramp = deck("rampe", 0, 0, 1000, 1000, 0, -600)
        block = rect(100, 0, 400, 500)
        self.assertIsNone(self.boden(dict(block), 0, ramp))                               # on the ground below it
        self.assertEqual(self.boden(dict(block), [0, 0, -300, -300], ramp), "rampe")      # follows the ramp

    def test_original_road_above_the_plane(self):
        both = on_ground((0, -5000, -5000, 5000, 5000), (-500, -5000, -5000, 5000, 5000))
        low = deck("flach", 0, 0, 1000, 1000, -550)
        self.assertIsNone(self.boden(rect(100, 100, 400, 400), -500, low, floors=both))
        self.assertEqual(self.boden(rect(100, 100, 400, 400), -550, low, floors=both), "flach")

    def test_original_road_under_a_part_of_it(self):
        # the road joins the plate at its height: only the ground far below holds the whole obstacle
        road = on_ground((0, -5000, -5000, 5000, 5000), (-1000, 1000, 0, 2000, 1000))
        self.assertEqual(self.boden(rect(800, 100, 1000, 400), -1000, self.PLATE, floors=road), "platte")
        self.assertEqual(self.boden(rect(800, 100, 1200, 400), -1000, self.PLATE, floors=road), "platte")

    def test_refused_by_the_build_but_named(self):
        self.assertEqual(self.boden(rect(800, 100, 1200, 400), -1000, self.PLATE), "platte")          # over the edge
        both = {"name": "bruecke", "faces": self.PLATE["faces"] + self.RAMP["faces"]}
        self.assertEqual(self.boden(rect(100, 800, 400, 1200), -1000, both), "bruecke")               # over the bend

    def test_nearer_one_then_the_earlier(self):
        up, down = deck("oben", 0, 0, 1000, 1000, -1100), deck("unten", 0, 0, 1000, 1000, -1000)
        self.assertEqual(self.boden(rect(100, 100, 400, 400), -1051, down, up), "oben")
        self.assertEqual(self.boden(rect(100, 100, 400, 400), -1049, up, down), "unten")
        self.assertEqual(self.boden(rect(100, 100, 400, 400), -1050, up, down), "oben")

    def test_section_by_hand_wins(self):
        self.assertIsNone(self.boden(rect(100, 100, 400, 400, section=0), -1000, self.PLATE))

    def test_nothing_to_find(self):
        cross = {"polygon": [[100, 100], [400, 400], [400, 100], [100, 400]]}             # the build reports it
        self.assertIsNone(self.boden(cross, -1000, self.PLATE))
        block = rect(100, 100, 400, 400)
        self.assertEqual(convert.assign_floors([block], [None], [self.PLATE], self.GROUND), [])       # height unknown
        self.assertEqual(convert.assign_floors([block], [[-1000] * 4], None, self.GROUND), [])
        self.assertNotIn("boden", block)

    def test_names_of_the_objects(self):
        blocks = [rect(100, 100, 200, 200), rect(300, 300, 400, 400), rect(500, 500, 600, 600)]
        said = convert.assign_floors(blocks, [[-1000] * 4] * 3, [self.PLATE], self.GROUND, ["Kiste", "Kiste", "Fass"])
        self.assertEqual(said, ["Kiste: steht auf platte.", "Fass: steht auf platte."])

    def test_lower_edge_off_the_floor(self):
        block = {"polygon": [[0, 0], [100, 0], [100, 100], [0, 100]]}

        def said(foot, low=0, **more):
            return convert.off_floor([dict(block, **more)], [foot], [low], ["Klotz"])
        for z, words in ((-512, "512 über"), (-101, "101 über"), (101, "101 unter")):
            self.assertEqual([m[:m.index(";")] for m in said([z] * 4)], [
                "Klotz: Die Unterkante liegt %s dem Boden, auf den der Build das Hindernis stellt (z 0)" % words])
        for z in (-100, 0, 100):
            self.assertEqual(said([z] * 4), [])
        self.assertEqual(said([-300, 200, 200, -300]), [])                      # slanted, passes the floor
        self.assertEqual(said(None) + said([-512] * 4, None) + said([-512] * 4, boden="Platte"), [])

    def test_feet_from_the_meshes(self):
        v = [(x, y, z) for z in (0.5, 1.5) for y in (0, -1) for x in (0, 1)]
        faces = [[4, 5, 7, 6], [0, 1, 3, 2], [0, 1, 5, 4], [2, 3, 7, 6], [0, 2, 6, 4], [1, 3, 7, 5]]
        flat = [(0, 0, 1), (1, 0, 1), (1, -1, 2), (3, 0, 0), (4, 0, 0), (4, -1, 0)]
        feet = []
        convert.blocks_from_meshes([("b", v, faces, None), ("a", flat, [[0, 1, 2], [3, 4, 5]], None)], feet)
        self.assertEqual(feet, [("a", [-1000, -1000, -2000], -2000), ("a", [0, 0, 0], 0), ("b", [-500] * 4, -1500)])

    def again(self, j, planes, floors, **kw):
        """The blocks after import and export."""
        meshes, feet = convert.blocks_to_meshes(j, planes), []
        tuples = [t + (b.get("style"), 0 if b.get("visible") is False else None)
                  for m, b in zip(meshes, j["blocks"]) for t in block_tuples([m], b.get("height"))]
        out = convert.blocks_from_meshes(tuples, feet)
        convert.assign_floors(out, [f[1] for f in feet], j.get("befahrbar"), floors, **kw)
        return out

    def test_roundtrip(self):
        ramp = deck("rampe", 0, 1000, 1000, 2000, -1000, 0)
        ramp2 = deck("quer", 2000, 0, 3007, 1013, 0, -377)
        j = dict(track(), befahrbar=[self.PLATE, ramp, ramp2], floors=[{"section": 0, "index": 0, "z": -1000},
                                                                       {"section": 1, "index": 0, "z": 0}])
        j["blocks"] = [rect(100, 100, 400, 400, height=300, boden="platte"), rect(100, 1700, 400, 2000, boden="rampe"),
                       rect(100, 1700, 400, 2000, boden="rampe", visible=False), rect(2003, 0, 2500, 400, boden="quer"),
                       rect(100, 100, 400, 400), rect(100, 1700, 400, 2000, visible=False),
                       rect(800, 100, 1200, 400, boden="platte"), rect(2800, 0, 3100, 400, boden="quer")]
        # the obstacles on the ground name no section, and the first floor is as high as the plate
        planes = [(0, -1000, 8000, 0, 9000, 1000), (1, 0, -5000, -5000, 5000, 5000)]
        floors = on_ground(*[p[1:] for p in planes])
        self.assertEqual(self.again(j, planes, floors), j["blocks"])
        named = copy.deepcopy(j)
        named["befahrbar"][0]["name"] = "neu"
        meshes, feet = convert.blocks_to_meshes(j, planes), []
        out = convert.blocks_from_meshes(block_tuples(meshes[:1], 300), feet)
        self.assertEqual(convert.assign_floors(out, [f[1] for f in feet], named["befahrbar"], floors),
                         ["Hindernis 1: steht auf neu."])

    def test_import_on_a_ramp(self):
        j = dict(track(), befahrbar=[deck("rampe", 0, 0, 1000, 1200, 0, -600)],
                 blocks=[rect(100, 300, 400, 600, height=200, boden="rampe")])
        m = convert.blocks_to_meshes(j)[0]
        got = [convert.from_blender(v, "", []) for v in m.verts]
        self.assertEqual([p[2] for p in got], [-500] * 4 + [-150, -150, -300, -300])

    OLD_DISC = [{"section": 0, "index": 0, "z": 0}]

    def older(self, j, blocks, *heights):
        """known_feet of a scene from an older import: which of the blocks, level at the heights, keep theirs."""
        feet = [[z] * len(b["polygon"]) for b, z in zip(blocks, heights)]
        got = convert.known_feet(j, dict(j, blocks=blocks), feet, self.OLD_DISC)
        self.assertTrue(all(g is None or g == f for g, f in zip(got, feet)))
        return [g is not None for g in got]

    def test_scene_of_an_older_import(self):
        # it put every obstacle on the first floor, whatever lies there; the floor was lowered since and exported
        j = dict(track(), floors=[{"section": 0, "index": 0, "z": 500}], blocks=[rect(100, 100, 400, 400)])
        same, moved, new = rect(100, 100, 400, 400), rect(500, 100, 800, 400), rect(600, 600, 700, 700)
        self.assertEqual(self.older(j, [same, same, same], 0, 500, 77), [False] * 3)      # its outline is there
        self.assertEqual(self.older(j, [moved, moved], 0, 500), [False] * 2)              # as high as a floor
        self.assertEqual(self.older(j, [new, new], -1, -1000), [True] * 2)
        slant = convert.known_feet(j, dict(j, blocks=[new]), [[0, 0, 0, 1]], self.OLD_DISC)
        self.assertEqual(slant, [[0, 0, 0, 1]])
        lowered = dict(j, blocks=[new], floors=[{"section": 0, "index": 0, "z": -1000}])  # in this export
        self.assertEqual(convert.known_feet(j, lowered, [[-1000] * 4], self.OLD_DISC), [None])

    def test_older_scene_exported_twice(self):
        j = dict(track(), floors=[{"section": 0, "index": 0, "z": 0}], blocks=[rect(100, 100, 400, 400)],
                 befahrbar=[self.PLATE])
        for _ in range(2):
            blocks = [rect(100, 100, 400, 400), rect(600, 600, 700, 700), rect(700, 100, 800, 200),
                      rect(700, 100, 800, 200)]
            new = dict(j, blocks=blocks)
            feet = [[-1000] * 4, [-1000] * 4, [-1000] * 4, [0] * 4]
            convert.assign_floors(blocks, convert.known_feet(j, new, feet, self.OLD_DISC), [self.PLATE], self.GROUND)
            self.assertEqual([b.get("boden") for b in blocks], [None, "platte", "platte", None])
            j = new

    def test_refused_boden_keeps_its_name(self):
        # over the joint of two objects at the same height: both are as near
        for boden in ("platte", "rampe"):
            before = [rect(100, 800, 400, 1200, boden=boden)]
            blocks = [rect(100, 800, 400, 1200)]
            convert.assign_floors(blocks, [[-1000] * 4], [self.PLATE, self.RAMP], self.GROUND, before=before)
            self.assertEqual(blocks, before)
        # as high as the original ground: kept only where the build refuses it
        flush = deck("flach", 0, 0, 1000, 1000, 0)
        for x, want in ((800, "flach"), (100, None)):
            blocks, before = [rect(x, 100, x + 400, 400)], [rect(x, 100, x + 400, 400, boden="flach")]
            convert.assign_floors(blocks, [[0] * 4], [flush], self.GROUND, before=before)
            self.assertEqual(blocks[0].get("boden"), want)

    def test_boden_that_the_next_export_loses(self):
        j = dict(track(), befahrbar=[self.PLATE], blocks=[
            rect(100, 100, 400, 400, boden="platte"), rect(100, 100, 400, 400, boden="weg"), rect(1, 1, 9, 9),
            rect(3000, 100, 3400, 400, boden="platte"), rect(800, 100, 1200, 400, boden="platte"),
            {"polygon": [[100, 100], [400, 400], [400, 100], [100, 400]], "boden": "platte"}])
        got = convert.lost_floors(j)
        self.assertEqual([m.split(":")[0] for m in got], ["Hindernis 2", "Hindernis 4", "Hindernis 6"])
        self.assertIn("Den Boden weg gibt es nicht. ", got[0])
        self.assertIn("liegt nicht ganz auf platte; verschieben oder kleiner machen. ", got[1])
        self.assertTrue(all("beim nächsten Export verloren" in m for m in got))

    def pierced(self, block, foot, top=None, **kw):
        return convert.pierced([block], [[foot] * 4], [foot if top is None else top], [self.PLATE, self.RAMP], ["Kiste"])

    def test_body_through_a_floor(self):
        text = ["Kiste: ragt durch platte, steht aber nicht darauf. Unterkante auf platte setzen, wenn es darauf "
                "stehen soll."]
        block = rect(100, 100, 400, 400, height=300)
        self.assertEqual(self.pierced(block, -701), text)
        self.assertEqual(self.pierced(block, -700), [])                                   # ends at the floor
        self.assertEqual(self.pierced(block, -1000), [])
        self.assertEqual(self.pierced(dict(block, boden="platte"), -950), [])
        self.assertEqual(self.pierced(rect(100, 100, 400, 400), -300), text)              # the usual height
        self.assertEqual(self.pierced(rect(100, 100, 400, 400), 0, -2000), text)          # a cube around the floor
        self.assertEqual(self.pierced(rect(100, 2100, 400, 2400), 0, -2000), [])
        self.assertEqual(convert.pierced([block], [None], [0], [self.PLATE], ["Kiste"]), [])

    def test_same_outline_at_two_heights(self):
        flat = [(x, y, z) for z in (0, 1) for x, y in ((0, 0), (1, 0), (1, -1))]
        hints, feet = [], []
        got = convert.blocks_from_meshes([("Paar", flat, [[0, 1, 2], [3, 4, 5]], None)], feet, hints)
        self.assertEqual((len(got), feet), (1, [("Paar", [0, 0, 0], -1000)]))
        self.assertEqual(hints, ["Paar: hat denselben Umriss in mehreren Höhen; nur das unterste Hindernis bleibt. "
                                 "Für die anderen eigene Objekte nehmen."])
        hints = []
        convert.blocks_from_meshes([("Doppelt", flat, [[0, 1, 2], [2, 1, 0]], None)], None, hints)
        m = convert.blocks_to_meshes(dict(track(), blocks=[rect(0, 0, 100, 100)]))[0]
        convert.blocks_from_meshes(block_tuples([m]), None, hints)
        self.assertEqual(hints, [])


class ShapeTest(unittest.TestCase):
    """What the import refuses before it builds anything: entries no mesh can be made of."""

    def test_sound_track(self):
        convert.check_shape(track())
        convert.check_shape(dict(track(), befahrbar=None))
        convert.check_shape(dict(track(), blocks=[rect(0, 0, 9, 9, height="754")], decor=[{"name": "a", "faces": []}],
                                 befahrbar=[deck("a", 0, 0, 9, 9, 0)]))

    def test_names_the_entry(self):
        v = [[0, 0, 0], [0, 9, 0], [9, 9, 0]]
        for change, want in (
                ({"blocks": None}, "blocks muss eine Liste sein."),
                ({"blocks": [rect(0, 0, 9, 9), {}]}, "Hindernis 2: Feld polygon"),
                ({"blocks": [None]}, "Hindernis 1: Feld polygon"),
                ({"blocks": [{"polygon": [[0, 0], [1, 1]]}]}, "Hindernis 1: "),
                ({"blocks": [{"polygon": [[0, 0], [1, 1], [2]]}]}, "Hindernis 1: "),
                ({"blocks": [{"polygon": [[0, 0], [1, 1], ["2", 0]]}]}, "Hindernis 1: "),
                ({"befahrbar": {}}, "befahrbar muss eine Liste sein."),
                ({"befahrbar": [None]}, "Befahrbar 1: Feld faces"),
                ({"befahrbar": [{"name": "a"}]}, "Befahrbar a: Feld faces"),
                ({"befahrbar": [{"name": "a", "faces": [{"v": v}, None]}]}, "Befahrbar a, Fläche 2: "),
                ({"befahrbar": [{"name": "a", "faces": [{"v": v[:2]}]}]}, "Befahrbar a, Fläche 1: "),
                ({"befahrbar": [{"name": "a", "faces": [{"v": v[:2] + [[9, 9]]}]}]}, "Befahrbar a, Fläche 1: "),
                ({"decor": [{"faces": [{}]}]}, "Deko 1, Fläche 1: "),
                ({"floors": None}, "floors muss eine Liste sein."),
                ({"floors": [{}]}, "Boden {}: Felder section, index, z (ganze Zahlen) nötig.")):
            with self.assertRaises(convert.ConvertError) as cm:
                convert.check_shape(dict(track(), **change))
            self.assertEqual(len(cm.exception.messages), 1, change)
            self.assertTrue(cm.exception.messages[0].startswith(want), cm.exception.messages)


def _core_images():
    path = os.path.join(os.path.dirname(__file__), "..", "..", "mmtrack")
    sys.path.insert(0, os.path.join(path, ".."))
    from mmtrack import images
    return images


IMG = {"a": {"file": "textures/eigene/a.png", "size": [256, 128]}}


class ImageLevelTest(unittest.TestCase):
    def test_image_level(self):
        base = {"file": "x.png", "size": [8, 8]}
        self.assertEqual(convert.IMAGE_LEVELS, ("16", "16R", "16B", "16BR", "256"))
        self.assertEqual(convert.image_level(base), "16")
        self.assertEqual(convert.image_level(dict(base, raster=True)), "16R")
        self.assertEqual(convert.image_level(dict(base, farben=256)), "256")
        self.assertEqual(convert.image_level(dict(base, farben=256, raster=True)), "256")
        self.assertEqual(convert.image_level(None), "16")
        self.assertEqual(convert.image_level(dict(base, bloecke=True)), "16B")
        self.assertEqual(convert.image_level(dict(base, bloecke=True, raster=True)), "16BR")
        self.assertEqual(convert.image_level(dict(base, bloecke=False, raster=True)), "16R")
        self.assertEqual(convert.image_level(dict(base, farben=256, bloecke=True)), "256")

    def test_export_levels(self):
        j = dict(track(), images=copy.deepcopy(IMG), decor=[
            {"name": "s", "faces": [{"v": [[0, 0, 0], [1000, 0, 0], [1000, 0, -500]], "style": "bild:a"}]}])
        want = {"16": {}, "16R": {"raster": True}, "256": {"farben": 256}, "16B": {"bloecke": True},
                "16BR": {"bloecke": True, "raster": True}}
        for level, extra in want.items():
            out = convert.from_meshes(j, blenderize(convert.to_meshes(j, set(), {})),
                                      decor=blenderize(convert.decor_to_meshes(j)), images={"a": (256, 128, level)})
            self.assertEqual(out["images"]["a"], dict(IMG["a"], **extra), level)


class ImagesTest(unittest.TestCase):
    def setUp(self):
        self.j = dict(track(), images=copy.deepcopy(IMG), decor=[
            {"name": "s", "faces": [{"v": [[0, 0, 0], [1000, 0, 0], [1000, 0, -500]], "style": "bild:a",
                                     "uv": [[0, 0], [200, 0], [200, 100]]},
                                    {"v": [[0, 0, 0], [1000, 0, -500], [0, 0, -500]], "style": "bild:a"}]}])

    def meshes(self):
        return blenderize(convert.to_meshes(self.j, set(), {}))

    def test_image_size_rule_matches_core(self):
        import random
        images = _core_images()
        rnd = random.Random(10)
        sizes = [(256, 256), (512, 256), (300, 200), (1000, 1), (10, 20), (200, 300)]
        sizes += [(rnd.randint(1, 4096), rnd.randint(1, 4096)) for _ in range(50)]
        for w, h in sizes:
            self.assertEqual(convert.image_target_size(w, h), images.target_size(w, h), (w, h))

    def test_decor_image_roundtrip(self):
        ms = blenderize(convert.decor_to_meshes(self.j))
        self.assertEqual(ms[0].material, ["mm_bild_a", "mm_bild_a"])
        self.assertEqual(convert.decor_from_meshes(self.j, ms), self.j["decor"])

    def test_images_only_used(self):
        out = convert.from_meshes(self.j, self.meshes(), decor=blenderize(convert.decor_to_meshes(self.j)),
                                  images={"a": (512, 256, "16"), "b": (64, 64, "16")})
        self.assertEqual(out["images"], IMG)

    def test_images_size_from_material_image(self):
        out = convert.from_meshes(self.j, self.meshes(), decor=blenderize(convert.decor_to_meshes(self.j)),
                                  images={"a": (300, 200, "16")})
        self.assertEqual(out["images"]["a"]["size"], [256, 171])

    def test_no_images_no_key(self):
        j = track()
        out = convert.from_meshes(j, blenderize(convert.to_meshes(j, set(), {})), decor=[], images={})
        self.assertNotIn("images", out)

    def test_images_none_keeps(self):
        out = convert.from_meshes(self.j, self.meshes())
        self.assertEqual(out["images"], IMG)

    def test_block_image_style_needs_material(self):
        blocks = [("mm_block_000", [(0, 0, 0), (1, 0, 0), (1, -1, 0)], [[0, 1, 2]], None, "bild:c", None)]
        with self.assertRaises(convert.ConvertError) as c:
            convert.from_meshes(self.j, self.meshes(), blocks=blocks, decor=[], images={})
        self.assertIn("mm_bild_c", " ".join(c.exception.messages))

    def test_block_image_style_counts_as_used(self):
        blocks = [("mm_block_000", [(0, 0, 0), (1, 0, 0), (1, -1, 0)], [[0, 1, 2]], None, "bild:a", None)]
        out = convert.from_meshes(self.j, self.meshes(), blocks=blocks, decor=[], images={"a": (256, 128, "16")})
        self.assertEqual(out["images"], IMG)

    def test_image_material_name_rules(self):
        m = convert.decor_to_meshes(self.j)[0]
        m.material[0] = "mm_bild_A-b"
        with self.assertRaises(convert.ConvertError):
            convert.decor_from_meshes(self.j, [m])


def core_road():
    """mmtrack.road, as the images above."""
    _core_images()
    from mmtrack import road
    return road


def controls(samples):
    """The points of road_to_curve with handles that make every piece straight."""
    return [(co, None, None, radius) for co, radius in samples]


class RoadTest(unittest.TestCase):
    """The field strasse from a curve and back."""
    def setUp(self):
        self.road = core_road()
        self.strasse = self.road.oval()
        self.j = {"format": 1, "track": "RATMAZE1", "disc_sha256": "ab" * 32, "lists": [], "floors": [], "textures": {},
                  "blocks": [], "decor": [], "strasse": self.strasse}

    def curve(self, strasse=None):
        return [(tuple(f32(c) for c in co), f32(radius)) for co, radius in convert.road_to_curve(strasse or self.strasse)]

    def back(self, lines, props=None, old=None):
        errors = []
        out = convert.road_from_curve(lines, props or convert.road_props(self.strasse), errors, old)
        return out, errors

    def test_there_and_back(self):
        points = self.strasse["punkte"]
        for i, breite in enumerate((800, 650, 933, 3000)):
            points[i]["breite"] = breite
            points[i]["z"] -= 17 * i
        out, errors = self.back([("Straße", True, self.curve())])
        self.assertEqual((out, errors), (self.strasse, []))
        self.assertTrue(convert.keep_road(self.j, out["punkte"]))
        self.assertEqual(self.curve()[4][1], 1.0)               # the usual width is radius 1

    def test_moved(self):
        line = [((x + 1.5, y - 0.25, z + 0.1), r) for (x, y, z), r in self.curve()]
        out, errors = self.back([("Straße", True, line)])
        self.assertEqual(errors, [])
        self.assertEqual(out["punkte"], [{"x": p["x"] + 1500, "y": p["y"] + 250, "z": p["z"] - 100, "breite": 800}
                                         for p in self.strasse["punkte"]])
        self.assertFalse(convert.keep_road(self.j, out["punkte"]))

    def test_point_deleted(self):
        line = self.curve()
        for i in (0, 7):                                        # at the start; in a bend
            out, errors = self.back([("Straße", True, line[:i] + line[i + 1:])])
            self.assertEqual(errors, [])
            self.assertEqual(out["punkte"], self.strasse["punkte"][:i] + self.strasse["punkte"][i + 1:])
            self.assertFalse(convert.keep_road(self.j, out["punkte"]))

    def test_open_curve(self):
        _, errors = self.back([("Straße", False, self.curve())])
        self.assertEqual(len(errors), 1)
        self.assertIn("nicht geschlossen", errors[0])

    def test_radius_zero(self):
        for bad in (0.0, -1.0, math.nan):
            line = self.curve()
            line[3] = (line[3][0], bad)
            _, errors = self.back([("Straße", True, line)])
            self.assertEqual(len(errors), 1)
            self.assertIn("Radius", errors[0])
            self.assertIn("(%d, %d)" % (self.strasse["punkte"][3]["x"], self.strasse["punkte"][3]["y"]), errors[0])

    def test_two_roads(self):
        line = self.curve()
        _, errors = self.back([("Straße", True, line), ("Straße.001", True, line)])
        self.assertEqual(len(errors), 1)
        self.assertIn("Straße.001", errors[0])
        self.assertEqual(len(self.back([])[1]), 1)

    def test_two_points_at_one_place(self):
        """As where a curve turns back on itself: one of them is enough, the shape gives the message."""
        line = self.curve()
        out, errors = self.back([("Straße", True, line[:5] + line[4:] + line[:1])])
        self.assertEqual((out["punkte"], errors), (self.strasse["punkte"], []))

    def test_not_a_number(self):
        line = self.curve()
        line[3] = ((math.inf, 0.0, 0.0), 1.0)
        self.assertEqual(len(self.back([("Straße", True, line)])[1]), 1)

    def test_straight_points_joined(self):
        """Up to 1024 in plan view; not where the width or the height bends."""
        def points(change):
            ps = [{"x": 1000 + 200 * i, "y": 1000, "z": -100 * i, "breite": 800} for i in range(11)]
            ps[5].update(change)
            ps.append({"x": 2000, "y": 9000, "z": -500, "breite": 800})
            return self.back([("Straße", True, self.curve(dict(self.strasse, punkte=ps)))])[0]["punkte"]
        self.assertEqual([p["x"] for p in points({})], [1000, 2000, 3000, 2000])
        self.assertEqual([p["x"] for p in points({"breite": 900})], [1000, 1800, 2000, 2200, 3000, 2000])
        self.assertEqual([p["x"] for p in points({"z": -450})], [1000, 1800, 2000, 2200, 3000, 2000])
        dense = points({})
        self.assertEqual(self.back([("Straße", True, self.curve(dict(self.strasse, punkte=dense)))])[0]["punkte"], dense)

    def test_keep_what_the_curve_would_change(self):
        """A curve that was not touched since the import, though it gives other points than the file has."""
        dense = [{"x": 1, "y": 2, "z": 3, "breite": 4}]
        known = {"punkte": self.strasse["punkte"], "kurve": dense}
        self.assertTrue(convert.keep_road(self.j, dense, known))
        self.assertFalse(convert.keep_road(self.j, dense))
        self.assertFalse(convert.keep_road(self.j, dense + dense, known))
        other = copy.deepcopy(self.j)
        other["strasse"]["punkte"][0]["x"] += 1                 # written anew since the import
        self.assertFalse(convert.keep_road(other, dense, known))

    def test_props(self):
        props = convert.road_props(self.strasse)
        self.assertEqual(props, {"breite": 800, "hoehe": 500, "links": True, "rechts": True, "material": None,
                                 "boden": ["farbe:78603f", "farbe:967850"], "wand": ["farbe:c83c32", "farbe:dcdcdc"],
                                 "hintergrund": True, "zielzeit": None})
        props.update(breite=1000, hoehe=300, links=False, material=2, boden=["bild:a"], hintergrund=False, zielzeit=1620)
        out, errors = self.back([("Straße", True, self.curve())], props, self.strasse)
        self.assertEqual(errors, [])
        self.assertEqual({p["breite"] for p in out.pop("punkte")}, {1000})
        self.assertEqual(out, {"wand": {"hoehe": 300, "links": False, "rechts": True}, "material": 2,
                               "aussehen": {"boden": ["bild:a"], "wand": ["farbe:c83c32", "farbe:dcdcdc"]},
                               "hintergrund": False, "zielzeit": 1620})
        out["punkte"] = self.strasse["punkte"]
        again = convert.road_props(out)
        self.assertEqual((again["material"], again["zielzeit"], again["boden"]), (2, 1620, ["bild:a"]))
        # back to automatic: the keys go
        props.update(material=None, zielzeit=None)
        out, _ = self.back([("Straße", True, self.curve())], props, out)
        self.assertFalse({"material", "zielzeit"} & set(out))

    def test_fields_the_panel_does_not_show_stay(self):
        three = ["farbe:AA0000", "farbe:00aa00", "farbe:0000aa"]
        old = dict(self.strasse, aussehen={"boden": three, "wand": ["farbe:c83c32"]}, eigenes=5)
        del old["hintergrund"]
        out, errors = self.back([("Straße", True, self.curve())], convert.road_props(old), old)
        self.assertEqual((out, errors), (old, []))

    def test_bad_props(self):
        for bad, text in (({"material": -1}, "material"), ({"material": "x"}, "material"), ({"zielzeit": 0}, "zielzeit"), ({"zielzeit": 9601}, "zielzeit"),
                          ({"hintergrund": 1}, "hintergrund"), ({"aussehen": []}, "aussehen"),
                          ({"aussehen": {"boden": [5]}}, "boden"), ({"aussehen": {"wand": []}}, "wand"),
                          ({"teile": 5}, "teile"), ({"teile": [{"x": 1, "y": 2, "z": 3}]}, "teile")):
            with self.assertRaises(convert.ConvertError) as e:
                convert.road_props(dict(self.strasse, **bad))
            self.assertEqual(len(e.exception.messages), 1, bad)
            self.assertIn(text, e.exception.messages[0])

    def test_sampling(self):
        """A circle of four points: pieces of the same length, none longer than 1024, turning at most 20 degrees."""
        r, k = 5.0, 5.0 * 0.5523
        dirs = [(1, 0), (0, -1), (-1, 0), (0, 1)]
        ring = [((16 + r * x, -16 + r * y, 4.0), (16 + r * x + k * -y, -16 + r * y + k * x, 4.0),
                 (16 + r * x + k * y, -16 + r * y + k * -x, 4.0), 1.0) for x, y in dirs]
        line = convert.sample_line(ring, True)
        out, errors = self.back([("Straße", True, line)])
        self.assertEqual(errors, [])
        got = self.road.read(out)
        steps = [math.dist(a[:2], b[:2]) for a, b in zip(got.points, got.points[1:] + got.points[:1])]
        self.assertTrue(700 < min(steps) and max(steps) <= 1024 and max(steps) - min(steps) < 60, steps)
        self.assertTrue(all(abs(math.dist(p[:2], (16000, 16000)) - 5000) < 10 for p in got.points))

    def test_sampling_leaves_straight_and_short_pieces_alone(self):
        samples = self.curve()
        self.assertEqual(convert.sample_line(controls(samples), True), samples)
        far = [((0.0, 0.0, 0.0), None, None, 1.0), ((3.0, 0.0, 0.0), None, None, 2.0)]
        line = convert.sample_line(far, False)
        self.assertEqual([round(co[0], 3) for co, _ in line], [0.0, 0.75, 1.5, 2.25, 3.0])
        self.assertEqual([round(radius, 3) for _, radius in line], [1.0, 1.25, 1.5, 1.75, 2.0])

    def test_tight_bend_gets_more_points(self):
        """A right angle of radius 600 at width 800 is a road that can be driven, not a corner."""
        points, k = [], 0.6 * 0.5523
        for (x, y), (dx, dy) in (((10, -10), (0, 1)), ((20, -10), (1, 0)), ((20, -20), (0, -1)), ((10, -20), (-1, 0))):
            ex, ey = dy, -dx                                    # clockwise: in along d, out along e
            a, b = (x - .6 * dx, y - .6 * dy, 4.0), (x + .6 * ex, y + .6 * ey, 4.0)
            points += [(a, a, (a[0] + k * dx, a[1] + k * dy, 4.0), 1.0), (b, (b[0] - k * ex, b[1] - k * ey, 4.0), b, 1.0)]
        out, errors = self.back([("Straße", True, convert.sample_line(points, True))])
        self.assertEqual(errors, [])
        self.assertLess(len(self.road.read(out).points), 80)

    def test_rounded_crest(self):
        """A hill of points with smooth handles gets no kink of more than 10 degrees, one that the user drew stays."""
        def kinks(line):
            ups = [math.degrees(math.atan2(q[2] - p[2], math.dist(p[:2], q[:2])))
                   for (p, _), (q, _) in zip(line, line[1:])]
            return max(abs(a - b) for a, b in zip(ups, ups[1:]))
        for high in (.5, 1.0, 2.0):
            places = [(0.0, 0.0, 0.0), (4.0, 0.0, 0.0), (6.5, 0.0, high), (9.0, 0.0, 0.0), (13.0, 0.0, 0.0)]
            hill = [(co, *convert.auto_handles(places[max(i - 1, 0)], co, places[min(i + 1, 4)]), 1.0)
                    for i, co in enumerate(places)]
            line = convert.sample_line(hill, False)
            self.assertLessEqual(kinks(line), 10)
            self.assertLess(len(line), 60)
        sharp = [(co, co, co, 1.0) for co in places]
        self.assertGreater(kinks(convert.sample_line(sharp, False)), 60)

    # ---- few points

    def fit(self, strasse):
        """(points as Blender keeps them [[index, point, types]], what the curve remembers)"""
        points = [[i, tuple(tuple(f32(c) for c in q) for q in p[:3]) + (f32(p[3]),), kinds]
                  for i, p, kinds in convert.fit_curve(strasse)]
        return points, convert.curve_marks(strasse, [i for i, _, _ in points], [p for _, p, _ in points])

    def moved(self, points, k, by):
        """The points after k was moved, with the handles that Blender then gives the automatic ones."""
        places = [p[0] for _, p, _ in points]
        places[k] = tuple(c + d for c, d in zip(places[k], by))
        out = []
        for m, (i, (_, left, right, radius), kinds) in enumerate(points):
            if m == k:
                left, right = (tuple(c + d for c, d in zip(q, by)) for q in (left, right))
            if kinds[0] == "AUTO":
                left, right = convert.auto_handles(places[m - 1], places[m], places[(m + 1) % len(places)])
            out.append([i, (places[m], left, right, radius), kinds])
        return out

    def drawn(self, points, known, old):
        out, errors = self.back([("Straße", True, convert.sample_line([p for _, p, _ in points], True, known))],
                                convert.road_props(old), old)
        self.assertEqual(errors, [])
        return out

    def off(self, a, b):
        """How far the cross-sections of a are from the line through those of b: (in plan view, in height)."""
        a, b = ([(p["x"], p["y"], p["z"]) for p in s["punkte"]] for s in (a, b))
        worst = [0, 0]
        for x, y, z in a:
            (far, t), p, q = min((convert._aside(p, q, x, y), p, q) for p, q in zip(b, b[1:] + b[:1]))
            worst = [max(worst[0], far), max(worst[1], abs(p[2] + (q[2] - p[2]) * t - z))]
        return worst

    def test_few_points(self):
        points, known = self.fit(self.strasse)
        self.assertLessEqual(len(points), 8)
        self.assertEqual(points[0][0], 0)
        self.assertLessEqual({k for _, _, kinds in points for k in kinds}, {"AUTO", "ALIGNED"})
        self.assertEqual(self.drawn(points, known, self.strasse), self.strasse)     # untouched: number for number
        again = self.drawn(points, None, self.strasse)                              # what the curve itself says
        self.assertLess(self.off(self.strasse, again)[0], 45)   # 25, and what a straight cuts off a bend
        self.assertLess(self.off(again, self.strasse)[0], 60)

    def test_drag_any_point(self):
        points, known = self.fit(self.strasse)
        for k in range(len(points)):
            a, b = points[k - 1][1][0], points[(k + 1) % len(points)][1][0]
            x, y, _ = convert._unit((b[0] - a[0], b[1] - a[1], 0.0))
            for dx, dy in ((x, y), (-x, -y), (y, -x), (-y, x)):
                self.road.read(self.drawn(self.moved(points, k, (1.5 * dx, 1.5 * dy, 0.0)), known, self.strasse))

    def test_rest_stays(self):
        """Where nobody changed the curve the points of the file stay; moved as a whole they move."""
        points, known = self.fit(self.strasse)
        out = self.drawn(self.moved(points, 2, (0.7, 0.0, 0.3)), known, self.strasse)["punkte"]
        begin = points[4][0]
        self.assertEqual(out[-(34 - begin):], self.strasse["punkte"][begin:])
        whole = [[i, tuple((x + 1.0, y, z + 0.5) for x, y, z in p[:3]) + p[3:], kinds] for i, p, kinds in points]
        self.assertEqual(self.drawn(whole, known, self.strasse)["punkte"],
                         [dict(p, x=p["x"] + 1000, z=p["z"] - 500) for p in self.strasse["punkte"]])

    def test_five_cycles(self):
        """Change, export, import, export: the same file, and what was not changed does not wander."""
        now = self.strasse
        for n in range(5):
            points, known = self.fit(now)
            k = min(range(len(points)), key=lambda k: abs(now["punkte"][points[k][0]]["x"] - 15886))
            now = self.drawn(self.moved(points, k, (0.4 * (-1) ** n, 0.2 * (-1) ** n, 0.1 * (-1) ** n)), known, now)
            self.road.read(now)
            again, known = self.fit(now)
            self.assertEqual(self.drawn(again, known, now), now)
            left = [p for p in self.strasse["punkte"] if p["x"] < 7000]
            self.assertEqual([p for p in now["punkte"] if p["x"] < 7000], left)
        # even drawn anew from its curve every time
        now = self.strasse
        for n in range(5):
            now = self.drawn(self.fit(now)[0], None, now)
        self.assertLess(max(self.off(now, self.strasse)[0], self.off(self.strasse, now)[0]), 75)

    def test_sharp_road_keeps_more(self):
        """Corners, a kink in the slope and a step in the width by hand."""
        ps = [(3000 + 1000 * k, 3000) for k in range(6)] + [(8000, 3000 + 1000 * k) for k in range(1, 6)]
        ps += [(8000 - 1000 * k, 8000) for k in range(1, 6)] + [(3000, 8000 - 1000 * k) for k in range(1, 5)]
        ps = [{"x": x, "y": y, "z": -4000, "breite": 800} for x, y in ps]
        j = dict(self.strasse, punkte=ps)
        points, known = self.fit(j)
        self.assertEqual(len(points), 4)
        self.assertEqual(max(self.off(j, self.drawn(points, None, j))), 0)
        ps[2]["z"] = ps[3]["z"] = -4600
        ps[7]["breite"] = 1100
        self.road.read(j)
        points, known = self.fit(j)
        self.assertTrue({1, 2, 3, 4, 6, 7, 8} <= {i for i, _, _ in points}, points)
        again = self.drawn(points, None, j)
        self.assertLess(max(self.off(j, again) + self.off(again, j)), 26)
        self.assertIn(ps[7], again["punkte"])
        self.assertEqual(self.drawn(points, known, j), j)

    def test_preview(self):
        j = dict(self.strasse, wand={"hoehe": 500, "links": True, "rechts": False})
        md = convert.road_preview(self.road.read(j), j)
        self.assertEqual(len(md.faces), 34 + 34 * 5)
        self.assertEqual(md.material[:2], ["mm_farbe_78603f", "mm_farbe_967850"])
        self.assertEqual(set(md.material[34:]), {"mm_farbe_c83c32", "mm_farbe_dcdcdc"})
        for face, uv in zip(md.faces, md.uv):
            self.assertEqual(len(set(uv)), len(face))

        def up(face):
            a, b, c = (md.verts[k] for k in face[:3])
            return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        self.assertTrue(all(up(f) > 0 for f in md.faces[:34]))
        self.assertEqual({round(v[2], 3) for v in md.verts}, {4.194, 4.694})

    def test_place_of_an_error(self):
        self.strasse["punkte"][15]["breite"] = 300
        with self.assertRaises(self.road.RoadError) as e:
            self.road.read(self.strasse)
        self.assertEqual(convert.error_place(e.exception.messages, self.strasse["punkte"]),
                         convert.to_blender((12486, 19400, -4194)))
        self.assertIsNone(convert.error_place(["Die Runde ist 5 lang."], self.strasse["punkte"]))
        self.assertIsNone(convert.error_place(["Punkt 99 bei (1, 2): x"], self.strasse["punkte"]))


class AutomaticTest(unittest.TestCase):
    """Racing line, start and items of a new track: in track.json only when they differ from the automatic ones."""
    LINE = [{"id": 0, "x": 9901, "y": 24600, "z": -4194}, {"id": 1, "x": 11000, "y": 24600, "z": -4194},
            {"id": 2, "x": 12000, "y": 24601, "z": -4194}, {"id": 3, "x": 15759, "y": 22000, "z": -4194},
            {"id": 4, "x": 10086, "y": 19400, "z": -4194}, {"id": 5, "x": 5213, "y": 22000, "z": -4194}]
    START = {"x": 10086, "y": 24600, "z": -4194, "angle": 359.9}
    ITEMS = [{"x": 11000, "y": 24500, "z": -4194, "art": 3}, {"x": 9000, "y": 24500, "z": -4194, "art": 0}]

    def setUp(self):
        self.road = core_road().read(core_road().oval())
        self.placed = convert.automatic(self.LINE, self.START, self.ITEMS)
        self.points = [tuple(f32(c) for c in p) for p in convert.racing_points({"racing_line": self.LINE})]
        loc, rot = convert.start_pose({"start": self.START})
        self.start = tuple(f32(c) for c in loc), f32(rot)

    def result(self, points=None, start=None):
        new = {"racing_line": copy.deepcopy(self.LINE), "start": dict(self.START), "strasse": {}}
        manual = convert.drop_automatic(new, self.placed, points or self.points, start or self.start)
        return [k for k in ("racing_line", "start") if k in new], manual

    def test_untouched(self):
        import json
        self.placed = json.loads(json.dumps(self.placed))
        self.assertEqual(self.result(), ([], []))

    def test_changed(self):
        x, y, z = self.points[1]
        self.assertEqual(self.result(points=[self.points[0], (x, y + 0.001, z), *self.points[2:]]),
                         (["racing_line"], ["racing_line"]))
        self.assertEqual(self.result(points=self.points[:2])[0], ["racing_line"])
        self.assertEqual(self.result(start=(self.start[0], self.start[1] + 0.01)), (["start"], ["start"]))

    def test_arrow_deleted(self):
        new = {"racing_line": self.LINE, "strasse": {}}
        self.assertEqual(convert.drop_automatic(new, self.placed, self.points, None), [])
        self.assertEqual(convert.drop_automatic(new, self.placed, None, self.start), [])
        self.assertEqual(new, {"strasse": {}})

    def test_items(self):
        marks = [("mm_teil_%03d" % i, tuple(f32(c) for c in loc), art)
                 for i, (loc, art) in enumerate(convert.item_marks(self.ITEMS))]
        errors = []
        self.assertIsNone(convert.items_from_marks(marks, True, self.placed, errors))           # automatic
        self.assertEqual(convert.items_from_marks(marks, False, self.placed, errors), [])       # switched off
        copied = marks + [("mm_teil_000.001", (1.0, -2.0, 3.0), 5.0)]
        self.assertEqual(convert.items_from_marks(copied, True, self.placed, errors),
                         [self.ITEMS[0], {"x": 1000, "y": 2000, "z": -3000, "art": 5}, self.ITEMS[1]])
        self.assertEqual(convert.items_from_marks([], True, self.placed, errors), [])           # all deleted
        off = dict(self.placed, items=None)                                                     # was off until now
        self.assertIsNone(convert.items_from_marks([], True, off, errors))
        self.assertEqual(errors, [])
        convert.items_from_marks([("a", (0, 0, 0), "x")], True, self.placed, errors)
        self.assertEqual(len(errors), 1)

    def test_off_the_road(self):
        new = {"racing_line": copy.deepcopy(self.LINE), "start": dict(self.START)}
        both = ["racing_line", "start"]
        self.assertEqual(convert.off_road(self.road, new, both), [])
        back = dict(new, racing_line=new["racing_line"][::-1])
        self.assertIn("gegen die Fahrtrichtung", convert.off_road(self.road, back, both)[0])
        new["racing_line"][1]["y"] = 22000
        new["racing_line"][2]["y"] = 22000
        new["start"]["y"] = 23000
        got = convert.off_road(self.road, new, both)
        self.assertEqual(len(got), 2)
        self.assertIn("2 Punkten", got[0])
        self.assertIn("(11000, 22000)", got[0])
        self.assertTrue(all("Fahrlinie und Start automatisch" in m for m in got))
        self.assertEqual(convert.off_road(self.road, new, []), [])
        items = {"strasse": {"teile": self.ITEMS + [{"x": 11000, "y": 22000, "z": -4194, "art": 0}]}}
        self.assertIn("1 Sammelteil ", convert.off_road(self.road, items, [])[0])
        # beside the road on a floor of one's own (a way over a bridge) all is well
        new["befahrbar"] = [{"name": "a", "faces": [{"v": [[10000, 21000, -4194], [10000, 23500, -4194],
                                                          [13000, 23500, -4194], [13000, 21000, -4194]]}]}]
        self.assertEqual(convert.off_road(self.road, new, both), [])
        # the road went up, the line did not
        new = {"racing_line": [dict(e, z=-3000) for e in self.LINE], "start": self.START}
        self.assertEqual(len(convert.off_road(self.road, new, both)), 1)

    def test_images_of_the_road_count_as_used(self):
        j = dict(track(), strasse={"aussehen": {"boden": ["bild:a"], "wand": ["farbe:c83c32"]}})
        meshes = blenderize(convert.to_meshes(j, set(), {}))
        out = convert.from_meshes(j, meshes, images={"a": (256, 128, "16"), "b": (64, 64, "16")})
        self.assertEqual(out["images"], IMG)
        with self.assertRaises(convert.ConvertError) as e:
            convert.from_meshes(j, meshes, images={})
        self.assertIn("mm_bild_a", str(e.exception))

    def test_obstacle_on_the_road(self):
        """No horizontal plane under it: it stands on the road, not at z 0."""
        block = {"polygon": [[11000, 24500], [11200, 24500], [11200, 24700], [11000, 24700]], "height": 300}
        slope = SimpleNamespace(at=lambda x, y: -4000 - (x - 11000) // 10, high=-4020)
        for ons, zs in (({}, {-4494, -4194}), ({1: slope}, {-4320, -4020, -4000})):      # along a slope, level on top
            md = convert.blocks_to_meshes({"blocks": [block]}, (), self.road, ons)[0]
            self.assertEqual({round(-1000 * v[2]) for v in md.verts}, zs)


if __name__ == "__main__":
    unittest.main()
