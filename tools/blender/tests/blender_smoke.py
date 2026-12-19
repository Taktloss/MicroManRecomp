"""Smoke test inside Blender, synthetic data only:
blender -b --factory-startup --python tools/blender/tests/blender_smoke.py
Exit code 0 = passed."""
import json
import shutil
import os
import sys
import tempfile
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path[:0] = [os.path.join(REPO, "tools", "blender"), os.path.join(REPO, "tools"),
                os.path.join(REPO, "tools", "mmtrack", "tests")]

import addon_utils  # noqa: E402
import bpy  # noqa: E402

import synth  # noqa: E402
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
    shutil.rmtree(tmp)
    print("SMOKE OK")


try:
    main()
except SystemExit:
    raise
except Exception:
    traceback.print_exc()
    sys.exit(1)
sys.exit(0)
