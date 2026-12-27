"""Spatial index of chunk 0 (NOTES.md, "Räumlicher Index").

Chunk 0 is a chain of sections. Each section header (0xCC bytes) holds:
  +0x00 u32 section size (offset to the next section; the last one may hold 0)
  +0x08 u32 nx, ny, nz       grid size in cells of 2048 units
  +0x18 u32 cell table offset (from the section start)
  +0x3C 9 x s16 rotation, +0x50 3 x s32 translation: world -> section-local (4096 = 1.0)
The cell table has nx*ny*nz u32 entries, index ix + iy*nx + iz*nx*ny; each is the offset of
one polygon list from the table start, 0 = empty. A list sits in the cell that holds the mean of
all its vertices, transformed to section-local, divided by 2048 (floored) and clamped to the grid.
That rule rebuilds all 5784 cells of the 41 PAL tracks exactly.
"""
import math
import struct
from dataclasses import dataclass, field

CELL = 2048
HEADER = 0xCC


def far(p, q):
    """Distance of two points. Not math.dist or hypot, nor sum: these may round differently on another computer or in
    another Python."""
    total = 0
    for a, b in zip(p, q):
        total += (b - a) * (b - a)
    return math.sqrt(total)


def _error(msg):
    from .gt import FormatError
    return FormatError(msg)


@dataclass
class Section:
    offset: int
    end: int
    dims: tuple
    table: int                      # absolute offset of the cell table, 0 when no grid
    rotation: tuple
    translation: tuple
    cells: list = field(default_factory=list)

    def list_starts(self):
        return sorted(self.table + c for c in self.cells if c)

    def to_local(self, p):
        r, t = self.rotation, self.translation
        return [(r[3 * i] * p[0] + r[3 * i + 1] * p[1] + r[3 * i + 2] * p[2]) / 4096 + t[i]
                for i in range(3)]

    def cell_of(self, point):
        """Cell index for a world point (clamped to the grid)."""
        loc = self.to_local(point)
        g = [min(max(int(loc[k] // CELL), 0), self.dims[k] - 1) for k in range(3)]
        nx, ny, _ = self.dims
        return g[0] + g[1] * nx + g[2] * nx * ny


def sections(payload):
    """Walk the section chain; FormatError (with offset) on an inconsistent header."""
    out, off, n = [], 0, len(payload)
    while off < n:
        if off + HEADER > n:
            raise _error("section header at 0x%x runs past the chunk end (0x%x)" % (off, n))
        size = struct.unpack_from("<I", payload, off)[0]
        end = n if size == 0 else off + size
        if end > n or end < off + HEADER:
            raise _error("section at 0x%x: size 0x%x does not fit the chunk (0x%x)" % (off, size, n))
        dims = struct.unpack_from("<III", payload, off + 8)
        count = dims[0] * dims[1] * dims[2]
        rot = struct.unpack_from("<9h", payload, off + 0x3C)
        trans = struct.unpack_from("<3i", payload, off + 0x50)
        s = Section(off, end, dims, 0, rot, trans)
        if count:
            s.table = off + struct.unpack_from("<I", payload, off + 0x18)[0]
            if s.table < off + HEADER or s.table + 4 * count > end:
                raise _error("section at 0x%x: cell table at 0x%x (%d cells) outside the section"
                             % (off, s.table, count))
            s.cells = list(struct.unpack_from("<%dI" % count, payload, s.table))
            for c in s.cells:
                if c and not s.table + 4 * count <= s.table + c < end:
                    raise _error("section at 0x%x: cell points to 0x%x outside the section"
                                 % (off, s.table + c))
        out.append(s)
        off = end
    return out


@dataclass
class SpatialIndex:
    payload: bytes
    sections: list

    def encode(self):
        out = bytearray(self.payload)
        for s in self.sections:
            if s.cells:
                struct.pack_into("<%dI" % len(s.cells), out, s.table, *s.cells)
        return bytes(out)


def decode(geo):
    p = geo.encode()
    return SpatialIndex(p, sections(p))


def build(geo):
    """Chunk-0 payload with every cell table recomputed from the lists' current vertices. Lists that no cell names
    (insert.add_polys, base.py) still have none; the original tracks have no such lists."""
    idx = decode(geo)
    lists = geo.lists()
    for s in idx.sections:
        if not s.cells:
            continue
        cells, listed = [0] * len(s.cells), set(s.list_starts())
        for pl in lists:
            if pl.start not in listed:
                continue
            verts = [v for _, g in pl.groups for p in g for v in p.vertices]
            if not verts:
                continue
            mean = [sum(v[k] for v in verts) / len(verts) for k in range(3)]
            ci = s.cell_of(mean)
            if cells[ci]:
                raise _error("section at 0x%x: lists at 0x%x and 0x%x both fall into cell %d"
                             % (s.offset, s.table + cells[ci], pl.start, ci))
            cells[ci] = pl.start - s.table
        s.cells = cells
    return idx.encode()
