"""Blender side: operators, panel, preferences. All format work is in convert.py and the core
library tools/mmtrack (found through the add-on preference "Repo-Ordner")."""
import contextlib
import hashlib
import io
import json
import os
import sys
from types import SimpleNamespace

import bpy
from bpy.props import (BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty, PointerProperty,
                       StringProperty)

from . import convert

ADDON = __package__
COLLECTION = "mmtrack"
CURVE = "mm_racing_line"
NAME_BYTES = convert.NAME_BYTES if bpy.app.version < (5, 0, 0) else 255    # of an object name
DEFAULT_REPO = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))


def prefs(context):
    return context.preferences.addons[ADDON].preferences


def core(context):
    """The mmtrack core library (tools/mmtrack of the repository)."""
    tools = os.path.join(bpy.path.abspath(prefs(context).repo), "tools")
    if not os.path.isfile(os.path.join(tools, "mmtrack", "__init__.py")):
        raise convert.ConvertError(["Repo-Ordner in den Add-on-Einstellungen zeigt nicht auf das "
                                    "MicroManRecomp-Repository (tools/mmtrack fehlt): %s" % tools])
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import mmtrack
    from mmtrack import disc, gt, trackdir
    return mmtrack, disc, gt, trackdir


def original(context, j):
    """The track as it is on the disc; for a new one the empty track with its road."""
    _, disc, gt, trackdir = core(context)
    cue = bpy.path.abspath(prefs(context).cue)
    if not os.path.isfile(cue):
        raise convert.ConvertError(["Disc (.cue) in den Add-on-Einstellungen fehlt: %s" % cue])
    f = disc.find(cue, j["track"] + ".GT")
    data = disc.read_file(cue, f)
    return gt.read(trackdir.original(data, j), f.name)


def stand_messages(track, j, new, feet, old):
    """Writes into the obstacles of the new track.json on which own floors they stand; returns the messages, also about
    those far from the floor of the track that the build puts them on
    [(kind of report, text)]. feet: from convert.blocks_from_meshes; old: the scene comes from an import without
    heights for obstacles."""
    if not feet:
        return []
    from mmtrack import ground, objects, stand, trackdir
    names, zs, tops = zip(*feet)
    payload = trackdir.ground_payload(track, new)
    known = convert.known_feet(j, new, zs, objects.floors(track.chunk(0, 0).payload)) if old else zs

    def off():
        lows = {s.number: s.low for s, _ in stand.on_track(payload, new["blocks"], new.get("befahrbar"))}
        return [("WARNING", m) for m in convert.off_floor(
            new["blocks"], known, [lows.get(n) for n in range(1, len(new["blocks"]) + 1)], names)]
    if not new.get("befahrbar"):
        return off()
    column = ground.Ground(payload).column

    def assign(blocks, zs):
        return convert.assign_floors(blocks, zs, new["befahrbar"], lambda x, y: [g[0] for g in column(x, y)], names,
                                     j.get("blocks"))
    unknown = [None if k else z for k, z in zip(known, zs)]
    out = [("INFO", m) for m in assign(new["blocks"], known)]
    if assign([dict(b) for b in new["blocks"]], unknown):        # copies: only to see whether one is left out
        out.append(("WARNING", convert.OLDER_IMPORT))
    return out + off() + [("WARNING", m) for m in convert.pierced(new["blocks"], known, tops, new["befahrbar"], names)]


class MMTRACK_Prefs(bpy.types.AddonPreferences):
    bl_idname = ADDON
    repo: StringProperty(name="Repo-Ordner", subtype="DIR_PATH", default=DEFAULT_REPO)
    cue: StringProperty(name="Disc (.cue)", subtype="FILE_PATH")
    out: StringProperty(name="Mod-Ausgabe", subtype="DIR_PATH",
                        description="z. B. <Spielordner>/mods/installed")
    mod_id: StringProperty(name="Mod-ID", default="mmtrack.meinestrecke")

    def draw(self, context):
        for p in ("repo", "cue", "out", "mod_id"):
            self.layout.prop(self, p)


# ---------------------------------------------------------------- import

def _material(name, folder, j):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if name == convert.UNTEXTURED:
        return mat
    tex = name[len("mm_tex_"):]
    t = j.get("textures", {}).get(tex)
    if not t:
        return mat
    path = os.path.join(folder, t["file"])
    img = bpy.data.images.load(path, check_existing=True)
    img["mm_texture"] = tex
    if hasattr(mat, "use_nodes"):
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    node = nt.nodes.new("ShaderNodeTexImage")
    node.image = img
    node.interpolation = "Closest"
    if bsdf:
        nt.links.new(node.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(node.outputs["Alpha"], bsdf.inputs["Alpha"])
    return mat


def _build_mesh(md, folder, j, coll):
    me = bpy.data.meshes.new(md.name)
    me.from_pydata(md.verts, [], md.faces)
    a_poly = me.attributes.new("mm_poly", "INT", "FACE")
    a_wall = me.attributes.new("mm_wall", "INT", "FACE")
    a_poly.data.foreach_set("value", md.poly)
    a_wall.data.foreach_set("value", md.wall)
    uvl = me.uv_layers.new(name="UVMap")
    col = me.color_attributes.new("mm_color", "FLOAT_COLOR", "CORNER")
    names = sorted(set(md.material))
    for n in names:
        me.materials.append(_material(n, folder, j))
    for fi, poly in enumerate(me.polygons):
        poly.material_index = names.index(md.material[fi])
        for c, li in enumerate(poly.loop_indices):
            if md.uv[fi] is not None:
                uvl.data[li].uv = md.uv[fi][c]
            col.data[li].color = md.color[fi][c]
    ob = bpy.data.objects.new(md.name, me)
    coll.objects.link(ob)
    return ob


def _image_material(name, folder, j):
    """Material mm_bild_<name> with its exported PNG (an existing material keeps its image); its
    colour level always follows track.json."""
    im = (j.get("images") or {}).get(name[len(convert.IMAGE_PREFIX):])
    mat = bpy.data.materials.get(name)
    if mat is not None:
        mat.mm_farben = convert.image_level(im)
        return mat
    mat = bpy.data.materials.new(name)
    mat.mm_farben = convert.image_level(im)
    if not isinstance(im, dict) or not isinstance(im.get("file"), str):
        return mat
    path = os.path.join(folder, im["file"])
    if not os.path.isfile(path):
        return mat
    img = bpy.data.images.load(path, check_existing=True)
    if hasattr(mat, "use_nodes"):
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    node = nt.nodes.new("ShaderNodeTexImage")
    node.image = img
    node.interpolation = "Closest"
    if bsdf:
        nt.links.new(node.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(node.outputs["Alpha"], bsdf.inputs["Alpha"])
    return mat


def _material_image(mat):
    """The image of the first image-texture node of a material, None without one."""
    if mat is None or not getattr(mat, "node_tree", None):
        return None
    node = next((n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image), None)
    return node.image if node else None


def scene_images():
    """{name: bpy image} of every mm_bild_<name> material with an image."""
    out = {}
    for mat in bpy.data.materials:
        if mat.name.startswith(convert.IMAGE_PREFIX) and convert.image_name_ok(mat.name[len(convert.IMAGE_PREFIX):]):
            img = _material_image(mat)
            if img is not None and img.size[0] > 0 and img.size[1] > 0:
                out[mat.name[len(convert.IMAGE_PREFIX):]] = img
    return out


def _srgb(v):
    """Scene-linear 0..1 -> sRGB 0..1."""
    v = max(0.0, min(1.0, v))
    return 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055


def write_image_png(context, img, path):
    """The image as an 8-bit RGBA PNG at its own size (rows top-down), whatever its source format.
    Float buffers (16-bit PNG, EXR, HDR) hold scene-linear colour: written as sRGB, as Blender
    shows them."""
    core(context)                    # puts tools/ on sys.path
    from mmtrack import png
    w, h = img.size
    px = list(img.pixels[:])
    if img.is_float and not img.colorspace_settings.is_data:
        px = [v if i % 4 == 3 else _srgb(v) for i, v in enumerate(px)]
    rows = []
    for y in range(h - 1, -1, -1):
        o = y * w * 4
        rows.append([tuple(max(0, min(255, int(round(px[o + 4 * x + c] * 255)))) for c in range(4))
                     for x in range(w)])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    png.write(path, w, h, rows)


def _decor_material(name, folder, j):
    if name.startswith(convert.IMAGE_PREFIX):
        return _image_material(name, folder, j)
    if name == convert.LIT_MATERIAL:
        mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        mat.diffuse_color = (0.65, 0.77, 1.0, 0.5)
        return mat
    if name.startswith("mm_farbe_"):
        col = convert.color_preview(convert.COLOR + name[len("mm_farbe_"):])
        mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        mat.diffuse_color = col[1]
        return mat
    return bpy.data.materials.get(name) or _material(name, folder, j)


def _build_decor(md, folder, j, coll):
    """A decor mesh (mm_decor = 1) with its materials (an empty slot = automatic style) and UVs;
    a stale object of the same name goes first, or the new one would get another name."""
    old = bpy.data.objects.get(md.name)
    if old is not None:
        bpy.data.objects.remove(old)
    me = bpy.data.meshes.new(md.name)
    me.from_pydata(md.verts, [], md.faces)
    uvl = me.uv_layers.new(name="UVMap")
    names = sorted(set(md.material), key=lambda n: (n is not None, n or ""))
    for n in names:
        me.materials.append(None if n is None else _decor_material(n, folder, j))
    for fi, poly in enumerate(me.polygons):
        poly.material_index = names.index(md.material[fi])
        if md.uv[fi] is not None:
            for c, li in enumerate(poly.loop_indices):
                uvl.data[li].uv = md.uv[fi][c]
    ob = bpy.data.objects.new(md.name, me)
    ob["mm_decor"] = 1
    coll.objects.link(ob)
    return ob


def _build_drive(md, props, folder, j, coll):
    """A drivable mesh: built like decor, plus mm_drive = 1 and the properties."""
    ob = _build_decor(md, folder, j, coll)
    del ob["mm_decor"]
    ob["mm_drive"] = 1
    ob.mm_spezial = props["spezial"].upper()
    ob.mm_material = props["material"]
    ob["mm_visible"] = 1 if props["visible"] else 0
    if "section" in props:
        ob["mm_section"] = props["section"]
        ob.id_properties_ui("mm_section").update(min=0, description="Sektion der Strecke, zu der der Boden gehört "
                                                                    "(ohne: der Build wählt sie)")
    if props.get("offen"):
        ob["mm_offen"] = 1
    if "dicke" in props:
        _set_thickness(ob, props["dicke"])
    return ob


def _set_thickness(ob, dicke):
    ob["mm_dicke"] = dicke
    ob.id_properties_ui("mm_dicke").update(min=convert.THICK_MIN, max=convert.THICK_MAX, default=convert.THICK,
                                           description="So weit liegt die Unterseite unter dem tiefsten Punkt der Fläche")


def _drive_props(ob):
    return {"spezial": ob.mm_spezial.lower(), "material": ob.mm_material,
            "visible": bool(ob.get("mm_visible", 1)), "section": ob.get("mm_section"),
            "offen": ob.get("mm_offen"), "dicke": ob.get("mm_dicke")}


def _decor_data(context, ob, unmirror=False):
    """MeshData of a decor object in world coordinates, modifiers applied. unmirror: a mirrored object
    (negative scale) turns its faces' corners around; put them back (first corner and UVs kept), so that
    the winding still shows the side Blender shows (which side is up decides what becomes floor)."""
    dg = context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    try:
        mw = ob.matrix_world
        md = convert.MeshData(ob.name)
        md.verts = [tuple(mw @ v.co) for v in me.vertices]
        uvl = me.uv_layers.active
        turn = unmirror and mw.determinant() < 0
        for poly in me.polygons:
            loops = list(poly.loop_indices)
            if turn:
                loops[1:] = loops[:0:-1]
            md.faces.append([me.loops[li].vertex_index for li in loops])
            mat = me.materials[poly.material_index] if len(me.materials) > poly.material_index else None
            md.material.append(mat.name if mat else None)
            md.uv.append([tuple(uvl.data[li].uv) for li in loops] if uvl else None)
        return md
    finally:
        ev.to_mesh_clear()


class MMTRACK_OT_import(bpy.types.Operator):
    """Streckenordner (track.json + textures/) als Blender-Objekte laden"""
    bl_idname = "mmtrack.import_folder"
    bl_label = "Streckenordner importieren"
    directory: StringProperty(subtype="DIR_PATH")

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        return load_folder(self, context, bpy.path.abspath(self.directory))


def load_folder(op, context, folder):
    """The import, for the operator op."""
    try:
        with open(os.path.join(folder, "track.json"), encoding="utf-8") as fh:
            j = json.load(fh)
        convert.check_shape(j)
        stamp = _stamp(j)
        if j.get("befahrbar", []) is None:
            del j["befahrbar"]
        # all that can be wrong with the values, before the scene changes
        load = _loaded(context, j)
    except convert.ConvertError as e:
        for m in e.messages:
            op.report({"ERROR"}, m)
        return {"CANCELLED"}
    except (OSError, ValueError) as e:
        op.report({"ERROR"}, str(e))
        return {"CANCELLED"}
    except Exception as e:                       # disc / format errors of the core
        op.report({"ERROR"}, "%s: %s" % (type(e).__name__, e))
        return {"CANCELLED"}
    if COLLECTION in bpy.data.collections:
        op.report({"ERROR"}, "Es ist schon eine Strecke geladen (Sammlung '%s')." % COLLECTION)
        return {"CANCELLED"}
    coll = bpy.data.collections.new(COLLECTION)
    context.scene.collection.children.link(coll)
    try:
        _fill(coll, folder, j, load)
    except Exception as e:                       # a missing texture: nothing half loaded stays, or the next
        for ob in list(coll.objects):            # import would be refused
            bpy.data.objects.remove(ob)
        bpy.data.collections.remove(coll)
        op.report({"ERROR"}, "%s: %s" % (type(e).__name__, str(e).strip()))
        return {"CANCELLED"}
    coll["mm_stand"] = stamp
    for m in load.warnings:
        op.report({"WARNING"}, m)
    op.report({"INFO"}, "%s: %d Polygonlisten geladen." % (j["track"], len(j["lists"])))
    return {"FINISHED"}


def _loaded(context, j):
    """All that an import puts into the scene, computed from the original track and track.json. j: this track.json,
    for a new track with its automatic racing line and start; new: a new track (new_road), else None."""
    core(context)
    from mmtrack import blocks, stand, trackdir
    new = new_road(context, j) if "strasse" in j else None
    track = new.track if new else original(context, j)
    if new:
        j = dict({"racing_line": new.line, "start": new.start}, **j)
    info = trackdir.poly_info(track)
    drive_props = convert.drive_props(j, NAME_BYTES)
    payload = trackdir.ground_payload(track, j) if j.get("blocks") else None
    planes = blocks.floors_xy(payload) if payload else []
    stands = stand.on_track(payload, j["blocks"], j.get("befahrbar")) if new and payload else []
    ons = {s.number: s.on for s, _ in stands}
    convert.racing_points(j), convert.racing_ids(j), convert.start_pose(j)       # built from j by their own functions
    return SimpleNamespace(
        j=j, new=new, info=info, lists=convert.to_meshes(j, info["walls"], info["textures"]),
        blocks=convert.blocks_to_meshes(j, planes, new and new.road, ons), floors=convert.floor_empties(j),
        decor=convert.decor_to_meshes(j, NAME_BYTES), drive=convert.drive_to_meshes(j, NAME_BYTES),
        drive_props=drive_props, warnings=convert.lost_floors(j))


def _fill(coll, folder, j, load):
    """The objects of an import (_loaded) in its collection."""
    coll["mm_folder"] = folder
    coll["mm_styles"] = ",".join(load.info.get("styles", []))
    coll["mm_color_ok"] = 1 if load.info.get("color") else 0
    coll["mm_decor_ok"] = 1          # imported with decor support: the scene owns the decor
    coll["mm_drive_ok"] = 1          # likewise for the drivable meshes
    coll["mm_stand_ok"] = 1          # every obstacle stands at the height of its floor
    coll["mm_images"] = ",".join(sorted(j.get("images") or {}))
    for n in sorted(j.get("images") or {}):
        _image_material(convert.IMAGE_PREFIX + n, folder, j)
    for md in load.lists:
        _build_mesh(md, folder, j, coll)
    for md, b in zip(load.blocks, j.get("blocks", [])):
        me = bpy.data.meshes.new(md.name)
        me.from_pydata(md.verts, [], md.faces)
        ob = bpy.data.objects.new(md.name, me)
        ob["mm_block"] = 1
        if b.get("height") is not None:
            ob["mm_height"] = b["height"]
        ob["mm_visible"] = 0 if b.get("visible", True) is False else 1
        if b.get("style"):
            ob["mm_style"] = b["style"]
        _block_look(ob)
        coll.objects.link(ob)
    for f in load.floors:
        e = bpy.data.objects.new(f.name, None)
        e.location = f.location
        e["mm_floor_z"] = f.z
        coll.objects.link(e)
    racing_curve(coll, load.j)
    start_arrow(coll, load.j)
    if load.new:
        _fill_road(coll, load.new)
    for md in load.decor:
        _build_decor(md, folder, j, coll)
    for md in load.drive:
        _build_drive(md, load.drive_props[md.name], folder, j, coll)


def racing_curve(coll, j):
    """The racing line as one cyclic poly curve in driving order; mm_line_ids (JSON) remembers
    where each numbered point sat, so the export can tell kept points from new ones."""
    old = bpy.data.objects.get(CURVE)
    if old is not None:
        cu_old = old.data
        bpy.data.objects.remove(old)
        if cu_old.users == 0:
            bpy.data.curves.remove(cu_old)
    cu = bpy.data.curves.new(CURVE, "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("POLY")
    pts = convert.racing_points(j)
    sp.points.add(len(pts) - 1)
    for p, co in zip(sp.points, pts):
        p.co = (co[0], co[1], co[2], 1.0)
    sp.use_cyclic_u = True
    ob = bpy.data.objects.new(CURVE, cu)
    ob["mm_line_ids"] = json.dumps(convert.racing_ids(j))
    coll.objects.link(ob)
    return ob


def start_arrow(coll, j):
    """The start anchor as an arrow empty (its z rotation is the start direction) with the four
    measured driver slots as small child markers; nothing without "start"."""
    old = bpy.data.objects.get(convert.START)       # a stale arrow would take the name
    if old is not None:
        for c in list(old.children):
            bpy.data.objects.remove(c)
        bpy.data.objects.remove(old)
    pose = convert.start_pose(j)
    if pose is None:
        return None
    ar = bpy.data.objects.new(convert.START, None)
    ar.empty_display_type = "SINGLE_ARROW"     # points along local z; the marker below shows +x
    ar.empty_display_size = 0.3
    ar.location = pose[0]
    ar.rotation_euler = (0.0, 0.0, pose[1])
    coll.objects.link(ar)
    tip = bpy.data.objects.new(convert.START + "_richtung", None)
    tip.empty_display_type = "CONE"
    tip.empty_display_size = 0.08
    tip.location = (0.3, 0.0, 0.0)
    tip.rotation_euler = (0.0, -1.5707963, 0.0)      # cone along +x
    tip.parent = ar
    tip.hide_select = True
    coll.objects.link(tip)
    for i, loc in enumerate(convert.slot_locals(), 1):
        m = bpy.data.objects.new("%s_platz_%d" % (convert.START, i), None)
        m.empty_display_type = "SPHERE"
        m.empty_display_size = 0.05
        m.location = loc
        m.parent = ar
        m.hide_select = True
        coll.objects.link(m)
    return ar


# ---------------------------------------------------------------- export

def _mesh_data(ob):
    me = ob.data
    mw = ob.matrix_world
    md = convert.MeshData(ob.name)
    md.verts = [tuple(mw @ v.co) for v in me.vertices]
    a_poly = me.attributes.get("mm_poly")
    a_wall = me.attributes.get("mm_wall")
    uvl = me.uv_layers.get("UVMap")
    col = me.color_attributes.get("mm_color")
    for fi, poly in enumerate(me.polygons):
        md.faces.append(list(poly.vertices))
        md.poly.append(a_poly.data[fi].value if a_poly else -1)
        md.wall.append(a_wall.data[fi].value if a_wall else 0)
        md.uv.append([tuple(uvl.data[li].uv) for li in poly.loop_indices] if uvl else None)
        md.color.append([tuple(col.data[li].color) for li in poly.loop_indices] if col else
                        [(1.0, 1.0, 1.0, 1.0)] * len(poly.vertices))
        mat = me.materials[poly.material_index] if me.materials else None
        md.material.append(mat.name if mat else convert.UNTEXTURED)
    return md


def collect(context):
    """(folder, original json, new json, dirty images, [(kind of report, message about an obstacle)]); ConvertError
    when anything does not fit."""
    coll = bpy.data.collections.get(COLLECTION)
    if coll is None or "mm_folder" not in coll:
        raise convert.ConvertError(["Keine importierte Strecke (Sammlung '%s') gefunden." % COLLECTION])
    folder = coll["mm_folder"]
    path = os.path.join(folder, "track.json")
    try:
        with open(path, encoding="utf-8") as fh:
            j = json.load(fh)
    except (OSError, ValueError) as e:
        raise convert.ConvertError(["%s lässt sich nicht lesen: %s" % (path, e)])
    road = scene_road(context, coll, j)
    track = road.track if road else original(context, j)
    info = core(context)[3].poly_info(track)
    meshes, floors, racing, blocks, known, start, decor = [], {}, None, [], None, None, []
    drive, dprops, feet, hints = [], {}, [], []
    for ob in coll.all_objects:
        if ob.get("mm_preview"):
            continue
        if ob.type == "MESH" and ob.get("mm_block"):
            mw = ob.matrix_world
            blocks.append((ob.name, [tuple(mw @ v.co) for v in ob.data.vertices],
                           [list(f.vertices) for f in ob.data.polygons], ob.get("mm_height"),
                           ob.get("mm_style"), ob.get("mm_visible")))
        elif ob.type == "MESH" and ob.get("mm_drive"):
            drive.append(_decor_data(context, ob, unmirror=True))
            dprops[ob.name] = _drive_props(ob)
        elif ob.type == "MESH" and ob.get("mm_decor"):
            decor.append(_decor_data(context, ob))
        elif ob.type == "MESH":
            meshes.append(_mesh_data(ob))
        elif ob.type == "EMPTY" and ob.name == convert.START:
            start = _pose(ob)
        elif ob.type == "EMPTY" and "mm_floor_z" in ob:
            floors[ob.name] = ob["mm_floor_z"]
        elif ob.type == "CURVE" and ob.name == CURVE:
            racing = _racing_line(ob)
            if "mm_line_ids" in ob:
                try:
                    known = json.loads(ob["mm_line_ids"])
                except ValueError:
                    known = None
    if racing is None:
        raise convert.ConvertError(["Die Ideallinie '%s' fehlt oder wurde umbenannt.%s" % (
            CURVE, " Der Knopf „%s“ legt sie neu an." % convert.AUTO_BUTTON if road else "")])
    if road:
        known = None                                            # the numbers of the automatic line: it moves with the road
    new = convert.from_meshes(road.j if road else j, meshes, info["textures"], floors=floors, racing=racing, blocks=blocks,
                               known=known, start=start, feet=feet, hints=hints,
                               decor=decor if decor or coll.get("mm_decor_ok") else None,
                               drive=(drive, dprops) if drive or coll.get("mm_drive_ok") else None,
                               images={n: (im.size[0], im.size[1],
                                           bpy.data.materials[convert.IMAGE_PREFIX + n].mm_farben)
                                       for n, im in scene_images().items()})
    if road:
        manual = convert.drop_automatic(new, road.placed, racing, start)
        hints += convert.off_road(road.road, new, manual)
        convert.assign_storeys(new.get("blocks") or [], [f[1] for f in feet], road.road)
    dirty = [im for im in bpy.data.images if "mm_texture" in im and im.is_dirty]
    stands = stand_messages(track, j, new, feet, not coll.get("mm_stand_ok"))
    return folder, j, new, dirty, stands + [("WARNING", m) for m in hints]


def _racing_line(ob):
    sp = ob.data.splines
    if len(sp) != 1:
        raise convert.ConvertError(["%s: genau ein Linienzug erwartet." % CURVE])
    return [tuple(ob.matrix_world @ p.co.xyz) for p in sp[0].points]


def _pose(ob):
    return tuple(ob.matrix_world.translation), ob.matrix_world.to_euler().z


ROAD_FIELDS = ("strasse", "racing_line", "start", "blocks")       # what the editor without Blender changes in track.json
_WRITTEN = {}                                            # folder: road_stamp of the last export in this session


def _stamp(j):
    """Road, racing line and start of track.json as a short text; "" for a track of the game."""
    if not isinstance(j, dict) or "strasse" not in j:
        return ""
    return hashlib.sha256(json.dumps({k: j.get(k) for k in ROAD_FIELDS}, sort_keys=True).encode()).hexdigest()


def road_stamp(folder):
    """_stamp of the file that is there now."""
    with open(os.path.join(folder, "track.json"), encoding="utf-8") as fh:
        return _stamp(json.load(fh))


def newer_road(coll):
    """The road_stamp of the folder where its road is neither the one that was loaded nor the one that was written last,
    else "". An undo in Blender also takes mm_stand back, hence _WRITTEN."""
    folder = coll["mm_folder"]
    now = road_stamp(folder)
    return "" if now in ("", coll.get("mm_stand"), _WRITTEN.get(folder)) else now


class AsksBeforeOverwriting:
    """For the operators that write the folder: a question where the road there is a newer one. gesehen: the road_stamp
    that the user agreed to overwrite."""
    gesehen: StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    def invoke(self, context, event):
        self.gesehen = ""
        coll = bpy.data.collections.get(COLLECTION)
        try:
            newer = newer_road(coll) if coll is not None and "mm_folder" in coll else ""
        except (OSError, ValueError):                   # execute reports it
            newer = ""
        if not newer:
            return self.execute(context)
        self.gesehen = newer
        return context.window_manager.invoke_props_dialog(self, width=460, title="Neuere Straße überschreiben?",
                                                          confirm_text="Überschreiben")

    def draw(self, context):
        col = self.layout.column()
        for text in ("Die Straße im Streckenordner wurde außerhalb von Blender geändert,",
                     "zum Beispiel im Strecken-Editor. „Überschreiben“ ersetzt sie durch die",
                     "Straße aus Blender. Um die neuere zu behalten: Abbrechen und den",
                     "Ordner in einer neuen Blender-Datei importieren."):
            col.label(text=text)


def write_folder(context, folder, new, dirty, seen):
    """seen: gesehen of the operator."""
    _, _, _, trackdir = core(context)
    coll = bpy.data.collections[COLLECTION]
    if newer_road(coll) not in ("", seen):
        raise convert.ConvertError(["Die Straße im Streckenordner wurde außerhalb von Blender geändert, zum Beispiel im "
                                    "Strecken-Editor. Nichts geschrieben. Den Ordner in einer neuen Blender-Datei "
                                    "importieren oder den Knopf noch einmal drücken und das Überschreiben bestätigen."])
    for im in dirty:
        im.save()
    have = scene_images()
    for n, e in sorted((new.get("images") or {}).items()):
        write_image_png(context, have[n], os.path.join(folder, e["file"]))
    trackdir.write_json(os.path.join(folder, "track.json"), new)
    coll["mm_stand"] = _WRITTEN[folder] = road_stamp(folder)
    if "strasse" in new:
        update_road(context, new_road(context, new))


class MMTRACK_OT_export(AsksBeforeOverwriting, bpy.types.Operator):
    """Änderungen in den Streckenordner zurückschreiben (track.json und geänderte Texturen)"""
    bl_idname = "mmtrack.export_folder"
    bl_label = "In Streckenordner schreiben"

    def execute(self, context):
        try:
            folder, _, new, dirty, stands = collect(context)
            write_folder(context, folder, new, dirty, self.gesehen)
        except convert.ConvertError as e:
            for m in e.messages:
                self.report({"ERROR"}, m)
            return {"CANCELLED"}
        except Exception as e:                       # disc, format, image save: report, no traceback
            self.report({"ERROR"}, "%s: %s" % (type(e).__name__, e))
            return {"CANCELLED"}
        for kind, m in stands:
            self.report({kind}, m)
        _report_crossings(self, context, new)
        self.report({"INFO"}, "Gespeichert: %s (%d Texturen)" % (folder, len(dirty)))
        return {"FINISHED"}


def _original_bytes(context, new):
    """The .GT of the track on the disc; for a new one see original."""
    _, disc, _, trackdir = core(context)
    cue = bpy.path.abspath(prefs(context).cue)
    data = disc.read_file(cue, disc.find(cue, new["track"] + ".GT"))
    return trackdir.original(data, new)


def _report_crossings(op, context, new):
    core(context)
    from mmtrack import line, stand
    new = _whole_track(context, new)
    stands = stand.read(_original_bytes(context, new), new) if new.get("blocks") else []
    for m in line.crossings(new.get("racing_line", []), new.get("blocks", []), stands):
        op.report({"WARNING"}, m)
    for m in start_messages(context, new):
        op.report({"WARNING"}, m)


def _whole_track(context, new, detour=True):
    """track.json as it is built: a new track with the racing line and the start that it gets by itself where it has
    none, and with its obstacles as the game tests them. detour: that line round them."""
    _, _, _, trackdir = core(context)
    if "strasse" not in new:
        return new
    from mmtrack import line
    orig = _original_bytes(context, new)
    try:
        return trackdir.complete(orig, new, detour=detour)
    except line.LineError:                      # no way round: the line shows where, and the build says so
        return trackdir.complete(orig, new, detour=False)


def start_messages(context, new):
    """Start problems (start.problems: errors the build will refuse, then hints) for track.json new;
    the export writes anyway, the build refuses the errors."""
    new = _whole_track(context, new)
    if "start" not in new:
        return []
    core(context)
    from mmtrack import start
    errors, hints = start.problems(_original_bytes(context, new), new)
    return ["%s (der Build lehnt das ab)" % m for m in errors] + hints


class MMTRACK_OT_route_line(AsksBeforeOverwriting, bpy.types.Operator):
    """Szene in den Streckenordner schreiben und die Fahrlinie der Computerfahrer mit Abstand um
    alle Hindernisse legen (Kurve wird neu aufgebaut)"""
    bl_idname = "mmtrack.route_line"
    bl_label = "Fahrlinie um Hindernisse legen"

    def execute(self, context):
        try:
            folder, _, new, dirty, stands = collect(context)
            core(context)
            from mmtrack import line
            hints = []
            whole = _whole_track(context, new, detour=False)
            entries, routed = line.rerouted(_original_bytes(context, new), whole, hints)
            added = sum("id" not in e for e in routed) - sum("id" not in e for e in entries)
            if "racing_line" in new or routed != entries:       # else the automatic line of a new track stays so
                new["racing_line"] = routed
            write_folder(context, folder, new, dirty, self.gesehen)
            racing_curve(bpy.data.collections[COLLECTION], dict(new, racing_line=routed))
        except convert.ConvertError as e:
            for m in e.messages:
                self.report({"ERROR"}, m)
            return {"CANCELLED"}
        except Exception as e:
            msgs = getattr(e, "messages", None) or ["%s: %s" % (type(e).__name__, e)]
            for m in msgs:
                self.report({"ERROR"}, m)
            return {"CANCELLED"}
        for kind, m in stands:
            self.report({kind}, m)
        for m in start_messages(context, new) + hints:
            self.report({"WARNING"}, m)
        self.report({"INFO"}, "Fahrlinie: %d Umweg-Punkte eingefügt, %d entfernt."
                    % (added, len(entries) + added - len(routed)))
        return {"FINISHED"}


def build_reports(text, folder):
    """[(kind, line)] for the output of "pack": the hints about the track, printed before the line
    "<folder> -> <package>", as warnings of their own. They come last: the status bar shows the last report."""
    lines = [m for m in text.splitlines() if m.strip()]
    n = next((i for i, m in enumerate(lines) if m.startswith("%s -> " % folder)), 0)
    return [("INFO", m) for m in lines[n:] or ["Mod gebaut."]] + [("WARNING", m) for m in lines[:n]]


class MMTRACK_OT_build(AsksBeforeOverwriting, bpy.types.Operator):
    """Streckenordner schreiben, prüfen und als Mod-Paket bauen"""
    bl_idname = "mmtrack.build_mod"
    bl_label = "Mod bauen"

    def execute(self, context):
        p = prefs(context)
        try:
            folder, j, new, dirty, stands = collect(context)
            mmtrack, _, _, _ = core(context)
            if not p.out or not p.mod_id:
                raise convert.ConvertError(["Mod-Ausgabe und Mod-ID in den Add-on-Einstellungen setzen."])
            write_folder(context, folder, new, dirty, self.gesehen)
        except convert.ConvertError as e:
            for m in e.messages:
                self.report({"ERROR"}, m)
            return {"CANCELLED"}
        except Exception as e:
            self.report({"ERROR"}, "%s: %s" % (type(e).__name__, e))
            return {"CANCELLED"}
        for kind, m in stands:
            self.report({kind}, m)
        from mmtrack import cli
        err, out = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            try:
                rc = cli.main(["pack", bpy.path.abspath(p.cue), j["track"], folder,
                               "--out", bpy.path.abspath(p.out), "--id", p.mod_id])
            except SystemExit as e:
                rc = e.code
            except Exception as e:                   # anything the CLI does not turn into a message
                print("%s: %s" % (type(e).__name__, e), file=sys.stderr)
                rc = 2
        if rc:
            for line in err.getvalue().splitlines() or ["Bauen fehlgeschlagen (Code %s)." % rc]:
                self.report({"ERROR"}, line)
            return {"CANCELLED"}
        said = {"Hinweis: " + m for _, m in stands}
        for kind, m in build_reports(out.getvalue(), folder):
            if m not in said:
                self.report({kind}, m)
        return {"FINISHED"}


def _block_look(ob):
    """Preview only: the material of a textured wall style, its colour for a colour style, glass-like
    for the lit style, wire for invisible blocks. The build reads nothing of it."""
    style = ob.get("mm_style")
    ob.display_type = "WIRE" if ob.get("mm_visible", 1) == 0 else "SOLID"
    col = convert.color_preview(style)
    if col:
        mat = bpy.data.materials.get(col[0]) or bpy.data.materials.new(col[0])
        mat.diffuse_color = col[1]
    elif isinstance(style, str) and style.startswith(convert.IMAGE_STYLE):
        mat = bpy.data.materials.get(convert.IMAGE_PREFIX + style[len(convert.IMAGE_STYLE):])
    else:
        mat = bpy.data.materials.get(convert.material_name(style)) if style and style != "beleuchtet" else None
    if mat is None:
        mat = bpy.data.materials.get("mm_block_lit") or bpy.data.materials.new("mm_block_lit")
        mat.diffuse_color = (0.65, 0.77, 1.0, 0.5)
    ob.data.materials.clear()
    ob.data.materials.append(mat)


_STYLE_ITEMS = []        # Blender keeps pointers into these strings: hold them here


def _style_items(self, context):
    coll = bpy.data.collections.get(COLLECTION)
    names = [n for n in (coll.get("mm_styles", "") if coll else "").split(",") if n]
    imgs = {n for n in (coll.get("mm_images", "") if coll else "").split(",") if n}
    imgs |= {m.name[len(convert.IMAGE_PREFIX):] for m in bpy.data.materials
             if m.name.startswith(convert.IMAGE_PREFIX) and convert.image_name_ok(m.name[len(convert.IMAGE_PREFIX):])}
    items = [("AUTO", "Automatisch (nächste Originalwand)", "")] + [(n, n, "Wandstil der Strecke") for n in names]
    items += [(convert.IMAGE_STYLE + n, convert.IMAGE_STYLE + n, "Eigenes Bild (Material %s%s)"
               % (convert.IMAGE_PREFIX, n)) for n in sorted(imgs)]
    if items != _STYLE_ITEMS:
        _STYLE_ITEMS[:] = items
    return _STYLE_ITEMS


def _decor_set_all(ob, name):
    """One look for every face of a decor object (None = automatic style)."""
    coll = bpy.data.collections.get(COLLECTION)
    folder = coll.get("mm_folder", "") if coll else ""
    ob.data.materials.clear()
    if name is not None:
        ob.data.materials.append(_decor_material(name, folder, {}))


class MMTRACK_OT_set_style(bpy.types.Operator):
    """Wandstil der ausgewählten Hindernisse setzen (Stile von Originalwänden dieser Strecke)"""
    bl_idname = "mmtrack.set_style"
    bl_label = "Wandstil"
    style: EnumProperty(name="Wandstil", items=_style_items)

    def execute(self, context):
        for ob in context.selected_objects:
            if ob.type == "MESH" and (ob.get("mm_decor") or ob.get("mm_drive")):
                _decor_set_all(ob, None if self.style == "AUTO" else convert.decor_material(self.style))
            if ob.type == "MESH" and ob.get("mm_block"):
                if self.style != "AUTO":
                    ob["mm_style"] = self.style
                elif "mm_style" in ob:
                    del ob["mm_style"]
                _block_look(ob)
        return {"FINISHED"}


class MMTRACK_OT_set_color(bpy.types.Operator):
    """Ausgewählte Hindernisse deckend in einer Farbe zeigen (Wandstil farbe:RRGGBB)"""
    bl_idname = "mmtrack.set_color"
    bl_label = "Farbe wählen"
    color: FloatVectorProperty(name="Farbe", subtype="COLOR_GAMMA", size=3, min=0.0, max=1.0,
                               default=(0.75, 0.31, 0.19))

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        style = convert.color_style(self.color)
        for ob in context.selected_objects:
            if ob.type == "MESH" and ob.get("mm_block"):
                ob["mm_style"] = style
                _block_look(ob)
            elif ob.type == "MESH" and (ob.get("mm_decor") or ob.get("mm_drive")):
                _decor_set_all(ob, convert.decor_material(style))
        return {"FINISHED"}


class MMTRACK_OT_toggle_visible(bpy.types.Operator):
    """Ausgewählte Hindernisse sichtbar/unsichtbar schalten (unsichtbar = nur Kollision, wie Teil 4)"""
    bl_idname = "mmtrack.toggle_visible"
    bl_label = "Sichtbar umschalten"

    def execute(self, context):
        for ob in context.selected_objects:
            if ob.type == "MESH" and ob.get("mm_block"):
                ob["mm_visible"] = 0 if ob.get("mm_visible", 1) else 1
                _block_look(ob)
        return {"FINISHED"}


def _of_the_track(ob):
    return ob.name.startswith("mm_list_") or bool(ob.get("mm_preview"))


class MMTRACK_OT_mark_block(bpy.types.Operator):
    """Ausgewählte Meshes als neue Wand/Hindernis markieren (jede Fläche = ein Grundriss auf dem Boden)"""
    bl_idname = "mmtrack.mark_block"
    bl_label = "Als Hindernis markieren"

    def execute(self, context):
        coll = bpy.data.collections.get(COLLECTION)
        n = 0
        for ob in context.selected_objects:
            if ob.type != "MESH" or _of_the_track(ob):
                continue
            ob["mm_block"] = 1
            if "mm_visible" not in ob:
                ob["mm_visible"] = 1
            _block_look(ob)
            if coll is not None and ob.name not in coll.objects:
                coll.objects.link(ob)
            n += 1
        self.report({"INFO"}, "%d Hindernis(se) markiert." % n)
        return {"FINISHED"}


class MMTRACK_OT_mark_decor(bpy.types.Operator):
    """Ausgewählte Meshes als Deko markieren: nur sichtbar, man fährt hindurch. Aussehen je Fläche
    über das Material (mm_tex_…, mm_farbe_rrggbb, mm_beleuchtet; ohne = automatisch)"""
    bl_idname = "mmtrack.mark_decor"
    bl_label = "Als Deko markieren"

    def execute(self, context):
        coll = bpy.data.collections.get(COLLECTION)
        n = 0
        for ob in context.selected_objects:
            if ob.type != "MESH" or _of_the_track(ob) or ob.get("mm_block") or ob.get("mm_drive"):
                continue
            ob["mm_decor"] = 1
            if not ob.name.startswith(convert.DECOR_PREFIX):
                ob.name = convert.DECOR_PREFIX + ob.name
            if coll is not None and ob.name not in coll.objects:
                coll.objects.link(ob)
            n += 1
        self.report({"INFO"}, "%d Deko-Objekt(e) markiert." % n)
        return {"FINISHED"}


class MMTRACK_OT_mark_drive(bpy.types.Operator):
    """Ausgewählte Meshes als befahrbar markieren: nach oben zeigende Flächen werden Boden oder Rampe.
    Untergrund und Material stellt das Panel ein; Aussehen je Fläche wie bei Deko"""
    bl_idname = "mmtrack.mark_drive"
    bl_label = "Als befahrbar markieren"

    def execute(self, context):
        coll = bpy.data.collections.get(COLLECTION)
        n = 0
        for ob in context.selected_objects:
            if ob.type != "MESH" or _of_the_track(ob) or ob.get("mm_block"):
                continue
            ob.pop("mm_decor", None)
            ob["mm_drive"] = 1
            if "mm_visible" not in ob:
                ob["mm_visible"] = 1
            name = ob.name[len(convert.DECOR_PREFIX):] if ob.name.startswith(convert.DECOR_PREFIX) else ob.name
            if not name.startswith(convert.DRIVE_PREFIX):
                ob.name = convert.DRIVE_PREFIX + name
            if coll is not None and ob.name not in coll.objects:
                coll.objects.link(ob)
            n += 1
        self.report({"INFO"}, "%d befahrbare(s) Objekt(e) markiert." % n)
        return {"FINISHED"}


class MMTRACK_OT_clear_section(bpy.types.Operator):
    """Die Sektion des aktiven befahrbaren Objekts entfernen: Der Build wählt sie dann selbst"""
    bl_idname = "mmtrack.clear_section"
    bl_label = "Sektion entfernen"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        ob = context.active_object
        if ob is None or "mm_section" not in ob:
            return {"CANCELLED"}
        del ob["mm_section"]
        return {"FINISHED"}


class MMTRACK_OT_toggle_open(bpy.types.Operator):
    """Das aktive befahrbare Objekt unten offen bauen (Brücke: oben fahren, unten hindurch)
    oder massiv bis zum Grund"""
    bl_idname = "mmtrack.toggle_open"
    bl_label = "Unten offen (Brücke)"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        ob = context.active_object
        if ob is None or ob.type != "MESH" or not ob.get("mm_drive"):
            return {"CANCELLED"}
        on = not convert.drive_open(ob.get("mm_offen"))
        ob["mm_offen"] = 1 if on else 0
        if on and "mm_dicke" not in ob:
            _set_thickness(ob, convert.THICK)
        return {"FINISHED"}


# ---------------------------------------------------------------- new tracks

ROAD_NAME = "Straße"
TEMPLATES = [("RATMAZE1", "RATMAZE1 (voreingestellt)", ""), ("SLICDICE", "SLICDICE", ""), ("TOYSWEEP", "TOYSWEEP", ""),
             ("DIY", "DIY", ""), ("SK8BOARD", "SK8BOARD (Skateboard)", "")]


def _core_errors(e):
    """The messages of an error of the core (RoadError, BuildError ...) or of the add-on; no traceback."""
    return list(getattr(e, "messages", None) or ["%s: %s" % (type(e).__name__, str(e).strip())])


def new_road(context, j):
    """What the core makes of "strasse" in track.json: road (mmtrack.road.Road), track (the empty track with it), and
    the automatic line, start and items. ConvertError with its messages, the 3D cursor then at the first place named."""
    _, disc, gt, trackdir = core(context)
    from mmtrack import course, curve, line, road, start
    try:
        got = road.read(j["strasse"])
        curve.road_props(j["strasse"])
        track = original(context, j)
        stock = original(context, {"track": j["track"]})
        items = b"".join(c.payload for c in stock.entries[0] if c.type == 6)
        return SimpleNamespace(j=j, road=got, track=track, stock=stock, line=line.to_json(track.racing_line(0)),
                               start=start.read(track), items=course.default_items(got, items))
    except (road.RoadError, curve.CurveError, trackdir.BuildError) as e:
        points = j["strasse"].get("punkte") if isinstance(j["strasse"], dict) else None
        place = curve.error_place(e.messages, points) if isinstance(points, list) else None
        if place:
            context.scene.cursor.location = place
        raise convert.ConvertError(e.messages)


def _roads(coll):
    return [ob for ob in coll.all_objects if ob.type == "CURVE" and ob.get("mm_road")]


def _marks(coll):
    return [ob for ob in coll.all_objects if ob.type == "EMPTY" and "mm_teil" in ob]


def _items(coll, ob, placed, errors):
    """"teile" as the scene has them (convert.items_from_marks). ob: the road."""
    return convert.items_from_marks([(m.name, tuple(m.matrix_world.translation), m["mm_teil"]) for m in _marks(coll)],
                                    ob.mm_strasse.teile, placed, errors)


def _switch_items(self, context):
    """Switched off, the marks go at once: switched on again, new ones come with the next update."""
    ob, coll = self.id_data, bpy.data.collections.get(COLLECTION)
    if not self.teile and coll is not None and "mm_auto" in ob:
        ob["mm_auto"] = json.dumps(dict(json.loads(ob["mm_auto"]), items=None))
        _show_items(coll, [])


def _bezier_points(ob, sp):
    mw = ob.matrix_world
    return [(tuple(mw @ p.co), tuple(mw @ p.handle_left), tuple(mw @ p.handle_right), p.radius) for p in sp.bezier_points]


def _road_lines(ob, known):
    """The samples for curve.road_from_curve of one curve. known: curve.curve_marks."""
    from mmtrack import curve
    if ob.mode == "EDIT":
        ob.update_from_editmode()
    out, mw = [], ob.matrix_world
    for sp in ob.data.splines:
        if sp.type == "BEZIER":
            points = _bezier_points(ob, sp)
        elif sp.type == "POLY":
            points = [(tuple(mw @ p.co.xyz), None, None, p.radius) for p in sp.points]
        else:
            raise convert.ConvertError(["%s: Diese Linienart (NURBS) geht nicht. Im Bearbeitungsmodus Kurve > Spline-Typ "
                                        "setzen > Bézier wählen." % ob.name])
        out.append((ob.name, sp.use_cyclic_u, curve.sample_line(points, sp.use_cyclic_u, known)))
    return out


def _props_of(ob):
    """The settings of the road as curve.road_props gives them."""
    p = ob.mm_strasse

    def look(image, *colors):
        return [image.strip()] if image.strip() else [convert.color_style(c) for c in colors]
    return {"breite": p.breite, "hoehe": p.hoehe, "links": p.links, "rechts": p.rechts,
            "material": None if p.material < 0 else p.material, "hintergrund": p.hintergrund,
            "zielzeit": round(p.zielzeit * 100) or None,
            "boden": look(p.boden_bild, p.boden_1, p.boden_2), "wand": look(p.wand_bild, p.wand_1, p.wand_2)}


def _set_props(ob, strasse):
    from mmtrack import curve
    props, p = curve.road_props(strasse), ob.mm_strasse
    p.breite, p.hoehe, p.links, p.rechts = (props[k] for k in ("breite", "hoehe", "links", "rechts"))
    p.material = -1 if props["material"] is None else props["material"]
    p.hintergrund, p.zielzeit = props["hintergrund"], (props["zielzeit"] or 0) / 100
    p.teile = strasse.get("teile") != []
    for part in convert.ROAD_PARTS:
        styles = props[part]
        setattr(p, part + "_bild", "" if len(styles) == 2 else styles[0])
        for k, style in enumerate(styles if len(styles) == 2 else (), 1):
            setattr(p, "%s_%d" % (part, k), convert.color_rgb(style))


def scene_road(context, coll, j):
    """The road of the scene as new_road, for track.json j of its folder, with j = this track.json with the road (and
    items) of the scene and a racing line, and placed (convert.automatic); None for a track of the game."""
    roads = _roads(coll)
    if not roads and "strasse" not in j:
        return None
    if "strasse" not in j:
        raise convert.ConvertError(["%s: Der Streckenordner gehört zu einer Strecke des Spiels, sie kann keine eigene "
                                    "Straße bekommen. Dafür „Neue Strecke …“ benutzen und diese Kurve löschen."
                                    % roads[0].name])
    if not roads:
        raise convert.ConvertError(["Die Kurve „%s“ fehlt. Rückgängig machen oder die Strecke neu importieren." % ROAD_NAME])
    core(context)
    from mmtrack import curve
    context.view_layer.update()
    ob, errors = roads[0], []
    placed, known = json.loads(ob["mm_auto"]), json.loads(ob["mm_road_points"])
    try:
        strasse = curve.road_from_curve([line for r in roads for line in _road_lines(r, known)], _props_of(ob), errors,
                                        j["strasse"])
    except curve.CurveError as e:
        raise convert.ConvertError(e.messages)
    items = _items(coll, ob, placed, errors)
    if errors:
        raise convert.ConvertError(errors)
    kept = curve.keep_road(j, strasse["punkte"], known)
    if kept:
        strasse["punkte"] = j["strasse"]["punkte"]
    if items is not None:
        strasse["teile"] = items
    got = new_road(context, dict(j, strasse=strasse))
    # by their place the points of the curve find the numbers they had; after a new shape those of the new track
    got.j = dict(got.j, racing_line=j["racing_line"] if kept and "racing_line" in j else got.line)
    got.j.pop("start", None)                        # without the arrow it is automatic again
    got.placed = placed
    return got


def _fill_road(coll, new):
    """The road of an import (new_road): its curve, the preview and the items."""
    from mmtrack import curve
    strasse = new.j["strasse"]
    cu = bpy.data.curves.new(ROAD_NAME, "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("BEZIER")
    fit = curve.fit_curve(strasse)
    sp.bezier_points.add(len(fit) - 1)
    sp.use_cyclic_u = True
    for p, (_, (co, left, right, radius), _) in zip(sp.bezier_points, fit):
        p.handle_left_type = p.handle_right_type = "FREE"
        p.co, p.handle_left, p.handle_right, p.radius = co, left, right, radius
    for p, (_, _, kinds) in zip(sp.bezier_points, fit):         # automatic ones look at the places of the others
        p.handle_left_type, p.handle_right_type = kinds
    ob = bpy.data.objects.new(ROAD_NAME, cu)
    ob["mm_road"] = 1
    ob.show_in_front = True
    coll.objects.link(ob)
    _set_props(ob, strasse)
    known = curve.curve_marks(strasse, [i for i, _, _ in fit], _bezier_points(ob, sp))
    untouched = curve.road_from_curve(_road_lines(ob, known), _props_of(ob), [], strasse)
    ob["mm_road_points"] = json.dumps(dict(known, kurve=untouched["punkte"]))
    ob["mm_auto"] = json.dumps(convert.automatic(new.line, new.start, new.items if ob.mm_strasse.teile else None))
    coll["mm_road_styles"] = ",".join(sorted(set(core(bpy.context)[3].poly_info(new.stock)["textures"].values())))
    _show_items(coll, strasse.get("teile", new.items))
    _show_preview(coll, new)


def _show_items(coll, items):
    for ob in _marks(coll):
        bpy.data.objects.remove(ob)
    for i, (loc, art) in enumerate(convert.item_marks(items)):
        e = bpy.data.objects.new("mm_teil_%03d" % i, None)
        e.empty_display_type = "SPHERE"
        e.empty_display_size = 0.12
        e.location = loc
        e["mm_teil"] = art
        coll.objects.link(e)


def _show_preview(coll, new):
    """Road and walls as a mesh that nobody can select."""
    for ob in [ob for ob in bpy.data.objects if ob.get("mm_preview")]:
        me = ob.data
        bpy.data.objects.remove(ob)
        if me.users == 0:
            bpy.data.meshes.remove(me)
    md = convert.road_preview(new.road, new.j["strasse"])
    me = bpy.data.meshes.new(md.name)
    me.from_pydata(md.verts, [], md.faces)
    names = sorted(set(md.material))
    for n in names:                                 # an image that is there keeps the settings of its material
        me.materials.append(bpy.data.materials.get(n) or _decor_material(n, coll.get("mm_folder", ""), new.j))
    uvl = me.uv_layers.new(name="UVMap")
    for fi, poly in enumerate(me.polygons):
        poly.material_index = names.index(md.material[fi])
        for c, li in enumerate(poly.loop_indices):
            uvl.data[li].uv = md.uv[fi][c]
    ob = bpy.data.objects.new(md.name, me)
    ob["mm_preview"] = 1
    ob.hide_select = True
    ob.lock_location = ob.lock_rotation = ob.lock_scale = (True, True, True)
    coll.objects.link(ob)


def _own_path(coll):
    """(points of the racing line, pose of the start arrow) in the scene, None for one that is not there."""
    obs = {ob.name: ob for ob in coll.all_objects}
    curve, arrow = obs.get(CURVE), obs.get(convert.START)
    return _racing_line(curve) if curve else None, _pose(arrow) if arrow else None


def update_road(context, new, everything=False):
    """The preview after a change of the road (new_road); racing line, start and items follow it as far as they are
    automatic. everything: line and start also when the user changed them."""
    context.view_layer.update()
    coll = bpy.data.collections[COLLECTION]
    ob = _roads(coll)[0]
    placed = json.loads(ob["mm_auto"])
    points, pose = _own_path(coll)
    manual = [] if everything else convert.drop_automatic({}, placed, points, pose)
    items = _items(coll, ob, placed, [])
    if items == []:
        ob.mm_strasse.teile = False                 # all deleted by hand
    now = convert.automatic(new.line, new.start, new.items if ob.mm_strasse.teile else None)
    if "racing_line" not in manual and (everything or points is None or now["line"] != placed["line"]):
        racing_curve(coll, {"racing_line": new.line})
    if "start" not in manual and (everything or pose is None or now["start"] != placed["start"]):
        start_arrow(coll, {"start": new.start})
    if items is None and now["items"] != placed["items"]:
        _show_items(coll, new.items)
    ob["mm_auto"] = json.dumps(now)
    _show_preview(coll, new)


def _refresh(op, context, everything):
    """Both buttons at the road: the scene follows its curve, nothing is written."""
    try:
        coll = bpy.data.collections.get(COLLECTION)
        if coll is None or not _roads(coll):
            raise convert.ConvertError(["Keine neue Strecke geladen."])
        with open(os.path.join(coll["mm_folder"], "track.json"), encoding="utf-8") as fh:
            j = json.load(fh)
        road = scene_road(context, coll, j)
        points, pose = _own_path(coll)
        manual = [] if everything else convert.drop_automatic({}, road.placed, points, pose)
        now = {"strasse": road.j["strasse"], "racing_line": convert.racing_entries(points or [], None),
               "start": convert.start_from_pose(*pose, []) if pose else None}
        drive = [ob for ob in coll.all_objects if ob.type == "MESH" and ob.get("mm_drive")]
        now["befahrbar"] = convert.drive_from_meshes(j, [_decor_data(context, ob, unmirror=True) for ob in drive],
                                                     {ob.name: _drive_props(ob) for ob in drive})
        hints = convert.off_road(road.road, now, manual)
        update_road(context, road, everything)
    except Exception as e:                           # also a missing file: report, no traceback
        for m in _core_errors(e):
            op.report({"ERROR"}, m)
        return {"CANCELLED"}
    op.report({"INFO"}, "Straße: Runde %d lang, %d Querschnitte." % (road.road.length, len(road.road.points)))
    for m in hints:
        op.report({"WARNING"}, m)
    return {"FINISHED"}


class MMTRACK_OT_new_track(bpy.types.Operator):
    """Eine ganz neue Strecke anlegen: ein fertiges Oval zum Verformen, auf dem Platz einer Strecke des Spiels.
    Den Ort für den neuen Ordner wählen, rechts Vorlage und Name einstellen"""
    bl_idname = "mmtrack.new_track"
    bl_label = "Neue Strecke …"
    directory: StringProperty(subtype="DIR_PATH")
    vorlage: EnumProperty(name="Vorlage", items=TEMPLATES, description="Die neue Strecke ersetzt diese im Spiel und "
                                                                       "übernimmt Klänge, Himmel und Hintergrund von ihr")
    ordner: StringProperty(name="Neuer Ordner", default="neue_strecke",
                           description="So heißt der Streckenordner; er wird am gewählten Ort angelegt")

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        folder = os.path.join(bpy.path.abspath(self.directory), self.ordner.strip())
        try:
            if COLLECTION in bpy.data.collections:
                raise convert.ConvertError(["Es ist schon eine Strecke geladen (Sammlung '%s'). Eine neue Blender-Datei "
                                            "öffnen." % COLLECTION])
            if os.path.exists(os.path.join(folder, "track.json")):
                raise convert.ConvertError(["In %s liegt schon eine Strecke. Einen anderen Namen wählen." % folder])
            _, disc, _, trackdir = core(context)
            stock = _original_bytes(context, {"track": self.vorlage})
            trackdir.new(self.vorlage, stock, disc.image_sha256(bpy.path.abspath(prefs(context).cue)), folder)
        except Exception as e:
            for m in _core_errors(e):
                self.report({"ERROR"}, m)
            return {"CANCELLED"}
        return load_folder(self, context, folder)


class MMTRACK_OT_update_road(bpy.types.Operator):
    """Straße und Wände nach der Kurve neu zeichnen und prüfen. Fahrlinie, Start und Sammelteile folgen, solange sie
    niemand verschoben hat. Beim Schreiben und Bauen geschieht das von selbst"""
    bl_idname = "mmtrack.update_road"
    bl_label = "Straße aktualisieren"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        return _refresh(self, context, False)


class MMTRACK_OT_auto_line(bpy.types.Operator):
    """Eigene Änderungen an Fahrlinie und Start verwerfen: Beide folgen wieder der Straße"""
    bl_idname = "mmtrack.auto_line"
    bl_label = convert.AUTO_BUTTON
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        return _refresh(self, context, True)


def _road_styles(self, context, edit_text):
    """What can be typed as the look of road and walls: own images and the textures of the template."""
    coll = bpy.data.collections.get(COLLECTION)
    names = [n for n in (coll.get("mm_road_styles", "") if coll else "").split(",") if n]
    own = [convert.IMAGE_STYLE + m.name[len(convert.IMAGE_PREFIX):] for m in bpy.data.materials
           if m.name.startswith(convert.IMAGE_PREFIX) and convert.image_name_ok(m.name[len(convert.IMAGE_PREFIX):])]
    return [n for n in sorted(own) + names if edit_text.lower() in n]


def _color_prop(k, default):
    return FloatVectorProperty(name="Farbe %d" % k, subtype="COLOR_GAMMA", size=3, min=0.0, max=1.0,
                               default=convert.color_rgb(default), description="Die zwei Farben wechseln sich ab")


def _image_prop(part):
    return StringProperty(name="Bild", search=_road_styles, description="%s: leer = die zwei Farben. Sonst ein eigenes Bild "
                          "(bild:name für das Material %sname) oder eine Textur der Vorlage" % (part, convert.IMAGE_PREFIX))


class MMTRACK_Road(bpy.types.PropertyGroup):
    """Settings of the road, at its curve."""
    breite: IntProperty(name="Breite", default=800, min=400, max=3000,
                        description="Breite der Straße an Punkten mit Radius 1; am Start mindestens 700")
    hoehe: IntProperty(name="Wandhöhe", default=500, min=1, max=3000)
    links: BoolProperty(name="Wand links", default=True, description="In Fahrtrichtung links")
    rechts: BoolProperty(name="Wand rechts", default=True, description="In Fahrtrichtung rechts")
    material: IntProperty(name="Material", default=-1, min=-1, description="Untergrund aus der Materialtabelle der "
                                                                           "Vorlage; -1 = automatisch")
    hintergrund: BoolProperty(name="Hintergrund der Vorlage", default=True)
    zielzeit: FloatProperty(name="Zielzeit (s)", default=0.0, min=0.0, max=convert.LONGEST / 100, precision=2,
                            description="Zeit, die man im Zeitfahren schlagen muss; 0 = automatisch nach der Länge")
    teile: BoolProperty(name="Sammelteile", default=True, update=_switch_items,
                        description="Aus- und wieder einschalten verteilt sie beim nächsten Aktualisieren neu")
    boden_1: _color_prop(1, "farbe:78603f")
    boden_2: _color_prop(2, "farbe:967850")
    boden_bild: _image_prop("Straße")
    wand_1: _color_prop(1, "farbe:c83c32")
    wand_2: _color_prop(2, "farbe:dcdcdc")
    wand_bild: _image_prop("Wand")


def _draw_road(col, coll, active):
    """The part of the panel for new tracks."""
    col.operator(MMTRACK_OT_update_road.bl_idname, icon="FILE_REFRESH")
    col.operator(MMTRACK_OT_auto_line.bl_idname, icon="LOOP_BACK")
    if active is None or not active.get("mm_road"):
        col.label(text="Einstellungen: Kurve „%s“ anklicken" % _roads(coll)[0].name)
        return
    p = active.mm_strasse
    for name in ("breite", "hoehe"):
        col.prop(p, name)
    row = col.row(align=True)
    row.prop(p, "links")
    row.prop(p, "rechts")
    for part, label in zip(convert.ROAD_PARTS, ("Straße", "Wand")):
        row = col.row(align=True)
        row.label(text=label)
        if not getattr(p, part + "_bild"):
            row.prop(p, part + "_1", text="")
            row.prop(p, part + "_2", text="")
        col.prop(p, part + "_bild")
    for name in ("material", "zielzeit", "teile", "hintergrund"):
        col.prop(p, name)
    col.label(text="Breite an einem Punkt: auswählen, Alt+S")
    col.label(text="Form ändern: Tab, Punkt auswählen, G")


class MMTRACK_PT_panel(bpy.types.Panel):
    bl_label = "Micro Maniacs"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "mmtrack"

    def draw(self, context):
        col = self.layout.column()
        col.operator(MMTRACK_OT_new_track.bl_idname, icon="ADD")
        col.operator(MMTRACK_OT_import.bl_idname, icon="IMPORT")
        col.operator(MMTRACK_OT_export.bl_idname, icon="EXPORT")
        col.operator(MMTRACK_OT_build.bl_idname, icon="PACKAGE")
        col.operator(MMTRACK_OT_route_line.bl_idname, icon="CURVE_PATH")
        col.operator(MMTRACK_OT_mark_block.bl_idname, icon="MOD_SOLIDIFY")
        col.operator(MMTRACK_OT_mark_decor.bl_idname, icon="SHADING_TEXTURE")
        col.operator(MMTRACK_OT_mark_drive.bl_idname, icon="MOD_PHYSICS")
        ob = context.active_object
        coll = bpy.data.collections.get(COLLECTION)
        if coll is not None and _roads(coll):
            _draw_road(col, coll, ob)
        if ob and ob.type == "EMPTY" and "mm_teil" in ob:
            col.prop(ob, '["mm_teil"]', text="Art des Sammelteils")
        if ob and ob.type == "MESH" and ob.get("mm_drive"):
            col.prop(ob, "mm_spezial", text="Untergrund")
            col.prop(ob, "mm_material", text="Material")
            col.prop(ob, '["mm_visible"]', text="Sichtbar (1 = ja, 0 = unsichtbar)")
            is_open = convert.drive_open(ob.get("mm_offen"))
            col.operator(MMTRACK_OT_toggle_open.bl_idname, text="Unten offen (Brücke)", depress=bool(is_open),
                         icon="CHECKBOX_HLT" if is_open else "CHECKBOX_DEHLT")
            if is_open and "mm_dicke" in ob:
                col.prop(ob, '["mm_dicke"]', text="Dicke")
            elif is_open:
                col.label(text="Dicke: Standard (%d)" % convert.THICK)
            if "mm_section" in ob:
                row = col.row(align=True)
                row.prop(ob, '["mm_section"]', text="Sektion")
                row.operator(MMTRACK_OT_clear_section.bl_idname, text="", icon="X")
        if ob and ob.type == "MESH" and ob.get("mm_block"):
            if "mm_height" in ob:
                col.prop(ob, '["mm_height"]', text="Höhe über Boden")
            else:
                col.label(text="Höhe: Standard (754)")
            vis = ob.get("mm_visible", 1)
            col.operator(MMTRACK_OT_toggle_visible.bl_idname,
                         text="Sichtbar: ja" if vis else "Sichtbar: nein (nur Kollision)",
                         icon="HIDE_OFF" if vis else "HIDE_ON")
            if vis:
                col.operator_menu_enum(MMTRACK_OT_set_style.bl_idname, "style",
                                       text="Wandstil: %s" % ob.get("mm_style", "automatisch"))
                if coll is None or coll.get("mm_color_ok", 1):
                    col.operator(MMTRACK_OT_set_color.bl_idname, text="Farbe wählen …", icon="COLOR")
        mat = ob.active_material if ob and ob.type == "MESH" else None
        if mat is not None and mat.name.startswith(convert.IMAGE_PREFIX):
            col.prop(mat, "mm_farben", text="Farben")
        if ob and ob.type == "EMPTY" and "mm_floor_z" in ob:
            col.prop(ob, '["mm_floor_z"]', text="Bodenhöhe z (Spiel)")


CLASSES = (MMTRACK_Prefs, MMTRACK_OT_import, MMTRACK_OT_export, MMTRACK_OT_build, MMTRACK_OT_route_line, MMTRACK_OT_mark_block,
           MMTRACK_OT_mark_decor, MMTRACK_OT_mark_drive, MMTRACK_OT_set_style, MMTRACK_OT_set_color, MMTRACK_OT_toggle_visible,
           MMTRACK_OT_clear_section, MMTRACK_OT_toggle_open, MMTRACK_OT_new_track, MMTRACK_OT_update_road,
           MMTRACK_OT_auto_line, MMTRACK_Road, MMTRACK_PT_panel)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Object.mm_strasse = PointerProperty(type=MMTRACK_Road)
    bpy.types.Object.mm_spezial = EnumProperty(
        name="Untergrund", default="NORMAL",
        # numbers: what a .blend stores
        items=[("NORMAL", "Normal", "Gewöhnlicher Boden", 0),
               ("SCHANZE", "Schanze klein", "Katapultiert die Figur", 1),
               ("SCHANZE2", "Schanze mittel", "Katapultiert die Figur stärker", 3),
               ("SCHANZE3", "Schanze groß", "Katapultiert die Figur am stärksten", 4),
               ("TOEDLICH", "Tödlich", "Die Figur stirbt beim Berühren", 2)])
    bpy.types.Object.mm_material = IntProperty(
        name="Material", default=0, min=0, description="Material der Strecke (Index in der Materialtabelle)")
    bpy.types.Material.mm_farben = EnumProperty(
        name="Farben", default="16",
        items=[("16", "16 Farben", "4 Bit: wenig Platz, für Schilder und Flächiges"),
               ("16R", "16 Farben gerastert", "4 Bit mit Rastern: für Verläufe"),
               ("16B", "16 Farben Blöcke", "4 Bit, eigene Palette je 64 × 64 Block: Fotos auf wenig Platz"),
               ("16BR", "16 Farben Blöcke gerastert", "Blöcke mit Rastern: noch weichere Übergänge"),
               ("256", "256 Farben", "8 Bit: doppelter Platz, für Fotos")])


def unregister():
    del bpy.types.Material.mm_farben
    del bpy.types.Object.mm_material
    del bpy.types.Object.mm_spezial
    del bpy.types.Object.mm_strasse
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
