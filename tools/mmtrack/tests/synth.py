"""Synthetic test data. No game data: everything here is built from scratch."""
import math
import os
import struct

RAW = 2352


def _dirrec(name, lba, size, is_dir):
    n = name.encode("ascii")
    ln = 33 + len(n) + (len(n) + 1) % 2
    r = bytearray(ln)
    r[0] = ln
    struct.pack_into("<I", r, 2, lba)
    struct.pack_into(">I", r, 6, lba)
    struct.pack_into("<I", r, 10, size)
    struct.pack_into(">I", r, 14, size)
    r[25] = 2 if is_dir else 0
    r[32] = len(n)
    r[33:33 + len(n)] = n
    return bytes(r)


def make_disc(folder, files):
    """files: {"DIR/SUB/NAME.EXT": bytes}. Writes a MODE2/2352 image + cue; returns the cue path.
    Every directory fits in one sector."""
    tree = {}
    for path, data in files.items():
        node = tree
        parts = path.split("/")
        for p in parts[:-1]:
            node = node.setdefault(p, {})
        node[parts[-1]] = data
    sectors = {}
    nxt = [18]

    def alloc(n):
        lba = nxt[0]
        nxt[0] += max(1, (n + 2047) // 2048)
        return lba

    def place(node):
        lba = alloc(2048)
        recs = [_dirrec("\x00", lba, 2048, True), _dirrec("\x01", lba, 2048, True)]
        for name in sorted(node):
            v = node[name]
            if isinstance(v, dict):
                recs.append(_dirrec(name, place(v), 2048, True))
            else:
                f = alloc(len(v))
                for i in range(0, max(len(v), 1), 2048):
                    sectors[f + i // 2048] = v[i:i + 2048]
                recs.append(_dirrec(name + ";1", f, len(v), False))
        sectors[lba] = b"".join(recs)
        return lba

    root = place(tree)
    pvd = bytearray(2048)
    pvd[0] = 1
    pvd[1:6] = b"CD001"
    pvd[156:156 + 34] = _dirrec("\x00", root, 2048, True)
    sectors[16] = bytes(pvd)
    img = bytearray(nxt[0] * RAW)
    for lba, data in sectors.items():
        img[lba * RAW + 24:lba * RAW + 24 + len(data)] = data
    bin_path = os.path.join(folder, "t.bin")
    with open(bin_path, "wb") as fh:
        fh.write(img)
    cue = os.path.join(folder, "t.cue")
    with open(cue, "w") as fh:
        fh.write('FILE "t.bin" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n')
    return cue


def chunk(ctype, count, payload):
    return struct.pack("<iII", ctype, count, 12 + len(payload)) + payload


def start_chunk(x=9293, y=10240, z=-4194, dx=4096, dy=0, dz=0):
    """Chunk 11 with two nodes; node 0 is the start-grid anchor (start.py)."""
    n0 = struct.pack("<6hIHHh", x, y, z, dx, dy, dz, 0x03001234, 7, 8, 9)
    n1 = struct.pack("<6hIHHh", x + 2000, y, z, 4096, 0, 0, 0x03005678, 1, 2, 3)
    return chunk(11, 2, n0 + n1)


def poly8(verts, flags=0xC0C0, code=0x24, uv=((1, 2), (3, 4), (0, 0)), clut=0x7FC0, tpage=0x0015):
    """One kind-8 record (textured triangle, 44 bytes). The third UV sits in vertex 0's pad."""
    r = b"".join(struct.pack("<hhhH", x, y, z, 0) for x, y, z in verts)
    r += struct.pack("<hhhH", 0, 0, 4096, flags)
    r += bytes((10, 20, 30, code))
    r += bytes(uv[0]) + struct.pack("<H", clut) + bytes(uv[1]) + struct.pack("<H", tpage)
    r = bytearray(r)
    r[6], r[7] = uv[2]
    assert len(r) == 44
    return bytes(r)


def poly0(verts):
    """One kind-0 record (invisible triangle, 32 bytes): 3 vertices, unit normal."""
    return b"".join(struct.pack("<hhhH", x, y, z, 0) for x, y, z in verts) + struct.pack("<hhhH", 0, 0, 4096, 0)


def poly4(verts):
    """One kind-4 record (invisible quad, 40 bytes): 4 vertices, unit normal."""
    return b"".join(struct.pack("<hhhH", x, y, z, 0) for x, y, z in verts) + struct.pack("<hhhH", 0, 0, 4096, 0)


def box(bbox, trees):
    """Type-1 object (NOTES.md, "Wandkollision: Code"): bbox min at +0, type at +6, max at +8,
    tree offsets (from the object) at +0x3C/+0x40, header 0x44, then the trees.
    trees: {0x3C or 0x40: [(poly, flags, a, b)]}."""
    head = bytearray(0x44)
    struct.pack_into("<hhhHhhh", head, 0, bbox[0], bbox[1], bbox[2], 1, bbox[3], bbox[4], bbox[5])
    body = b""
    for f in sorted(trees):
        struct.pack_into("<I", head, f, 0x44 + len(body))
        body += b"".join(struct.pack("<HHhh", *n) for n in trees[f])
    return bytes(head) + body


def quad_tree(idx):
    """The 4-node template the game uses for a convex quad footprint."""
    return [(idx, 0x48, 1, -1), (idx, 0x49, 2, -1), (idx, 0x4A, 3, -1), (idx, 0xDF, idx, -1)]


def plane(z, rect=(0, 0, 0, 0), matrix=(4096, 0, 0, 0, 4096, 0, 0, 0, 4096)):
    """Type-3 floor object (52 bytes, as RATMAZE1 section 1): origin x, y, z at +0, type 0x3483 at +6,
    width/depth at +8/+0xA, -z at +0xC, matrix (9 x s16) at +0x10, translation -origin (3 x s32)
    at +0x24. rect: (x, y, width, depth)."""
    x, y, w, d = rect
    o = bytearray(52)
    struct.pack_into("<hhhHhhh", o, 0, x, y, z, 0x3483, w, d, -z)
    struct.pack_into("<9h", o, 0x10, *matrix)
    struct.pack_into("<3i", o, 0x24, -x, -y, -z)
    return bytes(o)


def section(dims, cells, translation=(0, 0, 0), size_field=None, objects=(), grid2=b""):
    """One chunk-0 section as the game lays it out (NOTES.md, chunk handler 0x8002740C):
    u32 size at +0x00, u32 nx,ny,nz at +0x08, u32 nx*ny at +0x14, u32 cell-table offset at +0x18,
    world->local rotation (9 x s16, 4096 = 1.0) at +0x3C and translation (3 x s32) at +0x50,
    header 0xCC bytes, then the cell table (u32 offset from the table, 0 = empty), then lists.
    cells: {cell index: [poly records]} -> one list per cell (kind from the record size: 8, 4,
    12 for 52 bytes, 0); a (kind, raw) pair instead of a record names the kind (kind 20 is 52 too)."""
    nx, ny, nz = dims
    head = bytearray(0xCC)
    struct.pack_into("<III", head, 8, nx, ny, nz)
    struct.pack_into("<II", head, 0x14, nx * ny, 0xCC)
    struct.pack_into("<9h", head, 0x3C, 4096, 0, 0, 0, 4096, 0, 0, 0, 4096)
    struct.pack_into("<3i", head, 0x50, *translation)
    table = [0] * (nx * ny * nz)
    body = b""
    tsize = 4 * len(table)
    for ci in sorted(cells):
        table[ci] = tsize + len(body)
        polys = cells[ci]
        if isinstance(polys[0], tuple):
            kind, polys = polys[0][0], [p for _, p in polys]
        else:
            kind = {44: 8, 40: 4, 52: 12, 32: 0}[len(polys[0])]  # one kind per list (52: kind 12)
        body += struct.pack("<HH", kind, len(polys)) + b"".join(polys) + b"\xff\xff\xff\xff"
    out = head + struct.pack("<%dI" % len(table), *table) + body
    if objects:
        struct.pack_into("<H", out, 0x9E, len(objects))
        struct.pack_into("<I", out, 0xAC, len(out))
        offs, at = [], 4 * len(objects)
        for o in objects:
            offs.append(at)
            at += len(o)
        out += struct.pack("<%dI" % len(offs), *offs) + b"".join(objects)
    if grid2:                                             # second grid (+0xB8) up to the section end
        struct.pack_into("<I", out, 0xB8, len(out))
        out += grid2
    struct.pack_into("<I", out, 0, len(out) if size_field is None else size_field)
    return bytes(out)


def geometry_payload(polys):
    return section((1, 1, 1), {0: polys})


def make_gt(extra_chunks=(), geo=None, nodes=None, vram=b"", tiles=()):
    """A minimal two-entry MUNG circuit; returns the file bytes.
    nodes: [(x, y, z, next)] racing line; vram/tiles: one VRAM block per entry + tile list."""
    import mung
    if geo is None:
        geo = geometry_payload([poly8([(1, 2, 3), (4, 5, 6), (7, 8, 9)]), poly8([(9, 9, 9), (8, 8, 8), (7, 7, 7)])])
    if nodes is None:
        nodes = [(100, 200, 300, 0, 5000)]
    line = b"".join(struct.pack("<hhhHHhIHH", n[0], n[1], n[2], 1, n[3], -1, n[4] if len(n) > 4 else 0,
                                4096, 4096) for n in nodes)
    data = chunk(0, 1, geo) + chunk(9, len(nodes), line) + b"".join(extra_chunks) + struct.pack("<i", -1)
    return mung.build([0, 4], [(vram, b"", data), (vram, b"", data)], list(tiles) * 2)


def eight(lift=800, width=1000, wall=300, angle=66, sides=("links", "rechts"), flat=1800, ramp=3400, size=5200):
    """The field strasse of a figure eight whose two ways cross at about angle degrees, the one lift above the other."""
    high = size * math.tan(math.radians(angle / 2)) / 2

    def spot(t):
        return 16000 + size * math.cos(t), 22000 + high * math.sin(2 * t)
    fine = 4000
    spots, along = [spot(2 * math.pi * k / fine) for k in range(fine)], [0.0]
    for a, b in zip(spots, spots[1:] + spots[:1]):
        along.append(along[-1] + math.dist(a, b))
    n, k, out = round(along[-1] / 600), 0, []
    for i in range(n):
        d = i * along[-1] / n
        while along[k + 1] < d:
            k += 1
        share = max(0.0, min(1.0, 1 - (abs(d - along[fine // 4]) - flat) / ramp))
        x, y = spots[k]
        out.append({"x": round(x), "y": round(y), "z": -4194 - round(lift * share * share * (3 - 2 * share)), "breite": width})
    return {"punkte": out, "wand": {"hoehe": wall, "links": "links" in sides, "rechts": "rechts" in sides}}


def tilted_eight(slope=.26, room=1120):
    """An eight whose two ways rise in opposite senses where they cross, with just enough room everywhere."""
    j = eight(lift=0, size=9000)
    n = len(j["punkte"])
    for i, p in enumerate(j["punkte"]):
        x, up = p["x"] - 16000, abs(i - n / 4) < n / 8
        if abs(x) < 2600 and (up or abs(i - 3 * n / 4) < n / 8):
            p["z"] = -6000 + round(slope * x) * (1 if up else -1) - up * room
        else:
            p["z"] = None
    done = [i for i, p in enumerate(j["punkte"]) if p["z"] is not None]
    for a, b in zip(done, done[1:] + [done[0] + n]):                # the rest goes from one to the other
        za, zb = j["punkte"][a]["z"], j["punkte"][b % n]["z"]
        for k in range(a + 1, b):
            j["punkte"][k % n]["z"] = round(za + (zb - za) * (k - a) / (b - a))
    return j


def tight_loop(lift=800):
    """A road that comes back over itself after a short bend."""
    x, y, angle, way = 5000.0, 14000.0, 0.0, []

    def go(length, turn, begin, end, step=500):
        nonlocal x, y, angle
        n = max(1, round(length / step))
        for k in range(n):
            way.append((x, y, begin + (end - begin) * k / n))
            angle += math.radians(turn) / n / 2
            x, y = x + length / n * math.cos(angle), y + length / n * math.sin(angle)
            angle += math.radians(turn) / n / 2
    bend = 750 * math.pi
    go(8000, 0, 0, 0)
    go(3 * bend, -270, 0, 1)                    # left, all round
    go(3000, 0, 1, 1)                           # over the way it came
    go(16493 - y, 0, 1, .7)
    go(bend, 90, .7, .3)
    go(x - 3000, 0, .3, 0)
    go(bend, 90, 0, 0)
    go(y - 15500, 0, 0, 0)
    go(bend, 90, 0, 0)
    go(5000 - x, 0, 0, 0)
    return {"punkte": [{"x": round(px), "y": round(py), "z": -4000 - round(lift * h), "breite": 800} for px, py, h in way],
            "wand": {"hoehe": 300, "links": True, "rechts": True}}


def chain(rng, crossings):
    """A road that crosses itself 1 to 3 times, random in size, width, height and which way is above."""
    size, m = rng.randint(3600, 4600) * (crossings + 1), crossings + 1
    size = min(size, 15000)
    high = size / m * math.tan(math.radians(rng.uniform(55, 100) / 2)) * .75
    n, lift, width = 1000, rng.randint(720, 900), rng.randint(700, 900)
    spots = [(16500 + size * math.cos(2 * math.pi * k / n), 16000 + high * math.sin(m * 2 * math.pi * k / n)) for k in range(n)]
    along = [0.0]
    for a, b in zip(spots, spots[1:] + spots[:1]):
        along.append(along[-1] + math.dist(a, b))
    marks = []
    for k in range(1, m):                       # the two passes through every crossing
        up = rng.random() < .5
        marks += [(along[round(n * k / m / 2)], up), (along[round(n - n * k / m / 2)], not up)]
    marks.sort()
    out, count, k = [], round(along[-1] / 500), 0
    for i in range(count):
        d = i * along[-1] / count
        while along[k + 1] < d:
            k += 1
        (a, ha), (b, hb) = next(((p, q) for p, q in zip(marks, marks[1:]) if p[0] <= d < q[0]),
                                (marks[-1], (marks[0][0] + along[-1], marks[0][1])))
        d += along[-1] if d < a else 0
        t = max(0.0, min(1.0, (d - a - 1300) / max(1, b - a - 2600)))
        h = ha + (hb - ha) * t * t * (3 - 2 * t)
        out.append({"x": round(spots[k][0]), "y": round(spots[k][1]), "z": -4200 - round(lift * h), "breite": width})
    return {"punkte": out, "wand": {"hoehe": 300, "links": True, "rechts": True}}
