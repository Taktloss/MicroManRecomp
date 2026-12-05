#!/usr/bin/env python3
"""3D models inside the MUNG data blocks: characters (DATA/*.GC) and circuits (TRACK/*.GT).

  chunks  list the chunks of an unpacked data block (type, count, length)
  parts   list a character's parts and their primitives
  anims   list a character's animation tracks (frames per track)
  export  one character as OBJ + MTL + one PNG texture per (tpage, clut) + preview PNG,
          in any pose (--track T --frame F; default: track 0 frame 0, the rest pose)
  strip   a PNG strip of an animation's frames
  track   one circuit: visible OBJ (textures + vertex colours), collision OBJ (one group per
          material), racing line (OBJ polyline + JSON), overhead previews

Input is an entry's data block as written by `mung.py unpack` (NN_data.bin), next to its
mung.json and NN_vram.bin (the textures).

Chunk 2 (model), offsets relative to the chunk payload (chunk start + 12):
  u32 part_table, u32 anim_index, u32 anim_tracks, u16 parts, u16 parts_low ...
  part_table: {u32 offset, u16 0, u16 part_id} per part, two detail levels of 12 parts
              (high then low), sometimes extra parts after them.
  part:  lists of {u16 kind, u16 count, count records}, ended by FFFF FFFF.
         record = 3 x {s16 x, y, z, u16 pad} (the first pad holds uv2), normals
         (3 x 8 bytes when shaded smooth, else 1), colours+GPU code (3 x 4 or 1 x 4),
         then {u8 u0, v0, u16 clut} {u8 u1, v1, u16 tpage}.
         kinds seen: 22 = 68 bytes (code 0x34), 18 and 2 = 44 bytes (0x24 / 0x26),
         6 = 52 bytes (0x34, one normal).
  anim_index: {u16 first_track, s8 tracks, u8 flags} per animation (0,0 = none); flags
         bit 0: not restarted when asked again (the game's AnimPlay, 0x80024B78).
  anim_tracks: {u32 offset, u32 0xCDCDCDCD, u16 flags, u8 frames, u8 key format} per track;
         at offset: frames x 12 joints of 6 bytes stored joint by joint (joint 0 for every
         frame, then joint 1...): {u8 rx, ry, rz, s8 x, y, z} (the game's AnimApply,
         0x800247E0). Positions are absolute in model space (y up), angles are 256 per turn.
         Track 0 is the rest pose. Part i of the high-detail set belongs to joint i. Rotation:
         about Y, then X, then Z, by the negated angles (0x80048FAC, see rotate()).

Chunk 0 (circuit geometry, .GT), payload = chunk start + 12: two PS1 MATRIX (rotation 3x3
s16 + s32 translation), the bounding box, then a spatial index and lists of world
polygons {u16 kind, u16 count, records} ended by FFFF FFFF. Coordinates are absolute, z up.
  kind bits: 4 = quad, 8 = textured, 16 = one colour per vertex.
  record = vertices {s16 x, y, z, u16 pad} (pads hold uv2/uv3 or the last colour),
         normal {s16 x, y, z, u16 flags}, colours+GPU code, then for textured kinds
         {u8 u0, v0, u16 clut} {u8 u1, v1, u16 tpage}. Sizes: 8 = 44, 24 = 52, 12 = 52,
         28 = 64, 16 = 40, 20 = 52 bytes. The lists are found by walking the chunk (the
         spatial index that points at them is not decoded); 77-89% of each chunk is
         polygons, the rest is that index.
  kinds 0 (32 bytes) and 4 (40 bytes) carry only vertices and a unit normal, and are drawn
         as flat F3/F4 packets (PolysTransform): the colour is r = v0 pad low byte, g = v0 pad
         high byte, b = v1 pad low byte, GPU code = v1 pad high byte (0x20/0x22 triangle,
         0x28/0x2A quad). They are scenery: a tiled ground plane under the circuit and
         object outlines/props. track_polygons exports them as flat colour.
  surface flags (the u16 after every normal): bits 14-15 (0 or 3) and bits 6-11 (0-63)
         change with the surface (rim, walls, tiles, decals, floor plane). Their meaning
         (grip, sound, wall...) is not confirmed yet; the collision OBJ groups by them.
Chunk 9: racing line, one lap checkpoint per 20 bytes {s16 x, y, z, u16, u16 index, s16,
         u32 distance, u16, u16}; the first node's distance is the lap length.

Standard library only. Exit codes: 0 ok, 2 bad input.
"""
import argparse
import json
import math
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mung import data_chunks  # noqa: E402

KINDS = {22: (0x44, 3, 3), 18: (0x2C, 1, 1), 2: (0x2C, 1, 1), 6: (0x34, 1, 3)}  # size, normals, colours


class InputError(Exception):
    pass


def model_chunk(data):
    for t, cnt, off, ln in data_chunks(data):
        if t == 2:
            return off + 12
    raise InputError("no model (chunk 2) in this data block")


def part_table(data, P):
    tab_off, anim_index, anim_tracks = struct.unpack_from("<III", data, P)
    tab, q = [], P + tab_off
    while True:
        o, _, pid = struct.unpack_from("<IHH", data, q)
        if o >= anim_index or (tab and o <= tab[-1][0]):
            break
        tab.append((o, pid))
        q += 8
    ends = [o for o, _ in tab[1:]] + [anim_index]
    return [(o, pid, e) for (o, pid), e in zip(tab, ends)], anim_tracks


def primitives(data, start, end):
    out, q, kinds = [], start, {}
    while q < end:
        kind, n = struct.unpack_from("<HH", data, q)
        q += 4
        if (kind, n) == (0xFFFF, 0xFFFF):
            return out, kinds
        if kind not in KINDS:
            raise InputError("unknown primitive kind %d at 0x%x" % (kind, q - 4))
        size, nn, nc = KINDS[kind]
        kinds[kind] = kinds.get(kind, 0) + n
        for k in range(n):
            r = q + k * size
            v = [struct.unpack_from("<hhh", data, r + 8 * i) for i in range(3)]
            uo = r + 24 + 8 * nn + 4 * nc
            uv = [(data[uo], data[uo + 1]), (data[uo + 4], data[uo + 5]), (data[r + 6], data[r + 7])]
            clut = struct.unpack_from("<H", data, uo + 2)[0]
            tpage = struct.unpack_from("<H", data, uo + 6)[0]
            out.append((v, uv, clut, tpage))
        q += n * size
    raise InputError("part at 0x%x has no end marker" % start)


def anim_tracks(data, P, tracks_off):
    out, q = [], P + tracks_off
    while q + 12 <= len(data):
        o, mark, flags, n = struct.unpack_from("<IIHH", data, q)
        if mark != 0xCDCDCDCD:
            break
        out.append((o, flags, n))
        q += 12
    return out


def animations(data, P):
    """[(first_track, tracks)] from the anim index ({u16 first, s8 tracks, u8 flags} up to the
    track table; flags bit 0 = not restarted when asked again)."""
    _, idx, tracks_off = struct.unpack_from("<III", data, P)
    return [struct.unpack_from("<Hb", data, P + o) for o in range(idx, tracks_off, 4)]


def pose(data, P, track, frame):
    """12 joints {rx, ry, rz, x, y, z} of one frame. Layout from the game's animation player
    (AnimApply 0x800247E0, which builds each part's matrix with 0x80026D24): keys start at
    the track offset, joint-major, 6 bytes {u8 rx, ry, rz (256 per turn), s8 x, y, z}. The
    game doubles the offsets; they are kept as stored here (the parts fit best that way).
    Track byte 11 = 1 would mean 10-byte keys with s16 offsets; no .GC file uses it."""
    o, flags, n = track
    n &= 0xFF                                 # track +10 frames, +11 key format (0)
    if not 0 <= frame < n:
        raise InputError("frame %d out of range (track has %d)" % (frame, n))
    return [struct.unpack_from("<bbbbbb", data, P + o + (j * n + frame) * 6) for j in range(12)]


def rotate(p, rx, ry, rz):
    """The game's joint rotation (0x80048FAC, called when a key is applied): the matrix
    Rz(-rz) * Rx(-rx) * Ry(-ry), i.e. a vertex turns about Y, then X, then Z, by the negated
    angles (256 per turn), read from the code."""
    x, y, z = p
    for axis, r in (("y", ry), ("x", rx), ("z", rz)):
        if not r:
            continue
        c, s = math.cos(-r * math.pi / 128), math.sin(-r * math.pi / 128)
        if axis == "x":
            y, z = y * c - z * s, y * s + z * c
        elif axis == "y":
            x, z = x * c + z * s, -x * s + z * c
        else:
            x, y = x * c - y * s, x * s + y * c
    return x, y, z


def load_model(data, track=0, frame=0):
    P = model_chunk(data)
    tab, tracks_off = part_table(data, P)
    tracks = anim_tracks(data, P, tracks_off)
    if not 0 <= track < len(tracks):
        raise InputError("track %d out of range (model has %d)" % (track, len(tracks)))
    J = pose(data, P, tracks[track], frame)
    tris = []
    for i, (o, pid, e) in enumerate(tab[:12]):
        rx, ry, rz, jx, jy, jz = J[i]
        for v, uv, clut, tp in primitives(data, P + o, P + e)[0]:
            pts = [rotate(p, rx, ry, rz) for p in v]
            tris.append(([(x + jx, y + jy, z + jz) for x, y, z in pts], uv, clut, tp, None))
    return tris


TRACK_KINDS = {8: (44, 3, 1, True), 24: (52, 3, 3, True), 12: (52, 4, 1, True),
               28: (64, 4, 4, True), 16: (40, 3, 3, False), 20: (52, 4, 4, False),
               0: (32, 3, 0, False), 4: (40, 4, 0, False)}       # 0, 4: flat colour in the pads


def _track_lists(data, q, end):
    """Walk lists from q; returns (records, end) or None when q is not a list chain."""
    recs = []
    while q + 4 <= end:
        kind, n = struct.unpack_from("<HH", data, q)
        if (kind, n) == (0xFFFF, 0xFFFF):
            return (recs, q + 4) if recs else None
        if kind not in TRACK_KINDS or n == 0:
            return None
        size, nv, nc, tex = TRACK_KINDS[kind]
        if q + 4 + n * size > end:
            return None
        for i in range(n):
            r = q + 4 + i * size
            if nc == 0:                     # no GPU code to check: the normal must be unit (4096)
                nx, ny, nz = struct.unpack_from("<hhh", data, r + nv * 8)
                if abs(math.sqrt(nx * nx + ny * ny + nz * nz) - 4096) > 80:
                    return None
            elif not 0x20 <= data[r + nv * 8 + 8 + 3] <= 0x3F:
                return None
            recs.append((kind, r))
        q += 4 + n * size
    return None


def track_records(data):
    geo = [c for c in data_chunks(data) if c[0] == 0]
    if not geo:
        raise InputError("no circuit geometry (chunk 0) in this data block")
    _, _, off, ln = geo[0]
    q, end, recs = off + 12, off + ln, []
    while q < end - 4:
        w = _track_lists(data, q, end)
        if not w:
            q += 4
            continue
        recs += w[0]
        q = w[1]
    return recs


def surface(data, kind, r):
    """The u16 after a polygon's normal: (bits 14-15, bits 6-11). Meaning not confirmed."""
    nv = TRACK_KINDS[kind][1]
    f = struct.unpack_from("<H", data, r + nv * 8 + 6)[0]
    return f >> 14, (f >> 6) & 63


def track_collision(data):
    """Every surface with its flag: (points, flag group, visible). Group = bits 14-15 * 64 +
    bits 6-11, so the same surface type always lands in the same group."""
    out = []
    for kind, r in track_records(data):
        hi, mat = surface(data, kind, r)
        nv = TRACK_KINDS[kind][1]
        v = [struct.unpack_from("<hhh", data, r + 8 * i) for i in range(nv)]
        for a, b, c in ((0, 1, 2),) if nv == 3 else ((0, 1, 2), (1, 3, 2)):
            out.append(([v[a], v[b], v[c]], hi * 64 + mat, kind not in (0, 4)))
    return out


def racing_line(data):
    """Chunk 9: lap checkpoints {s16 x, y, z, u16 ?, u16 index, s16 ?, u32 distance, u16 ?, u16 ?}.
    The first node's distance is the lap length, the others the distance from the start."""
    for t, cnt, off, ln in data_chunks(data):
        if t == 9:
            out = []
            for i in range(cnt):
                x, y, z, a, idx, b, dist, w1, w2 = struct.unpack_from("<hhhHHhIHH", data, off + 12 + 20 * i)
                out.append({"index": idx, "x": x, "y": y, "z": z, "distance": dist, "a": a, "b": b,
                            "w1": w1, "w2": w2})
            return out
    return []


def track_polygons(data):
    """Visible world triangles: (points, uv or None, clut, tpage, rgb or None)."""
    tris = []
    for kind, r in track_records(data):
        size, nv, nc, tex = TRACK_KINDS[kind]
        v = [struct.unpack_from("<hhh", data, r + 8 * i) for i in range(nv)]
        uv = clut = tp = rgb = None
        if tex:
            uo = r + nv * 8 + 8 + 4 * nc
            uv = [(data[uo], data[uo + 1]), (data[uo + 4], data[uo + 5]), (data[r + 6], data[r + 7])]
            if nv == 4:
                uv.append((data[r + 14], data[r + 15]))
            clut = struct.unpack_from("<H", data, uo + 2)[0]
            tp = struct.unpack_from("<H", data, uo + 6)[0]
        elif kind in (0, 4):                 # flat F3/F4: colour in the vertex pads
            rgb = (data[r + 6], data[r + 7], data[r + 14])
        else:
            co = r + nv * 8 + 8
            rgb = tuple(data[co:co + 3])
        for a, b, c in ((0, 1, 2),) if nv == 3 else ((0, 1, 2), (1, 3, 2)):
            tris.append(([v[a], v[b], v[c]], [uv[a], uv[b], uv[c]] if uv else None, clut, tp, rgb))
    return tris


def vram_for(folder, entry):
    with open(os.path.join(folder, "mung.json")) as fh:
        meta = json.load(fh)
    V = bytearray(1024 * 512 * 2)
    ti = 0
    for i, names in enumerate(meta["entries"]):
        blk = b""
        if "vram" in names:
            with open(os.path.join(folder, names["vram"]), "rb") as fh:
                blk = fh.read()
        n = len(blk) // 2048
        if i == entry:
            for k in range(n):
                t = meta["tiles"][ti + k]
                x0, y0 = (t & 0xFF) * 32, (t >> 8) * 32
                for r in range(32):
                    o = ((y0 + r) * 1024 + x0) * 2
                    V[o:o + 64] = blk[k * 2048 + r * 64:k * 2048 + (r + 1) * 64]
        ti += n
    return V


def texel(V, tpage, clut, u, v):
    """RGBA of one texel, or None when transparent (colour 0)."""
    def hw(x, y):
        o = ((y & 511) * 1024 + (x & 1023)) * 2
        return V[o] | (V[o + 1] << 8)
    bx, by, mode = (tpage & 15) * 64, ((tpage >> 4) & 1) * 256, (tpage >> 7) & 3
    cx, cy = (clut & 63) * 16, (clut >> 6) & 511
    if mode == 0:
        c = hw(cx + ((hw(bx + u // 4, by + v) >> ((u & 3) * 4)) & 15), cy)
    elif mode == 1:
        c = hw(cx + ((hw(bx + u // 2, by + v) >> ((u & 1) * 8)) & 255), cy)
    else:
        c = hw(bx + u, by + v)
    if c == 0:
        return None
    return ((c & 31) * 255 // 31, ((c >> 5) & 31) * 255 // 31, ((c >> 10) & 31) * 255 // 31)


def write_png(path, w, h, px, channels):
    raw = b"".join(b"\x00" + bytes(px[y * w * channels:(y + 1) * w * channels]) for y in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    ctype = {3: 2, 4: 6}[channels]
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, ctype, 0, 0, 0))
                 + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def character_view(yaw=0.5, pitch=0.15):
    """y-up model to screen (x right, y down, z depth)."""
    cyw, syw, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)

    def xf(p):
        x, y, z = p
        y = -y
        x, z = x * cyw + z * syw, -x * syw + z * cyw
        return x, y * cp - z * sp, y * sp + z * cp
    return xf


def overhead_view(p):
    """z-up circuit seen from above."""
    x, y, z = p
    return x, y, z


def render(tris, V, W=320, H=380, view=None):
    view = view or character_view()
    T = [([view(p) for p in t[0]],) + tuple(t[1:]) for t in tris]
    xs = [p[0] for t in T for p in t[0]]
    ys = [p[1] for t in T for p in t[0]]
    s = 0.92 * min(W / (max(xs) - min(xs) or 1), H / (max(ys) - min(ys) or 1))
    mx, my = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    px = bytearray(b"\x28\x28\x30" * (W * H))
    zb = [1e18] * (W * H)
    for pts, uv, clut, tp, rgb in T:
        (ax, ay, az), (bx, by, bz), (qx, qy, qz) = [((p[0] - mx) * s + W / 2, (p[1] - my) * s + H / 2, p[2])
                                                    for p in pts]
        den = (by - qy) * (ax - qx) + (qx - bx) * (ay - qy)
        if abs(den) < 1e-9:
            continue
        for yy in range(max(0, int(min(ay, by, qy))), min(H - 1, int(max(ay, by, qy)) + 1) + 1):
            for xx in range(max(0, int(min(ax, bx, qx))), min(W - 1, int(max(ax, bx, qx)) + 1) + 1):
                l1 = ((by - qy) * (xx - qx) + (qx - bx) * (yy - qy)) / den
                l2 = ((qy - ay) * (xx - qx) + (ax - qx) * (yy - qy)) / den
                l3 = 1 - l1 - l2
                if l1 < -0.01 or l2 < -0.01 or l3 < -0.01:
                    continue
                z = l1 * az + l2 * bz + l3 * qz
                if z >= zb[yy * W + xx]:
                    continue
                if uv:
                    c = texel(V, tp, clut, int(l1 * uv[0][0] + l2 * uv[1][0] + l3 * uv[2][0]) & 255,
                              int(l1 * uv[0][1] + l2 * uv[1][1] + l3 * uv[2][1]) & 255)
                    if c is None:
                        continue
                else:
                    c = rgb
                zb[yy * W + xx] = z
                px[(yy * W + xx) * 3:(yy * W + xx) * 3 + 3] = bytes(c)
    return px


def entry_paths(path):
    folder = os.path.dirname(os.path.abspath(path))
    try:
        entry = int(os.path.basename(path).split("_")[0])
    except ValueError:
        raise InputError("%s: expected an NN_data.bin from mung.py unpack" % path)
    return folder, entry


def read(path):
    with open(path, "rb") as fh:
        return fh.read()


def write_obj(out, name, tris, V, comment):
    """OBJ + MTL; textured triangles get one PNG per (tpage, clut), untextured ones vertex colours."""
    os.makedirs(out, exist_ok=True)
    mats = {}
    for _, uv, clut, tp, _ in tris:
        if uv:
            mats.setdefault((tp, clut), "tex_%04x_%04x" % (tp, clut))
    for (tp, clut), m in mats.items():
        px = bytearray(256 * 256 * 4)
        for v in range(256):
            for u in range(256):
                c = texel(V, tp, clut, u, v)
                if c:
                    px[(v * 256 + u) * 4:(v * 256 + u) * 4 + 4] = bytes(c) + b"\xff"
        write_png(os.path.join(out, m + ".png"), 256, 256, px, 4)
    with open(os.path.join(out, name + ".mtl"), "w") as fh:
        for m in mats.values():
            fh.write("newmtl %s\nKd 1 1 1\nmap_Kd %s.png\nmap_d %s.png\n\n" % (m, m, m))
        fh.write("newmtl vertex_colour\nKd 1 1 1\n")
    with open(os.path.join(out, name + ".obj"), "w") as fh:
        fh.write("# %s, %d triangles\nmtllib %s.mtl\n" % (comment, len(tris), name))
        vi = 1
        groups = [((tp, clut), m) for (tp, clut), m in mats.items()] + [(None, "vertex_colour")]
        for key, m in groups:
            fh.write("usemtl %s\n" % m)
            for pts, uv, c, t, rgb in tris:
                if (key is None) != (uv is None) or (key is not None and (t, c) != key):
                    continue
                for x, y, z in pts:
                    if rgb:
                        fh.write("v %d %d %d %.3f %.3f %.3f\n" % (x, y, z, rgb[0] / 255.0, rgb[1] / 255.0,
                                                                   rgb[2] / 255.0))
                    else:
                        fh.write("v %d %d %d\n" % (x, y, z))
                if uv:
                    for u, v in uv:
                        fh.write("vt %.5f %.5f\n" % ((u + 0.5) / 256.0, 1 - (v + 0.5) / 256.0))
                    fh.write("f %d/%d %d/%d %d/%d\n" % (vi, vi, vi + 1, vi + 1, vi + 2, vi + 2))
                    vi += 3
                else:
                    fh.write("f %d %d %d\n" % (vi, vi + 1, vi + 2))
                    vi += 3
    return len(mats)


def cmd_chunks(a):
    for t, cnt, off, ln in data_chunks(read(a.file)):
        print("type %3d  count %4d  offset 0x%06x  length 0x%06x" % (t, cnt, off, ln))
    return 0


def cmd_parts(a):
    data = read(a.file)
    P = model_chunk(data)
    tab, tracks_off = part_table(data, P)
    J = pose(data, P, anim_tracks(data, P, tracks_off)[0], 0)
    for i, (o, pid, e) in enumerate(tab):
        prims, kinds = primitives(data, P + o, P + e)
        print("part %2d  id %2d  %4d triangles  kinds %s%s" % (i, pid, len(prims), kinds,
              "  joint %s" % (J[i][3:],) if i < 12 else ""))
    return 0


def cmd_anims(a):
    data = read(a.file)
    P = model_chunk(data)
    _, tracks_off = part_table(data, P)
    tracks = anim_tracks(data, P, tracks_off)
    for i, (first, n) in enumerate(animations(data, P)):
        if n:
            print("animation %2d  tracks %s" % (i, ", ".join("%d (%d frame%s, flags 0x%x)" % (
                t, tracks[t][2], "" if tracks[t][2] == 1 else "s", tracks[t][1])
                for t in range(first, first + n) if t < len(tracks))))
    print("%d tracks" % len(tracks))
    return 0


def cmd_export(a):
    data = read(a.file)
    folder, entry = entry_paths(a.file)
    tris = load_model(data, a.track, a.frame)
    V = vram_for(folder, entry)
    name = a.name or "model_%02d" % entry
    n = write_obj(a.out, name, tris, V, "%s entry %d track %d frame %d" % (os.path.basename(folder), entry,
                                                                           a.track, a.frame))
    if not a.no_preview:
        write_png(os.path.join(a.out, name + "_preview.png"), 320, 380, render(tris, V), 3)
    print("%s -> %s: %d triangles, %d texture(s)" % (a.file, os.path.join(a.out, name + ".obj"), len(tris), n))
    return 0


def cmd_strip(a):
    data = read(a.file)
    folder, entry = entry_paths(a.file)
    P = model_chunk(data)
    _, tracks_off = part_table(data, P)
    tracks = anim_tracks(data, P, tracks_off)
    if not 0 <= a.track < len(tracks):
        raise InputError("track %d out of range (model has %d)" % (a.track, len(tracks)))
    n = tracks[a.track][2]
    frames = list(range(0, n, max(1, -(-n // a.count))))[:a.count]
    V = vram_for(folder, entry)
    W, H = 180, 220
    ims = [render(load_model(data, a.track, f), V, W, H, character_view(a.yaw, 0.1)) for f in frames]
    rows = bytearray()
    for y in range(H):
        for im in ims:
            rows += im[y * W * 3:(y + 1) * W * 3]
    write_png(a.out, W * len(ims), H, rows, 3)
    print("%s track %d: frames %s -> %s" % (a.file, a.track, frames, a.out))
    return 0


def overlay_line(img, W, H, bounds, pts, colour):
    x0, y0, x1, y1 = bounds
    sc = 0.92 * min(W / ((x1 - x0) or 1), H / ((y1 - y0) or 1))
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    P = [(int((x - mx) * sc + W / 2), int((y - my) * sc + H / 2)) for x, y in pts]

    def dot(px, py, c, r):
        for yy in range(py - r, py + r + 1):
            for xx in range(px - r, px + r + 1):
                if 0 <= xx < W and 0 <= yy < H:
                    img[(yy * W + xx) * 3:(yy * W + xx) * 3 + 3] = bytes(c)
    for (ax, ay), (bx, by) in zip(P, P[1:] + P[:1]):
        n = max(abs(bx - ax), abs(by - ay), 1)
        for k in range(n + 1):
            dot(ax + (bx - ax) * k // n, ay + (by - ay) * k // n, colour, 1)
    for i, (px, py) in enumerate(P):
        dot(px, py, (255, 255, 255) if i == 0 else colour, 4)


MATERIAL_COLOURS = [(230, 70, 70), (70, 200, 90), (80, 130, 240), (240, 200, 40), (200, 90, 220),
                    (40, 210, 210), (250, 140, 40), (160, 240, 120), (240, 120, 170), (120, 90, 200),
                    (200, 200, 120), (90, 160, 160), (255, 255, 255), (150, 110, 60), (110, 220, 255),
                    (220, 60, 140)]


def cmd_track(a):
    data = read(a.file)
    folder, entry = entry_paths(a.file)
    tris = track_polygons(data)
    coll = track_collision(data)
    line = racing_line(data)
    V = vram_for(folder, entry)
    name = a.name or "track_%02d" % entry
    n = write_obj(a.out, name, tris, V, "%s entry %d, z up" % (os.path.basename(folder), entry))
    with open(os.path.join(a.out, name + "_collision.obj"), "w") as fh:
        fh.write("# every surface, one group per surface flag; '_flat' = kinds 0 and 4 (flat colour, no texture)\n")
        vi = 1
        for key in sorted({(m, vis) for _, m, vis in coll}):
            fh.write("g flag_%d_%02d%s\n" % (key[0] // 64, key[0] % 64, "" if key[1] else "_flat"))
            for pts, m, vis in coll:
                if (m, vis) != key:
                    continue
                for x, y, z in pts:
                    fh.write("v %d %d %d\n" % (x, y, z))
                fh.write("f %d %d %d\n" % (vi, vi + 1, vi + 2))
                vi += 3
    if line:
        with open(os.path.join(a.out, name + "_racing_line.json"), "w") as fh:
            json.dump(line, fh, indent=1)
        with open(os.path.join(a.out, name + "_racing_line.obj"), "w") as fh:
            fh.write("# racing line, %d checkpoints, lap length %d\n" % (len(line), line[0]["distance"]))
            for p in line:
                fh.write("v %d %d %d\n" % (p["x"], p["y"], p["z"]))
            fh.write("l %s 1\n" % " ".join(str(i + 1) for i in range(len(line))))
    if not a.no_preview:
        xs = [p[0] for t in tris for p in t[0]]
        ys = [p[1] for t in tris for p in t[0]]
        bounds = (min(xs), min(ys), max(xs), max(ys))
        frame = [([(bounds[0], bounds[1], -32000)] * 3, None, None, None, (0, 0, 0)),
                 ([(bounds[2], bounds[3], -32000)] * 3, None, None, None, (0, 0, 0))]
        top = render(tris, V, 800, 800, overhead_view)
        if line:
            overlay_line(top, 800, 800, bounds, [(p["x"], p["y"]) for p in line], (255, 40, 40))
        write_png(os.path.join(a.out, name + "_top.png"), 800, 800, top, 3)
        inside = [(pts, None, None, None, MATERIAL_COLOURS[m % len(MATERIAL_COLOURS)] if m >= 64 else (90, 90, 100))
                  for pts, m, vis in coll
                  if all(bounds[0] <= p[0] <= bounds[2] and bounds[1] <= p[1] <= bounds[3] for p in pts)]
        if inside:
            write_png(os.path.join(a.out, name + "_collision.png"), 800, 800,
                      render(inside + frame, V, 800, 800, overhead_view), 3)
    print("%s -> %s: %d triangles, %d texture(s), %d surface triangles, %d racing-line nodes" % (
        a.file, os.path.join(a.out, name + ".obj"), len(tris), n, len(coll), len(line)))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="mm_model.py", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd")
    for nm, fn, hp in (("chunks", cmd_chunks, "list the chunks of a data block"),
                       ("parts", cmd_parts, "list a character's parts"),
                       ("anims", cmd_anims, "list a character's animations and tracks")):
        s = sub.add_parser(nm, help=hp)
        s.add_argument("file")
        s.set_defaults(fn=fn)
    s = sub.add_parser("export", help="character as OBJ + MTL + textures + preview")
    s.add_argument("file")
    s.add_argument("--out", required=True)
    s.add_argument("--name")
    s.add_argument("--track", type=int, default=0)
    s.add_argument("--frame", type=int, default=0)
    s.add_argument("--no-preview", action="store_true")
    s.set_defaults(fn=cmd_export)
    s = sub.add_parser("strip", help="PNG strip of an animation track")
    s.add_argument("file")
    s.add_argument("--track", type=int, required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--count", type=int, default=6)
    s.add_argument("--yaw", type=float, default=1.2)
    s.set_defaults(fn=cmd_strip)
    s = sub.add_parser("track", help="circuit: OBJ, collision, racing line, previews")
    s.add_argument("file")
    s.add_argument("--out", required=True)
    s.add_argument("--name")
    s.add_argument("--no-preview", action="store_true")
    s.set_defaults(fn=cmd_track)
    a = p.parse_args(argv)
    if not getattr(a, "fn", None):
        p.print_help()
        return 2
    try:
        return a.fn(a)
    except (InputError, OSError, struct.error, ValueError, KeyError, IndexError) as e:
        sys.stderr.write("error: %s\n" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
