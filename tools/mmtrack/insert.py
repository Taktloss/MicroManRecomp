"""Insert polygon records into a chunk-0 section (NOTES.md, "Strecken-Editor Teil 4: Spike").

The new records form one polygon list without a grid cell, placed in front of the section's
object table (or its second grid, or the section end, whichever comes first). Wall trees reach
it through `poly * 4` from the section's polygon base, so it is never drawn. Everything behind
the insert point moves: the section size (+0x00, kept 0 in a last section that holds 0), the
object table (+0xAC) and second grid (+0xB8) offsets, cell entries, and every tree index or
leaf that points at a polygon behind the insert point. Other sections hold only relative
offsets and stay as they are. No other chunk points into chunk 0 (checked on all 41 tracks).
"""
import struct

from . import objects, spatial
from .gt import END, FormatError, TRACK_KINDS
from .sprache import T

FIELDS = (0xAC, 0xB8)


def _u32(p, o):
    return struct.unpack_from("<I", p, o)[0]


def insert_point(payload, section):
    """Absolute payload offset where new lists go in this section."""
    s = spatial.sections(payload)[section]
    cand = [s.offset + _u32(payload, s.offset + f) for f in FIELDS if _u32(payload, s.offset + f)]
    return min(cand + [s.end])


def _body(polys):
    """(group bytes, record offsets within them): one group per kind, kinds in first-appearance order."""
    kinds = []
    for p in polys:
        if p.kind not in kinds:
            kinds.append(p.kind)
    body, where = bytearray(), {}
    for k in kinds:
        group = [i for i, p in enumerate(polys) if p.kind == k]
        body += struct.pack("<HH", k, len(group))
        for i in group:
            if len(polys[i].raw) != TRACK_KINDS[k][0]:
                raise FormatError("polygon record (kind %d) is %d bytes" % (k, len(polys[i].raw)))
            where[i] = len(body)
            body += polys[i].raw
    return body, [where[i] for i in range(len(polys))]


def _splice(payload, section, at, body, cell=None):
    """payload with body inserted at absolute offset at inside the section. Moves what lies
    behind: section size, FIELDS, cell entries and every tree index or leaf behind at; with cell,
    that (empty) cell then points at the new list at `at`. The polygon base must stay reachable:
    tree indices and leaves stay under FREE (the game reads them unsigned: 10 116 original
    leaves are over 0x7FFF), else FormatError."""
    s = spatial.sections(payload)[section]
    base = objects._base(s)
    n = len(body)
    out = bytearray(payload[:at]) + body + payload[at:]
    hdr = s.offset
    size = _u32(payload, hdr)
    if size:
        struct.pack_into("<I", out, hdr, size + n)
    for f in FIELDS:
        v = _u32(payload, hdr + f)
        if v and hdr + v >= at:
            struct.pack_into("<I", out, hdr + f, v + n)
    for ci, c in enumerate(s.cells):
        if c and s.table + c >= at:
            struct.pack_into("<I", out, s.table + 4 * ci, c + n)
    if cell is not None:
        struct.pack_into("<I", out, s.table + 4 * cell, at - s.table)

    def moved(i):
        """Tree index i (from base) after the insert."""
        return i + n // 4 if base + 4 * i >= at else i

    for o in objects.read(payload):
        if o.section != section or not o.trees:
            continue
        obj = o.offset + (n if o.offset >= at else 0)
        for f, nodes in o.trees.items():
            tree = obj + _u32(payload, o.offset + f)
            for k, (w, fl, a, b) in enumerate(nodes):
                if (f, k, "a") in o.leaves:
                    a = moved(a & 0xFFFF)
                if (f, k, "b") in o.leaves:
                    b = moved(b & 0xFFFF)
                w = moved(w)
                over = [v for v, leaf in ((w, True), (a, (f, k, "a") in o.leaves), (b, (f, k, "b") in o.leaves))
                        if leaf and v >= objects.FREE]
                if over:
                    raise FormatError(T("Sektion %d: Polygon %d läge zu weit hinter der ersten Liste "
                                        "(Grenze %d); zu viele neue Flächen in dieser Sektion")
                                      % (section, over[0], objects.FREE - 1))
                struct.pack_into("<HHhh", out, tree + 8 * k, w, fl,
                                 a if a < 0x8000 else a - 0x10000, b if b < 0x8000 else b - 0x10000)
    return bytes(out)


NO_ROOM = T("Abschnitt %d der Strecke kann hier kein Hindernis aufnehmen; Hindernis verschieben.")


def add_polys(payload, section, polys):
    """(new payload, payload offsets of the inserted records in input order).
    polys: gt.Poly records; one new list without a grid cell (see module docstring)."""
    secs = spatial.sections(payload)
    if not 0 <= section < len(secs):
        raise FormatError("section %d does not exist" % section)
    s = secs[section]
    base = objects._base(s)
    if base is None:
        raise FormatError(NO_ROOM % section)
    at = insert_point(payload, section)
    body, rel = _body(polys)
    offs = [at + r for r in rel]
    for o in offs:
        if (o - base) // 4 >= objects.FREE:
            raise FormatError("section %d: polygon at 0x%x lies too far behind the polygon base "
                              "(index over 0xFFFF)" % (section, o))
    return _splice(payload, section, at, bytes(body) + END), offs


def add_to_cell(payload, section, polys):
    """(new payload, payload offsets of the inserted records) with polys drawn by the game: they
    go into the grid cell of their vertex centre (NOTES.md, "Teil 5: Spike"). An occupied cell's
    list gets them as new groups in front of its end mark; an empty cell gets a new list, in
    front of the old base list when the cell comes first in table order (it becomes the base),
    else at the insert point. The list's centre stays in its cell: the centre of the new
    vertices is in it, and so is every mix with the old ones (cells are convex)."""
    secs = spatial.sections(payload)
    if not 0 <= section < len(secs):
        raise FormatError("section %d does not exist" % section)
    s = secs[section]
    if not s.cells:
        raise FormatError(T("Sektion %d hat kein Raster; dort lässt sich nichts Sichtbares einhängen") % section)
    verts = [v for p in polys for v in p.vertices]
    if not verts:
        raise FormatError("no polygons to attach")
    centre = tuple(sum(v[k] for v in verts) / len(verts) for k in range(3))
    ci = s.cell_of(centre)
    body, rel = _body(polys)
    if s.cells[ci]:
        q = s.table + s.cells[ci]
        while payload[q:q + 4] != END:
            k, n = struct.unpack_from("<HH", payload, q)
            q += 4 + n * TRACK_KINDS[k][0]
        return _splice(payload, section, q, bytes(body)), [q + r for r in rel]
    first = next((i for i, c in enumerate(s.cells) if c), None)
    at = s.table + s.cells[first] if first is not None and ci < first else insert_point(payload, section)
    return _splice(payload, section, at, bytes(body) + END, cell=ci), [at + r for r in rel]
