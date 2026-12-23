"""Circuit files (MANIACS/TRACK/*.GT): MUNG container -> entries -> chunk chains.

Every byte is kept: chunks the editor does not understand stay raw, and chunk 0 (world
polygons) is split into polygon list chains and the raw bytes between them (the spatial
index, header). write(read(x)) == x for every circuit on the disc (`python3 -m tools.mmtrack check`).

Polygon layouts: tools/mm_model.py (TRACK_KINDS, docstring)."""
import struct
from dataclasses import dataclass, field

import mung
from mm_model import TRACK_KINDS

END = b"\xff\xff\xff\xff"


class FormatError(Exception):
    pass


@dataclass
class Chunk:
    type: int
    count: int
    payload: bytes

    def encode(self):
        return struct.pack("<iII", self.type, self.count, 12 + len(self.payload)) + self.payload


class Poly:
    """One world polygon record; raw is the record as stored (edits write into it)."""

    def __init__(self, kind, raw):
        self.kind = kind
        self.raw = bytearray(raw)
        self.size, self.nv, self.nc, self.textured = TRACK_KINDS[kind]

    @property
    def vertices(self):
        return [struct.unpack_from("<hhh", self.raw, 8 * i) for i in range(self.nv)]

    @vertices.setter
    def vertices(self, pts):
        if len(pts) != self.nv:
            raise ValueError("kind %d has %d vertices, got %d" % (self.kind, self.nv, len(pts)))
        for i, p in enumerate(pts):
            struct.pack_into("<hhh", self.raw, 8 * i, *p)

    @property
    def normal(self):
        return struct.unpack_from("<hhh", self.raw, 8 * self.nv)

    @normal.setter
    def normal(self, n):
        struct.pack_into("<hhh", self.raw, 8 * self.nv, *n)

    def _ncolors(self):
        """Colours stored in the record (gouraud kinds 16/20 keep their last one elsewhere)."""
        room = self.size - 8 * self.nv - 8 - (8 if self.textured else 0)
        return max(0, min(self.nc, room // 4))

    @property
    def colors(self):
        o = 8 * self.nv + 8
        return [tuple(self.raw[o + 4 * i:o + 4 * i + 3]) for i in range(self._ncolors())]

    @colors.setter
    def colors(self, cols):
        if len(cols) != self._ncolors():
            raise ValueError("kind %d stores %d colours, got %d" % (self.kind, self._ncolors(), len(cols)))
        o = 8 * self.nv + 8
        for i, c in enumerate(cols):
            self.raw[o + 4 * i:o + 4 * i + 3] = bytes(c)

    @property
    def surface_flags(self):
        """Surface word, u16 at +0x1E for every kind (the padding of vertex 3)."""
        return struct.unpack_from("<H", self.raw, 0x1E)[0]

    @surface_flags.setter
    def surface_flags(self, v):
        struct.pack_into("<H", self.raw, 0x1E, v)

    @property
    def surface(self):
        """(A, B): A = bits 0-5, B = bits 6-11 of surface_flags (bits 12-15 kept on write)."""
        f = self.surface_flags
        return (f & 63, (f >> 6) & 63)

    @surface.setter
    def surface(self, ab):
        a, b = ab
        if not (0 <= a < 64 and 0 <= b < 64):
            raise ValueError("surface A and B must be 0..63")
        self.surface_flags = (self.surface_flags & 0xF000) | (b << 6) | a

    @property
    def surface_group(self):
        """bits 14-15 * 64 + bits 6-11 of surface_flags, as tools/mm_model.py groups them.
        Meaning not confirmed (NOTES.md). The word sits at +0x1E for triangles and quads
        alike (earlier code read quads at +0x26 and so always saw 0); bits 0-5 and
        6-11 are set on some polygons, 0xC000 on most."""
        f = self.surface_flags
        return (f >> 14) * 64 + ((f >> 6) & 63)

    @surface_group.setter
    def surface_group(self, g):
        if not 0 <= g < 256:
            raise ValueError("surface group must be 0..255")
        f = self.surface_flags & ~0xCFC0
        self.surface_flags = f | ((g >> 6) << 14) | ((g & 63) << 6)

    def _tex(self):
        if not self.textured:
            return None
        return 8 * self.nv + 8 + 4 * self.nc

    @property
    def clut(self):
        o = self._tex()
        return None if o is None else struct.unpack_from("<H", self.raw, o + 2)[0]

    @property
    def tpage(self):
        o = self._tex()
        return None if o is None else struct.unpack_from("<H", self.raw, o + 6)[0]

    @property
    def uv(self):
        o = self._tex()
        if o is None:
            return None
        r = self.raw
        out = [(r[o], r[o + 1]), (r[o + 4], r[o + 5]), (r[6], r[7])]
        if self.nv == 4:
            out.append((r[14], r[15]))
        return out

    @uv.setter
    def uv(self, uvs):
        o = self._tex()
        if o is None or len(uvs) != self.nv:
            raise ValueError("kind %d takes %d UVs" % (self.kind, self.nv if o is not None else 0))
        places = [o, o + 4, 6, 14][:self.nv]
        for q, (u, v) in zip(places, uvs):
            self.raw[q], self.raw[q + 1] = u, v


@dataclass
class PolyList:
    """A chain of {u16 kind, u16 count, records} groups ended by FFFF FFFF."""
    start: int
    groups: list = field(default_factory=list)      # [(kind, [Poly])]
    size: int = None                                # encoded size as read; None for new lists

    def encode(self):
        if self.size is not None:
            counts = sum(4 + len(g) * TRACK_KINDS[k][0] for k, g in self.groups) + 4
            if counts != self.size:
                raise FormatError("polygon list at 0x%x: polygon or group count changed; adding or "
                                  "removing polygons is not supported yet" % self.start)
        out = []
        for kind, polys in self.groups:
            out.append(struct.pack("<HH", kind, len(polys)))
            for p in polys:
                if len(p.raw) != p.size:
                    raise FormatError("polygon record (kind %d) is %d bytes, must stay %d"
                                      % (p.kind, len(p.raw), p.size))
                out.append(bytes(p.raw))
        return b"".join(out) + END


def _record_ok(data, kind, r):
    size, nv, nc, _ = TRACK_KINDS[kind]
    if nc == 0:                     # invisible: the normal must be unit length (4096)
        nx, ny, nz = struct.unpack_from("<hhh", data, r + nv * 8)
        return abs((nx * nx + ny * ny + nz * nz) ** 0.5 - 4096) <= 80
    return 0x20 <= data[r + nv * 8 + 8 + 3] <= 0x3F


def _group_start(data, q, end):
    """(kind, n) when a plausible polygon group starts at q, else None."""
    if q + 4 > end:
        return None
    kind, n = struct.unpack_from("<HH", data, q)
    if kind not in TRACK_KINDS or n == 0:
        return None
    if q + 4 + TRACK_KINDS[kind][0] > end or not _record_ok(data, kind, q + 4):
        return None
    return kind, n


def _chain(data, q, end, base):
    """Parse a polygon chain at q: (PolyList, end) or None when q does not start a clean chain.
    Used for lists the spatial index does not point at (heuristic, as tools/mm_model.py)."""
    if not _group_start(data, q, end):
        return None
    pl = PolyList(q - base)
    while q + 4 <= end:
        if data[q:q + 4] == END:
            pl.size = q + 4 - pl.start - base
            return pl, q + 4
        g = _group_start(data, q, end)
        if not g:
            return None
        kind, n = g
        size = TRACK_KINDS[kind][0]
        if q + 4 + n * size > end:
            return None
        recs = []
        for i in range(n):
            r = q + 4 + i * size
            if not _record_ok(data, kind, r):
                return None
            recs.append(Poly(kind, data[r:r + size]))
        pl.groups.append((kind, recs))
        q += 4 + n * size
    return None


def _indexed_list(data, q, end, known=()):
    """A list the spatial index points at: must parse up to its end mark without running into
    another indexed list, else FormatError."""
    pl, start = PolyList(q), q
    while True:
        hit = next((k for k in known if start < k < q + 4), None)
        if hit is not None:
            raise FormatError("polygon list at 0x%x runs into the indexed list at 0x%x" % (start, hit))
        if q + 4 > end:
            raise FormatError("polygon list at 0x%x runs past the section end (0x%x)" % (start, end))
        if data[q:q + 4] == END:
            pl.size = q + 4 - start
            return pl, q + 4
        kind, n = struct.unpack_from("<HH", data, q)
        if kind not in TRACK_KINDS:
            raise FormatError("polygon list at 0x%x: unknown kind %d at 0x%x" % (start, kind, q))
        size = TRACK_KINDS[kind][0]
        if q + 4 + n * size > end:
            raise FormatError("polygon list at 0x%x: group at 0x%x (%d x kind %d) runs past 0x%x"
                              % (start, q, n, kind, end))
        pl.groups.append((kind, [Poly(kind, data[q + 4 + i * size:q + 4 + (i + 1) * size])
                                 for i in range(n)]))
        q += 4 + n * size
        if next((k for k in known if start < k < q), None) is not None:
            raise FormatError("polygon list at 0x%x: group ending at 0x%x covers another indexed list"
                              % (start, q))


class Geometry:
    """Chunk 0 payload: [bytes | PolyList] in file order. Lists the spatial index points at
    (spatial.py) are authoritative; elsewhere lists are found heuristically."""

    def __init__(self, payload):
        from . import spatial
        known = {}
        for sec in spatial.sections(payload):
            for q in sec.list_starts():
                known[q] = sec.end
        starts = sorted(known)
        for k in starts:
            if k % 4:
                raise FormatError("spatial index points at 0x%x, not 4-byte aligned" % k)
        self.segments = []
        raw_from, q, end = 0, 0, len(payload)
        while q < end - 4:
            if q in known:
                c = _indexed_list(payload, q, known[q], starts)
            else:
                c = _chain(payload, q, end, 0)
                nxt = next((k for k in starts if k > q), None)
                if c and nxt is not None and c[1] > nxt:
                    c = None                    # would swallow a list the index points at
            if not c:
                q += 4
                continue
            if q > raw_from:
                self.segments.append(bytes(payload[raw_from:q]))
            self.segments.append(c[0])
            q = raw_from = c[1]
        if raw_from < end:
            self.segments.append(bytes(payload[raw_from:]))
        found = {pl.start for pl in self.lists()}
        for k in starts:
            if k not in found:
                raise FormatError("spatial index points at 0x%x, no polygon list starts there" % k)

    def lists(self):
        return [s for s in self.segments if isinstance(s, PolyList)]

    def polys(self):
        return [p for pl in self.lists() for _, g in pl.groups for p in g]

    def encode(self):
        return b"".join(s if isinstance(s, bytes) else s.encode() for s in self.segments)


NODE = struct.Struct("<hhhHHhIHH")


@dataclass
class RacingNode:
    """Chunk 9, 20 bytes per node. Evidence: NOTES.md, Strecken-Editor.
    x, y, z: the line the computer drivers follow (moving nodes moves their path).
    next: index of the following node (every circuit's nodes form one cycle).
    distance: track distance from the start; node 0 holds the lap length.
    a, b, w1, w2: not confirmed (a is 0/1; b is -1 or a second node index at forks;
    w1 is always 4096, w2 nearly always). Kept as read."""
    x: int
    y: int
    z: int
    a: int
    next: int
    b: int
    distance: int
    w1: int
    w2: int


class Track:
    def __init__(self, container, entries, tails):
        self.container = container      # mung.parse() result (vram/sound blocks, tiles, slack)
        self.entries = entries          # per MUNG entry: [Chunk] of its data block
        self.tails = tails              # per entry: bytes after the chunk chain (the -1 end)

    def chunk(self, entry, ctype):
        hits = [c for c in self.entries[entry] if c.type == ctype]
        if len(hits) != 1:
            raise FormatError("entry %d has %d chunks of type %d" % (entry, len(hits), ctype))
        return hits[0]

    def geometry(self, entry):
        return Geometry(self.chunk(entry, 0).payload)

    def set_geometry(self, entry, geo):
        self.chunk(entry, 0).payload = geo.encode()

    def racing_line(self, entry=0):
        c = self.chunk(entry, 9)
        if len(c.payload) != NODE.size * c.count:
            raise FormatError("chunk 9: %d bytes for %d nodes" % (len(c.payload), c.count))
        return [RacingNode(*NODE.unpack_from(c.payload, NODE.size * i)) for i in range(c.count)]

    def set_racing_line(self, nodes):
        """Writes the line into every entry (both MUNG entries carry the same chunk 9)."""
        payload = b"".join(NODE.pack(n.x, n.y, n.z, n.a, n.next, n.b, n.distance, n.w1, n.w2) for n in nodes)
        for e in range(len(self.entries)):
            c = self.chunk(e, 9)
            c.payload, c.count = payload, len(nodes)


def read(data, name="circuit"):
    try:
        c = mung.parse(data, name)
    except mung.InputError as e:
        raise FormatError(str(e))
    entries, tails = [], []
    for i, (_, _, d) in enumerate(c["blocks"]):
        chunks, off = [], 0
        for t, cnt, o, ln in mung.data_chunks(d):
            if o != off:
                raise FormatError("%s entry %d: chunk chain gap at 0x%x" % (name, i, off))
            if o + ln > len(d):
                raise FormatError("%s entry %d: chunk type %d at 0x%x is 0x%x bytes, past the block end 0x%x"
                                  % (name, i, t, o, ln, len(d)))
            chunks.append(Chunk(t, cnt, bytes(d[o + 12:o + ln])))
            off = o + ln
        for ch in chunks:
            if ch.type == 0:
                try:
                    Geometry(ch.payload)
                except FormatError as e:
                    raise FormatError("%s entry %d chunk 0: %s" % (name, i, e))
        entries.append(chunks)
        tails.append(bytes(d[off:]))
    return Track(c, entries, tails)


def write(t):
    blocks = []
    for (v, s, _), chunks, tail in zip(t.container["blocks"], t.entries, t.tails):
        blocks.append((v, s, b"".join(ch.encode() for ch in chunks) + tail))
    return mung.build(t.container["version"], blocks, t.container["tiles"], t.container["slack"])
