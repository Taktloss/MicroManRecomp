"""Smoke test inside Blender, synthetic data only:
blender -b --factory-startup --python tools/blender/tests/blender_smoke.py
Exit code 0 = passed."""
import json
import shutil
import os
import struct
import sys
import tempfile
import traceback
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path[:0] = [os.path.join(REPO, "tools", "blender"), os.path.join(REPO, "tools"),
                os.path.join(REPO, "tools", "mmtrack", "tests")]

import addon_utils  # noqa: E402
import bpy  # noqa: E402

import synth  # noqa: E402
import test_base  # noqa: E402
import test_menu  # noqa: E402
import test_ghost  # noqa: E402
import test_trackdir  # noqa: E402
from mmtrack import disc, trackdir, gt  # noqa: E402


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        raise SystemExit(1)


def run(op):
    """Operator result; ERROR reports raise RuntimeError in background mode."""
    try:
        return op(), ""
    except RuntimeError as e:
        return {"CANCELLED"}, str(e).strip()


def main():
    tmp = tempfile.mkdtemp()
    orig = test_trackdir.original()
    cue = synth.make_disc(tmp, {"MANIACS/TRACK/T.GT": orig})
    folder = os.path.join(tmp, "t")
    trackdir.export(gt.read(orig), "T", disc.image_sha256(cue), folder)
    before = open(os.path.join(folder, "track.json"), encoding="utf-8").read()

    addon_utils.enable("mmtrack_blender", default_set=True)
    p = bpy.context.preferences.addons["mmtrack_blender"].preferences
    p.repo, p.cue, p.out, p.mod_id = REPO, cue, os.path.join(tmp, "mods"), "mmtrack.smoke"

    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "import")
    coll = bpy.data.collections["mmtrack"]
    names = sorted(o.name for o in coll.all_objects)
    check(names == ["mm_floor_s0_o0", "mm_list_000", "mm_list_001", "mm_racing_line"]
          or names == ["mm_list_000", "mm_list_001", "mm_racing_line"], "objects %s" % names)

    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export unchanged")
    after = open(os.path.join(folder, "track.json"), encoding="utf-8").read()
    check(after == before, "unchanged export gives an identical track.json")

    # new obstacle: a mesh with one face, marked with the operator
    me = bpy.data.meshes.new("Hindernis")
    me.from_pydata([(1.0, -1.0, 0.0), (1.6, -1.0, 0.0), (1.6, -1.4, 0.0), (1.0, -1.4, 0.0)], [], [[0, 1, 2, 3]])
    ob = bpy.data.objects.new("Hindernis", me)
    bpy.context.scene.collection.objects.link(ob)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    check(bpy.ops.mmtrack.mark_block() == {"FINISHED"} and ob.get("mm_block") == 1, "mark block")
    ob["mm_height"] = 300
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export with block")
    j = json.load(open(os.path.join(folder, "track.json"), encoding="utf-8"))
    check(j["blocks"] == [{"height": 300, "polygon": [[1000, 1000], [1600, 1000], [1600, 1400], [1000, 1400]]}],
          "block in the json: %s" % j["blocks"])
    check(ob.get("mm_visible") == 1, "marked block is visible by default")
    check(bpy.ops.mmtrack.toggle_visible() == {"FINISHED"} and ob.get("mm_visible") == 0, "toggle visible")
    check(ob.display_type == "WIRE", "invisible block drawn as wire")
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export invisible block")
    j = json.load(open(os.path.join(folder, "track.json"), encoding="utf-8"))
    check(j["blocks"][0].get("visible") is False, "visible false in the json: %s" % j["blocks"])
    bpy.ops.mmtrack.toggle_visible()
    ob["mm_style"] = "beleuchtet"
    check(bpy.ops.mmtrack.set_style(style="AUTO") == {"FINISHED"} and "mm_style" not in ob, "style back to automatic")
    ob["mm_style"] = "beleuchtet"
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export styled block")
    j = json.load(open(os.path.join(folder, "track.json"), encoding="utf-8"))
    check(j["blocks"] == [{"height": 300, "polygon": [[1000, 1000], [1600, 1000], [1600, 1400], [1000, 1400]],
                           "style": "beleuchtet"}], "styled block in the json: %s" % j["blocks"])
    check(bpy.ops.mmtrack.set_color(color=(0.7529, 0.3137, 0.1882)) == {"FINISHED"}
          and ob.get("mm_style") == "farbe:c05030", "set colour: %s" % ob.get("mm_style"))
    check(ob.data.materials[0].name == "mm_farbe_c05030", "colour preview material")
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export coloured block")
    j = json.load(open(os.path.join(folder, "track.json"), encoding="utf-8"))
    check(j["blocks"][0].get("style") == "farbe:c05030", "colour in the json: %s" % j["blocks"])
    bpy.data.objects.remove(ob)
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export after removing the block")
    check(open(os.path.join(folder, "track.json"), encoding="utf-8").read() == before, "json back to the original")

    me = bpy.data.objects["mm_list_000"].data
    me.vertices[0].co.x -= 0.004                     # 4 game units
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export moved vertex")
    j = json.load(open(os.path.join(folder, "track.json"), encoding="utf-8"))
    check(j["lists"][0]["polys"][0]["v"][0] == [96, 100, 0], "moved vertex in the json: %s" % j["lists"][0]["polys"][0]["v"][0])

    # racing line: insert a point after the second, delete the third original one
    cu = bpy.data.objects["mm_racing_line"]
    pts = [tuple(p.co) for p in cu.data.splines[0].points]
    pts.insert(2, (1.0, -0.5, 0.0, 1.0))
    del pts[3]
    set_curve(cu, pts)
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export edited racing line")
    j = json.load(open(os.path.join(folder, "track.json"), encoding="utf-8"))
    check([e.get("id") for e in j["racing_line"]] == [0, 1, None, 3], "line ids: %s" % j["racing_line"])
    out = os.path.join(tmp, "x.GT")
    from mmtrack import cli
    check(cli.main(["build", cue, folder, "--out", out]) == 0, "build edited racing line")
    check(len(gt.read(open(out, "rb").read()).racing_line(0)) == 4, "built line has 4 points")

    r, msg = run(bpy.ops.mmtrack.build_mod)          # pack accepts only the PAL disc
    check(r == {"CANCELLED"} and "not the supported disc" in msg, "build mod refuses a foreign disc: %s" % msg)

    # structure change: delete a face -> export refused, json unchanged
    saved = open(os.path.join(folder, "track.json"), encoding="utf-8").read()
    import bmesh
    ob = bpy.data.objects["mm_list_001"]
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[0]], context="FACES")
    bm.to_mesh(ob.data)
    bm.free()
    r, msg = run(bpy.ops.mmtrack.export_folder)
    check(r == {"CANCELLED"} and "Flächen" in msg, "deleted face refused: %s" % msg.splitlines()[-1:])
    check(open(os.path.join(folder, "track.json"), encoding="utf-8").read() == saved, "nothing written")
    # unreadable track.json -> a report, not a Python traceback
    with open(os.path.join(folder, "track.json"), "w", encoding="utf-8") as fh:
        fh.write("{")
    for op in (bpy.ops.mmtrack.export_folder, bpy.ops.mmtrack.build_mod):
        r, msg = run(op)
        check(r == {"CANCELLED"} and "Traceback" not in msg and "track.json" in msg,
              "broken track.json reported: %s" % msg.splitlines()[-1:])
    route_smoke(tmp)
    start_smoke(tmp)
    decor_smoke(tmp)
    drive_smoke(tmp)
    section_smoke(tmp)
    open_smoke(tmp)
    stand_smoke(tmp)
    names_smoke(tmp)
    build_reports_smoke(tmp)
    image_smoke(tmp)
    road_smoke(tmp)
    shutil.rmtree(tmp)
    print("SMOKE OK")


def set_curve(ob, pts):
    """Replace the curve's one spline by these points (what inserting/deleting in edit mode leaves)."""
    cu = ob.data
    cu.splines.clear()
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, co in zip(sp.points, pts):
        p.co = co
    sp.use_cyclic_u = True


def route_smoke(tmp):
    """The route button on a track with a floor and an obstacle on the line."""
    from mmtrack import line
    plane = synth.plane(0, rect=(0, 0, 10000, 4000))
    geo = synth.section((3, 1, 1), {0: [synth.poly0([(1, 2, 0), (4, 5, 0), (7, 8, 0)])]}, objects=[plane])
    data = synth.make_gt(geo=geo, nodes=[(1000, 1000, 0, 1), (9000, 1000, 0, 2), (9000, 3000, 0, 3),
                                         (1000, 3000, 0, 0)])
    d = os.path.join(tmp, "r")
    os.makedirs(d)
    cue = synth.make_disc(d, {"MANIACS/TRACK/R.GT": data})
    folder = os.path.join(d, "r")
    trackdir.export(gt.read(data), "R", disc.image_sha256(cue), folder)
    bpy.context.preferences.addons["mmtrack_blender"].preferences.cue = cue
    for ob in list(bpy.data.collections["mmtrack"].all_objects):
        bpy.data.objects.remove(ob)
    bpy.data.collections.remove(bpy.data.collections["mmtrack"])
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "import route track")
    me = bpy.data.meshes.new("Klotz")
    me.from_pydata([(4.8, -0.8, 0.0), (5.2, -0.8, 0.0), (5.2, -1.2, 0.0), (4.8, -1.2, 0.0)], [], [[0, 1, 2, 3]])
    ob = bpy.data.objects.new("Klotz", me)
    bpy.data.collections["mmtrack"].objects.link(ob)
    ob["mm_block"] = 1
    check(bpy.ops.mmtrack.route_line() == {"FINISHED"}, "route button")
    j = json.load(open(os.path.join(folder, "track.json"), encoding="utf-8"))
    n = len(bpy.data.objects["mm_racing_line"].data.splines[0].points)
    check(len(j["racing_line"]) > 4 and n == len(j["racing_line"]), "curve rebuilt: %d points" % n)
    check(line.crossings(j["racing_line"], j["blocks"]) == [], "no crossing left")
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export after route")
    j2 = json.load(open(os.path.join(folder, "track.json"), encoding="utf-8"))
    check(j2["racing_line"] == j["racing_line"], "export keeps the routed line and its ids")
    # places where a way round leaves the road as the line did (line.route) come as warnings
    from types import SimpleNamespace
    from mmtrack_blender import ops
    said, falling = [], line._falling
    line._falling = lambda entries, obs: [line.FALLS % ("1", 20, 30)]
    try:
        ops.MMTRACK_OT_route_line.execute(SimpleNamespace(gesehen="", report=lambda kind, m: said.append((kind, m))), bpy.context)
    finally:
        line._falling = falling
    check(({"WARNING"}, line.FALLS % ("1", 20, 30)) in said, "hint of the route button: %s" % said)
    # an obstacle far above the floor that the build puts it on; as imported or drawn on the floor nothing is said
    for z, n in ((0.0, 0), (0.512, 1)):
        ob.location.z = z
        bpy.context.view_layer.update()
        said.clear()
        ops.MMTRACK_OT_export.execute(SimpleNamespace(gesehen="", report=lambda kind, m: said.append(m)), bpy.context)
        check(sum("Die Unterkante liegt 512 über dem Boden" in m for m in said) == n
              and sum("Die Unterkante" in m for m in said) == n, "lower edge at %s: %s" % (z, said))


def start_smoke(tmp):
    """The start arrow: imported with four slot markers, moved and turned, exported."""
    import math
    d = os.path.join(tmp, "s")
    os.makedirs(d)
    data = test_trackdir.started()
    cue = synth.make_disc(d, {"MANIACS/TRACK/S.GT": data})
    folder = os.path.join(d, "s")
    trackdir.export(gt.read(data), "S", disc.image_sha256(cue), folder)
    bpy.context.preferences.addons["mmtrack_blender"].preferences.cue = cue
    for ob in list(bpy.data.collections["mmtrack"].all_objects):
        bpy.data.objects.remove(ob)
    bpy.data.collections.remove(bpy.data.collections["mmtrack"])
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "import start track")
    ar = bpy.data.objects.get("mm_start")
    check(ar is not None and ar.type == "EMPTY", "start arrow imported")
    kids = sorted(c.name for c in ar.children)
    check(kids == ["mm_start_platz_1", "mm_start_platz_2", "mm_start_platz_3", "mm_start_platz_4",
                  "mm_start_richtung"],
          "slot markers %s" % kids)
    before = open(os.path.join(folder, "track.json"), encoding="utf-8").read()
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export unchanged start")
    check(open(os.path.join(folder, "track.json"), encoding="utf-8").read() == before, "start json unchanged")
    ar.location.x += 1.0
    ar.rotation_euler.z += math.radians(90)          # Blender +90 = game -90
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export moved start")
    j = json.load(open(os.path.join(folder, "track.json"), encoding="utf-8"))
    check(j["start"] == {"x": 10293, "y": 10240, "z": -4194, "angle": 270.0}, "start in the json: %s" % j["start"])
    out = os.path.join(d, "x.GT")
    from mmtrack import cli, start
    check(cli.main(["build", cue, folder, "--out", out]) == 0, "build moved start")
    check(start.read(gt.read(open(out, "rb").read()))["angle"] == 270.0, "built start turned")
    # a block on slot 1 -> the export warns
    x, y = start.slots(j["start"])[0]
    me = bpy.data.meshes.new("Klotz")
    me.from_pydata([((x - 60) / 1000, -(y - 60) / 1000, 4.194), ((x + 60) / 1000, -(y - 60) / 1000, 4.194),
                    ((x + 60) / 1000, -(y + 60) / 1000, 4.194), ((x - 60) / 1000, -(y + 60) / 1000, 4.194)],
                   [], [[0, 1, 2, 3]])
    ob = bpy.data.objects.new("Klotz", me)
    bpy.data.collections["mmtrack"].objects.link(ob)
    ob["mm_block"] = 1
    ob["mm_visible"] = 0
    r, msg = run(bpy.ops.mmtrack.export_folder)
    check(r == {"FINISHED"}, "export with a block on the start: %s" % msg)
    from mmtrack_blender import ops
    j = json.load(open(os.path.join(folder, "track.json"), encoding="utf-8"))
    msgs = ops.start_messages(bpy.context, j)
    check(any("Platz 1" in m for m in msgs), "export warns about the start slot: %s" % msgs)
    # a stale arrow left in the scene (other track objects are renamed loudly; the arrow
    # would be ignored silently): a re-import must still give an arrow the export reads
    bpy.data.objects.remove(ob)
    coll = bpy.data.collections["mmtrack"]
    stale = {"mm_start"} | {c.name for c in bpy.data.objects["mm_start"].children}
    for o in list(coll.objects):
        if o.name in stale:
            bpy.context.scene.collection.objects.link(o)
        else:
            bpy.data.objects.remove(o)
    bpy.data.collections.remove(coll)
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "re-import over a stale arrow")
    ar = bpy.data.objects.get("mm_start")
    check(ar is not None and ar.name in bpy.data.collections["mmtrack"].objects, "fresh arrow named mm_start")
    ar.location.x += 1.0
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export after re-import")
    j = json.load(open(os.path.join(folder, "track.json"), encoding="utf-8"))
    check(j["start"]["x"] == 11293, "moved arrow exported after re-import: %s" % j["start"])


def decor_smoke(tmp):
    """A free mesh marked as decor: material = texture style, exported, built, re-imported."""
    d = os.path.join(tmp, "d")
    os.makedirs(d)
    data = test_trackdir.original()
    cue = synth.make_disc(d, {"MANIACS/TRACK/D.GT": data})
    folder = os.path.join(d, "d")
    trackdir.export(gt.read(data), "D", disc.image_sha256(cue), folder)
    bpy.context.preferences.addons["mmtrack_blender"].preferences.cue = cue
    for ob in list(bpy.data.collections["mmtrack"].all_objects):
        bpy.data.objects.remove(ob)
    bpy.data.collections.remove(bpy.data.collections["mmtrack"])
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "import decor track")
    tex = "%04x_%04x" % (test_trackdir.TPAGE, test_trackdir.CLUT)
    me = bpy.data.meshes.new("Bogen")
    me.from_pydata([(0.3, -0.3, 0.0), (0.7, -0.3, 0.0), (0.7, -0.7, 0.0), (0.3, -0.7, 0.0),
                    (0.3, -0.3, 0.4), (0.7, -0.3, 0.4)], [], [[0, 3, 2, 1], [0, 1, 5, 4]])
    me.materials.append(bpy.data.materials.get("mm_tex_" + tex) or bpy.data.materials.new("mm_tex_" + tex))
    ob = bpy.data.objects.new("Bogen", me)
    bpy.context.scene.collection.objects.link(ob)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    check(bpy.ops.mmtrack.mark_decor() == {"FINISHED"}, "mark decor")
    check(ob.name == "mm_decor_Bogen" and ob.get("mm_decor") == 1, "decor named %s" % ob.name)
    r, msg = run(bpy.ops.mmtrack.export_folder)
    check(r == {"FINISHED"}, "export decor: %s" % msg)
    j = json.load(open(os.path.join(folder, "track.json"), encoding="utf-8"))
    faces = j["decor"][0]["faces"] if j["decor"] else []
    check(j["decor"] and j["decor"][0]["name"] == "Bogen" and len(faces) == 2
          and all(f.get("style") == tex for f in faces), "decor in the json: %s" % j["decor"])
    check(faces[0]["v"] == [[300, 300, 0], [300, 700, 0], [700, 700, 0], [700, 300, 0]], "corners %s" % faces[0]["v"])
    out = os.path.join(d, "x.GT")
    from mmtrack import cli
    check(cli.main(["build", cue, folder, "--out", out]) == 0, "build with decor")
    before = open(os.path.join(folder, "track.json"), encoding="utf-8").read()
    for o in list(bpy.data.collections["mmtrack"].all_objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(bpy.data.collections["mmtrack"])
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "re-import with decor")
    ob = bpy.data.objects.get("mm_decor_Bogen")
    check(ob is not None and ob.get("mm_decor") == 1 and len(ob.data.polygons) == 2, "decor re-imported")
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export re-imported decor")
    check(open(os.path.join(folder, "track.json"), encoding="utf-8").read() == before, "decor json unchanged")
    # a scene imported before part 9 (no marker, no decor objects) keeps the folder's decor
    coll = bpy.data.collections["mmtrack"]
    del coll["mm_decor_ok"]
    bpy.data.objects.remove(bpy.data.objects["mm_decor_Bogen"])
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export old scene")
    j = json.load(open(os.path.join(folder, "track.json"), encoding="utf-8"))
    check(len(j["decor"]) == 1, "old scene keeps decor: %s" % j["decor"])


def drive_smoke(tmp):
    """A box marked as drivable (ramp style, material 1) and a mirrored one: exported to "befahrbar",
    built, re-imported."""
    from mmtrack import cli, drive, objects
    from mmtrack_blender import convert
    d = os.path.join(tmp, "dr")
    os.makedirs(d)
    data = test_trackdir.drivable()
    cue = synth.make_disc(d, {"MANIACS/TRACK/D.GT": data})
    folder = os.path.join(d, "d")
    trackdir.export(gt.read(data), "D", disc.image_sha256(cue), folder)
    bpy.context.preferences.addons["mmtrack_blender"].preferences.cue = cue
    _reset_scene()
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "import drive track")
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.5, -0.5, 0.2))
    ob = bpy.context.active_object
    ob.name = "Quader"
    tex = "%04x_%04x" % (test_trackdir.TPAGE, test_trackdir.CLUT)
    ob.data.materials.append(bpy.data.materials["mm_tex_" + tex])
    _whole_uvs(ob)
    check(bpy.ops.mmtrack.mark_drive() == {"FINISHED"}, "mark drive")
    check(ob.name == "mm_drive_Quader" and ob.get("mm_drive") == 1 and "mm_decor" not in ob,
          "drive named %s" % ob.name)
    ob.mm_spezial = "SCHANZE"
    ob.mm_material = 1
    r, msg = run(bpy.ops.mmtrack.export_folder)
    check(r == {"FINISHED"}, "export drive: %s" % msg)
    path = os.path.join(folder, "track.json")
    j = json.load(open(path, encoding="utf-8"))
    e = (j.get("befahrbar") or [{}])[0]
    check(len(j.get("befahrbar", [])) == 1 and e["name"] == "Quader" and e["spezial"] == "schanze"
          and e["material"] == 1 and e["visible"] is True and len(e["faces"]) == 6,
          "befahrbar in the json: %s" % j.get("befahrbar"))
    check(not j.get("decor"), "a drivable mesh is not decor: %s" % j.get("decor"))
    # mirrored (scale x -1): its top must still be the floor, with every UV on its own corner
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(1.6, -1.5, 0.2))
    mir = bpy.context.active_object
    mir.name = "Spiegel"
    mir.data.materials.append(bpy.data.materials["mm_tex_" + tex])
    _whole_uvs(mir)
    mir.scale.x = -1.0
    bpy.context.view_layer.update()
    check(bpy.ops.mmtrack.mark_drive() == {"FINISHED"}, "mark mirrored drive")
    mir.mm_spezial = "SCHANZE3"
    r, msg = run(bpy.ops.mmtrack.export_folder)
    check(r == {"FINISHED"}, "export mirrored drive: %s" % msg)
    j = json.load(open(path, encoding="utf-8"))
    e = next(x for x in j["befahrbar"] if x["name"] == "Spiegel")
    errors = []
    rings = drive.drivable_faces(e, "Befahrbar Spiegel", errors)
    check(errors == [] and [sorted(q) for q in rings]
          == [[(1100, 1000, -700), (1100, 2000, -700), (2100, 1000, -700), (2100, 2000, -700)]],
          "top of the mirrored box is the floor: %s %s" % (rings, errors))
    rect = j["textures"][tex]["rect"]
    got = [{tuple(v): tuple(u) for v, u in zip(f["v"], f.get("uv") or convert._default_uv(rect, len(f["v"])))}
           for f in e["faces"]]
    uvl = mir.data.uv_layers.active
    want = [{tuple(convert.from_blender(mir.matrix_world @ mir.data.vertices[mir.data.loops[k].vertex_index].co, "", [])):
             tuple(convert._uv_from_clamped(uvl.data[k].uv, rect)) for k in poly.loop_indices} for poly in mir.data.polygons]
    check(got == want and all(len(set(x.values())) == 4 for x in want), "UVs stay on their corners: %s" % got)
    out = os.path.join(d, "x.GT")
    check(cli.main(["build", cue, folder, "--out", out]) == 0, "build with befahrbar")
    for n in range(2):
        t = gt.read(open(out, "rb").read())
        pay = t.chunk(n, 0).payload
        polys = objects._poly_at(gt.Geometry(pay))
        new = [(o.bbox, polys[o.refs[0]].surface_flags) for o in objects.read(pay) if o.type == 1]
        check(new == [((0, 0, -700, 1000, 1000, 0), 0xC000 | 1 << 6 | 45), ((1100, 1000, -700, 2100, 2000, 0), 0xC000 | 47)],
              "both floors built in entry %d: %s" % (n, new))
        check(len(t.geometry(n).polys()) == len(gt.read(data).geometry(n).polys()) + 2 + 2 * 6 * 4,
              "all faces of both boxes drawn")
    before = open(path, encoding="utf-8").read()
    _reset_scene()
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "re-import with befahrbar")
    ob = bpy.data.objects.get("mm_drive_Quader")
    check(ob is not None and ob.get("mm_drive") == 1 and len(ob.data.polygons) == 6
          and ob.mm_spezial == "SCHANZE" and ob.mm_material == 1 and ob.get("mm_visible") == 1,
          "drive re-imported")
    check(bpy.data.objects["mm_drive_Spiegel"].mm_spezial == "SCHANZE3", "third ramp style re-imported")
    items = [(i.identifier, i.name) for i in bpy.types.Object.bl_rna.properties["mm_spezial"].enum_items]
    check(items == [("NORMAL", "Normal"), ("SCHANZE", "Schanze klein"), ("SCHANZE2", "Schanze mittel"),
                    ("SCHANZE3", "Schanze groß"), ("TOEDLICH", "Tödlich")], "surface menu %s" % items)
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export re-imported drive")
    check(open(path, encoding="utf-8").read() == before, "drive json unchanged")
    # values edited by hand that the scene cannot hold: a message, no traceback, no half-loaded track
    _reset_scene()
    for bad in ({"spezial": "schanzee"}, {"spezial": 5}, {"material": 1.5}, {"material": -1}, {"material": 2 ** 40},
                {"section": 1.5}, {"section": True}, {"section": "1"}, {"section": -1}, {"section": 2 ** 40}):
        j = json.loads(before)
        j["befahrbar"][0].update(bad)
        trackdir.write_json(path, j)
        r, msg = run(lambda: bpy.ops.mmtrack.import_folder(directory=folder))
        check(r == {"CANCELLED"} and "mm_drive_Quader" in msg and "Traceback" not in msg
              and "mmtrack" not in bpy.data.collections, "import refuses %s: %s" % (bad, msg))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(before)
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "import works again")


def _drive_track(tmp, sub, name="D", **fields):
    """(folder, cue) of a drivable track with these track.json fields, exported to tmp/sub; no scene loaded."""
    d = os.path.join(tmp, sub)
    os.makedirs(d)
    data = test_trackdir.drivable()
    cue = synth.make_disc(d, {"MANIACS/TRACK/%s.GT" % name: data})
    folder = os.path.join(d, "d")
    trackdir.export(gt.read(data), name, disc.image_sha256(cue), folder)
    _write(folder, dict(_json(folder), **fields))
    bpy.context.preferences.addons["mmtrack_blender"].preferences.cue = cue
    _reset_scene()
    return folder, cue


def _json(folder):
    return json.load(open(os.path.join(folder, "track.json"), encoding="utf-8"))


def _write(folder, j):
    trackdir.write_json(os.path.join(folder, "track.json"), j)


def _text(folder):
    return open(os.path.join(folder, "track.json"), encoding="utf-8").read()


def _floor(name, x, z=-60, **kw):
    """A complete drivable entry: a level square of 100 units."""
    return dict({"name": name, "visible": False, "spezial": "normal", "material": 0,
                 "faces": [{"v": [[x, 100, z], [x, 200, z], [x + 100, 200, z], [x + 100, 100, z]]}]}, **kw)


class _Layout:
    """Stands for a panel layout: collects what is drawn."""

    def __init__(self):
        self.seen = []

    def column(self, **kw):
        return self
    row = column

    def prop(self, data, name, **kw):
        self.seen.append(name)

    def operator(self, name, **kw):
        self.seen.append(name)

    def label(self, **kw):
        pass

    operator_menu_enum = prop


def _panel(ob):
    """Properties and operators the panel shows for the object."""
    from types import SimpleNamespace
    from mmtrack_blender import ops
    layout = _Layout()
    ops.MMTRACK_PT_panel.draw(SimpleNamespace(layout=layout), SimpleNamespace(active_object=ob))
    return layout.seen


def section_smoke(tmp):
    """"section" of a drivable entry: kept (also 0), shown in the panel, changed, removed."""
    folder, _ = _drive_track(tmp, "sec", befahrbar=[_floor("a", 100, section=0), _floor("b", 300)])
    before = _text(folder)
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "import section")
    a, b = (bpy.data.objects["mm_drive_" + n] for n in "ab")
    check(a.get("mm_section") == 0 and "mm_section" not in b, "section on its object only")
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"} and _text(folder) == before, "section 0 survives")
    check('["mm_section"]' in _panel(a) and "mmtrack.clear_section" in _panel(a), "panel shows a set section")
    check(not {'["mm_section"]', "mmtrack.clear_section"} & set(_panel(b)), "panel shows no section when not set")
    a["mm_section"] = 3
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}
          and [d.get("section") for d in _json(folder)["befahrbar"]] == [3, None], "section changed")
    for bad in (True, 1.5):
        a["mm_section"] = bad
        r, msg = run(bpy.ops.mmtrack.export_folder)
        check(r == {"CANCELLED"} and "mm_section muss eine ganze Zahl" in msg, "export refuses section %s: %s" % (bad, msg))
    bpy.context.view_layer.objects.active = a
    check(bpy.ops.mmtrack.clear_section() == {"FINISHED"} and "mm_section" not in a, "section removed")
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}
          and not any("section" in d for d in _json(folder)["befahrbar"]), "no section in the json")


def open_smoke(tmp):
    """"offen" and "dicke" of a drivable entry: kept, switched in the panel, refused when wrong."""
    folder, _ = _drive_track(tmp, "off", befahrbar=[_floor("a", 100, offen=True, dicke=150), _floor("b", 300)])
    before = _text(folder)
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "import open floor")
    a, b = (bpy.data.objects["mm_drive_" + n] for n in "ab")
    check((a.get("mm_offen"), a.get("mm_dicke")) == (1, 150) and not {"mm_offen", "mm_dicke"} & set(b.keys()),
          "open on its object only")
    ui = a.id_properties_ui("mm_dicke").as_dict()
    check((ui["min"], ui["max"], ui["default"]) == (20, 1000, 100), "limits of the thickness: %s" % ui)
    check('["mm_dicke"]' in _panel(a), "panel shows the thickness")
    check("mmtrack.toggle_open" in _panel(b) and '["mm_dicke"]' not in _panel(b), "panel without thickness when closed")
    check(not {"mm_offen", "mm_dicke"} & set(b.keys()), "drawing changes nothing")
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"} and _text(folder) == before, "open floor survives")

    def entry(n):
        r, msg = run(bpy.ops.mmtrack.export_folder)
        check(r == {"FINISHED"}, "export open floor: %s" % msg)
        d = _json(folder)["befahrbar"][n]
        return d.get("offen"), d.get("dicke")
    from mmtrack_blender import ops
    check("UNDO" in ops.MMTRACK_OT_toggle_open.bl_options, "the switch can be undone")
    bpy.context.view_layer.objects.active = b
    check(bpy.ops.mmtrack.toggle_open() == {"FINISHED"} and '["mm_dicke"]' in _panel(b)
          and entry(1) == (True, 100), "switched on: thickness 100")
    b["mm_dicke"] = 250.0
    check(entry(1) == (True, 250), "whole float as thickness")
    check(bpy.ops.mmtrack.toggle_open() == {"FINISHED"} and '["mm_dicke"]' not in _panel(b)
          and entry(1) == (None, None), "switched off: neither in the json")
    check(bpy.ops.mmtrack.toggle_open() == {"FINISHED"} and entry(1) == (True, 250), "switched on again: thickness kept")
    del b["mm_dicke"]
    check('["mm_dicke"]' not in _panel(b) and "mm_dicke" not in b and entry(1) == (True, 100), "open without a thickness")
    b["mm_offen"] = True
    check(entry(1) == (True, 100), "a real boolean")
    for key, bads, text in (("mm_offen", (2, 0.5, "ja", [1, 2]), "mm_offen muss 0 oder 1 sein"),
                            ("mm_dicke", (True, "100", 19, 1001, 100.5, [1, 2]),
                             "mm_dicke muss eine ganze Zahl von 20 bis 1000 sein")):
        for bad in bads:
            b["mm_offen"] = 1
            b[key] = bad
            _panel(b)
            r, msg = run(bpy.ops.mmtrack.export_folder)
            check(r == {"CANCELLED"} and text in msg and "Traceback" not in msg, "export refuses %s %s: %s" % (key, bad, msg))
    b["mm_offen"] = 0
    check(entry(1) == (None, None), "closed: a wrong thickness does not matter")
    j = _json(folder)
    _reset_scene()
    for bad in ({"offen": 1}, {"offen": "ja"}, {"offen": None}, {"dicke": True}, {"dicke": "100"}, {"dicke": 19},
                {"dicke": 1001}, {"dicke": 100.0}):
        _write(folder, dict(j, befahrbar=[dict(j["befahrbar"][0], **bad)]))
        text = "Befahrbar a: " + ("offen muss true oder false sein." if "offen" in bad else
                                  "dicke muss eine ganze Zahl von 20 bis 1000 sein.")
        r, msg = run(lambda: bpy.ops.mmtrack.import_folder(directory=folder))
        check(r == {"CANCELLED"} and text in msg and "Traceback" not in msg
              and "mmtrack" not in bpy.data.collections, "import refuses %s: %s" % (bad, msg))
    _write(folder, j)
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "import open floor again")


def _obstacle(name, x0, y0, x1, y1, z, height=None):
    """A new obstacle in the scene, its lower edge at the game's height z: a solid, or invisible and flat."""
    ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    verts = [(x / 1000, -y / 1000, -z / 1000) for x, y in ring]
    faces = [[0, 1, 2, 3]]
    if height is not None:
        verts += [(x, y, z + height / 1000) for x, y, z in verts]
        faces += [[7, 6, 5, 4]] + [[k, (k + 1) % 4, 4 + (k + 1) % 4, 4 + k] for k in range(4)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    ob = bpy.data.objects.new(name, me)
    bpy.data.collections["mmtrack"].objects.link(ob)
    ob["mm_block"] = 1
    if height is None:
        ob["mm_visible"] = 0
    else:
        ob["mm_height"] = height
    return ob


def _turn_round(ob):
    """The road the other way, as Blender's Switch Direction does it."""
    points = ob.data.splines[0].bezier_points
    now = [(p.co.copy(), p.handle_right.copy(), p.handle_left.copy(), p.handle_right_type, p.handle_left_type, p.radius)
           for p in points]
    for p, (co, left, right, left_type, right_type, radius) in zip(points, now[::-1]):
        p.handle_left_type = p.handle_right_type = "FREE"
        p.co, p.handle_left, p.handle_right, p.radius = co, left, right, radius
        p.handle_left_type, p.handle_right_type = left_type, right_type


def _told(op, **fields):
    """[(kind, message)] of the reports of an operator that finishes."""
    from types import SimpleNamespace
    got = []
    r = op.execute(SimpleNamespace(gesehen="", report=lambda kind, m: got.append((kind, m)), **fields), bpy.context)
    check(r == {"FINISHED"}, "%s: %s" % (op.bl_idname, got))
    return got


def stand_smoke(tmp):
    """Obstacles on a bridge, on its ramp and under both: the export finds the floor, a re-import keeps it."""
    from mmtrack_blender import ops
    ramp = _floor("rampe", 0, offen=True, dicke=100)
    ramp["faces"] = [{"v": [[1000, 1000, 0], [1000, 1500, 0], [2000, 1500, -600], [2000, 1000, -600]]}]
    top = _floor("platte", 0, offen=True, dicke=100)
    top["faces"] = [{"v": [[2000, 1000, -600], [2000, 1500, -600], [3000, 1500, -600], [3000, 1000, -600]]}]
    folder, cue = _drive_track(tmp, "sta", befahrbar=[top, ramp])
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "import bridge")
    _obstacle("a_oben", 2100, 1100, 2300, 1300, -620, 200)
    _obstacle("b_unten", 2100, 1100, 2300, 1300, 0, 200)
    _obstacle("c_flach", 2600, 1100, 2800, 1300, -600)
    _obstacle("d_rampe", 1500, 1100, 1700, 1300, -350, 200)
    _obstacle("e_boden", 1500, 1600, 1700, 1800, 0)
    got = _told(ops.MMTRACK_OT_export)
    floors = [b.get("boden") for b in _json(folder)["blocks"]]
    check(floors == ["platte", None, "platte", "rampe", None], "floors of the obstacles: %s" % floors)
    check([m for kind, m in got if kind == {"INFO"}][:-1]
          == ["a_oben: steht auf platte.", "c_flach: steht auf platte.", "d_rampe: steht auf rampe."], "told: %s" % got)
    before = _text(folder)
    for n in range(2):
        _reset_scene()
        check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "import obstacles on a bridge")
        zs = [sorted({round(-1000 * v.co.z) for v in bpy.data.objects["mm_block_%03d" % i].data.vertices})
              for i in range(5)]
        check(zs == [[-800, -600], [-200, 0], [-600], [-620, -420, -300], [0]], "heights of the obstacles: %s" % zs)
        check(bpy.ops.mmtrack.export_folder() == {"FINISHED"} and _text(folder) == before, "obstacles keep their floors")
    from mmtrack import cli
    j = _json(folder)
    _write(folder, dict(j, blocks=[dict(b, visible=False) for b in j["blocks"]]))     # the track has no wall to copy
    check(cli.main(["build", cue, folder, "--out", os.path.join(tmp, "sta", "x.GT")]) == 0, "build them")
    bpy.data.objects["mm_drive_platte"].name = "mm_drive_neu"
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}
          and [b.get("boden") for b in _json(folder)["blocks"]] == ["neu", None, "neu", "rampe", None], "renamed floor")
    # a scene of an older import, which put every obstacle on the first floor: here as high as the plate
    del bpy.data.collections["mmtrack"]["mm_stand_ok"]
    j = _json(folder)
    j["blocks"] = [j["blocks"][1]]
    _write(folder, dict(j, floors=[dict(j["floors"][0], z=-600)]))
    for n in range(5):
        if n != 1:
            bpy.data.objects.remove(bpy.data.objects["mm_block_%03d" % n])
    for v in bpy.data.objects["mm_block_001"].data.vertices:
        v.co.z += 0.6
    _obstacle("neu", 2600, 1100, 2800, 1300, -610)
    got = _told(ops.MMTRACK_OT_export)
    check(_json(folder)["blocks"] == j["blocks"] + [{"polygon": [[2600, 1100], [2800, 1100], [2800, 1300], [2600, 1300]],
                                                     "visible": False, "boden": "neu"}], "older scene unchanged")
    old = [m for kind, m in got if kind == {"WARNING"} and "älteren Import" in m]
    check(len(old) == 1 and "neu importieren" in old[0], "told once about the older import: %s" % got)
    # a cube centred on the deck, and entries that no floor of the scene answers to
    _write(folder, dict(j, floors=[dict(j["floors"][0], z=0)],
                        blocks=[dict(j["blocks"][0], boden="weg"), dict(j["blocks"][0], boden="neu")]))
    _reset_scene()
    got = _told(ops.MMTRACK_OT_import, directory=folder)
    warned = [m for kind, m in got if kind == {"WARNING"}]
    check(len(warned) == 1 and warned[0].startswith("Hindernis 1: Den Boden weg gibt es nicht."), "lost floor: %s" % got)
    _obstacle("Wuerfel", 2400, 1100, 2500, 1200, 400, 2000).pop("mm_height")
    got = _told(ops.MMTRACK_OT_export)
    check([m for kind, m in got if kind == {"WARNING"} and "Wuerfel: ragt durch neu" in m] != [], "cube: %s" % got)
    # nothing half loaded: every mesh is made before the scene changes
    good = _json(folder)
    _reset_scene()
    counts = len(bpy.data.objects), len(bpy.data.collections)
    face = good["befahrbar"][0]["faces"][0]["v"]
    for bad, text in (({"befahrbar": [{"name": "a", "faces": [None]}]}, "Befahrbar a, Fläche 1"),
                      ({"befahrbar": [{"name": "a", "faces": [{"v": face[:2]}]}]}, "Befahrbar a, Fläche 1"),
                      ({"decor": [{"name": "a", "faces": [{"v": [1, 2, 3]}]}]}, "Deko a, Fläche 1"),
                      ({"floors": None}, "floors muss eine Liste sein"), ({"floors": [{}]}, "section, index, z"),
                      ({"blocks": [{"polygon": 5}]}, "Hindernis 1"), ({"racing_line": [{}]}, "KeyError"),
                      ({"lists": [{}]}, "KeyError"), ({"start": {}}, "KeyError"),
                      ({"images": {"a": {"file": 5}}, "textures": 5}, "Error")):
        with open(os.path.join(folder, "track.json"), "w", encoding="utf-8") as fh:
            json.dump(dict(good, **bad), fh)
        r, msg = run(lambda: bpy.ops.mmtrack.import_folder(directory=folder))
        check(r == {"CANCELLED"} and text in msg and "Traceback" not in msg
              and (len(bpy.data.objects), len(bpy.data.collections)) == counts, "import refuses %s: %s" % (bad, msg))
    # found out only while the scene is built: a texture file is gone
    _write(folder, good)
    tex = os.path.join(folder, next(iter(good["textures"].values()))["file"])
    os.rename(tex, tex + ".weg")
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)
    for im in list(bpy.data.images):
        bpy.data.images.remove(im)
    r, msg = run(lambda: bpy.ops.mmtrack.import_folder(directory=folder))
    check(r == {"CANCELLED"} and "Traceback" not in msg
          and (len(bpy.data.objects), len(bpy.data.collections)) == counts, "missing texture: %s" % msg)
    os.rename(tex + ".weg", tex)
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "import works after all that")


def names_smoke(tmp):
    """Entries of the same name: every one keeps its mesh and its properties; a re-import over the objects of an
    earlier one replaces them."""
    long = "x" * 300
    drives = [_floor(n, 100 + 200 * i, material=i, section=i)
              for i, n in enumerate(("a", "a", "a.001", long, long))]
    decors = [{"name": n, "faces": _floor("", 100 + 200 * i, -900)["faces"]} for i, n in enumerate(("a", "a", "b"))]
    folder, _ = _drive_track(tmp, "nam", befahrbar=drives, decor=decors)

    def scene():
        """{x of the first corner: (object name, material, section)} of the drivable, {x: name} of the decor objects."""
        obs = [(round(min(v.co.x for v in o.data.vertices) * 1000), o) for o in bpy.data.objects if o.type == "MESH"]
        return ({x: (o.name, o.mm_material, o.get("mm_section")) for x, o in obs if o.get("mm_drive")},
                {x: o.name for x, o in obs if o.get("mm_decor")}, len(bpy.data.objects))
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "import same names")
    first = scene()
    check([v[1:] for _, v in sorted(first[0].items())] == [(i, i) for i in range(5)], "no floor lost: %s" % first[0])
    check([first[0][x][0] for x in (100, 300, 500)] == ["mm_drive_a", "mm_drive_a.002", "mm_drive_a.001"], "numbered")
    check(first[1] == {100: "mm_decor_a", 300: "mm_decor_a.001", 500: "mm_decor_b"}, "no decor lost: %s" % first[1])
    # the collection deleted alone: its objects stay behind in the scene
    coll = bpy.data.collections["mmtrack"]
    for o in list(coll.objects):
        if o.get("mm_drive") or o.get("mm_decor"):
            bpy.context.scene.collection.objects.link(o)
        else:
            bpy.data.objects.remove(o)
    bpy.data.collections.remove(coll)
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"} and scene() == first, "re-import replaces")
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export same names")
    j = _json(folder)
    check(sorted((d["material"], d["section"], d["faces"][0]["v"][0][0]) for d in j["befahrbar"])
          == [(i, i, 100 + 200 * i) for i in range(5)] and len({d["name"] for d in j["befahrbar"]}) == 5
          and [d["name"] for d in j["decor"]] == ["a", "a.001", "b"], "all entries exported under their own names")
    before = _text(folder)
    _reset_scene()
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}
          and bpy.ops.mmtrack.export_folder() == {"FINISHED"} and _text(folder) == before, "names stay from then on")
    # built in Blender alone: an object without the prefix beside the one with it
    _write(folder, dict(j, befahrbar=[_floor("aplateau", 100), _floor("b", 300)], decor=[]))
    _reset_scene()
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "import aplateau")
    bpy.data.objects["mm_drive_b"].name = "aplateau"
    for _ in range(2):
        check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export aplateau twice")
        got = {d["name"]: d["faces"][0]["v"][0][0] for d in _json(folder)["befahrbar"]}
        check(got == {"aplateau": 100, "aplateau.001": 300}, "both plateaus exported: %s" % got)
        _reset_scene()
        check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "import both plateaus")


def build_reports_smoke(tmp):
    """The build button reports every hint of the build as a warning of its own."""
    from types import SimpleNamespace
    from mmtrack import pack
    from mmtrack_blender import ops
    folder, cue = _drive_track(tmp, "rep", "RATMAZE1", befahrbar=[_floor("a", 100, -200), _floor("b", 400, -300)])
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "import for the build")
    got = []
    kept, pack.PAL_DISC_SHA256 = pack.PAL_DISC_SHA256, disc.image_sha256(cue)
    try:
        r = ops.MMTRACK_OT_build.execute(SimpleNamespace(gesehen="", report=lambda kind, m: got.append((kind, m))), bpy.context)
    finally:
        pack.PAL_DISC_SHA256 = kept
    check(r == {"FINISHED"}, "build mod: %s" % got)
    walls = [m for kind, m in got if kind == {"WARNING"} and "wirkt als Wand" in m]
    check([m.split(":")[0] for m in walls] == ["Befahrbar a", "Befahrbar b"], "one warning per hint: %s" % got)
    check(all("\n" not in m for _, m in got), "one line per report")
    infos = [m for kind, m in got if kind == {"INFO"}]
    check(infos and " -> " in infos[0] and not any("Befahrbar" in m for m in infos), "the package as info: %s" % infos)
    check(got[-1][0] == {"WARNING"}, "a warning comes last, where the status bar shows it")


def _whole_uvs(ob):
    """Every quad of the mesh shows the whole texture, its first corner bottom left."""
    uvl = ob.data.uv_layers.active
    for poly in ob.data.polygons:
        for k, uv in zip(poly.loop_indices, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            uvl.data[k].uv = uv


def _reset_scene():
    for o in list(bpy.data.collections["mmtrack"].all_objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(bpy.data.collections["mmtrack"])


def image_smoke(tmp):
    """An own image (JPG, 300 x 200) on a decor mesh and as an obstacle style: exported as PNG,
    built, re-imported with its material, offered in the style menu, exported again unchanged."""
    from mmtrack import cli, png
    from mmtrack_blender import ops
    d = os.path.join(tmp, "i")
    os.makedirs(d)
    data = test_trackdir.original()
    cue = synth.make_disc(d, {"MANIACS/TRACK/I.GT": data})
    folder = os.path.join(d, "i")
    trackdir.export(gt.read(data), "I", disc.image_sha256(cue), folder)
    bpy.context.preferences.addons["mmtrack_blender"].preferences.cue = cue
    _reset_scene()
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "import image track")
    img = bpy.data.images.new("holz", 300, 200)
    img.pixels[:] = [v for i in range(300 * 200) for v in ((0.8, 0.4, 0.1, 1.0) if (i % 300) < 150 else (0.1, 0.2, 0.9, 1.0))]
    jpg = os.path.join(d, "holz.jpg")
    img.filepath_raw = jpg
    img.file_format = "JPEG"
    img.save()
    bpy.data.images.remove(img)
    img = bpy.data.images.load(jpg)
    mat = bpy.data.materials.new("mm_bild_holz")
    mat.use_nodes = True
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = img
    me = bpy.data.meshes.new("Brett")
    me.from_pydata([(0.3, -0.3, 0.0), (0.7, -0.3, 0.0), (0.7, -0.7, 0.0), (0.3, -0.7, 0.0)], [], [[0, 3, 2, 1]])
    me.materials.append(mat)
    ob = bpy.data.objects.new("Brett", me)
    bpy.context.scene.collection.objects.link(ob)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    check(bpy.ops.mmtrack.mark_decor() == {"FINISHED"}, "mark image decor")
    check(("bild:holz", "bild:holz") in [i[:2] for i in ops._style_items(None, bpy.context)], "style menu offers bild:holz")
    # an obstacle with the image style alone keeps the image in the json
    bm = bpy.data.meshes.new("Klotz")
    bm.from_pydata([(0.1, -0.1, 0.0), (0.2, -0.1, 0.0), (0.2, -0.2, 0.0)], [], [[0, 1, 2]])
    blk = bpy.data.objects.new("mm_block_900", bm)
    blk["mm_block"] = 1
    blk["mm_style"] = "bild:holz"
    bpy.data.collections["mmtrack"].objects.link(blk)
    r, msg = run(bpy.ops.mmtrack.export_folder)
    check(r == {"FINISHED"}, "export image decor and block: %s" % msg)
    j = json.load(open(os.path.join(folder, "track.json"), encoding="utf-8"))
    check(j.get("images") == {"holz": {"file": "textures/eigene/holz.png", "size": [256, 171]}},
          "images in the json: %s" % j.get("images"))
    check(j["blocks"][-1].get("style") == "bild:holz", "block style %s" % j["blocks"][-1])
    w, h, _ = png.read(os.path.join(folder, "textures", "eigene", "holz.png"))
    check((w, h) == (300, 200), "PNG written at the image size: %dx%d" % (w, h))
    bpy.data.objects.remove(blk)
    r, msg = run(bpy.ops.mmtrack.export_folder)
    check(r == {"FINISHED"}, "export image decor: %s" % msg)
    check(cli.main(["build", cue, folder, "--out", os.path.join(d, "x.GT")]) == 0, "build with an image")
    before = open(os.path.join(folder, "track.json"), encoding="utf-8").read()
    pbefore = open(os.path.join(folder, "textures", "eigene", "holz.png"), "rb").read()
    _reset_scene()
    bpy.data.materials.remove(mat)
    bpy.data.images.remove(img)
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "re-import with an image")
    m2 = bpy.data.materials.get("mm_bild_holz")
    check(m2 is not None and ops._material_image(m2) is not None, "image material re-created")
    check(("bild:holz", "bild:holz") in [i[:2] for i in ops._style_items(None, bpy.context)], "menu after re-import")
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export re-imported image")
    check(open(os.path.join(folder, "track.json"), encoding="utf-8").read() == before, "image json unchanged")
    check(open(os.path.join(folder, "textures", "eigene", "holz.png"), "rb").read() == pbefore, "PNG unchanged")
    # colour level: material field -> track.json -> back on import (also onto a kept material)
    check(m2.mm_farben == "16", "level default 16")
    m2.mm_farben = "256"
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export level 256")
    j = json.load(open(os.path.join(folder, "track.json"), encoding="utf-8"))
    check(j["images"]["holz"].get("farben") == 256 and "raster" not in j["images"]["holz"], "json farben 256: %s" % j["images"])
    check(cli.main(["build", cue, folder, "--out", os.path.join(d, "x256.GT")]) == 0, "build with a 256-colour image")
    _reset_scene()
    bpy.data.materials.remove(m2)
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "re-import level 256")
    m2 = bpy.data.materials.get("mm_bild_holz")
    check(m2 is not None and m2.mm_farben == "256", "level 256 back after import")
    del j["images"]["holz"]["farben"]
    j["images"]["holz"]["raster"] = True
    trackdir.write_json(os.path.join(folder, "track.json"), j)
    _reset_scene()
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "re-import with kept material")
    check(bpy.data.materials["mm_bild_holz"].mm_farben == "16R", "kept material takes the level from track.json")
    # block palettes: 16B -> "bloecke": true, builds; back on import; kept material takes 16BR
    bpy.data.materials["mm_bild_holz"].mm_farben = "16B"
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export level 16B")
    j = json.load(open(os.path.join(folder, "track.json"), encoding="utf-8"))
    check(j["images"]["holz"].get("bloecke") is True and "raster" not in j["images"]["holz"], "json bloecke: %s" % j["images"])
    check(cli.main(["build", cue, folder, "--out", os.path.join(d, "xblk.GT")]) == 0, "build with a block image")
    _reset_scene()
    bpy.data.materials.remove(bpy.data.materials["mm_bild_holz"])
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "re-import level 16B")
    check(bpy.data.materials["mm_bild_holz"].mm_farben == "16B", "level 16B back after import")
    j["images"]["holz"]["raster"] = True
    trackdir.write_json(os.path.join(folder, "track.json"), j)
    _reset_scene()
    check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "re-import 16BR with kept material")
    check(bpy.data.materials["mm_bild_holz"].mm_farben == "16BR", "kept material takes 16BR")
    bpy.data.materials["mm_bild_holz"].mm_farben = "16"
    check(bpy.ops.mmtrack.export_folder() == {"FINISHED"}, "export level 16 again")
    check(open(os.path.join(folder, "track.json"), encoding="utf-8").read() == before, "level 16: json as before")
    # a 16-bit PNG loads as a float (scene-linear) buffer: the export must still write sRGB values
    grey = bpy.data.images.new("grau", 8, 8)
    grey.pixels[:] = [0.5, 0.5, 0.5, 1.0] * 64
    p16 = os.path.join(d, "grau16.png")
    grey.filepath_raw = p16
    grey.file_format = "PNG"
    scene = bpy.context.scene
    scene.render.image_settings.color_depth = "16"
    grey.save_render(p16, scene=scene)
    bpy.data.images.remove(grey)
    g16 = bpy.data.images.load(p16)
    check(g16.is_float, "16-bit PNG loads as float")
    m16 = bpy.data.materials.get("mm_bild_holz")
    next(n for n in m16.node_tree.nodes if n.type == "TEX_IMAGE").image = g16
    out16 = os.path.join(d, "g16.png")
    ops.write_image_png(bpy.context, g16, out16)
    _, _, rows = png.read(out16)
    check(abs(rows[0][0][0] - 128) <= 2 and rows[0][0][3] == 255, "16-bit PNG exported as sRGB: %s" % (rows[0][0],))


def _drag(ob, k, by):
    """What a user does: select a point of the road's curve and move it."""
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for i, q in enumerate(ob.data.splines[0].bezier_points):
        q.select_control_point = q.select_left_handle = q.select_right_handle = i == k
    bpy.ops.transform.translate(value=by)
    bpy.ops.object.mode_set(mode="OBJECT")


def road_smoke(tmp):
    """A new track: made, bent, widened, exported, imported again, with an obstacle on it, built."""
    import math
    from unittest import mock
    from mmtrack import base, pack, road
    from mmtrack_blender import convert, ops
    d = os.path.join(tmp, "neu")
    os.makedirs(d)
    check([t[0] for t in ops.TEMPLATES] == list(base.TEMPLATES), "the same templates as mmtrack")
    cue = synth.make_disc(d, {"MANIACS/TRACK/RATMAZE1.GT": test_base.stock(),
                              "SLES_019.21": test_menu.exe(), "MANIACS/DATA/TRACKSEL.MNG": test_menu.mng(room=1800),
                              "MANIACS/TRACK/RATMAZE1.TT": test_ghost.stock()})
    p = bpy.context.preferences.addons["mmtrack_blender"].preferences
    p.cue, p.out, p.mod_id = cue, os.path.join(d, "mods"), "smoke.neu"

    def make():
        return bpy.ops.mmtrack.new_track(directory=d, vorlage="RATMAZE1", ordner="oval")
    r, msg = run(make)
    check(r == {"CANCELLED"} and "schon eine Strecke geladen" in msg, "new track over a loaded one: %s" % msg)
    _reset_scene()
    check(make() == {"FINISHED"}, "new track")
    folder = os.path.join(d, "oval")
    before = _text(folder)
    _reset_scene()
    r, msg = run(make)
    check(r == {"CANCELLED"} and "liegt schon eine Strecke" in msg and _text(folder) == before, "folder taken: %s" % msg)
    obs = bpy.data.objects

    def load():
        check(bpy.ops.mmtrack.import_folder(directory=folder) == {"FINISHED"}, "import new track")
        return bpy.data.collections["mmtrack"], obs["Straße"]

    def export():
        r, msg = run(bpy.ops.mmtrack.export_folder)
        check(r == {"FINISHED"}, "export new track %s" % msg)
        return _text(folder)

    def marks():
        return [o for o in bpy.data.collections["mmtrack"].all_objects if "mm_teil" in o]

    def line():
        return [convert.from_blender(p, "", []) for p in ops._racing_line(obs["mm_racing_line"])]
    coll, ob = load()
    start = convert.from_blender(obs["mm_start"].location, "", [])
    points = ob.data.splines[0].bezier_points
    check(len(points) <= 8 and ob.mm_strasse.breite == 800 and ob.mm_strasse.material == -1 and len(marks()) == 10,
          "curve, settings and items")
    preview = obs["mm_strasse_vorschau"]
    check(preview.hide_select and len(preview.data.polygons) == 34 * 11, "locked preview")
    check(export() == before, "unchanged new track: same track.json")

    # marking functions leave the preview alone, also when a script selects it
    preview = obs["mm_strasse_vorschau"]
    preview.hide_select = False
    for o in bpy.context.selected_objects:
        o.select_set(False)
    preview.select_set(True)
    for op in (bpy.ops.mmtrack.mark_block, bpy.ops.mmtrack.mark_decor, bpy.ops.mmtrack.mark_drive):
        op()
    check(preview.name == "mm_strasse_vorschau" and not {"mm_block", "mm_decor", "mm_drive"} & set(preview.keys()),
          "preview not marked")

    # every point dragged once each way: how many of the roads are good ones
    good, count = {}, len(points)
    for far in (1.5, 2.0):
        for k in range(count):
            a, b = points[k - 1].co, points[(k + 1) % count].co
            way = (b - a).normalized() * far
            for name, by in (("out", (way.y, -way.x, 0)), ("sideways", (way.x, way.y, 0))):
                if name == "out" and (points[k].co - sum((q.co for q in points), a * 0) / count).dot(by) < 0:
                    by = tuple(-c for c in by)
                old = tuple(points[k].co)
                _drag(ob, k, by)
                points = ob.data.splines[0].bezier_points
                check(math.dist(points[k].co, old) > far - .01, "point %d dragged" % k)
                r, msg = run(bpy.ops.mmtrack.update_road)
                good[far, name] = good.get((far, name), 0) + (r == {"FINISHED"})
                _drag(ob, k, tuple(-c for c in by))
                points = ob.data.splines[0].bezier_points
    print("dragged by 1500 and 2000: %s of %d points give a good road" % (good, count))
    check(good[1.5, "out"] == good[1.5, "sideways"] == count, "every point can be dragged by 1500")
    check(bpy.ops.mmtrack.update_road() == {"FINISHED"} and export() == before, "dragged back: same track.json")

    # points moved, another width: line, start and items follow and stay automatic
    old = line()
    _drag(ob, max(range(count), key=lambda k: points[k].co.x), (.6, 0, 0))
    ob.mm_strasse.breite = 900
    ob.mm_strasse.wand_1 = (0, 0, 1)
    ob.mm_strasse.zielzeit = 16.2
    check(bpy.ops.mmtrack.update_road() == {"FINISHED"} and line() != old and _text(folder) == before, "update writes nothing")
    bent = export()
    j = _json(folder)
    s = j["strasse"]
    check(not {"racing_line", "start"} & set(j) and "teile" not in s, "automatic things stay out: %s" % sorted(j))
    check(s["zielzeit"] == 1620 and s["aussehen"]["wand"] == ["farbe:0000ff", "farbe:dcdcdc"]
          and {p["breite"] for p in s["punkte"]} == {900}
          and (15886 + 600, 22000) in [(p["x"], p["y"]) for p in s["punkte"]],
          "road in the json: %s" % s)
    check(j["blocks"] == j["decor"] == j["lists"] == [] and "befahrbar" not in j, "preview not exported")
    for _ in range(2):
        _reset_scene()
        load()
        check(export() == bent, "there and back again")

    # an obstacle on the road
    _obstacle("Klotz", 9000, 19250, 9200, 19450, -4194, 300)
    got = _told(ops.MMTRACK_OT_export)
    check(len(_json(folder)["blocks"]) == 1 and not any("Klotz" in m for _, m in got), "obstacle on the road: %s" % got)
    check(any("Hindernis 1" in m for kind, m in got if kind == {"WARNING"}), "it blocks the automatic line: %s" % got)
    with_block = _text(folder)
    _reset_scene()
    load()
    zs = sorted({round(-1000 * v.co.z) for v in obs["mm_block_000"].data.vertices})
    check(zs == [-4494, -4194] and export() == with_block, "obstacle stays on the road: %s" % zs)
    check(bpy.ops.mmtrack.route_line() == {"FINISHED"} and _json(folder).get("racing_line")
          and "start" not in _json(folder), "way round the obstacle is written")
    routed = _text(folder)
    check(export() == routed, "and stays")
    with mock.patch.object(pack, "PAL_DISC_SHA256", disc.image_sha256(cue)):
        got = _told(ops.MMTRACK_OT_build)
    package = os.path.join(d, "mods", "smoke.neu", "1.0.0", "assets")
    check({"RATMAZE1.GT", "RATMAZE1.TT"} <= set(os.listdir(package)), "package with ghost: %s" % got)
    check(sum("Speicherkarte" in m for _, m in got) == 1 and not any("Hindernis 1" in m for _, m in got),
          "one hint about records, none about the obstacle: %s" % got)
    obs.remove(obs["mm_block_000"])
    check(bpy.ops.mmtrack.auto_line() == {"FINISHED"} and export() == bent, "line automatic again")

    # the road changed outside of Blender since it was loaded: nothing is written without a question
    ours = _text(folder)
    j = _json(folder)
    for q in j["strasse"]["punkte"]:
        q["breite"] = 1000
    trackdir.write_json(os.path.join(folder, "track.json"), j)
    theirs = _text(folder)
    for op in (bpy.ops.mmtrack.export_folder, bpy.ops.mmtrack.build_mod, bpy.ops.mmtrack.route_line):
        r, msg = run(op)
        check(r == {"CANCELLED"} and "außerhalb von Blender" in msg and _text(folder) == theirs, "newer road kept: %s" % msg)
    for cls in (ops.MMTRACK_OT_export, ops.MMTRACK_OT_build, ops.MMTRACK_OT_route_line):
        asked = []
        manager = SimpleNamespace(invoke_props_dialog=lambda op, **kw: asked.append(kw) or {"RUNNING_MODAL"})
        op = SimpleNamespace(gesehen="", execute=lambda context: {"FINISHED"}, bl_label=cls.bl_label)
        r = cls.invoke(op, SimpleNamespace(window_manager=manager), None)
        check(r == {"RUNNING_MODAL"} and len(asked) == 1 and op.gesehen == ops.road_stamp(folder), "the button asks")
    seen = ops.road_stamp(folder)
    j["strasse"]["punkte"][0]["breite"] = 1010
    trackdir.write_json(os.path.join(folder, "track.json"), j)
    r, msg = run(lambda: bpy.ops.mmtrack.export_folder(gesehen=seen))
    check(r == {"CANCELLED"} and _json(folder) == j, "changed again after the question: %s" % msg)
    check(bpy.ops.mmtrack.export_folder(gesehen=ops.road_stamp(folder)) == {"FINISHED"} and _text(folder) == ours,
          "overwritten after a yes")
    op = SimpleNamespace(gesehen="x", execute=lambda context: {"FINISHED"})
    check(ops.MMTRACK_OT_export.invoke(op, None, None) == {"FINISHED"} and op.gesehen == "", "own road: no question")
    bpy.data.collections["mmtrack"]["mm_stand"] = "as an undo leaves it"
    check(export() == ours, "after an undo the own export is still known")

    # line, start and items changed by hand, then the road moves away from them
    obs["mm_racing_line"].data.splines[0].points[3].co.y += 0.1
    obs["mm_start"].location.x += 0.2
    copy = marks()[0].copy()
    bpy.data.collections["mmtrack"].objects.link(copy)
    copy.location.x += 0.1
    got = _told(ops.MMTRACK_OT_export)
    j = _json(folder)
    check({"racing_line", "start"} <= set(j) and len(j["strasse"]["teile"]) == 11
          and not any("neben der Straße" in m for _, m in got), "changed by hand: written, no warning: %s" % got)
    by_hand = _text(folder)
    _reset_scene()
    coll, ob = load()
    check(export() == by_hand, "changed by hand: there and back")
    _turn_round(ob)                                             # against the line: no lap would count
    for op in (ops.MMTRACK_OT_update_road, ops.MMTRACK_OT_export):
        warned = [m for kind, m in _told(op) if kind == {"WARNING"} and "gegen die Fahrtrichtung" in m]
        check(len(warned) == 1 and "Fahrlinie und Start automatisch" in warned[0], "road turned round: %s" % warned)
    with mock.patch.object(pack, "PAL_DISC_SHA256", disc.image_sha256(cue)):
        r, msg = run(bpy.ops.mmtrack.build_mod)
    check(r == {"CANCELLED"} and "gegen die Fahrtrichtung" in msg, "turned round: not built: %s" % msg)
    _turn_round(ob)
    check(export() == by_hand, "and turned back")
    obs["mm_racing_line"].name = "weg"
    r, msg = run(bpy.ops.mmtrack.export_folder)
    check(r == {"CANCELLED"} and "Fahrlinie und Start automatisch" in msg, "line gone, the button is named: %s" % msg)
    obs["weg"].name = "mm_racing_line"
    ob.location.y += 3
    old = line()
    for op in (ops.MMTRACK_OT_update_road, ops.MMTRACK_OT_export):
        warned = [m for kind, m in _told(op) if kind == {"WARNING"} and "neben der Straße" in m]
        check(len(warned) == 3 and sum("Fahrlinie und Start automatisch" in m for m in warned) == 2 and line() == old,
              "road moved away: %s" % warned)
    check(bpy.ops.mmtrack.auto_line() == {"FINISHED"} and line() != old, "button puts them back")
    ob.mm_strasse.teile = False
    check(marks() == [] and export(), "items switched off")
    j = _json(folder)
    check(j["strasse"]["teile"] == [] and not {"racing_line", "start"} & set(j), "no items in the json")
    ob.mm_strasse.teile = True
    check(export() and len(marks()) == 10 and "teile" not in _json(folder)["strasse"], "items switched on")
    check(convert.from_blender(obs["mm_start"].location, "", [])[1] == start[1] - 3000, "start moved with the road")

    # an own image as the look of the road
    mat = bpy.data.materials.new("mm_bild_belag")
    mat.use_nodes = True
    mat.node_tree.nodes.new("ShaderNodeTexImage").image = bpy.data.images.new("belag", 32, 32)
    mat.mm_farben = "256"
    ob.mm_strasse.boden_bild = "bild:belag"
    check(bpy.ops.mmtrack.update_road() == {"FINISHED"} and export(), "image on the road")
    j = _json(folder)
    check(j["strasse"]["aussehen"]["boden"] == ["bild:belag"] and j["images"]["belag"]["farben"] == 256
          and mat.mm_farben == "256", "image in the json: %s" % j.get("images"))
    check("bild:belag" in ops._road_styles(None, bpy.context, "BEL"), "image offered")

    # the panel
    check("breite" in _panel(ob) and "mmtrack.update_road" in _panel(ob), "panel of the road")
    check("breite" not in _panel(None) and "mmtrack.auto_line" in _panel(None), "panel without the road selected")

    # a wrong road: message, cursor, nothing written
    saved = _text(folder)
    _drag(ob, 4, (0, 0, 5))
    bpy.context.scene.cursor.location = (0, 0, 0)
    for op in (bpy.ops.mmtrack.update_road, bpy.ops.mmtrack.export_folder, bpy.ops.mmtrack.build_mod):
        r, msg = run(op)
        check(r == {"CANCELLED"} and "zu steil" in msg and "Traceback" not in msg and _text(folder) == saved, "steep: %s" % msg)
    x, y, _ = convert.from_blender(bpy.context.scene.cursor.location, "", [])
    check("(%d, %d)" % (x, y) in msg, "cursor at the place")
    _drag(ob, 4, (0, 0, -5))
    spline = ob.data.splines[0]
    for what, key, bad, fine, text in ((spline.bezier_points[4], "radius", 0.0, 1.0, "Radius"),
                                       (spline, "use_cyclic_u", False, True, "nicht geschlossen")):
        setattr(what, key, bad)
        r, msg = run(bpy.ops.mmtrack.export_folder)
        check(r == {"CANCELLED"} and text in msg and _text(folder) == saved, "refused: %s" % msg)
        setattr(what, key, fine)
    twin = ob.copy()
    coll.objects.link(twin)
    r, msg = run(bpy.ops.mmtrack.export_folder)
    check(r == {"CANCELLED"} and "2 Straßen" in msg, "two roads: %s" % msg)
    obs.remove(twin)

    # a point deleted in edit mode; the road deleted
    count = len(ob.data.splines[0].bezier_points)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for k, q in enumerate(ob.data.splines[0].bezier_points):
        q.select_control_point = q.select_left_handle = q.select_right_handle = k == 2
    bpy.ops.curve.delete(type="VERT")
    check(bpy.ops.mmtrack.update_road() == {"FINISHED"} and ob.mode == "EDIT", "update in edit mode")
    bpy.ops.object.mode_set(mode="OBJECT")
    left = len(ob.data.splines[0].bezier_points)
    check(left == count - 1 and export(), "point deleted: %d left of %d" % (left, count))
    road.read(_json(folder)["strasse"])
    obs.remove(ob)
    r, msg = run(bpy.ops.mmtrack.export_folder)
    check(r == {"CANCELLED"} and "Straße" in msg and "fehlt" in msg, "road deleted: %s" % msg)


try:
    main()
except SystemExit:
    raise
except Exception:
    traceback.print_exc()
    sys.exit(1)
sys.exit(0)
