"""A circuit of the game as triangles and pictures, for the page of the editor to draw.

It comes from the disc of the user every time a folder is opened, with the faces that Blender moved, and goes to the page
once; nothing of it is written anywhere."""
import base64
import itertools
import struct

from . import curve, portrait, trackdir, visual, vram

HIGH, BESIDE = 700, 1500    # a face that hangs so far above the racing line, that is so near, hides it from above
CORNER = struct.Struct("<8f")


def _polys(track, j):
    """[gt.Poly] as the build will have them; as they were where it refuses those of the folder."""
    geo, errors = track.geometry(0), []
    trackdir._apply_polys(geo, j, errors)
    return list((track.geometry(0) if errors else geo).polys())


def _pictures(track):
    """{style: (key, rect)} of the textures that lie in the file of the circuit."""
    v, out = vram.Vram.from_track(track), {}
    for style, rect in trackdir.texture_rects(track).items():
        key = int(style[:4], 16), int(style[5:], 16)
        if v.editable(key, rect):
            out[style] = key, rect
    return out


def _colours(p):
    """A colour for every corner. 1: as bright as the picture, or without one the brightest there is."""
    got = list(p.colors)
    if p.nc > len(got):                         # smooth without a picture: r, g, b of the last corner lie in the free
        got.append((p.raw[6], p.raw[7], p.raw[14]))             # halfwords of the first two
    got = got * p.nv if len(got) == 1 else got
    return [[c / (128 if p.textured else 255) for c in colour] for colour in got]


def _hangs(corners, line):
    """Whether a face hangs above the racing line and is in the way of who looks from above. Not where the line also comes
    by at its own height: then it may be a road."""
    low = max(v[2] for v in corners)            # z grows downwards
    x0, y0, x1, y1 = (f(v[k] for v in corners) for f in (min, max) for k in (0, 1))
    near = [z for x, y, z in line if max(x0 - x, x - x1, 0) ** 2 + max(y0 - y, y - y1, 0) ** 2 <= BESIDE ** 2]
    return bool(near) and low < min(near) - HIGH


def pieces(track, j, line=()):
    """[{"stil": name of the texture or "", "halb": it shines through, "misch": how (0 half, 1 added, 2 taken away, 3 a
    quarter added), "hoch": _hangs, "anzahl": corners, "zahlen"}]: triangles; per corner eight float32: the place on the
    page, the colour, u and v in the picture. line: [(x, y, z)] of the racing line, close together."""
    known, out = _pictures(track), {}
    lowest = max((p[2] for p in line), default=None)
    for p in _polys(track, j):
        if not p.nc:
            continue                            # only there to stand on or to run against
        corners, key = p.vertices, vram.texture_key(p)
        style = trackdir._key_name(key) if key else ""
        uvs = [(0, 0)] * p.nv
        if style in known:
            u0, v0, w, h = known[style][1]
            uvs = [((u - u0 + .5) / w, (v - v0 + .5) / h) for u, v in p.uv]
        else:
            style = ""
        hangs = lowest is not None and max(v[2] for v in corners) < lowest - HIGH and _hangs(corners, line)
        rows = [CORNER.pack(*curve.to_view(v), *colour, *uv) for v, colour, uv in zip(corners, _colours(p), uvs)]
        group = out.setdefault((style, visual._semi(p) and bool(style), hangs), bytearray())
        for n in ((0, 1, 2), (1, 3, 2))[:p.nv - 2]:
            for k in n:
                group += rows[k]
    return [{"stil": style, "halb": half, "misch": _mode(style) if half else 0, "hoch": high,
             "anzahl": len(data) // CORNER.size, "zahlen": base64.b64encode(data).decode()}
            for (style, half, high), data in sorted(out.items())]


def _mode(style):
    """How a texture mixes with what is behind it: bits 5 and 6 of its texture page."""
    return int(style[:4], 16) >> 5 & 3


def pixels(rows):
    """What the page gets of a picture: base64 of its pixels, four bytes each."""
    return base64.b64encode(b"".join(bytes(itertools.chain.from_iterable(row)) for row in rows)).decode()


def mean(rows):
    seen = [px for row in rows for px in row if px[3]]
    return "#%02x%02x%02x" % (tuple(sum(px[k] for px in seen) // len(seen) for k in range(3)) if seen else portrait.GREY)


def textures(track):
    """[{"stil", "b", "h", "punkte", "farbe", "tauschbar", "flaechen"}] of the textures in the file of the circuit. First
    those that can be exchanged, the largest area of the circuit first."""
    v, can, count = vram.Vram.from_track(track), list(trackdir.exchangeable(track)), {}
    for p in track.geometry(0).polys():
        key = vram.texture_key(p)
        if key:
            count[trackdir._key_name(key)] = count.get(trackdir._key_name(key), 0) + 1
    place = {style: i for i, style in enumerate(can)}
    out = []
    for style, (key, rect) in sorted(_pictures(track).items(), key=lambda e: (place.get(e[0], len(can)), e[0])):
        rows = v.read_texture(key, rect)
        out.append({"stil": style, "b": rect[2], "h": rect[3], "punkte": pixels(rows), "farbe": mean(rows),
                    "tauschbar": style in place, "flaechen": count[style]})
    return out
