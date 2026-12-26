"""track.json <-> mesh data, without bpy (tested by tools/blender/tests/test_convert.py). Only obstacles on own
floors need the core library: its stand.py knows where they lie, imported there; ops.core has put it on sys.path.

Coordinates: Blender (X, Y, Z) = (x, -y, -z) / 1000. The game's z grows downwards; this is a
rotation (no mirror), so Blender's Z is up and face windings stay as in the game. Values are
rounded back to whole numbers; float32 keeps every s16 value exact.

Walls and obstacles to add ("blocks" in track.json) are meshes with the object property
mm_block = 1 (optional mm_height, whole number; mm_style, a wall style name or farbe:rrggbb; mm_visible 0/1,
default 1): every face with an area in x/y is one footprint, faces repeating one are dropped.
Visible blocks import as solids (the footprint extruded to its height, a preview only), invisible
ones as the flat footprint. The height of their lower edge decides on which of the own drivable floors they
stand ("boden", assign_floors); the build does not read it.
One mesh per polygon list ("mm_list_NNN"). Faces carry mm_poly (index in the list) and mm_wall
(1 = footprint polygon of a wall box: moving it moves the wall). Quads are stored by the game as
0-1-3-2 strips; the face ring is 0-1-3-2. Equal positions inside a list share one vertex, so
moving it moves every polygon that touches it; a polygon that repeats a corner gets its own
vertex for the repeat (Blender faces need distinct vertices).

A new track ("strasse" in track.json) has its road as a closed curve with the object property mm_road = 1. This file
only turns the curve into cross-sections; the shape of the road and all checks are those of mmtrack/road.py.
"""
import copy
import math
import re
from dataclasses import dataclass, field

SCALE = 1000.0
QUAD_RING = (0, 1, 3, 2)
UNTEXTURED = "mm_untextured"
WHOLE_PAGE = (0, 0, 256, 256)


class ConvertError(Exception):
    def __init__(self, messages):
        self.messages = list(messages)
        super().__init__("\n".join(self.messages))


@dataclass
class MeshData:
    name: str
    verts: list = field(default_factory=list)       # [(X, Y, Z)]
    faces: list = field(default_factory=list)       # [[vertex index]] in ring order
    poly: list = field(default_factory=list)        # per face: index in the list
    wall: list = field(default_factory=list)        # per face: 1 = wall footprint
    uv: list = field(default_factory=list)          # per face: [(u, v)] per corner, or None
    color: list = field(default_factory=list)       # per face: [(r, g, b, a)] per corner
    material: list = field(default_factory=list)    # per face: material name


@dataclass
class FloorEmpty:
    name: str
    z: int
    location: tuple


def list_name(i):
    return "mm_list_%03d" % i


COLOR = "farbe:"


def color_style(rgb):
    """Wall style farbe:rrggbb from a Blender colour (sRGB, 0..1; clamped)."""
    return COLOR + "".join("%02x" % round(min(1.0, max(0.0, c)) * 255) for c in rgb[:3])


def color_preview(style):
    """(material name, linear RGBA) of a colour style for the viewport, None for other styles."""
    if not isinstance(style, str) or not style.lower().startswith(COLOR):
        return None
    h = style[len(COLOR):].lower()
    if len(h) != 6 or any(c not in "0123456789abcdef" for c in h):
        return None

    def lin(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return "mm_farbe_" + h, tuple(lin(int(h[i:i + 2], 16)) for i in (0, 2, 4)) + (1.0,)


def color_rgb(style):
    """sRGB 0..1 of a colour style, for a colour field."""
    return tuple(int(style[len(COLOR) + i:len(COLOR) + i + 2], 16) / 255 for i in (0, 2, 4))


def material_name(tex):
    return UNTEXTURED if tex is None else "mm_tex_" + tex


def to_blender(p):
    return (p[0] / SCALE, -p[1] / SCALE, -p[2] / SCALE)


def _num(x, what, errors):
    if not isinstance(x, (int, float)) or not math.isfinite(x):
        errors.append("%s: ungültige Zahl %r" % (what, x))
        return 0
    return int(round(x * SCALE))


def from_blender(p, what, errors):
    x, y, z = (_num(c, what, errors) for c in p)
    return [x, -y, -z]


def _ring(n):
    return QUAD_RING if n == 4 else tuple(range(n))


def _rect(j, tex):
    if tex and tex.startswith(IMAGE_STYLE):
        im = (j.get("images") or {}).get(tex[len(IMAGE_STYLE):])
        return (0, 0) + tuple(im["size"]) if isinstance(im, dict) and "size" in im else WHOLE_PAGE
    t = j.get("textures", {}).get(tex) if tex else None
    return tuple(t["rect"]) if t else WHOLE_PAGE


def _uv_to(uv, r):
    return ((uv[0] - r[0] + 0.5) / r[2], 1.0 - (uv[1] - r[1] + 0.5) / r[3])


def _uv_from(uv, r):
    return [int(math.floor(uv[0] * r[2])) + r[0], int(math.floor((1.0 - uv[1]) * r[3])) + r[1]]


def _uv_from_clamped(uv, r):
    """_uv_from for decor: Blender's 0..1 edges (u 1.0, v 0.0) stay on the last texel; values
    clearly outside 0..1 still land outside the rect, so the build reports them."""
    eps = 1e-4
    u = min(uv[0], 1.0 - eps) if uv[0] <= 1.0 + eps else uv[0]
    v = max(uv[1], eps) if uv[1] >= -eps else uv[1]
    return _uv_from((max(u, 0.0) if u >= -eps else u, min(v, 1.0) if v <= 1.0 + eps else v), r)


def _numbers(p, n):
    return isinstance(p, list) and len(p) == n and all(
        isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in p)


def check_shape(j):
    """ConvertError with every entry of a track.json (edited by hand) of which no mesh can be made, named as in the
    build. What else is wrong with an entry the build reports."""
    errors = []
    for key, label in (("befahrbar", "Befahrbar"), ("decor", "Deko")):
        entries = j.get(key, [])
        if entries is None and key == "befahrbar":              # the build takes that as none
            continue
        if not isinstance(entries, list):
            errors.append("%s muss eine Liste sein." % key)
            continue
        for n, d in enumerate(entries, 1):
            where = "%s %s" % (label, d["name"] if isinstance(d, dict) and isinstance(d.get("name"), str) else n)
            if not isinstance(d, dict) or not isinstance(d.get("faces"), list):
                errors.append("%s: Feld faces (Liste von Flächen) fehlt." % where)
                continue
            for i, f in enumerate(d["faces"], 1):
                v = f.get("v") if isinstance(f, dict) else None
                if not isinstance(v, list) or len(v) < 3 or not all(_numbers(p, 3) for p in v):
                    errors.append("%s, Fläche %d: v muss 3 oder 4 Ecken [x, y, z] mit ganzen Zahlen haben." % (where, i))
    blocks = j.get("blocks", [])
    if not isinstance(blocks, list):
        errors.append("blocks muss eine Liste sein.")
        blocks = []
    for n, b in enumerate(blocks, 1):
        polygon = b.get("polygon") if isinstance(b, dict) else None
        if not isinstance(polygon, list):
            errors.append("Hindernis %d: Feld polygon (Liste von [x, y]) fehlt." % n)
        elif len(polygon) < 3 or not all(_numbers(p, 2) for p in polygon):
            errors.append("Hindernis %d: polygon braucht mindestens 3 Ecken [x, y] mit ganzen Zahlen." % n)
    floors = j.get("floors", [])
    if not isinstance(floors, list):
        errors.append("floors muss eine Liste sein.")
        floors = []
    errors += ["Boden %r: Felder section, index, z (ganze Zahlen) nötig." % (f,) for f in floors
               if not isinstance(f, dict) or any(isinstance(f.get(k), bool) or not isinstance(f.get(k), int)
                                                 for k in ("section", "index", "z"))]
    if errors:
        raise ConvertError(errors)


def to_meshes(j, walls, textures):
    """walls: [(list, poly)]; textures: {(list, poly): texture name} (trackdir.poly_info)."""
    walls = {tuple(w) for w in walls}
    out = []
    for li, lst in enumerate(j["lists"]):
        m = MeshData(list_name(li))
        shared = {}
        for pi, p in enumerate(lst["polys"]):
            ring = _ring(len(p["v"]))
            face = []
            for k in ring:
                pos = tuple(p["v"][k])
                vi = shared.get(pos)
                if vi is None or vi in face:
                    vi = len(m.verts)
                    m.verts.append(to_blender(pos))
                    shared.setdefault(pos, vi)
                face.append(vi)
            tex = textures.get((li, pi))
            m.faces.append(face)
            m.poly.append(pi)
            m.wall.append(1 if (li, pi) in walls else 0)
            r = _rect(j, tex)
            m.uv.append(None if p["uv"] is None else [_uv_to(p["uv"][k], r) for k in ring])
            rgb = p["rgb"] or [[255, 255, 255]]
            m.color.append([tuple(c / 255.0 for c in rgb[min(k, len(rgb) - 1)]) + (1.0,) for k in ring])
            m.material.append(material_name(tex))
        out.append(m)
    return out


START = "mm_start"
SLOT_OFFSETS = ((14, -249), (-145, -70), (-16, -67), (9, 68))  # = mmtrack/start.py OFFSETS


def start_pose(j):
    """(Blender location, rotation about z) of the start arrow, None without "start".
    Blender's y is the game's -y, so the angle turns the other way."""
    s = j.get("start")
    if not isinstance(s, dict):
        return None
    return to_blender((s["x"], s["y"], s["z"])), -math.radians(s["angle"])


def start_from_pose(loc, rot_z, errors):
    x, y, z = from_blender(loc, START, errors)
    if not isinstance(rot_z, (int, float)) or not math.isfinite(rot_z):
        errors.append("%s: ungültige Drehung %r" % (START, rot_z))
        return {"x": x, "y": y, "z": z, "angle": 0.0}
    return {"x": x, "y": y, "z": z, "angle": round(-math.degrees(rot_z) % 360, 1) % 360}


def slot_locals():
    """The four measured driver slots in the arrow's local frame (shown, never exported)."""
    return [(ox / SCALE, -oy / SCALE, 0.0) for ox, oy in SLOT_OFFSETS]


IMAGE_PREFIX = "mm_bild_"
IMAGE_STYLE = "bild:"
IMAGE_DIR = "textures/eigene"
IMAGE_MAX_SIDE = 256
_IMAGE_NAME = re.compile(r"[a-z0-9_]{1,32}\Z")


def image_target_size(w, h):
    """Size of an own image after the build shrinks it (= tools/mmtrack/images.target_size)."""
    if max(w, h) <= IMAGE_MAX_SIDE:
        return w, h
    if w >= h:
        return IMAGE_MAX_SIDE, max(1, (h * IMAGE_MAX_SIDE + w // 2) // w)
    return max(1, (w * IMAGE_MAX_SIDE + h // 2) // h), IMAGE_MAX_SIDE


IMAGE_LEVELS = ("16", "16R", "16B", "16BR", "256")   # 16, 16 dithered, block palettes (dithered), 256


def image_level(entry):
    """Colour level of a track.json images entry: farben 256 -> "256", bloecke -> "16B" / "16BR" (raster),
    raster -> "16R", else "16"."""
    if not isinstance(entry, dict):
        return "16"
    if entry.get("farben") == 256 and not isinstance(entry.get("farben"), bool):
        return "256"
    if entry.get("bloecke") is True:
        return "16BR" if entry.get("raster") is True else "16B"
    return "16R" if entry.get("raster") is True else "16"


def _level_fields(level):
    return {"256": {"farben": 256}, "16R": {"raster": True}, "16B": {"bloecke": True},
            "16BR": {"bloecke": True, "raster": True}}.get(level, {})


def image_name_ok(name):
    return bool(_IMAGE_NAME.match(name))


NAME_BYTES = 63                         # of an object name in Blender before 5.0


def _cut_name(name, limit):
    return name if limit is None else name.encode()[:limit].decode(errors="ignore")


def unique_names(names, limit=None, last=()):
    """The names, repeats numbered like Blender's own (a, a.001, ...) with numbers that no other name of the
    list has, all cut to limit bytes. The first of equal names stays as it is; names that had to be cut and
    those at the indices last only do when no other one has theirs."""
    out = [_cut_name(n, limit) for n in names]
    taken, used = set(out), set()
    for i in sorted(range(len(out)), key=lambda i: out[i] != names[i] or i in last):
        name, k = out[i], 0
        if name in used:
            stem = re.sub(r"\.[0-9]{3,}\Z", "", name)
            while name in taken:
                k += 1
                end = ".%03d" % k
                name = _cut_name(stem, None if limit is None else limit - len(end)) + end
            taken.add(name)
        used.add(name)
        out[i] = name
    return out


def _entry_names(meshes, prefix):
    """track.json names of the objects: without the prefix. Beside "<prefix>a" an object renamed to "a" gets
    a number, or the next import would find two entries of one name."""
    return unique_names([m.name[len(prefix):] if m.name.startswith(prefix) else m.name for m in meshes],
                        last={i for i, m in enumerate(meshes) if not m.name.startswith(prefix)})


DECOR_PREFIX = "mm_decor_"
LIT = "beleuchtet"
LIT_MATERIAL = "mm_beleuchtet"


def decor_name(d, i):
    n = d.get("name") if isinstance(d, dict) else None
    return DECOR_PREFIX + (n if isinstance(n, str) and n else "%03d" % i)


def decor_material(style):
    """Material name for a decor face style (None: no material = automatic style)."""
    if style is None:
        return None
    if style == LIT:
        return LIT_MATERIAL
    if style.startswith(IMAGE_STYLE):
        return IMAGE_PREFIX + style[len(IMAGE_STYLE):]
    col = color_preview(style)
    return col[0] if col else material_name(style)


def _style_of(mat, errors, where):
    if mat is None:
        return None
    if mat == LIT_MATERIAL:
        return LIT
    if mat.startswith("mm_farbe_") and color_preview(COLOR + mat[len("mm_farbe_"):]):
        return COLOR + mat[len("mm_farbe_"):]
    if mat.startswith(IMAGE_PREFIX) and image_name_ok(mat[len(IMAGE_PREFIX):]):
        return IMAGE_STYLE + mat[len(IMAGE_PREFIX):]
    if mat.startswith("mm_tex_") and len(mat) > len("mm_tex_"):
        return mat[len("mm_tex_"):]
    errors.append("%s: Material %s ist kein Deko-Aussehen (mm_tex_…, mm_farbe_rrggbb, mm_bild_<name> "
                  "mit a-z, 0-9, _, %s)." % (where, mat, LIT_MATERIAL))
    return None


def _default_uv(rect, n):
    u0, v0, w, h = rect
    return [[u0, v0], [u0 + w - 1, v0], [u0 + w - 1, v0 + h - 1], [u0, v0 + h - 1]][:n]


def decor_to_meshes(j, limit=NAME_BYTES):
    """One mesh per decor entry, each with a name of its own (unique_names, at most limit bytes);
    corners shared by position, a material name (or None) and UVs (in the texture's rect, the
    default rect when the face has none) per face."""
    out = []
    entries = j.get("decor", [])
    for d, name in zip(entries, unique_names([decor_name(d, i) for i, d in enumerate(entries)], limit)):
        m = MeshData(name)
        shared = {}
        for f in d.get("faces", []):
            face = []
            for p in f["v"]:
                pos = tuple(p)
                vi = shared.get(pos)
                if vi is None or vi in face:
                    vi = len(m.verts)
                    m.verts.append(to_blender(pos))
                    shared.setdefault(pos, vi)
                face.append(vi)
            m.faces.append(face)
            style = f.get("style")
            m.material.append(decor_material(style))
            tex = style if style and style != LIT and not color_preview(style) else None
            if tex:
                r = _rect(j, tex)
                m.uv.append([_uv_to(u, r) for u in (f.get("uv") or _default_uv(r, len(f["v"])))])
            else:
                m.uv.append(None)
            m.poly.append(-1)
            m.wall.append(0)
            m.color.append([(1.0, 1.0, 1.0, 1.0)] * len(face))
        out.append(m)
    return out


def _planar(pts):
    a, b, c, d = pts
    u = [b[k] - a[k] for k in range(3)]
    w = [c[k] - a[k] for k in range(3)]
    n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
    ln = math.sqrt(sum(x * x for x in n))
    return ln == 0 or abs(sum(n[k] * (d[k] - a[k]) for k in range(3))) / ln <= 1.0


def _faces_from_mesh(j, m, errors):
    """Faces of one decor-style mesh: polygons with more than four corners and bent quads become
    triangle fans; material = style, UVs only when not the default rect."""
    faces = []
    for fi, face in enumerate(m.faces):
        where = "%s, Fläche %d" % (m.name, fi + 1)
        pts = [from_blender(m.verts[k], m.name, errors) for k in face]
        style = _style_of(m.material[fi], errors, where)
        tex = style if style and style != LIT and not style.startswith(COLOR) else None
        uv = None
        if tex and m.uv[fi] is not None:
            uv = [_uv_from_clamped(u, _rect(j, tex)) for u in m.uv[fi]]
        if len(pts) > 4 or (len(pts) == 4 and not _planar(pts)):
            parts = [(0, k, k + 1) for k in range(1, len(pts) - 1)]
        else:
            parts = [tuple(range(len(pts)))]
        for part in parts:
            f = {"v": [pts[k] for k in part]}
            if style is not None:
                f["style"] = style
            if uv is not None:
                puv = [uv[k] for k in part]
                if puv != _default_uv(_rect(j, tex), len(part)):
                    f["uv"] = puv
            faces.append(f)
    return faces


def decor_from_meshes(j, meshes):
    """track.json decor from the decor meshes (MeshData in world coordinates): polygons with more
    than four corners and bent quads become triangle fans."""
    errors = []
    out = []
    meshes = sorted(meshes, key=lambda m: m.name)
    for m, name in zip(meshes, _entry_names(meshes, DECOR_PREFIX)):
        out.append({"name": name, "faces": _faces_from_mesh(j, m, errors)})
    if errors:
        raise ConvertError(errors)
    return out


DRIVE_PREFIX = "mm_drive_"
DRIVE_SPECIAL = ("normal", "schanze", "schanze2", "schanze3", "toedlich")      # = mmtrack/drive.py SPEZIAL
DRIVE_SPECIAL_BAD = "%s: Untergrund %r unbekannt (normal, schanze, schanze2, schanze3 oder toedlich)."
THICK_MIN, THICK_MAX, THICK = 20, 1000, 100       # "dicke" of a floor open below: limits and default
THICK_BAD = "%%s: %%s muss eine ganze Zahl von %d bis %d sein" % (THICK_MIN, THICK_MAX)
INT_MAX = 2 ** 31 - 1                   # of a Blender integer property


def drive_name(d, i):
    n = d.get("name") if isinstance(d, dict) else None
    return DRIVE_PREFIX + (n if isinstance(n, str) and n else "%03d" % i)


def _drive_names(j, limit):
    """The object names of the "befahrbar" entries, the same for the meshes and their properties."""
    return unique_names([drive_name(d, i) for i, d in enumerate(j.get("befahrbar", []))], limit)


def drive_to_meshes(j, limit=NAME_BYTES):
    """One mesh per "befahrbar" entry, built like a decor mesh from its faces."""
    ms = decor_to_meshes(dict(j, decor=j.get("befahrbar", [])), limit)
    for m, name in zip(ms, _drive_names(j, limit)):
        m.name = name
    return ms


def _whole(v):
    """A whole float as int (Blender makes new custom properties float), anything else as it is."""
    return int(v) if isinstance(v, float) and v.is_integer() else v


def _thick_ok(v):
    return isinstance(v, int) and not isinstance(v, bool) and THICK_MIN <= v <= THICK_MAX


def drive_open(v):
    """An object's mm_offen: True for 1, False for 0 or missing (None), None for any other value."""
    v = _whole(v)
    if v is None:
        return False
    return bool(v) if isinstance(v, int) and v in (0, 1) else None


def drive_props(j, limit=NAME_BYTES):
    """{mesh name: {"spezial", "material", "visible"[, "section"][, "offen"][, "dicke"]}} of the entries,
    defaults filled in but for the section; "offen" only when true, "dicke" with it or when given.
    ConvertError lists the values (edited by hand) that a Blender object cannot hold."""
    out, errors = {}, []
    for i, (d, own) in enumerate(zip(j.get("befahrbar", []), _drive_names(j, limit))):
        name = drive_name(d, i)                     # for the messages: as in track.json
        spezial, material = d.get("spezial", "normal"), d.get("material", 0)
        if spezial not in DRIVE_SPECIAL:
            errors.append(DRIVE_SPECIAL_BAD % (name, spezial))
        if isinstance(material, bool) or not isinstance(material, int) or not 0 <= material <= INT_MAX:
            errors.append("%s: material muss eine ganze Zahl ab 0 sein, wie in der Materialtabelle der Strecke (%r)."
                          % (name, material))
        out[own] = {"spezial": spezial, "material": material, "visible": d.get("visible", True) is not False}
        section = d.get("section")
        if section is not None:
            if isinstance(section, bool) or not isinstance(section, int) or not 0 <= section <= INT_MAX:
                errors.append("%s: section muss eine ganze Zahl ab 0 sein, die Nummer einer Sektion, oder fehlen (%r)."
                              % (name, section))
            out[own]["section"] = section
        offen, dicke = d.get("offen", False), d.get("dicke", THICK)
        where = "Befahrbar %s" % (d["name"] if isinstance(d.get("name"), str) else i + 1)      # as in the build
        if not isinstance(offen, bool):
            errors.append("%s: offen muss true oder false sein." % where)
        if not _thick_ok(dicke):
            errors.append(THICK_BAD % (where, "dicke") + ".")
        if offen:
            out[own]["offen"] = True
        if offen or "dicke" in d:
            out[own]["dicke"] = dicke
    if errors:
        raise ConvertError(errors)
    return out


def drive_from_meshes(j, meshes, props):
    """track.json "befahrbar" from the drivable meshes (MeshData in world coordinates) and their
    object properties props = {mesh name: {"spezial", "material", "visible", "section", "offen", "dicke"}}
    (missing = defaults; without a section the entry has none: the build chooses it; "offen" and "dicke"
    are written only when the mesh is open below, else "dicke" is not even checked)."""
    errors = []
    out = []
    meshes = sorted(meshes, key=lambda m: m.name)
    for m, name in zip(meshes, _entry_names(meshes, DRIVE_PREFIX)):
        p = props.get(m.name) or {}
        spezial, material, visible = p.get("spezial", "normal"), p.get("material", 0), p.get("visible", True)
        if spezial not in DRIVE_SPECIAL:
            errors.append(DRIVE_SPECIAL_BAD % (m.name, spezial))
        if isinstance(material, bool) or not isinstance(material, int) or material < 0:
            errors.append("%s: mm_material muss eine ganze Zahl ab 0 sein (%r)." % (m.name, material))
        out.append({"name": name, "faces": _faces_from_mesh(j, m, errors), "visible": bool(visible),
                    "spezial": spezial, "material": material})
        section = _whole(p.get("section"))
        if section is not None:
            if isinstance(section, bool) or not isinstance(section, int) or section < 0:
                errors.append("%s: mm_section muss eine ganze Zahl ab 0 sein (%r)." % (m.name, section))
            out[-1]["section"] = section
        offen = drive_open(p.get("offen"))
        if offen is None:
            errors.append("%s: mm_offen muss 0 oder 1 sein (%r)." % (m.name, p["offen"]))
        elif offen:
            dicke = THICK if p.get("dicke") is None else _whole(p["dicke"])
            if not _thick_ok(dicke):
                errors.append(THICK_BAD % (m.name, "mm_dicke") + " (%r)." % (p["dicke"],))
            out[-1].update({"offen": True, "dicke": dicke})
    if errors:
        raise ConvertError(errors)
    return out


def floor_empties(j):
    return [FloorEmpty("mm_floor_s%d_o%d" % (f["section"], f["index"]), f["z"], (0.0, 0.0, -f["z"] / SCALE))
            for f in j.get("floors", [])]


def _racing_order(line):
    """Indices in driving order: new format as listed, old format (next, no id) along next from 0."""
    old = any("next" in e for e in line) and not any("id" in e for e in line)
    if not old:
        return list(range(len(line)))
    out, cur = [], 0
    for _ in range(len(line)):
        out.append(cur)
        nxt = line[cur].get("next")
        if not isinstance(nxt, int) or not 0 < nxt < len(line) or nxt in out:
            break
        cur = nxt
    return out if len(out) == len(line) else list(range(len(line)))


def racing_points(j):
    """Racing line points in driving order (Blender coordinates)."""
    line = j["racing_line"]
    return [to_blender((line[i]["x"], line[i]["y"], line[i]["z"])) for i in _racing_order(line)]


def racing_ids(j):
    """[[id, x, y, z]] of the points that carry a node number (old format: the index); stored on the
    curve as mm_line_ids so the export can tell kept points from new ones."""
    line = j["racing_line"]
    old = any("next" in e for e in line) and not any("id" in e for e in line)
    return [[i if old else line[i]["id"], line[i]["x"], line[i]["y"], line[i]["z"]]
            for i in _racing_order(line) if old or "id" in line[i]]


def racing_from_curve(j, points, known, errors=None):
    """racing_line for the curve points. known = the curve's mm_line_ids; None = a curve from a
    part 1-6 import, built in list (node number) order: point i is node i, the count must stay."""
    errors = [] if errors is None else errors
    line = j["racing_line"]
    old = any("next" in e for e in line) and not any("id" in e for e in line)
    if known is None and old:
        if len(points) != len(line):
            raise ConvertError(["Ideallinie: Diese Blender-Datei stammt von vor Teil 7. Zum Hinzufügen "
                                "oder Löschen von Punkten den Streckenordner neu importieren."])
        out = copy.deepcopy(line)
        for i, (e, p) in enumerate(zip(out, points)):
            x, y, z = from_blender(p, "Ideallinie Punkt %d" % i, errors)
            e.update({"x": x, "y": y, "z": z})
        return out
    return racing_entries(points, racing_ids(j) if known is None else known, errors)


def racing_entries(points, known, errors=None):
    """Curve points (Blender coordinates) -> racing_line in the new format. The first point is
    node 0; another point keeps its id when it sits exactly where one remembered point (not 0)
    sat and that id is still free; every other point is new (no id)."""
    errors = [] if errors is None else errors
    spots = {}
    for k in known or []:
        if k[0] != 0:
            spots.setdefault(tuple(k[1:4]), []).append(k[0])
    out, used = [], set()
    for i, p in enumerate(points):
        x, y, z = from_blender(p, "Ideallinie Punkt %d" % i, errors)
        e = {"x": x, "y": y, "z": z}
        if i == 0:
            e = {"id": 0, **e}
        else:
            ids = [n for n in spots.get((x, y, z), []) if n not in used]
            if len(spots.get((x, y, z), [])) == 1 and ids:
                used.add(ids[0])
                e = {"id": ids[0], **e}
        out.append(e)
    return out


def _apply_mesh(j, lst, m, tex_of, errors):
    n = len(lst["polys"])
    counts = [len(m.faces), len(m.poly), len(m.uv), len(m.color), len(m.material)]
    if any(c != n for c in counts):
        errors.append("%s: %d Flächen, die Strecke hat dort %d Polygone. Flächen hinzufügen oder "
                      "löschen geht noch nicht." % (m.name, len(m.faces), n))
        return
    if sorted(m.poly) != list(range(n)):
        errors.append("%s: Die Flächen-Kennungen mm_poly passen nicht mehr (doppelt oder fehlend)." % m.name)
        return
    for fi, pi in enumerate(m.poly):
        p = lst["polys"][pi]
        nv = len(p["v"])
        face = m.faces[fi]
        what = "%s, Polygon %d" % (m.name, pi)
        tex = tex_of(pi)
        if m.material[fi] != material_name(tex):
            errors.append("%s: Material %s statt %s. Material oder Textur einer Fläche ändern geht "
                          "noch nicht." % (what, m.material[fi], material_name(tex)))
            continue
        if len(face) != nv:
            errors.append("%s: %d Ecken statt %d." % (what, len(face), nv))
            continue
        ring = _ring(nv)
        v = [None] * nv
        for c, k in enumerate(ring):
            if not 0 <= face[c] < len(m.verts):
                errors.append("%s: Eckindex %d ungültig." % (what, face[c]))
                return
            v[k] = from_blender(m.verts[face[c]], what, errors)
        p["v"] = v
        if p["uv"] is not None and m.uv[fi] is not None:
            r = _rect(j, tex)
            uv = [None] * nv
            for c, k in enumerate(ring):
                uv[k] = _uv_from(m.uv[fi][c], r)
            p["uv"] = uv
        if p["rgb"]:
            cols = {k: m.color[fi][c] for c, k in enumerate(ring)}
            rgb = []
            for i in range(len(p["rgb"])):
                col = cols[i]
                bad = [x for x in col[:3] if not isinstance(x, (int, float)) or not math.isfinite(x)]
                if bad:
                    errors.append("%s: ungültige Farbe %r" % (what, col))
                    break
                rgb.append([min(255, max(0, int(round(x * 255.0)))) for x in col[:3]])
            else:
                p["rgb"] = rgb


def _used_images(j):
    styles = [f.get("style") for d in (j.get("decor") or []) + (j.get("befahrbar") or [])
              for f in d.get("faces", [])]
    styles += [b.get("style") for b in j.get("blocks") or []]
    looks = (j.get("strasse") or {}).get("aussehen") or {}
    styles += [s for part in ROAD_PARTS for s in looks.get(part) or []]
    return sorted({s[len(IMAGE_STYLE):] for s in styles if isinstance(s, str) and s.startswith(IMAGE_STYLE)})


def from_meshes(j, meshes, textures=None, floors=None, racing=None, blocks=None, known=None, start=None,
                decor=None, images=None, drive=None, feet=None, hints=None):
    """New track.json from edited meshes. floors: {empty name: z}; racing: [(X, Y, Z)] curve points
    with known = the curve's mm_line_ids (default: the ids of j);
    blocks: [(name, world verts, faces, mm_height or None)] of the mm_block objects;
    feet, hints: see blocks_from_meshes;
    start: (location, rotation about z) of the mm_start arrow, None = keep j["start"];
    decor: MeshData of the decor meshes, None = keep j["decor"];
    drive: (MeshData list, props) of the drivable meshes, None = keep j["befahrbar"];
    images: {name: (width, height, level)} of the scene's mm_bild_ material images (level one of
    IMAGE_LEVELS), None = keep
    j["images"]; else "images" lists exactly the images decor and blocks use.
    ConvertError (all problems at once) when the structure no longer matches."""
    out = copy.deepcopy(j)
    errors = []
    byname = {}
    for m in meshes:
        byname.setdefault(m.name, m)
    want = [list_name(i) for i in range(len(out["lists"]))]
    missing = [n for n in want if n not in byname]
    extra = sorted(n for n in byname if n not in want)
    if missing:
        errors.append("Objekte fehlen oder wurden umbenannt: %s." % ", ".join(missing))
    if extra:
        errors.append("Unbekannte Streckenobjekte: %s. Für ein neues Hindernis die Eigenschaft "
                      "mm_block = 1 setzen." % ", ".join(extra))
    textures = textures or {}
    for li, name in enumerate(want):
        if name in byname:
            _apply_mesh(out, out["lists"][li], byname[name], lambda pi, li=li: textures.get((li, pi)), errors)
    if floors is not None:
        empties = {e.name: i for i, e in enumerate(floor_empties(out))}
        for name, z in sorted(floors.items()):
            if name not in empties:
                errors.append("Unbekanntes Boden-Objekt %s." % name)
            elif isinstance(z, bool) or not isinstance(z, int):
                errors.append("%s: mm_floor_z muss eine ganze Zahl sein (%r)." % (name, z))
            else:
                out["floors"][empties[name]]["z"] = z
    if racing is not None:
        try:
            out["racing_line"] = racing_from_curve(j, racing, known, errors)
        except ConvertError as e:
            errors.extend(e.messages)
    if blocks is not None:
        try:
            out["blocks"] = blocks_from_meshes(blocks, feet, hints)
        except ConvertError as e:
            errors.extend(e.messages)
    if start is not None:
        out["start"] = start_from_pose(start[0], start[1], errors)
    if images is not None:
        out["images"] = {n: dict({"file": "%s/%s.png" % (IMAGE_DIR, n), "size": list(image_target_size(w, h))},
                                 **_level_fields(level))
                         for n, (w, h, level) in sorted(images.items())}
    if decor is not None:
        try:
            out["decor"] = decor_from_meshes(out, decor)
        except ConvertError as e:
            errors.extend(e.messages)
    if drive is not None:
        try:
            out["befahrbar"] = drive_from_meshes(out, drive[0], drive[1])
        except ConvertError as e:
            errors.extend(e.messages)
        if not out.get("befahrbar") and "befahrbar" not in j:
            out.pop("befahrbar", None)
    if images is not None:
        used = _used_images(out)
        errors.extend("Bild %s: Material %s%s mit Bild fehlt." % (n, IMAGE_PREFIX, n)
                      for n in used if n not in out["images"])
        out["images"] = {n: out["images"][n] for n in used if n in out["images"]}
        if not out["images"]:
            del out["images"]
    if errors:
        raise ConvertError(errors)
    return out


def block_name(i):
    return "mm_block_%03d" % i


DEFAULT_BLOCK_HEIGHT = 754


def _section_z(j, b):
    """Height of the floor of the block's section, or of the first floor when the block names none."""
    zs = {f["section"]: f["z"] for f in j.get("floors", [])}
    return zs.get(b.get("section"), j["floors"][0]["z"] if j.get("floors") else 0)


def _outline_ok(b):
    """Whether stand.py can take the outline of the block; the build reports what is wrong with it."""
    from mmtrack import blocks
    return not blocks.problems(b["polygon"])


def _road_z(road, polygon):
    """z of the lowest corner of the outline on the road of a new track, None when none is on it."""
    return max((z for z in (road.height(*p) for p in polygon) if z is not None), default=None)


def _stand_heights(j, b, planes, road=None, low=None):
    """(z of the lower edge at every corner, z of its highest point) for the import. On the own floor "boden",
    following it; level at its highest point when the build refuses the place, so that the next export finds
    the same floor. Else on the original plane (planes: mmtrack.blocks.floors_xy) that holds the whole outline; on a
    new track where the build puts it (low), or on its road when that is not known."""
    polygon = b["polygon"]
    if b.get("boden") is not None and _outline_ok(b):
        from mmtrack import stand
        entries = j.get("befahrbar")
        on = stand.on_floor(b, entries)[0]
        if on is not None:
            return [on.at(x, y) for x, y in polygon], on.high
        for d in entries if isinstance(entries, list) else []:
            got = stand.reached(b, d) if isinstance(d, dict) and d.get("name") == b["boden"] else None
            if got:
                return [math.floor(got[1])] * len(polygon), math.floor(got[1])
    if road is not None:
        z = low if low is not None else _road_z(road, polygon)
        if z is not None:
            return [z] * len(polygon), z
    z = next((z for sec, z, x0, y0, x1, y1 in planes if b.get("section") in (None, sec)
              and all(x0 <= p[0] <= x1 and y0 <= p[1] <= y1 for p in polygon)), _section_z(j, b))
    return [z] * len(polygon), z


def blocks_to_meshes(j, planes=(), road=None, lows=None):
    """One mesh per block on its floor (_stand_heights): visible blocks as a solid of their height (top
    face first, in the footprint's order, so the export reads it back), invisible ones flat. road: mmtrack.road.Road
    of a new track, with lows = {number of the block, from 1: z of the floor that the build puts it on}."""
    out = []
    for i, b in enumerate(j.get("blocks", [])):
        feet, high = _stand_heights(j, b, planes, road, (lows or {}).get(i + 1))
        m = MeshData(block_name(i))
        n = len(b["polygon"])
        m.verts = [to_blender((p[0], p[1], z)) for p, z in zip(b["polygon"], feet)]
        m.faces = [list(range(n))]
        if b.get("visible", True) is not False:
            h = b.get("height", DEFAULT_BLOCK_HEIGHT)
            top = high - (h if isinstance(h, int) and not isinstance(h, bool) else DEFAULT_BLOCK_HEIGHT)
            m.verts = [to_blender((p[0], p[1], top)) for p in b["polygon"]] + m.verts
            m.faces = [list(range(n)), list(range(2 * n - 1, n - 1, -1))]
            m.faces += [[k, (k + 1) % n, n + (k + 1) % n, n + k] for k in range(n)]
        out.append(m)
    return out


def blocks_from_meshes(meshes, feet=None, hints=None):
    """track.json blocks from (name, world verts, faces, mm_height or None[, mm_style or None,
    mm_visible or None]), in name order; every face with an area in x/y is one block, repeats
    of a footprint are dropped. feet: a list that gets (name, [z of the lower edge at every corner of
    the polygon], z of the highest point) for each block; hints: one that gets messages about obstacles that are
    left out. ConvertError lists all problems."""
    out, errors = [], []
    feet = [] if feet is None else feet
    hints = [] if hints is None else hints
    for name, verts, faces, height, *rest in sorted(meshes, key=lambda m: m[0]):
        style, visible = (list(rest) + [None, None])[:2]
        if isinstance(visible, float) and visible.is_integer():
            visible = int(visible)
        if visible is not None and visible not in (0, 1):
            errors.append("%s: mm_visible muss 0 oder 1 sein (%r)." % (name, visible))
            continue
        if style is not None and not isinstance(style, str):
            errors.append("%s: mm_style muss ein Name sein (%r)." % (name, style))
            continue
        if isinstance(height, float) and height.is_integer():
            height = int(height)                    # Blender makes new custom properties float
        if height is not None and (isinstance(height, bool) or not isinstance(height, int)):
            errors.append("%s: mm_height muss eine ganze Zahl sein (%r)." % (name, height))
            continue
        seen, blocks = {}, []                       # seen: {footprint: [{corner: z} of each face with it]}
        solid = False
        for face in faces:
            points = [from_blender(verts[k], name, errors) for k in face]
            ring = [p[:2] for p in points]
            # faces standing upright (sides of a solid) have no footprint; top and bottom repeat it
            area = sum(ring[i - 1][0] * ring[i][1] - ring[i][0] * ring[i - 1][1] for i in range(len(ring)))
            key = frozenset(map(tuple, ring))
            if area == 0:
                solid = True                        # a side face: the object is a solid
                continue
            new = key not in seen
            seen.setdefault(key, []).append({(x, y): z for x, y, z in points})
            if not new:
                continue
            b = {"polygon": ring}
            if height is not None:
                b["height"] = height
            if style:
                b["style"] = style
            if visible == 0:
                b["visible"] = False
            blocks.append(b)
        if not blocks:
            errors.append("%s: hat keine waagrechte Fläche; ein Hindernis braucht eine Grundfläche." % name)
        elif solid and len(blocks) > 1:
            errors.append("%s: Klotz mit verschiedener Ober- und Unterseite (oder schrägen Seiten). Ecken "
                          "oben und unten gleich setzen, oder für mehrere Hindernisse flache Flächen "
                          "ohne Seiten zeichnen." % name)
            continue
        out.extend(blocks)
        for b, levels in zip(blocks, seen.values()):
            feet.append((name, [max(f[tuple(p)] for f in levels) for p in b["polygon"]],
                         min(min(f.values()) for f in levels)))
            if len({tuple(sorted(f.items())) for f in levels}) > (2 if solid else 1):     # a solid: bottom and top
                hints.append(TWO_HEIGHTS % name)
    if errors:
        raise ConvertError(errors)
    return out


TWO_HEIGHTS = ("%s: hat denselben Umriss in mehreren Höhen; nur das unterste Hindernis bleibt. Für die anderen eigene "
               "Objekte nehmen.")
OLDER_IMPORT = ("Die Szene stammt aus einem älteren Import; die Höhe mancher Hindernisse zählt darum nicht. Die Strecke "
                "neu importieren, um Hindernisse auf Brücken zu stellen.")
STAND_REACH = 100                       # an obstacle stands on an own floor at most this far above or below it


def known_feet(j, new, feet, disc_floors):
    """feet for assign_floors from a scene that an older add-on imported: it put every obstacle on the floor of its
    section or on the first one, whatever lies there, so such a height must not lift one onto a bridge. None for
    the obstacles of the new track.json whose outline is in j, the one before it, without "boden" (none of the same
    outline has one), and for those level at the height of any floor: of j, of new or on the disc (disc_floors)."""
    was = [b for b in j.get("blocks") or [] if isinstance(b, dict)]
    known = [b.get("polygon") for b in was if b.get("boden") is not None]
    left = [b.get("polygon") for b in was if b.get("polygon") not in known]
    level = {f["z"] for floors in (j.get("floors"), new.get("floors"), disc_floors) for f in floors or []}
    return [None if b["polygon"] in left or len(set(foot)) == 1 and foot[0] in level else foot
            for b, foot in zip(new["blocks"], feet)]


def _reached(block, entries):
    """[(name, lowest z, highest z)] of the own floors under a part of the outline, in the order of the entries."""
    from mmtrack import stand
    if not isinstance(entries, list) or not entries or not _outline_ok(block):
        return []
    got = [(d["name"], stand.reached(block, d)) for d in entries
           if isinstance(d, dict) and isinstance(d.get("name"), str)]
    return [(name,) + z for name, z in got if z]


def assign_floors(blocks, feet, drive_entries, floors, names=None, before=()):
    """Writes "boden", the name of the own drivable floor it stands on, into every block that does; returns the
    messages. An own floor counts when the outline covers a part of it and the heights of the lower edge come
    within STAND_REACH of the heights of the floor there. The nearest one wins, before it the original ground when
    it is as near, then the earlier entry. Also where the build will refuse the place (over the edge or a bend):
    left out, the obstacle would silently stand on the ground below. A "section" set by hand wins.
    feet: per block z of the lower edge at every corner, None = not known; drive_entries: "befahrbar";
    floors: (x, y) -> heights of the original ground there; names: of the objects, for the messages;
    before: the blocks of the track.json so far. The "boden" of the same outline there wins over floors as near,
    and over the original ground where the build refuses it: its message must not vanish with it."""
    out = []
    for i, (b, foot) in enumerate(zip(blocks, feet)):
        if foot is None or b.get("section") is not None:
            continue
        had = [d.get("boden") for d in before or [] if isinstance(d, dict) and d.get("polygon") == b["polygon"]]
        near = [(max(0, min(foot) - low, high - max(foot)), name not in had, name)
                for name, low, high in _reached(b, drive_entries)]
        best = min(near, key=lambda n: n[:2], default=None)
        if best is None or best[0] > STAND_REACH:
            continue
        # corner by corner: ground of that height under a part of the outline does not carry it
        ground = max(min((abs(h - z) for h in floors(x, y)), default=math.inf) for (x, y), z in zip(b["polygon"], foot))
        if ground > best[0] or ground == best[0] and not best[1] and _refused(dict(b, boden=best[2]), drive_entries):
            b["boden"] = best[2]
            out.append("%s: steht auf %s." % (names[i] if names else "Hindernis %d" % (i + 1), best[2]))
    return list(dict.fromkeys(out))             # one object can hold several obstacles


def _refused(b, entries):
    """What the build says against the "boden" of a block, None when it takes it."""
    from mmtrack import blocks, stand
    return next(iter(blocks.problems(b["polygon"])), None) or stand.problem(b, entries)


def lost_floors(j):
    """Messages about the obstacles of track.json whose "boden" leads to no floor under them: in the scene they stand
    on the original ground, and the next export would drop the name without a word."""
    from mmtrack import stand
    out, entries = [], j.get("befahrbar")
    for i, b in enumerate(j.get("blocks", []), 1):
        if b.get("boden") is None or any(name == b["boden"] for name, _, _ in _reached(b, entries)):
            continue
        # an entry that is no floor at all: stand.problem leaves that to the messages about the entry
        out.append("Hindernis %d: %s Der Eintrag boden geht beim nächsten Export verloren, wenn das Hindernis nicht "
                   "auf einen Boden gestellt wird." % (i, _refused(b, entries) or stand.on_floor(b, entries)[1]))
    return out


def off_floor(blocks, feet, lows, names):
    """Warnings about obstacles drawn more than STAND_REACH above or below the original floor on which the build puts
    them: on FROZENPO that lies far under the road. feet, names: as for assign_floors; lows: per block z of that floor,
    None = not known."""
    out = []
    for b, foot, low, name in zip(blocks, feet, lows, names):
        if foot is None or low is None or b.get("boden") is not None:
            continue
        above, below = low - max(foot), min(foot) - low                         # smaller z is higher
        if max(above, below) > STAND_REACH:
            out.append("%s: Die Unterkante liegt %d %s dem Boden, auf den der Build das Hindernis stellt (z %d); seine "
                       "Höhe zählt von dort. Unterkante auf diesen Boden setzen und die Höhe anpassen, oder das "
                       "Hindernis auf eine eigene Fläche stellen."
                       % (name, max(above, below), "über" if above > below else "unter", low))
    return list(dict.fromkeys(out))


def pierced(blocks, feet, tops, drive_entries, names):
    """Warnings about own floors that go through the body of an obstacle standing elsewhere, as with a cube centred
    on a bridge. The body: from the lower edge up to its height, or to the highest point drawn when that is higher.
    feet, names: as for assign_floors; tops: z of the highest point drawn."""
    out = []
    for b, foot, top, name in zip(blocks, feet, tops, names):
        if foot is None:
            continue
        top = min(top, min(foot) - b.get("height", DEFAULT_BLOCK_HEIGHT))
        out += ["%s: ragt durch %s, steht aber nicht darauf. Unterkante auf %s setzen, wenn es darauf stehen soll."
                % (name, own, own) for own, low, high in _reached(b, drive_entries)
                if own != b.get("boden") and high < max(foot) and low > top]
    return list(dict.fromkeys(out))


ROAD_PARTS = "boden", "wand"            # of "aussehen": the road and its walls
PIECE, PIECE_TURN = 800, math.radians(16)   # what one piece of the road spans at most, by a quarter more where that
SPARE = 0.25                                # saves a point: 1000 long, turning 20 degrees
STEPS = 48                              # to measure one piece of the curve
OFF_PLACE, OFF_HEIGHT, OFF_WIDTH = 0.025, 0.015, 10     # the curve may leave the file's cross-sections by (width: units)
PLEASANT, FAR = 4.6, 12.0              # points this far apart are easy to work with; the most that is tried
LOOSE = 1.5                             # so many times that where the file has no cross-section between and turns gently
DENSE = 0.4                             # no two points closer than that, but for corners
CORNER = math.radians(4)                # the road has two directions at a point
ROUND = 0.39                            # a line that turns less at every point (22 degrees) stands for a round one
SAME = 2e-4                             # a fifth of a unit: the curve was not touched there
LONGEST = 9600                          # target time in 1/100 s, as far as the ghost reaches
AUTO_BUTTON = "Fahrlinie und Start automatisch"
OFF_ROAD = "Entweder die Straße zurückformen oder den Knopf „%s“ drücken." % AUTO_BUTTON


def _color(style):
    return color_preview(style) is not None


def road_props(strasse):
    """What the panel shows of "strasse": {"breite": the usual width, "hoehe", "links", "rechts" of the walls,
    "material" and "zielzeit" (1/100 s) or None = automatic, "boden", "wand": two colours in turn or one other style,
    "hintergrund"}. For a road that mmtrack.road.read takes; ConvertError lists what is wrong with the rest."""
    from mmtrack import road
    errors, wall, looks = [], strasse["wand"], strasse.get("aussehen", {})
    for key, low, high in (("material", 0, INT_MAX), ("zielzeit", 1, LONGEST)):
        v = strasse.get(key)
        if v is not None and (isinstance(v, bool) or not isinstance(v, int) or not low <= v <= high):
            errors.append("strasse: %s muss eine ganze Zahl von %d bis %d sein oder fehlen (%r)." % (key, low, high, v))
    if not isinstance(strasse.get("hintergrund", True), bool):
        errors.append("strasse: hintergrund muss true oder false sein (%r)." % (strasse["hintergrund"],))
    if not isinstance(looks, dict):
        errors.append("strasse: aussehen muss ein Objekt mit boden und wand sein (%r)." % (looks,))
        looks = {}
    shown = {}
    for part in ROAD_PARTS:
        styles = looks.get(part, road.oval()["aussehen"][part])
        if not isinstance(styles, list) or not styles or not all(isinstance(s, str) and s for s in styles):
            errors.append("strasse: aussehen: %s muss eine Liste von Farben oder Bildern sein (%r)." % (part, styles))
        elif _color(styles[0]):
            shown[part] = [s.lower() for s in (styles * 2)[:2] if _color(s)]
            shown[part] = (shown[part] * 2)[:2]
        else:
            shown[part] = styles[:1]
    items = strasse.get("teile", [])
    if not isinstance(items, list) or not all(isinstance(t, dict) and _numbers([t.get(k) for k in (
            "x", "y", "z", "art")], 4) for t in items):
        errors.append("strasse: teile muss eine Liste von Teilen mit x, y, z und art (ganze Zahlen) sein.")
    if errors:
        raise ConvertError(errors)
    return {"breite": _usual_width(strasse["punkte"]), "hoehe": wall["hoehe"], "links": wall["links"],
            "rechts": wall["rechts"], "material": strasse.get("material"), "boden": shown["boden"],
            "wand": shown["wand"], "hintergrund": strasse.get("hintergrund", True), "zielzeit": strasse.get("zielzeit")}


def _usual_width(punkte):
    widths = [p["breite"] for p in punkte]
    return max(widths, key=widths.count)


def _cross_sections(punkte, usual):
    return [(to_blender((p["x"], p["y"], p["z"])), p["breite"] / usual) for p in punkte]


def road_to_curve(strasse):
    """[(co, radius)] of all cross-sections, radius 1 = the usual width (road_props). The curve has points at some of
    them (fit_curve)."""
    return _cross_sections(strasse["punkte"], _usual_width(strasse["punkte"]))


def _between(a, b, t):
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def _bezier(a, b, c, d, t):
    ab, bc, cd = _between(a, b, t), _between(b, c, t), _between(c, d, t)
    return _between(_between(ab, bc, t), _between(bc, cd, t), t)


def _angle(u, v):
    lu, lv = math.hypot(*u), math.hypot(*v)
    if lu < 1e-9 or lv < 1e-9:
        return 0.0
    return math.acos(max(-1.0, min(1.0, sum(p * q for p, q in zip(u, v)) / (lu * lv))))


def _piece(a, b, steps=STEPS):
    """The Bezier piece between two points [(co, left handle, right handle, radius)] (no handles: straight) as steps + 1
    places."""
    right = a[2] or _between(a[0], b[0], 1 / 3)
    left = b[1] or _between(a[0], b[0], 2 / 3)
    return [_bezier(a[0], right, left, b[0], k / steps) for k in range(steps + 1)]


def _sampled(a, b):
    """[(co, radius)] of a and of as many places before b as the bends need (PIECE, PIECE_TURN), evenly spread over
    length and turn."""
    out, spots = [(a[0], a[3])], _piece(a, b)
    if not all(math.isfinite(c) for p in spots for c in p):
        return out                                              # road_from_curve names the point
    steps = [[q - p for p, q in zip(*pair)] for pair in zip(spots, spots[1:])]
    sums = [0.0]
    for k, step in enumerate(steps):
        turn = _angle(steps[k - 1], step) if k else 0.0
        sums.append(sums[-1] + max(math.hypot(*step[:2]) * SCALE / PIECE, turn / PIECE_TURN))
    n = max(1, math.ceil(sums[-1] - SPARE))
    k = 0
    for i in range(1, n):
        want = sums[-1] * i / n
        while sums[k + 1] < want:
            k += 1
        part = (want - sums[k]) / (sums[k + 1] - sums[k])
        out.append((_between(spots[k], spots[k + 1], part), a[3] + (b[3] - a[3]) * (k + part) / STEPS))
    return out


def _untouched(a, b, known):
    """The points of the file for the piece from a to b, where it still has the shape it was made with, wherever it was
    moved to; else None. known: see curve_marks."""
    best = None
    if known:
        marks = known["stuetzen"]
        for (i, *c), (k, *d) in zip(marks, marks[1:] + marks[:1]):
            move = [q - p for p, q in zip(c[0], a[0])]
            if all(abs(p + m - q) < SAME for old, new in ((c[2], a[2]), (d[0], b[0]), (d[1], b[1]))
                   for p, m, q in zip(old, move, new)) and abs(c[3] - a[3]) < SAME and abs(d[3] - b[3]) < SAME:
                far = max(map(abs, move))
                if best is None or far < best[0]:
                    best = far, move if far >= SAME else (0, 0, 0), i, k
    if best is None:
        return None
    _, move, i, k = best
    points = known["punkte"][i:k] if i < k else known["punkte"][i:] + known["punkte"][:k]
    return [(tuple(c + m for c, m in zip(co, move)), radius) for co, radius in _cross_sections(points, known["breite"])]


def sample_line(points, closed, known=None):
    """[(co, radius)] along a Bezier line of [(co, left handle, right handle, radius)]. known (curve_marks): its pieces
    that nobody changed keep the points of the file, so that a road does not wander from import to import."""
    out = []
    for a, b in zip(points, points[1:] + points[:1] if closed else points[1:]):
        out += closed and _untouched(a, b, known) or _sampled(a, b)
    if not closed:
        out.append((points[-1][0], points[-1][3]))
    return out


def curve_marks(strasse, indices, points):
    """What the curve remembers of the file it was made from: known of sample_line. indices: of its points in "punkte"
    (fit_curve); points: as Blender has them, with handles."""
    return {"punkte": strasse["punkte"], "breite": _usual_width(strasse["punkte"]),
            "stuetzen": [[i, *p] for i, p in zip(indices, points)]}


def _along(p, way, far):
    return tuple(c + d * far for c, d in zip(p, way))


def _unit(v):
    size = math.hypot(*v)
    return tuple(c / size for c in v) if size > 1e-9 else (0.0, 0.0, 0.0)


def auto_handles(before, co, after):
    """The handles that Blender gives a point of the type AUTO between two others."""
    u, v = [q - p for p, q in zip(before, co)], [q - p for p, q in zip(co, after)]
    lu, lv = math.hypot(*u) or 1.0, math.hypot(*v) or 1.0
    way = [p / lu + q / lv for p, q in zip(u, v)]
    size = math.hypot(*way) * 2.5614
    if not size:
        return co, co
    lu, lv = min(lu, 5 * lv), min(lv, 5 * lu)
    return _along(co, way, -lu / size), _along(co, way, lv / size)


def _aside(p, q, x, y):
    """(distance of the place from the straight p-q in plan view, share of the way from p to q)"""
    dx, dy = q[0] - p[0], q[1] - p[1]
    d2 = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((x - p[0]) * dx + (y - p[1]) * dy) / d2)) if d2 else 0.0
    return math.hypot(p[0] + dx * t - x, p[1] + dy * t - y), t


class _Fit:
    """Bezier pieces from one cross-section to another that keep close to those between."""

    def __init__(self, points, usual):
        """points: _cross_sections, usual: their _usual_width"""
        self.points, self.usual, n = points, usual, len(points)
        cos = [co for co, _ in points]
        steps = [[q - p for p, q in zip(cos[i], cos[(i + 1) % n])] for i in range(n)]
        self.sizes = sizes = [math.hypot(*v) or 1e-9 for v in steps]
        ways = [_unit(v) for v in steps]
        self.into, self.out, self.bulge, self.turns = [], [], [], []
        for i in range(n):
            # the direction at the point three times: from the points before it, around it and after it. Where a
            # straight goes over into a bend the middle one is wrong, beside such a place one of the others
            a, b, c, d = ways[i - 2], ways[i - 1], ways[i], ways[(i + 1) % n]
            la, lb, lc, ld = sizes[i - 2], sizes[i - 1], sizes[i], sizes[(i + 1) % n]
            tries = [_unit([q + (q - p) * lb / (la + lb) for p, q in zip(a, b)]),
                     _unit([(p * lc + q * lb) / (lb + lc) for p, q in zip(b, c)]),
                     _unit([p - (q - p) * lc / (lc + ld) for p, q in zip(c, d)])]
            apart, u, v = min((_angle(u, v), u, v) for u, v in ((tries[0], tries[1]), (tries[1], tries[2]),
                                                               (tries[0], tries[2])))
            smooth = _unit([p + q for p, q in zip(u, v)]) if apart < CORNER else tries[1]
            corner = apart >= CORNER and _angle(b, c) > ROUND
            self.into.append(tries[0] if corner else smooth)
            self.out.append(tries[2] if corner else smooth)
            self.turns.append([q - p for p, q in zip(b, c)])
        for i in range(n):              # by how much a round road leaves the straight between two of its points
            u, v = self.turns[i], self.turns[(i + 1) % n]
            turn = min(math.hypot(*u), math.hypot(*v))
            round_ = sum(p * q for p, q in zip(u, v)) > 0 and turn < ROUND
            self.bulge.append(sizes[i] * turn / 8 if round_ else 0.0)

    def corner(self, i):
        return self.into[i] != self.out[i]

    def gentle(self, i):
        return math.hypot(*self.turns[i]) < ROUND

    def between(self, i, k):
        n = len(self.points)
        return [(i + m) % n for m in range(1, (k - i) % n or n)]

    def piece(self, i, k):
        """(length of the handle after point i, before point k) for the piece between them."""
        (p, _), (q, _), inner = self.points[i], self.points[k], self.between(i, k)
        u, v = self.out[i], self.into[k]
        chord = [d - c for c, d in zip(p, q)]
        far = math.hypot(*chord)
        lean = (_angle(u, chord) + _angle(chord, v)) / 2
        size = lengths = (far * 2 / (3 * (1 + max(0.0, math.cos(lean)))),) * 2      # of an arc
        if not inner:
            return lengths
        at, whole = [self.sizes[i]], self.sizes[i]
        for m in inner:
            whole += self.sizes[m]
            at.append(whole)
        at = [t / whole for t in at[:-1]]
        for turn in range(3):
            if turn:                    # where on the last curve the cross-sections really are
                spots = _piece((p, None, _along(p, u, lengths[0]), 0), (q, _along(q, v, -lengths[1]), None, 0), 24)
                at = [(s + part) / 24 for s, part in self._places(spots, inner)]
            uu = uv = vv = ru = rv = 0.0
            for t, m in zip(at, inner):
                b1, b2 = 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t)
                b3 = t ** 3
                rest = [c - (o * (1 - b2 - b3) + e * (b2 + b3)) for c, o, e in zip(self.points[m][0], p, q)]
                a1, a2 = [c * b1 for c in u], [-c * b2 for c in v]
                uu += sum(c * c for c in a1)
                uv += sum(c * d for c, d in zip(a1, a2))
                vv += sum(c * c for c in a2)
                ru += sum(c * d for c, d in zip(a1, rest))
                rv += sum(c * d for c, d in zip(a2, rest))
            det = uu * vv - uv * uv
            if det < 1e-6 * uu * vv or not det:
                return size
            lengths = (ru * vv - rv * uv) / det, (rv * uu - ru * uv) / det
            if not all(0.1 * far < c < 1.5 * far for c in lengths):
                return size
        return lengths

    def _places(self, spots, inner):
        """[(number of the step, share of it)] nearest to the cross-sections, one after the other."""
        out, last = [], 0
        for m in inner:
            x, y = self.points[m][0][:2]
            best = _aside(spots[last], spots[last + 1], x, y)
            for s in range(last + 1, min(last + 8, len(spots) - 1)):
                got = _aside(spots[s], spots[s + 1], x, y)
                if got[0] < best[0]:
                    best, last = got, s
            out.append((last, best[1]))
        return out

    def error(self, i, k, a, b):
        """How far the piece from a to b (points i and k, with handles) is off, 1 = as much as allowed."""
        inner = self.between(i, k)
        steps = max(16, min(64, 5 * (len(inner) + 1)))
        spots = _piece(a, b, steps)
        places, worst = self._places(spots, inner), 0.0
        for m, (s, part) in zip(inner, places):
            (x, y, z), radius = self.points[m]
            here = _between(spots[s], spots[s + 1], part)
            wide = abs(a[3] + (b[3] - a[3]) * (s + part) / steps - radius) * self.usual
            worst = max(worst, math.hypot(here[0] - x, here[1] - y) / OFF_PLACE, abs(here[2] - z) / OFF_HEIGHT,
                        wide / OFF_WIDTH)
        ends = [0] + [s for s, _ in places] + [steps]
        for m, lo, hi in zip([i] + inner, ends, ends[1:]):
            p, q = self.points[m][0], self.points[(m + 1) % len(self.points)][0]
            for x, y, z in spots[lo + 1:hi]:
                off, part = _aside(p, q, x, y)
                worst = max(worst, off / (OFF_PLACE + self.bulge[m]),
                            abs(p[2] + (q[2] - p[2]) * part - z) / (OFF_HEIGHT + self.bulge[m]))
        return worst

    def point(self, i, before, after):
        """The control point at cross-section i with handles of these lengths."""
        co, radius = self.points[i]
        return co, _along(co, self.into[i], -before), _along(co, self.out[i], after), radius


def fit_curve(strasse):
    """[(index in "punkte", (co, left, right, radius), (type of the left handle, of the right one))]: the few points of
    a curve that stays as close to all cross-sections as OFF_PLACE, OFF_HEIGHT and OFF_WIDTH say. The first is point 0.
    Handles are automatic where that is close enough, else aligned; at a corner each side has its own."""
    punkte = strasse["punkte"]
    usual, n = _usual_width(punkte), len(punkte)
    fit = _Fit(_cross_sections(punkte, usual), usual)
    along = [0.0]
    for size in fit.sizes:
        along.append(along[-1] + size)
    spots = [0]                         # where a point may be: not at every one of many close together
    for i in range(1, n):
        if fit.corner(i) or along[i] - along[spots[-1]] >= DENSE:
            spots.append(i)
    spots.append(n)
    ways = {i: (math.inf, None) for i in spots}                 # (cost, piece that ends there) of the best way from 0
    ways[0] = 0.0, None
    for at, i in enumerate(spots):
        missed = 0
        for nr, k in enumerate(spots[at + 1:]):
            far = along[k] - along[i]
            if nr and (far > FAR or far > along[n] / 3):
                break
            handles, line = fit.piece(i, k % n), False
            error = fit.error(i, k % n, fit.point(i, 0, handles[0]), fit.point(k % n, handles[1], 0))
            if error > (LOOSE if k == i + 1 and fit.gentle(i) and fit.gentle(k % n) else 1):
                missed += 1
                line = not nr                                   # as at a sharp corner
                if missed > 3 and nr > 2:
                    break
                if not line:
                    continue
            cost = ways[i][0] + 1 + (far / PLEASANT) ** 2 + (3 if line else error * error / 2)
            if cost < ways[k][0]:
                ways[k] = cost, (i, handles, line)
    pieces, k = [], n
    while k:
        pieces.insert(0, ways[k][1])
        k = pieces[0][0]
    out = []
    for (_, before, straight), (i, after, line) in zip(pieces[-1:] + pieces, pieces):
        kind = "FREE" if straight or line or fit.corner(i) else "ALIGNED"
        out.append((i, fit.point(i, before[1], after[0]), ("VECTOR" if straight else kind, "VECTOR" if line else kind)))
    cos = [p[1][0] for p in out]
    for k, (i, (co, left, right, radius), kinds) in enumerate(out):
        a, b = cos[k - 1], cos[(k + 1) % len(out)]
        if "VECTOR" in kinds:
            out[k] = i, (co, _between(co, a, 1 / 3) if kinds[0] == "VECTOR" else left,
                         _between(co, b, 1 / 3) if kinds[1] == "VECTOR" else right, radius), kinds
    for k, (i, (co, _, _, radius), kinds) in enumerate(out):
        before, after = out[k - 1], out[(k + 1) % len(out)]
        auto = (co, *auto_handles(before[1][0], co, after[1][0]), radius)
        if kinds == ("ALIGNED", "ALIGNED") and fit.error(before[0], i, before[1], auto) <= 1 and \
                fit.error(i, after[0], auto, after[1]) <= 1:
            out[k] = i, auto, ("AUTO", "AUTO")
    return out


def _joined(points):
    """The cross-sections without those on a straight between two others at most 1024 apart in plan view."""
    from mmtrack import road

    def straight(i, k):
        a, b = points[i], points[k % len(points)]
        d = [q - p for p, q in zip(a, b)]
        d2 = d[0] ** 2 + d[1] ** 2
        if not 0 < d2 <= road.MAX_SPACING ** 2:
            return False
        for p in points[i + 1:k]:
            t = ((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1]) / d2
            if not 0 < t < 1 or any(abs(v + t * w - q) > 1 for v, w, q in zip(a, d, p)):
                return False
        return True
    out, i = [], 0
    while i < len(points):
        out.append(points[i])
        k = i + 1
        while k < len(points) and straight(i, k + 1):
            k += 1
        i = k
    return out


def road_from_curve(samples, props, errors, old=None):
    """"strasse" (without "teile") from samples = [(object name, closed, [(co, radius)])], one for every line of every
    road in the scene, and props as from road_props. old: "strasse" so far; what the props say no different about
    stays as it is there. Problems go into errors, the result is of use only without any."""
    out = {k: v for k, v in (old or {}).items() if k != "teile"}
    if len(samples) != 1:
        errors.append("Die Szene hat %d Straßen (%s), eine neue Strecke hat genau eine Linie. Die anderen löschen."
                      % (len(samples), ", ".join(n for n, _, _ in samples)) if samples else
                      "Die Straße hat keine Punkte mehr. Rückgängig machen oder die Strecke neu importieren.")
        return out
    name, closed, line = samples[0]
    if not closed:
        errors.append("%s: Die Linie ist nicht geschlossen. Im Bearbeitungsmodus alle Punkte auswählen und "
                      "Alt+C drücken (Kurve > Zyklisch umschalten)." % name)
    points, thin = [], []
    for co, radius in line:
        x, y, z = from_blender(co, name, errors)
        if not math.isfinite(radius) or radius <= 0:
            thin.append((x, y))
            radius = 0
        if not points or points[-1][:2] != (x, y):
            points.append((x, y, z, int(round(props["breite"] * radius))))
    if len(points) > 1 and points[-1][:2] == points[0][:2]:
        points.pop()
    if thin:
        errors.append("%s: Der Radius ist bei (%d, %d) nicht größer als 0, die Straße hätte dort keine Breite. Den Punkt "
                      "auswählen und den Radius größer machen (Alt+S; 1 = eingestellte Breite)." % (name, *thin[0]))
    out["punkte"] = [dict(zip(("x", "y", "z", "breite"), p)) for p in _joined(points)]
    was = road_props(old) if old else {}

    def put(key, value, *names):
        if not old or any(was[n] != props[n] for n in names):
            out[key] = value
            if value is None:
                del out[key]
    put("wand", {k: props[k] for k in ("hoehe", "links", "rechts")}, "hoehe", "links", "rechts")
    put("material", props["material"], "material")
    put("zielzeit", props["zielzeit"], "zielzeit")
    put("hintergrund", props["hintergrund"], "hintergrund")
    looks = (old or {}).get("aussehen", {})
    put("aussehen", {part: looks[part] if part in looks and was[part] == props[part] else list(props[part])
                     for part in ROAD_PARTS}, *ROAD_PARTS)
    return out


def keep_road(j, new_punkte, known=None):
    """True when the curve still says what is in track.json j, whose points then stay number for number. known: the
    curve's mm_road_points: curve_marks and "kurve", what it gave untouched, which differs from the file where _joined
    leaves points out."""
    punkte = j["strasse"]["punkte"]
    return new_punkte == punkte or bool(known) and new_punkte == known["kurve"] and punkte == known["punkte"]


def error_place(messages, punkte):
    """Where the first message of road.read that names a point is (Blender coordinates), or None."""
    for m in messages:
        got = re.search(r"\bPunkt (\d+) bei \(", m)
        if got and 1 <= int(got[1]) <= len(punkte):
            p = punkte[int(got[1]) - 1]
            return to_blender((p["x"], p["y"], p["z"]))
    return None


ROAD_PREVIEW = "mm_strasse_vorschau"


def road_preview(road, strasse):
    """MeshData of road and walls (mmtrack.road.Road) with their styles as materials; never exported."""
    m, looks = MeshData(ROAD_PREVIEW), road_props(strasse)
    looks.update({k: v for k, v in strasse.get("aussehen", {}).items() if k in ROAD_PARTS})

    def add(corners, uv, part, i):
        m.faces.append(list(range(len(m.verts), len(m.verts) + len(corners))))
        m.verts += [to_blender(p) for p in corners]
        m.uv.append(uv)
        m.material.append(decor_material(looks[part][i % len(looks[part])]))
    n = len(road.points)
    for i, ring in road.floors():
        k = (i + 1) % n
        uv = {road.left[i]: (0.0, 0.0), road.left[k]: (0.0, 1.0), road.right[k]: (1.0, 1.0), road.right[i]: (1.0, 0.0)}
        ring = ring[::-1]                                       # in the game floors face down in x/y
        add(ring, [uv[p] for p in ring], "boden", i)
    square = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for i, _, ring, low, high in road.walls():
        add([(x, y, high) for x, y in ring], square, "wand", i)
        for a, b in zip(ring, ring[1:] + ring[:1]):
            add([(*a, low), (*b, low), (*b, high), (*a, high)], square, "wand", i)
    return m


def automatic(line, start, items):
    """What the build gives a new track by itself, as the scene reads it back: kept on the road (mm_auto) to tell what
    the user changed. line, start: as in track.json; items: "teile", None = switched off."""
    loc, rot = start_pose({"start": start})
    return {"line": [[e["x"], e["y"], e["z"]] for e in line], "start": start_from_pose(loc, rot, []),
            "items": None if items is None else [[t["x"], t["y"], t["z"], t["art"]] for t in items]}


def drop_automatic(new, placed, points, start):
    """Takes "racing_line" and "start" out of the new track.json where the scene still has them as placed (automatic);
    returns the names of the others. points: of the curve; start: (location, rotation) of the arrow; None = the object
    is gone, which makes it automatic again."""
    manual = []
    if points is None or [from_blender(p, "", []) for p in points] == placed["line"]:
        new.pop("racing_line", None)
    else:
        manual.append("racing_line")
    if start is None or start_from_pose(start[0], start[1], []) == placed["start"]:
        new.pop("start", None)
    else:
        manual.append("start")
    return manual


def item_marks(items):
    """[(location, kind)] of "teile"."""
    return [(to_blender((t["x"], t["y"], t["z"])), t["art"]) for t in items]


def items_from_marks(marks, on, placed, errors):
    """"teile" from [(object name, location, kind)]; None = automatic, the field stays out. on: the switch."""
    if not on:
        return []
    out = []
    for name, loc, art in sorted(marks):
        art = _whole(art)
        if isinstance(art, bool) or not isinstance(art, int) or art < 0:
            errors.append("%s: mm_teil (Art des Sammelteils) muss eine ganze Zahl ab 0 sein (%r)." % (name, art))
        out.append(dict(zip(("x", "y", "z", "art"), from_blender(loc, name, errors) + [art])))
    if placed["items"] is None:                                 # just switched on
        return out or None
    return None if [list(t.values()) for t in out] == placed["items"] else out


def off_road(road, new, manual):
    """Warnings about the racing line and the start, as far as the user made them (manual: drop_automatic), that do
    not lie on the road any more, and about items placed by hand. Own floors carry them as well: a way over a bridge."""
    def lies(e):
        x, y, z = e["x"], e["y"], e["z"]
        spot = {"polygon": [[x - 1, y - 1], [x + 1, y - 1], [x + 1, y + 1], [x - 1, y + 1]]}
        on = road.height(x, y)
        return on is not None and abs(on - z) <= STAND_REACH or any(
            high - STAND_REACH <= z <= low + STAND_REACH for _, low, high in _reached(spot, new.get("befahrbar")))
    out = []
    if "racing_line" in manual:
        off = [e for e in new["racing_line"] if not lies(e)]
        if off:
            out.append("Die Fahrlinie liegt mit %s neben der Straße, zuerst bei (%d, %d). %s" % (
                "1 Punkt" if len(off) == 1 else "%d Punkten" % len(off), off[0]["x"], off[0]["y"], OFF_ROAD))
    if "start" in manual and not lies(new["start"]):
        out.append("Der Start liegt bei (%d, %d) neben der Straße. %s" % (new["start"]["x"], new["start"]["y"], OFF_ROAD))
    off = [e for e in new.get("strasse", {}).get("teile", []) if road.height(e["x"], e["y"]) is None and not lies(e)]
    if off:
        out.append("%s neben der Straße, zuerst bei (%d, %d). Verschieben, oder „Sammelteile“ aus- und wieder "
                   "einschalten, dann werden sie neu verteilt." % (
                       "1 Sammelteil liegt" if len(off) == 1 else "%d Sammelteile liegen" % len(off),
                       off[0]["x"], off[0]["y"]))
    return out
