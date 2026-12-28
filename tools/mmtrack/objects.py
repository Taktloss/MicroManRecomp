"""Section objects of chunk 0: floors and walls (NOTES.md, "Forschung: Boden, Wände, Kollision"
and "Wandkollision: Code"; physics 0x8008746C in GAME.BIN).

Section header: +0x9E u16 object count, +0xAC u32 object table (from the section start);
the table holds u32 offsets from the table start. Object type = byte +6 & 0x7F.
  type 3 (floor plane): origin z at +4 (s16), translation z at +0x2C (s32).
  type 1/6/7 (box): bbox min x,y,z at +0, max at +8 (s16); u32 tree offsets (from the object,
  0 = none) at +0x3C/+0x40. Tree node, 8 bytes: u16 poly, u16 flags, s16 a, s16 b.
  flags & 4: a is a leaf value, flags & 8: b is a leaf value; otherwise a/b are node indices.
  Leaf value 0xFFFF = free, else a polygon index. Polygon index * 4 is an offset from the
  section's polygon base: the first non-empty cell of the cell table, in table order
  (0x80088F10 walks the table that way). The wall test is 2D on the referenced polygon's edges;
  the bbox (x/y margin 245) only gates it.
"""
import struct
from dataclasses import dataclass, field

from . import spatial
from .sprache import T

BOX_TYPES = (1, 6, 7)
FLOOR_TYPE = 3
FREE = 0xFFFF


@dataclass
class Obj:
    section: int
    index: int
    offset: int
    type: int
    bbox: tuple = None
    trees: dict = field(default_factory=dict)     # {0x3C/0x40: [(poly, flags, a, b)]}
    refs: list = field(default_factory=list)      # payload offsets of referenced polygons
    leaves: list = field(default_factory=list)    # [(tree field, node, 'a'/'b')] holding a polygon


def _error(msg):
    from .gt import FormatError
    return FormatError(msg)


def _base(sec):
    return next((sec.table + c for c in sec.cells if c), None)


def _walk(p, at, end, what):
    """Node list of the tree at payload offset at: nodes reachable from node 0."""
    nodes, todo, seen = {}, [0], set()
    while todo:
        k = todo.pop()
        if k in seen:
            continue
        if k < 0 or at + 8 * k + 8 > end:
            raise _error("%s: tree node %d lies outside the section" % (what, k))
        seen.add(k)
        w, fl, a, b = struct.unpack_from("<HHhh", p, at + 8 * k)
        nodes[k] = (w, fl, a, b)
        if not fl & 4:
            todo.append(a)
        if not fl & 8:
            todo.append(b)
    n = max(nodes) + 1
    if len(nodes) != n:
        raise _error("%s: tree has gaps" % what)
    return [nodes[k] for k in range(n)]


def read(payload):
    out = []
    for si, sec in enumerate(spatial.sections(payload)):
        count = struct.unpack_from("<H", payload, sec.offset + 0x9E)[0]
        if not count:
            continue
        table = sec.offset + struct.unpack_from("<I", payload, sec.offset + 0xAC)[0]
        base = _base(sec)
        for i in range(count):
            off = table + struct.unpack_from("<I", payload, table + 4 * i)[0]
            o = Obj(si, i, off, payload[off + 6] & 0x7F)
            if o.type in BOX_TYPES:
                v = struct.unpack_from("<hhhHhhh", payload, off)
                o.bbox = v[:3] + v[4:]
                what = "section %d, object %d" % (si, i)
                for f in (0x3C, 0x40):
                    rel = struct.unpack_from("<I", payload, off + f)[0]
                    if not rel:
                        continue
                    if base is None:
                        raise _error("%s: tree but no polygon lists in the section" % what)
                    nodes = _walk(payload, off + rel, sec.end, what)
                    o.trees[f] = nodes
                    for k, (w, fl, a, b) in enumerate(nodes):
                        o.refs.append(base + 4 * w)
                        for side, flag, val in (("a", 4, a), ("b", 8, b)):
                            if fl & flag and val & 0xFFFF != FREE:
                                o.leaves.append((f, k, side))
                o.refs = sorted(set(o.refs))
            out.append(o)
    return out


def _poly_at(geo):
    """{payload offset: Poly} for every polygon record."""
    from .gt import TRACK_KINDS
    out = {}
    for pl in geo.lists():
        q = pl.start
        for kind, polys in pl.groups:
            q += 4
            for p in polys:
                out[q] = p
                q += TRACK_KINDS[kind][0]
    return out


def _cross_signs(v):
    """Signs of the turn at each corner of a quad walked 0-1-3-2 (the game's edge order)."""
    ring = [v[0], v[1], v[3], v[2]]
    s = []
    for i in range(4):
        a, b, c = ring[i], ring[(i + 1) % 4], ring[(i + 2) % 4]
        s.append((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]))
    return s


def _is_quad_template(o, at):
    nodes = [n for t in o.trees.values() for n in t]
    return len(o.refs) == 1 and len(nodes) == 4 and at[o.refs[0]].nv == 4


Z_BELOW, Z_ABOVE = 1960, 245        # the box test runs for z in min-1960 .. max+245 (0x8008A1FC)


def _new_bbox(o, at0, at1):
    """The box shifted by its footprint's move: each min/max follows the footprint's min/max."""
    old = [v for r in o.refs for v in at0[r].vertices]
    cur = [v for r in o.refs for v in at1[r].vertices]
    bb = list(o.bbox)
    for k in (0, 1, 2):
        bb[k] += min(v[k] for v in cur) - min(v[k] for v in old)
        bb[3 + k] += max(v[k] for v in cur) - max(v[k] for v in old)
    return bb


def check(original, new):
    """Problems with walls after polygons moved (original/new chunk-0 payloads)."""
    from .gt import Geometry
    at0, at1 = _poly_at(Geometry(original)), _poly_at(Geometry(new))
    errors = []
    for o in read(original):
        if not o.trees:
            continue
        name = T("Sektion %d, Wand-Objekt %d") % (o.section, o.index)
        missing = [r for r in o.refs if r not in at0]
        if missing:
            errors.append(T("%s: der Kantenbaum zeigt auf 0x%x, dort beginnt kein Polygon.") % (name, missing[0]))
            continue
        base1 = _base(spatial.sections(new)[o.section])
        if base1 is None or any(not 0 <= (r - base1) // 4 < FREE for r in o.refs):
            errors.append(T("%s: Nach dem Verschieben liegt die erste Polygonliste der Sektion (in der "
                            "Reihenfolge der Zellen) hinter dem Grundriss; der Kantenbaum kann ihn so "
                            "nicht erreichen. Den Grundriss weniger weit verschieben.") % name)
            continue
        old = [at0[r].vertices for r in o.refs]
        cur = [at1[r].vertices for r in o.refs]
        if old == cur:
            continue
        bad = [x for x in _new_bbox(o, at0, at1) if not -32768 <= x <= 32767]
        if bad:
            errors.append(T("%s: Der Wand-Quader (Grundriss-Polygon bei 0x%x) läge mit dem Wert %d "
                            "außerhalb -32768..32767. Den Grundriss weniger weit verschieben.")
                          % (name, o.refs[0], bad[0]))
            continue
        if _is_quad_template(o, at0):
            s0, s1 = _cross_signs(old[0]), _cross_signs(cur[0])
            sign0 = 1 if s0[0] > 0 else -1
            if any(x * sign0 <= 0 for x in s1):
                if all(x * sign0 < 0 for x in s1):
                    errors.append(T("%s: Grundriss (Polygon bei 0x%x) hat jetzt die umgekehrte "
                                    "Drehrichtung (gespiegelt). Die Wand würde nicht mehr halten.")
                                  % (name, o.refs[0]))
                else:
                    errors.append(T("%s: Grundriss (Polygon bei 0x%x) ist nicht mehr konvex. Die "
                                    "Wand hätte Lücken.") % (name, o.refs[0]))
        else:
            deltas = {tuple(c[k] - b[k] for k in range(3)) for vo, vc in zip(old, cur) for b, c in zip(vo, vc)}
            if len(deltas) != 1:
                errors.append(T("%s: Die %d Grundriss-Polygone dieser Wand dürfen nur gemeinsam um "
                                "denselben Weg verschoben werden.") % (name, len(o.refs)))
    return errors


def update(original, new):
    """new with every wall bbox shifted by its footprint's move and tree indices rebased."""
    from .gt import Geometry
    at0, at1 = _poly_at(Geometry(original)), _poly_at(Geometry(new))
    secs = spatial.sections(new)
    out = bytearray(new)
    for o in read(original):
        if not o.trees:
            continue
        bb = _new_bbox(o, at0, at1)
        if any(not -32768 <= x <= 32767 for x in bb):
            raise _error("section %d, object %d: wall box leaves the s16 range" % (o.section, o.index))
        struct.pack_into("<hhh", out, o.offset, *bb[:3])
        struct.pack_into("<hhh", out, o.offset + 8, *bb[3:])
        base0 = _base(spatial.sections(original)[o.section])
        base1 = _base(secs[o.section])
        for f, nodes in o.trees.items():
            at = o.offset + struct.unpack_from("<I", original, o.offset + f)[0]

            def rebase(i):
                j = (base0 + 4 * i - base1) // 4
                if not 0 <= j < FREE:
                    raise _error("section %d, object %d: polygon index %d out of range after the move"
                                 % (o.section, o.index, j))
                return j
            for k, (w, fl, a, b) in enumerate(nodes):
                a = rebase(a & 0xFFFF) if (f, k, "a") in o.leaves else a
                b = rebase(b & 0xFFFF) if (f, k, "b") in o.leaves else b
                struct.pack_into("<HHhh", out, at + 8 * k, rebase(w), fl,
                                 a if a < 0x8000 else a - 0x10000, b if b < 0x8000 else b - 0x10000)
    return bytes(out)


def floors(payload):
    return [{"section": o.section, "index": o.index, "z": struct.unpack_from("<h", payload, o.offset + 4)[0]}
            for o in read(payload) if o.type == FLOOR_TYPE]


def set_floors(payload, wanted, errors):
    """Floor heights from track.json; translation z follows by the same amount."""
    out = bytearray(payload)
    allobjs = read(payload)
    objs = {(o.section, o.index): o for o in allobjs if o.type == FLOOR_TYPE}
    boxes = [o for o in allobjs if o.trees]
    if not isinstance(wanted, list):
        errors.append(T("floors muss eine Liste sein."))
        return payload
    for f in wanted:
        vals = [f.get(k) for k in ("section", "index", "z")] if isinstance(f, dict) else [None]
        if not all(isinstance(v, int) and not isinstance(v, bool) for v in vals):
            errors.append(T("Boden %r: Felder section, index, z (ganze Zahlen) nötig.") % (f,))
            continue
        key, z = tuple(vals[:2]), vals[2]
        o = objs.get(key)
        if o is None:
            errors.append(T("Boden Sektion %d, Objekt %d: dort liegt keine Bodenebene.") % key)
            continue
        if not -32768 <= z <= 32767:
            errors.append(T("Boden Sektion %d, Objekt %d: z %d liegt außerhalb -32768..32767.") % (key + (z,)))
            continue
        z0 = struct.unpack_from("<h", out, o.offset + 4)[0]
        lost = [b for b in boxes if b.section == o.section
                and b.bbox[2] - Z_BELOW <= z0 <= b.bbox[5] + Z_ABOVE
                and not b.bbox[2] - Z_BELOW <= z <= b.bbox[5] + Z_ABOVE]
        if lost:
            b = lost[0]
            errors.append(T("Boden Sektion %d, Objekt %d: Bei z %d wirkt die Wand Sektion %d, "
                            "Wand-Objekt %d nicht mehr (sie wirkt für z %d bis %d). Die Wand-Grundrisse "
                            "mit verschieben.") % (key + (z, b.section, b.index, b.bbox[2] - Z_BELOW,
                                                       b.bbox[5] + Z_ABOVE)))
            continue
        t = struct.unpack_from("<i", out, o.offset + 0x2C)[0]
        struct.pack_into("<h", out, o.offset + 4, z)
        struct.pack_into("<i", out, o.offset + 0x2C, t - (z - z0))
    return bytes(out)


# Head of a wall box as all 113 originals with a +0x40 template hold it (NOTES.md, "Strecken-Editor
# Teil 4: Spike"), with the box (+0, +8) and the tree offset (+0x40) zeroed.
BOX_HEAD = bytes.fromhex("000000000000010000000000000000000010000000000000001000000000000000f0cdcd"
                         "000000000000000000000000040000000000000000f000000000000000000000")
MAX_OBJECTS = 1000          # per section; 1000 tested in RATMAZE1 without frame-time change


def _chain_tree(chain, base):
    """Edge chain (NOTES.md, edge table 0x8001ADA0): every node but the last goes on (a = next node)
    when the point is inside its edge and is free (b = -1 leaf) otherwise; the last one is solid
    (a = the polygon index leaf)."""
    tree = []
    for n, (off, kind, k) in enumerate(chain):
        i = (off - base) // 4
        if (off - base) % 4 or not 0 <= i < FREE:
            raise _error("polygon at 0x%x cannot be reached from the polygon base 0x%x" % (off, base))
        flag = (0x40 | k) if kind == 4 else k
        if n < len(chain) - 1:
            tree.append((i, flag | 0x08, n + 1, -1))
        else:
            tree.append((i, flag | 0x1C | (0x80 if kind == 4 else 0), i if i < 0x8000 else i - 0x10000, -1))
    return tree


def add_box(payload, section, chain, bbox):
    """payload with one more type-1 wall box in the section: head BOX_HEAD, box bbox (min x,y,z,
    max x,y,z), a chain tree over chain = [(polygon offset, kind 4 or 0, edge k in its ring)]."""
    if len(chain) < 3:
        raise _error("a wall needs at least 3 edges")
    if any(not -32768 <= v <= 32767 for v in bbox):
        raise _error("wall box %r leaves the s16 range" % (tuple(bbox),))
    base = _base(spatial.sections(payload)[section])
    if base is None:
        raise _error(T("Abschnitt %d der Strecke kann hier kein Hindernis aufnehmen; Hindernis verschieben.") % section)
    head = bytearray(BOX_HEAD)
    struct.pack_into("<hhh", head, 0, *bbox[:3])
    struct.pack_into("<hhh", head, 8, *bbox[3:])
    struct.pack_into("<I", head, 0x40, len(head))
    return add_object(payload, section, head, _chain_tree(chain, base))


def add_object(payload, section, head, nodes):
    """payload with one more object in the section: head (its tree offsets already set; the tree
    starts right behind it), then the tree nodes [(poly, flags, a, b)], appended behind the last
    object (a new object table when the section has none)."""
    s = spatial.sections(payload)[section]
    hdr = s.offset
    cnt = struct.unpack_from("<H", payload, hdr + 0x9E)[0]
    if cnt >= MAX_OBJECTS:
        raise _error("section %d already holds %d objects (limit %d)" % (section, cnt, MAX_OBJECTS))
    obj = bytes(head) + b"".join(struct.pack("<HHhh", *t) for t in nodes)

    ac = struct.unpack_from("<I", payload, hdr + 0xAC)[0]
    b8 = struct.unpack_from("<I", payload, hdr + 0xB8)[0]
    end = hdr + b8 if b8 and (not ac or b8 > ac) else s.end         # objects end here
    if ac:
        tab = hdr + ac
        cut = tab + 4 * cnt                                          # new table entry goes here
    else:
        tab = cut = end                                              # new table right here
    grow1, grow2 = 4, 4 + len(obj)

    def delta(off):
        return 0 if off < cut else grow1 if off < end else grow2

    out = bytearray(payload[:cut]) + b"\0\0\0\0" + payload[cut:end] + obj + payload[end:]
    size = struct.unpack_from("<I", payload, hdr)[0]
    if size:
        struct.pack_into("<I", out, hdr, size + grow2)
    if ac:
        for i in range(cnt):
            rel = struct.unpack_from("<I", payload, tab + 4 * i)[0]
            struct.pack_into("<I", out, tab + 4 * i, tab + rel + delta(tab + rel) - tab)
    else:
        struct.pack_into("<I", out, hdr + 0xAC, tab - hdr)
    struct.pack_into("<I", out, tab + 4 * cnt, end + grow1 - tab)
    if b8 and hdr + b8 >= cut:
        struct.pack_into("<I", out, hdr + 0xB8, b8 + delta(hdr + b8))
    for ci, c in enumerate(s.cells):
        if c:
            struct.pack_into("<I", out, s.table + 4 * ci, c + delta(s.table + c))
    struct.pack_into("<H", out, hdr + 0x9E, cnt + 1)
    if any(r >= cut for o in read(payload) if o.section == section for r in o.refs):
        raise _error("section %d: a wall polygon lies behind the object table" % section)
    return bytes(out)
