"""Free-form visible decor (part 9; NOTES.md, "Teil 9: Spike Deko").

track.json "decor": [{"name", "faces": [{"v": [[x, y, z]] * 3|4, "style"?, "uv"?}]}]. Every face
becomes a polygon copied from a template of the track and is hung into the grid cell of its
centre (insert.add_to_cell). Decor is only drawn; it has no collision.

- The game drops the back side of free faces: every face is written twice, once per winding,
  each with the normal of the side it shows (spike).
- Edges are at most MAX_EDGE: longer faces are drawn, but cover the drivers once they pass their
  far half (the game sorts by mean depth); 1024 tiles do not (spike).
- Styles: any texture of the track ("tttt_cccc", template = an original polygon with that
  texture, quad before triangle), "farbe:RRGGBB" (kind 20) or "beleuchtet" (kind 4); without a
  style the same automatic choice as for obstacles.
- uv: absolute texels of the texture page, inside the texture's rect from track.json
  (whole page without one); without uv the rect is laid once over the face.
"""
import math

from . import blockcut, gt, images as imgs, insert, spatial, visual, vram
from .gt import FormatError
from .sprache import T, listed

MAX_EDGE = 1024
DOUBLE_SIDED = True
WHOLE_PAGE = (0, 0, 256, 256)


def _key_name(key):
    return "%04x_%04x" % key


def shade(normal):
    """Light out of 256: facing up 256, vertical as visual.shade (140..230 by direction),
    in between mixed by the tilt; undersides like vertical faces. Whole numbers only."""
    nx, ny, nz = normal
    if nz == 0:
        return visual.shade(normal)
    h = math.isqrt(nx * nx + ny * ny)
    side = visual.shade((nx * 4096 // h, ny * 4096 // h, 0) if h else (0, 0, 0))
    if nz > 0:
        return side
    return side + (256 - side) * min(-nz, 4096) // 4096


def _cross(ring):
    """Newell's normal (not normalised) of a ring."""
    x = y = z = 0
    for i in range(len(ring)):
        a, b = ring[i], ring[(i + 1) % len(ring)]
        x += (a[1] - b[1]) * (a[2] + b[2])
        y += (a[2] - b[2]) * (a[0] + b[0])
        z += (a[0] - b[0]) * (a[1] + b[1])
    return x, y, z


def normal(ring):
    """Normal (length 4096) of the side the ring's winding shows: -(v1 - v0) x (v2 - v0); a ring
    counter-clockwise in x/y shows its top, (0, 0, -4096) (game z grows downwards)."""
    x, y, z = _cross(ring)
    n = math.sqrt(x * x + y * y + z * z)
    if n == 0:
        return None
    return tuple(int(round(-c * 4096 / n)) for c in (x, y, z))


def texture_templates(geo):
    """{texture name: original polygon with it}, a quad before a triangle, first in list order."""
    out = {}
    for pl in geo.lists():
        for _, polys in pl.groups:
            for p in polys:
                key = vram.texture_key(p)
                if key is None:
                    continue
                name = _key_name(key)
                if name not in out or (out[name].nv == 3 and p.nv == 4):
                    out[name] = p
    return out


def nearest_section(payload, point, among=None):
    """Section with a grid (one of the numbers among, if given) that is nearest to a point outside all of them: first in
    x/y, then in height. The game draws what hangs in a cell at its rim (driven, part 23)."""
    best = None
    for i, s in enumerate(spatial.sections(payload)):
        if not s.cells or among is not None and i not in among:
            continue
        loc = s.to_local(point)
        out = [max(0, -loc[k], loc[k] - (s.dims[k] * spatial.CELL - 1)) for k in range(3)]
        rate = out[0] * out[0] + out[1] * out[1], out[2]
        if best is None or rate < best[0]:
            best = rate, i
    return None if best is None else best[1]


def section_of(payload, point, among=None):
    """Section (one of the numbers among, if given) with a grid whose cells contain the point in x/y; of
    several, the first that also contains its height, else the nearest in height (the grid ends at wall
    height: decor above it hangs in the top cell of its column, cell_of clamps). None outside every grid."""
    best = None
    for i, s in enumerate(spatial.sections(payload)):
        if not s.cells or among is not None and i not in among:
            continue
        loc = s.to_local(point)
        if not all(0 <= loc[k] < s.dims[k] * spatial.CELL for k in range(2)):
            continue
        dz = max(0, -loc[2], loc[2] - (s.dims[2] * spatial.CELL - 1))
        if best is None or dz < best[0]:
            best = (dz, i)
    return None if best is None else best[1]


def _paint(p, rgb):
    k = shade(p.normal)
    c = bytes(v * k // 256 for v in rgb)
    for o in (40, 44, 48):
        p.raw[o:o + 3] = c
    p.raw[6:8] = c[0:2]
    p.raw[14:16] = bytes((c[2], 0))
    return p


def _rect_uv(rect, n):
    u0, v0, w, h = rect
    return [(u0, v0), (u0 + w - 1, v0), (u0 + w - 1, v0 + h - 1), (u0, v0 + h - 1)][:n]


def faces(face, tmpl, rgb, rect, both=DOUBLE_SIDED):
    """gt.Poly records for one face (both windings, or only the side that shows). tmpl: a gt.Poly or a
    visual.Template; rgb paints a colour template; rect: the texture rect for default UVs."""
    ring = [tuple(v) for v in face["v"]]
    proto = gt.Poly(tmpl.kind, bytes(tmpl.raw))
    textured = proto.uv is not None
    uvs = None
    if textured:
        uvs = [tuple(u) for u in face["uv"]] if face.get("uv") is not None else _rect_uv(rect or WHOLE_PAGE, len(ring))
    windings = [(ring, uvs)]
    if both:
        back = [ring[0]] + ring[:0:-1]
        windings.append((back, None if uvs is None else [uvs[0]] + uvs[:0:-1]))
    out = []
    for r, uv in windings:
        n = normal(r)
        if proto.nv == 4:
            r4 = r if len(r) == 4 else r + [r[2]]
            u4 = None if uv is None else (uv if len(uv) == 4 else uv + [uv[2]])
            pieces = [([r4[0], r4[1], r4[3], r4[2]], None if u4 is None else [u4[0], u4[1], u4[3], u4[2]])]
        else:
            idx = [(0, 1, 2)] if len(r) == 3 else [(0, 1, 2), (0, 2, 3)]
            pieces = [([r[i] for i in t], None if uv is None else [uv[i] for i in t]) for t in idx]
        for verts, puv in pieces:
            p = gt.Poly(tmpl.kind, bytes(tmpl.raw))
            p.vertices = verts
            p.normal = n
            if puv is not None:
                p.uv = puv
            if rgb is not None:
                _paint(p, rgb)
            out.append(p)
    return out


def _int3(v):
    return (isinstance(v, list) and len(v) == 3 and
            all(not isinstance(c, bool) and isinstance(c, int) and -32768 <= c <= 32767 for c in v))


def _check_face(where, f, errors):
    if not isinstance(f, dict) or not isinstance(f.get("v"), list) or len(f["v"]) not in (3, 4) \
            or not all(_int3(v) for v in f["v"]):
        errors.append(T("%s: v muss 3 oder 4 Ecken [x, y, z] mit ganzen Zahlen haben.") % where)
        return False
    if f.get("style") is not None and not isinstance(f["style"], str):
        errors.append(T("%s: style muss ein Name sein (%r).") % (where, f["style"]))
        return False
    uv = f.get("uv")
    if uv is not None and (not isinstance(uv, list) or len(uv) != len(f["v"]) or not all(
            isinstance(u, list) and len(u) == 2 and all(not isinstance(c, bool) and isinstance(c, int) for c in u)
            for u in uv)):
        errors.append(T("%s: uv muss je Ecke ein Paar ganzer Zahlen [u, v] haben.") % where)
        return False
    ring = f["v"]
    for i in range(len(ring)):
        a, b = ring[i], ring[(i + 1) % len(ring)]
        d = spatial.far(a, b)
        if d > MAX_EDGE:
            errors.append(T("%s: Kante %d Einheiten lang (Grenze %d); die Fläche in Blender unterteilen.")
                          % (where, round(d), MAX_EDGE))
            return False
    if normal(ring) is None:
        errors.append(T("%s: Die Fläche hat keine Ausdehnung (Ecken auf einer Linie).") % where)
        return False
    return True


def apply(payload, decor, textures, errors, images=None, drawn=(), cut=None, into=None, count=None,
          anywhere=False):
    """payload with every decor face hung in; problems go to errors ("Deko <name>, Fläche <i>:")
    and leave the payload unchanged. images: {name: images.Slot} for the styles bild:<name>.
    drawn: [(where, entry)] drawn after the decor in the same way, where = their name in messages
    (the visible drivable floors, drive.drawn); cut(corners) = the corner numbers of the pieces to draw
    of such a face (drive.cut: the picture then lies on the floor whatever the template's kind).
    into: {(k, i): section} for face i of entry k of drawn, both from 0, that go into a certain section
    (drive.drawn_into); all others go into one of the first count sections (section_of), or where there is none
    into one of those named for other faces of the same entry. anywhere: decor outside every grid goes to the nearest
    one, as on a new track, whose grids are only as large as its road."""
    if decor is None or decor == []:
        if not drawn:
            return payload
        decor = []
    if not isinstance(decor, list):
        errors.append(T("decor muss eine Liste sein."))
        return payload
    if not isinstance(textures, dict):
        textures = {}
    geo = gt.Geometry(payload)                     # templates from the track before any decor
    tex = texture_templates(geo)
    styles = visual.wall_styles(geo)
    colour = visual.color_template(geo)
    image_tmpl = imgs.poly_template(geo)
    images = images or {}
    secs = spatial.sections(payload)
    groups = {}
    first = len(errors)
    entries = [(T("Deko %s") % (d["name"] if isinstance(d, dict) and isinstance(d.get("name"), str) else n), d)
               for n, d in enumerate(decor, 1)]
    for k, (name, d) in enumerate(entries + list(drawn)):
        if not isinstance(d, dict) or not isinstance(d.get("faces"), list):
            errors.append(T("%s: Feld faces (Liste von Flächen) fehlt.") % name)
            continue
        for i, f in enumerate(d["faces"], 1):
            where = T("%s, Fläche %d") % (name, i)
            if not _check_face(where, f, errors):
                continue
            ring = [tuple(v) for v in f["v"]]
            key = f.get("style")
            if key is None:
                key = (visual.nearest_wall_style(geo, [v[:2] for v in ring]) if styles
                       else visual.DEFAULT_COLOR if colour else None)
            if key is None:
                errors.append(T("%s: Die Strecke hat keine Vorlage für sichtbare Flächen; style angeben.") % where)
                continue
            try:
                rgb = visual.parse_color(key)
            except ValueError as e:
                errors.append(T("%s: %s") % (where, e))
                continue
            rect = None
            slot = None
            if key.startswith(imgs.STYLE):
                slot = images.get(key[len(imgs.STYLE):])
                if slot is None:
                    errors.append(T("%s: Bild %s gibt es nicht (vorhanden: %s).")
                                  % (where, key[len(imgs.STYLE):], ", ".join(sorted(images)) or T("keine")))
                    continue
                if image_tmpl is None:
                    errors.append(T("%s: Die Strecke hat keine deckende texturierte Vorlage für Bilder.") % where)
                    continue
                uv = f.get("uv")
                if uv is not None:
                    if not all(0 <= u < slot.w and 0 <= v < slot.h for u, v in uv):
                        errors.append(T("%s: UV liegt außerhalb des Bildes %s (0..%d, 0..%d); die Fläche in "
                                        "Blender unterteilen statt das Bild zu kacheln.")
                                      % (where, slot.name, slot.w - 1, slot.h - 1))
                        continue
                    f = dict(f, uv=[[u + slot.u0, v + slot.v0] for u, v in uv])
                tmpl = imgs.retarget(image_tmpl, slot)
                rect = (slot.u0, slot.v0, slot.w, slot.h)
            elif rgb is not None:
                tmpl = colour
            elif key == visual.LIT:
                tmpl = styles.get(visual.LIT)
            elif key in tex:
                tmpl = tex[key]
                t = textures.get(key)
                rect = tuple(t["rect"]) if isinstance(t, dict) and "rect" in t else WHOLE_PAGE
            else:
                tmpl = None
            if tmpl is None:
                have = sorted(tex) + [visual.LIT] * (visual.LIT in styles) + ["farbe:RRGGBB"] * bool(colour)
                errors.append(T("%s: Stil %s gibt es auf dieser Strecke nicht (vorhanden: %s).")
                              % (where, key, ", ".join(have)))
                continue
            if rect is not None and f.get("uv") is not None and not key.startswith(imgs.STYLE):
                u0, v0, w, h = rect
                if not all(u0 <= u <= u0 + w - 1 and v0 <= v <= v0 + h - 1 for u, v in f["uv"]):
                    errors.append(T("%s: UV liegt außerhalb der Textur %s (%d..%d, %d..%d); die Fläche in "
                                    "Blender unterteilen statt die Textur zu kacheln.")
                                  % (where, key, u0, u0 + w - 1, v0, v0 + h - 1))
                    continue
            centre = tuple(sum(v[k] for v in ring) / len(ring) for k in range(3))
            sec = (into or {}).get((k - len(entries), i - 1))
            if sec is None:
                sec = section_of(payload, centre, None if count is None else range(count))
            if sec is None:
                beside = sorted({s for (n, _), s in (into or {}).items() if n == k - len(entries)})
                sec = section_of(payload, centre, beside) if beside else None
                sec = beside[0] if sec is None and beside else sec
            if sec is None and anywhere:
                sec = nearest_section(payload, centre, None if count is None else range(count))
            if sec is None:
                errors.append(T("%s: liegt in keiner Sektion mit Raster (außerhalb der Strecke).") % where)
                continue
            if cut is None or k < len(entries):
                polys = faces(f, tmpl, rgb, rect)
            else:
                # default UVs lie once over the whole face; a piece on one line shows nothing
                uv = f["uv"] if f.get("uv") is not None else _rect_uv(rect or WHOLE_PAGE, len(ring))
                pieces = [{"v": [ring[c] for c in part], "uv": [uv[c] for c in part]} for part in cut(ring)]
                polys = [p for g in pieces if normal(g["v"]) for p in faces(g, tmpl, rgb, rect)]
            for p in (blockcut.split(polys, slot) if slot is not None else polys):
                c = tuple(sum(v[k] for v in p.vertices) / len(p.vertices) for k in range(3))
                groups.setdefault((sec, secs[sec].cell_of(c)), []).append(p)
    if len(errors) > first:
        return payload
    out = payload
    try:
        for (sec, _), polys in sorted(groups.items(), key=lambda kv: kv[0]):
            out, _ = insert.add_to_cell(out, sec, polys)
    except FormatError as e:
        errors.append(T("%s: %s") % (listed([T("Deko")] * bool(decor) + [T("Befahrbar")] * bool(drawn), "/"), e))
        return payload
    return out
