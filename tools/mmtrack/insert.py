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

FIELDS = (0xAC, 0xB8)


def _u32(p, o):
    return struct.unpack_from("<I", p, o)[0]


def insert_point(payload, section):
    """Absolute payload offset where new lists go in this section."""
    s = spatial.sections(payload)[section]
    cand = [s.offset + _u32(payload, s.offset + f) for f in FIELDS if _u32(payload, s.offset + f)]
    return min(cand + [s.end])


def add_polys(payload, section, polys):
    """(new payload, payload offsets of the inserted records in input order).
    polys: gt.Poly records; one group per kind, kinds in first-appearance order."""
    secs = spatial.sections(payload)
    if not 0 <= section < len(secs):
        raise FormatError("section %d does not exist" % section)
    s = secs[section]
    base = objects._base(s)
    if base is None:
        raise FormatError("section %d has no polygon lists; a wall polygon cannot be referenced there"
                          % section)
    at = insert_point(payload, section)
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
            where[i] = at + len(body)
            body += polys[i].raw
    body += END
    n = len(body)
    offs = [where[i] for i in range(len(polys))]
    for o in offs:
        if (o - base) // 4 >= objects.FREE:
            raise FormatError("section %d: polygon at 0x%x lies too far behind the polygon base "
                              "(index over 0xFFFF)" % (section, o))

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
                struct.pack_into("<HHhh", out, tree + 8 * k, moved(w), fl,
                                 a if a < 0x8000 else a - 0x10000, b if b < 0x8000 else b - 0x10000)
    return bytes(out), offs
