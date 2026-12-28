"""Visible faces for obstacles (NOTES.md, "Strecken-Editor Teil 5: Spike").

A wall style is an original vertical wall polygon of the track: kind 4 without texture, lit by
its normal at run time (`beleuchtet`, glass on RATMAZE1), or a textured quad (kind 12/28),
named like the textures in track.json. Faces copy the style's record (colours, GPU code,
texture page, palette) and change only vertices, normal and UVs. One tile has the world size
of the style polygon; walls are cut into tiles along the edge and upwards, the cap is a fan of
quads over the convex pieces of the footprint, cut on a 1024 grid and wound counter-clockwise
like the original floors (triangles as quads with a repeated corner).
The game draws both sides (spike), the normal only sets the light: walls point outwards, the
cap up (0, 0, -4096; game z grows downwards).

A colour style `farbe:RRGGBB` (part 6) copies an opaque gouraud quad of the track (kind 20, GPU
code 0x38) and paints it in one colour, walls darker by direction (NOTES.md, "Teil 6: Spike").
Kind 20 keeps three colour words after the normal; the fourth colour sits in the u16 after the
vertices: v0 = (r, g), v1 = (b, 0).
"""
import math
from dataclasses import dataclass
from fractions import Fraction

from . import blocks, gt, spatial, vram
from .sprache import T

LIT = "beleuchtet"
STYLE_KINDS = (4, 12, 28)
COLOR = "farbe:"
DEFAULT_COLOR = "farbe:a0a0a0"
COLOR_KIND = 20
ORDER = 0x16                         # byte of a polygon: bits 0-4 shift it in the order of painting, see base.LAYER
COLOR_OPAQUE = 0x38                  # GPU code of an opaque gouraud quad (0x3A: semi-transparent)
COLOR_TILE = (1024, 1024)


@dataclass
class Template:
    name: str
    kind: int
    raw: bytes
    size: tuple          # (length along the wall, height) in world units
    uv: dict             # {(along 0/1, up 0/1): (u, v)} or None


def _key_name(key):
    return "%04x_%04x" % key


def _vertical(p):
    """{(along, up): vertex index} for a vertical quad, along = 0 at the vertical edge of v0."""
    v = p.vertices
    zs = sorted({q[2] for q in v})
    if len(zs) != 2:
        return None
    bottom, top = zs[1], zs[0]                     # larger z is lower
    xy = sorted({q[:2] for q in v})
    if len(xy) != 2 or any(sum(1 for q in v if q[:2] == c) != 2 for c in xy):
        return None
    start = v[0][:2]
    return {(0 if q[:2] == start else 1, 0 if q[2] == bottom else 1): i for i, q in enumerate(v)}


def _semi(p):
    return bool(p.raw[8 * p.nv + 8 + 3] & 2) if p.textured else False


def _template(name, p, roles):
    v = p.vertices
    a, b = v[roles[(0, 0)]], v[roles[(1, 0)]]
    size = (round(spatial.far(a[:2], b[:2])), v[roles[(0, 0)]][2] - v[roles[(0, 1)]][2])
    uv = None if p.uv is None else {r: p.uv[i] for r, i in roles.items()}
    return Template(name, p.kind, bytes(p.raw), size, uv)


def _walls(geo):
    for pl in geo.lists():
        for kind, polys in pl.groups:
            if kind not in STYLE_KINDS:
                continue
            for p in polys:
                roles = _vertical(p)
                # a tile that runs out in a corner (_wall_tiles) lacks one that _template needs
                if roles and {(0, 0), (1, 0), (0, 1)} <= roles.keys() and not _semi(p):
                    yield (LIT if kind == 4 else _key_name(vram.texture_key(p))), p, roles


def wall_styles(geo):
    """{style name: Template}: per style the largest original wall polygon (first on a tie)."""
    best = {}
    for name, p, roles in _walls(geo):
        t = _template(name, p, roles)
        if t.size[0] > 0 and t.size[1] > 0 and (name not in best
                                                 or t.size[0] * t.size[1] > best[name].size[0] * best[name].size[1]):
            best[name] = t
    return dict(sorted(best.items()))


def nearest_wall_style(geo, ring):
    """Style of the original wall polygon closest to the footprint's centre (ties: smaller name)."""
    cx = sum(p[0] for p in ring) / len(ring)
    cy = sum(p[1] for p in ring) / len(ring)
    hits = []
    for name, p, _ in _walls(geo):
        v = p.vertices
        mx = sum(q[0] for q in v) / len(v)
        my = sum(q[1] for q in v) / len(v)
        hits.append(((mx - cx) ** 2 + (my - cy) ** 2, name))
    return min(hits)[1] if hits else None


def parse_color(style):
    """(r, g, b) of a colour style, None for any other style; ValueError for a bad colour."""
    if not style.lower().startswith(COLOR):
        return None
    h = style[len(COLOR):]
    if len(h) != 6 or any(c not in "0123456789abcdefABCDEF" for c in h):
        raise ValueError(T("Stil %r: Farbe als farbe:RRGGBB angeben (6 Hex-Ziffern).") % style)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def color_template(geo):
    """Template for colour styles: the first opaque vertical kind-20 quad, else the first opaque
    kind-20 quad; None without one."""
    first = None
    for pl in geo.lists():
        for kind, polys in pl.groups:
            if kind != COLOR_KIND:
                continue
            for p in polys:
                if p.raw[43] != COLOR_OPAQUE:
                    continue
                if _vertical(p):
                    return Template(COLOR, kind, bytes(p.raw), COLOR_TILE, None)
                if first is None:
                    first = p
    return None if first is None else Template(COLOR, COLOR_KIND, bytes(first.raw), COLOR_TILE, None)


def shade(normal):
    """Light factor out of 256: cap 256, walls 140..230 by direction (whole numbers only)."""
    nx, ny, nz = normal
    if nz:
        return 256
    light = (3 * nx + 4 * ny) // 5
    return 140 + (90 * (light + 4096)) // 8192


def _paint(p, rgb):
    k = shade(p.normal)
    c = bytes(v * k // 256 for v in rgb)
    for o in (40, 44, 48):
        p.raw[o:o + 3] = c
    p.raw[6:8] = c[0:2]
    p.raw[14:16] = bytes((c[2], 0))
    return p


def _uv_at(t, s, h):
    """UV at fraction s along and h up the style polygon (bilinear over its four corners)."""
    def lerp(a, b, f):
        return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
    lo = lerp(t.uv[(0, 0)], t.uv[(1, 0)], s)
    hi = lerp(t.uv[(0, 1)], t.uv[(1, 1)], s)
    u, v = lerp(lo, hi, h)
    return int(round(u)), int(round(v))


def _face(t, verts, normal, uvs=None):
    p = gt.Poly(t.kind, t.raw)
    p.vertices = verts
    p.normal = normal
    if uvs is not None:
        p.uv = uvs
    return p


def _wall_tiles(t, a, b, floor_z, height, under):
    """The wall over the edge a-b in tiles of the style. On a slanting floor (under) every tile is as high at
    each of its ends as the wall is there: the rows follow the floor and the level top cuts them."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = spatial.far(a[:2], b[:2])
    normal = (round(dy / length * 4096), round(-dx / length * 4096), 0)    # outward for area > 0
    out = []
    nu = max(1, math.ceil(length / t.size[0]))
    for i in range(nu):
        s0, s1 = i * t.size[0], min(length, (i + 1) * t.size[0])
        p0 = (round(a[0] + dx * s0 / length), round(a[1] + dy * s0 / length))
        p1 = (round(a[0] + dx * s1 / length), round(a[1] + dy * s1 / length))
        if p0 == p1:
            continue
        f0, f1 = 0.0, (s1 - s0) / t.size[0]
        g0, g1 = (floor_z, floor_z) if under is None else (under(*p0), under(*p1))      # the floor, and up to the top
        full0, full1 = height + g0 - floor_z, height + g1 - floor_z
        for j in range(max(1, math.ceil(max(full0, full1) / t.size[1]))):
            (lo0, hi0), (lo1, hi1) = ((min(full, j * t.size[1]), min(full, (j + 1) * t.size[1]))
                                      for full in (full0, full1))
            if lo0 == hi0 and lo1 == hi1:
                continue
            # stored like the originals: v0 bottom start, v1 top start, v2 bottom end, v3 top end;
            # start = b, end = a: seen from outside the wall runs left to right
            verts = [(p1[0], p1[1], g1 - lo1), (p1[0], p1[1], g1 - hi1),
                     (p0[0], p0[1], g0 - lo0), (p0[0], p0[1], g0 - hi0)]
            uvs = None
            if t.uv is not None:
                v0, v1 = (hi0 - lo0) / t.size[1], (hi1 - lo1) / t.size[1]
                uvs = [_uv_at(t, 0, 0), _uv_at(t, 0, v1), _uv_at(t, f1 - f0, 0), _uv_at(t, f1 - f0, v0)]
                if uvs[0][0] == uvs[2][0] and uvs[0][1] == uvs[2][1]:      # keep at least one texel
                    du = 1 if t.uv[(1, 0)][0] >= t.uv[(0, 0)][0] else -1
                    uvs[2] = (uvs[2][0] + du, uvs[2][1])
                    uvs[3] = (uvs[3][0] + du, uvs[3][1])
            out.append(_face(t, verts, normal, uvs))
    return out


CAP_TILE = 1024                      # cap pieces are cut on this grid (GPU drops huge polygons)


def _cut(a, b, axis, v):
    """Point where edge a-b crosses axis = v, rounded the same way from either direction."""
    p, q = (a, b) if a < b else (b, a)
    o = 1 - axis
    t = Fraction(v - p[axis], q[axis] - p[axis])
    r = [0, 0]
    r[axis] = v
    r[o] = p[o] + round((q[o] - p[o]) * t)
    return tuple(r)


def _clip(poly, axis, v, keep_low):
    out = []
    for i in range(len(poly)):
        a, b = poly[i - 1], poly[i]
        ina = a[axis] <= v if keep_low else a[axis] >= v
        inb = b[axis] <= v if keep_low else b[axis] >= v
        if inb:
            if not ina:
                out.append(_cut(a, b, axis, v))
            out.append(b)
        elif ina:
            out.append(_cut(a, b, axis, v))
    clean = []
    for p in out:
        if not clean or clean[-1] != p:
            clean.append(p)
    if len(clean) > 1 and clean[0] == clean[-1]:
        clean.pop()
    return clean


def _cap_tiles(pts):
    """Convex pieces of the footprint cut on a CAP_TILE grid from its lower corner, each turning
    counter-clockwise in x/y like every original floor (the game culls the other way round)."""
    x0 = min(p[0] for p in pts)
    y0 = min(p[1] for p in pts)
    x1 = max(p[0] for p in pts)
    y1 = max(p[1] for p in pts)
    out = []
    for piece in blocks.decompose(pts):
        piece = [tuple(p) for p in piece]
        for gx in range(x0, x1, CAP_TILE):
            col = _clip(_clip(piece, 0, gx, False), 0, gx + CAP_TILE, True)
            if len(col) < 3:
                continue
            for gy in range(y0, y1, CAP_TILE):
                cell = _clip(_clip(col, 1, gy, False), 1, gy + CAP_TILE, True)
                a = blocks._area2(cell) if len(cell) >= 3 else 0
                if a:
                    out.append(cell if a > 0 else cell[::-1])      # wound like the original floors
    return out


def pieces(p, along, up):
    """A face with four corners cut into pieces of at most this size, from corner 0 to 2 and from 0 to 1."""
    v, uv = p.vertices, p.uv if p.uv else None
    n, m = (max(1, math.ceil(max(math.sqrt(sum((s - t) ** 2 for s, t in zip(v[a], v[b]))) for a, b in edges) / most))
            for edges, most in ((((0, 2), (1, 3)), along), (((0, 1), (2, 3)), up)))

    def at(c, i, j):
        """Of the four corners (stored bottom, top, bottom, top) the value i of n along and j of m up."""
        return tuple(round(Fraction((a * (n - i) + e * i) * (m - j) + (b * (n - i) + f * i) * j, n * m))
                     for a, b, e, f in zip(*c))
    return [_face(p, [at(v, i + x, j + y) for x, y in CORNERS], p.normal,
                  uv and [at(uv, i + x, j + y) for x, y in CORNERS]) for i in range(n) for j in range(m)]


CORNERS = (0, 0), (0, 1), (1, 0), (1, 1)


def _with_corners(piece, points):
    """The ring with those of the points that lie on its edges: faces that meet without common corners show slits."""
    out = []
    for a, b in zip(piece, piece[1:] + piece[:1]):
        far = spatial.far(a, b)
        on = [p for p in points if p not in (a, b) and abs(blocks._cross(a, b, p)) <= far
              and 0 < (p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1]) < far * far]
        out += [a, *sorted(on, key=lambda p: (p[0] - a[0]) ** 2 + (p[1] - a[1]) ** 2)]
    return out


def faces(ring, floor_z, height, tmpl, rgb=None, under=None, fine=None):
    """gt.Poly faces of an obstacle: walls from floor_z up to floor_z - height in tiles of the
    style, then the cap. ring: footprint corners (x, y), any turning direction. rgb: colour of a
    colour style (tmpl from color_template), walls shaded by direction. under(x, y): z of a slanting
    floor, where the walls begin instead of at floor_z, its highest point; the cap stays level. fine: largest pieces of
    the sides that the camera of a race sees, which always looks towards +x and -y; else the tiles of the style."""
    pts = blocks.clean(ring)
    if blocks._area2(pts) < 0:
        pts = pts[::-1]
    out = []
    for k in range(len(pts)):
        side = _wall_tiles(tmpl, pts[k], pts[(k + 1) % len(pts)], floor_z, height, under)
        if fine and side and side[0].normal[0] < side[0].normal[1]:
            side = [q for p in side for q in pieces(p, *fine)]
        out += side
    top = floor_z - height
    ends = sorted({v[:2] for p in out for v in p.vertices if v[2] == top}) if fine else []
    for piece in _cap_tiles(pts):
        if fine:
            piece = _with_corners(piece, ends)
        n = len(piece)
        i = 1
        while i < n - 1:
            take = [0, i, i + 1, i + 2] if i + 2 <= n - 1 else [0, i, i + 1, i + 1]
            q = [piece[t] for t in take]
            verts = [(q[0][0], q[0][1], top), (q[1][0], q[1][1], top),
                     (q[3][0], q[3][1], top), (q[2][0], q[2][1], top)]            # stored 0-1-3-2
            uvs = None
            if tmpl.uv is not None:
                c = [tmpl.uv[(0, 0)], tmpl.uv[(1, 0)], tmpl.uv[(1, 1)], tmpl.uv[(0, 1)]]
                uvs = [c[0], c[1], c[3], c[2]]
            out.append(_face(tmpl, verts, (0, 0, -4096), uvs))
            i = take[2] if take[3] == take[2] else take[3]
    if rgb is not None:
        out = [_paint(p, rgb) for p in out]
    return out
