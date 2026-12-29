"""A circuit of the game as triangles and pictures, for the page of the editor to draw.

It comes from the disc of the user every time a folder is opened, with the faces that Blender moved, and goes to the page
once; nothing of it is written anywhere."""
import base64
import itertools
import struct

from . import base, curve, images, portrait, room, trackdir, visual, vram

HIGH, BESIDE = 700, 1500    # a face that hangs so far above the racing line, that is so near, hides it from above
CORNER = struct.Struct("<8f")
ROOM = "raum:"              # begins the style of a picture on the floor or the walls of the room
GRID = struct.Struct("<3iI3iI4x")     # at 92 of a face of chunk 10: the step to the next node, how many; and the other way
NODE = struct.Struct("<4B2BH2BH")       # r g b, code; u v, clut; the last of its w and h, texture page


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


def _room(track):
    """[(corners, colours, (u, v, w, h), key, shines through)] of the cells of floor and walls of the room, chunk 10. A
    node of a grid has the colour of its corner and the picture of the cell that begins there; the last ones have none."""
    chunk = next((c for c in track.entries[0] if c.type == 10), None)
    return _cells(chunk.payload, chunk.count) if chunk else []


def _cells(payload, count):
    at, out = 0, []
    for _ in range(count):
        face = payload[at:]
        if len(face) < 92 + GRID.size:
            break
        size, (*right, n, dx, dy, dz, m) = struct.unpack_from("<I", face)[0], GRID.unpack_from(face, 92)
        first = 92 + GRID.size
        if size < first + n * m * NODE.size or size > len(face):
            break
        origin = struct.unpack_from("<3i", face, 44)
        nodes = [NODE.unpack_from(face, first + NODE.size * i) for i in range(n * m)]
        for j in range(m - 1):
            for i in range(n - 1):
                numbers = [(j + b) * n + i + a for a, b in ((0, 0), (1, 0), (0, 1), (1, 1))]
                *_, code, u, v, clut, w, h, page = nodes[numbers[0]]
                if code & 0x3C == 0x3C:
                    out.append(([tuple(o + (i + a) * r + (j + b) * d for o, r, d in zip(origin, right, (dx, dy, dz)))
                                 for a, b in ((0, 0), (1, 0), (0, 1), (1, 1))],
                                [[c / 128 for c in nodes[k][:3]] for k in numbers], (u, v, w + 1, h + 1), (page, clut), bool(code & 2)))
        at += size
    return out


def _room_style(key, rect):
    return ROOM + "%04x_%04x_" % key + bytes(rect[k] & 255 for k in range(4)).hex()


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
    v, there = vram.Vram.from_track(track), {}
    for corners, colours, rect, key, half in _room(track):
        style = _room_style(key, rect)
        if there.setdefault(style, v.editable(key, rect)):
            hangs = lowest is not None and max(c[2] for c in corners) < lowest - HIGH and _hangs(corners, line)
            out.setdefault((style, half, hangs), bytearray()).extend(_square(corners, colours, rect))
    return _pieces(out)


def _square(corners, colours, rect):
    """Two triangles with a whole picture of the size of rect on them."""
    uvs = [(x, y) for y in (.5 / rect[3], 1 - .5 / rect[3]) for x in (.5 / rect[2], 1 - .5 / rect[2])]
    rows = [CORNER.pack(*curve.to_view(c), *colour, *uv) for c, colour, uv in zip(corners, colours, uvs)]
    return b"".join(rows[k] for k in (0, 1, 2, 1, 3, 2))


def room_pieces(points, raum, sizes):
    """The room of a new track like pieces, one square for every picture on it. sizes: as for room.check, which finds
    nothing in it."""
    out, light = {}, room.light(points, raum) or (lambda x, y, z: 1)
    for g in room.grids(points, raum):
        across, down = room.pair(g.cell(0, 0)[3])   # a grid begins and ends with whole pictures
        for j in range(0, g.m, down):
            for i in range(0, g.n, across):
                style = g.cell(i, j)[0]
                corners = [tuple(o + a * r + b * d for o, r, d in zip(g.origin, g.right, g.down))
                           for a, b in ((i, j), (i + across, j), (i, j + down), (i + across, j + down))]
                w, h, _ = sizes[style[len(images.STYLE):]]
                out.setdefault((style, False, False), bytearray()).extend(_square(corners, [(light(*c),) * 3 for c in corners], (0, 0, w, h)))
    return _pieces(out)


def ground_pieces(track, points):
    """The ground that a new track has from its template, like pieces. track: the template."""
    v, out = vram.Vram.from_track(track), {}
    for corners, colours, rect, key, half in _cells(*(base.ground(track, points) or (b"", 0))):
        if v.editable(key, rect):
            out.setdefault((_room_style(key, rect), half, False), bytearray()).extend(_square(corners, colours, rect))
    return _pieces(out)


def ground_textures(track):
    """Those of textures that lie on the ground of the template."""
    seen = {p["stil"] for p in ground_pieces(track, [(0, 0, 0)])}
    return [t for t in textures(track) if t["stil"] in seen]


def _pieces(out):
    return [{"stil": style, "halb": half, "misch": _mode(style) if half else 0, "hoch": high,
             "anzahl": len(data) // CORNER.size, "zahlen": base64.b64encode(data).decode()}
            for (style, half, high), data in sorted(out.items())]


def _mode(style):
    """How a texture mixes with what is behind it: bits 5 and 6 of its texture page."""
    return int(style.removeprefix(ROOM)[:4], 16) >> 5 & 3


def pixels(rows):
    """What the page gets of a picture: base64 of its pixels, four bytes each."""
    return base64.b64encode(b"".join(bytes(itertools.chain.from_iterable(row)) for row in rows)).decode()


def mean(rows):
    seen = [px for row in rows for px in row if px[3]]
    return "#%02x%02x%02x" % (tuple(sum(px[k] for px in seen) // len(seen) for k in range(3)) if seen else portrait.GREY)


def textures(track):
    """[{"stil", "b", "h", "punkte", "farbe", "tauschbar", "flaechen"}] of the textures in the file of the circuit. First
    those that can be exchanged, the largest area of the circuit first; those of the room last."""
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
    cells = {}
    for _, _, rect, key, _ in _room(track):
        cells.setdefault((_room_style(key, rect), key, rect), []).append(1)
    for (style, key, rect), found in sorted(cells.items()):
        if v.editable(key, rect):
            rows = v.read_texture(key, rect)
            out.append({"stil": style, "b": rect[2], "h": rect[3], "punkte": pixels(rows), "farbe": mean(rows),
                        "tauschbar": False, "flaechen": len(found)})
    return out
