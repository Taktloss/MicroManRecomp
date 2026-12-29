"""PS1 VRAM of a circuit (MUNG VRAM blocks, tools/mung.py) and its palette textures.

Each entry's VRAM block is a run of 2048-byte tiles of 32x32 halfwords; the container's tile
list (spanning all entries in order) says where each goes: x = (t & 0xFF) * 32,
y = (t >> 8) * 32. A texture is (tpage, clut): page x = (tp & 15) * 64, y = ((tp >> 4) & 1) * 256,
mode (tp >> 7) & 3 (0 = 4-bit, 1 = 8-bit, 2 = 15-bit); CLUT x = (clut & 63) * 16,
y = (clut >> 6) & 511. Colour 0 is transparent.
"""
import struct

W, H, TILE = 1024, 512, 2048


def _tile_xy(t):
    return (t & 0xFF) * 32, (t >> 8) * 32


def _entry_tiles(c):
    out, ti = [], 0
    for v, _, _ in c["blocks"]:
        n = len(v) // TILE
        out.append(c["tiles"][ti:ti + n])
        ti += n
    return out


def texture_key(poly):
    return None if poly.tpage is None else (poly.tpage, poly.clut)


def tiles_of(poly):
    """(tiles its picture lies in, tiles of its palette) of a face with a texture."""
    us, vs = zip(*poly.uv)
    x0, y0, mode = (poly.tpage & 15) * 64, (poly.tpage >> 4 & 1) * 256, poly.tpage >> 7 & 3
    per = {0: 4, 1: 2}.get(mode, 1)
    cx, cy, wide = (poly.clut & 63) * 16, poly.clut >> 6 & 511, {0: 16, 1: 256}.get(mode, 0)
    return ({y << 8 | x for y in range((y0 + min(vs)) // 32, (y0 + max(vs)) // 32 + 1)
             for x in range((x0 + min(us) // per) // 32, (x0 + max(us) // per) // 32 + 1)},
            {cy // 32 << 8 | x for x in range(cx // 32, (cx + wide + 31) // 32)})


def rect_for(uv_sets):
    """Bounding box (u, v, w, h) of all UVs, in texels of the texture page."""
    us = [u for uvs in uv_sets for u, _ in uvs]
    vs = [v for uvs in uv_sets for _, v in uvs]
    return min(us), min(vs), max(us) - min(us) + 1, max(vs) - min(vs) + 1


def _ge0(c, s, lo, hi):
    """[a, b] of the integers u in [lo, hi] with c - s * u >= 0 (empty: a > b)."""
    if s > 0:
        return lo, min(hi, c // s)
    if s < 0:
        return max(lo, -(c // -s)), hi
    return (lo, hi) if c >= 0 else (lo, lo - 1)


def _row(fs, lo, hi):
    """Ranges of u in [lo, hi] where all the linear functions c - s * u of fs are >= 0, or all
    are <= 0 (a point inside the triangle or on its edge)."""
    out = []
    for sign in (1, -1):
        a, b = lo, hi
        for c, s in fs:
            a2, b2 = _ge0(sign * c, sign * s, lo, hi)
            a, b = max(a, a2), min(b, b2)
        if a <= b:
            out.append((a, b))
    return out


def coverage(uv_sets):
    """Texels (u, v) the UV triangles reach (quads: triangles 0-1-2 and 1-2-3, as the GPU
    draws them). Conservative: a texel counts when its centre or a corner is inside.

    Exact integer form of the per-texel test: an edge function is linear, so along a texel row
    the corners (and, doubled, the centres) that pass it form ranges; the texel row is the
    union of those ranges. Same triangles count once."""
    out = set()
    tris = set()
    for uvs in uv_sets:
        pts = [tuple(p) for p in uvs]
        tris.add(tuple(pts[:3]))
        if len(pts) == 4:
            tris.add(tuple(pts[1:4]))
    for a, b, c in tris:
        out.update((a, b, c))
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if not area:
            continue
        # w(px, py) = ey * py - ex * px + k for the edges a-b, b-c, c-a
        edges = []
        for p, q in ((a, b), (b, c), (c, a)):
            ey, ex = q[0] - p[0], q[1] - p[1]
            edges.append((ey, ex, -ey * p[1] + ex * p[0]))
        u0, u1 = min(a[0], b[0], c[0]), max(a[0], b[0], c[0])
        for v in range(min(a[1], b[1], c[1]), max(a[1], b[1], c[1]) + 1):
            # corners on the lines v and v + 1 (u in [u0, u1 + 1]); centres doubled:
            # w(u, v) + w(u + 1, v + 1) = 2 * (ey * v + k) + ey - ex - 2 * ex * u
            lo = _row([(ey * v + k, ex) for ey, ex, k in edges], u0, u1 + 1)
            hi = _row([(ey * (v + 1) + k, ex) for ey, ex, k in edges], u0, u1 + 1)
            mid = _row([(2 * (ey * v + k) + ey - ex, 2 * ex) for ey, ex, k in edges], u0, u1)
            rs = mid + [(x, y) for x, y in lo + hi] + [(x - 1, y - 1) for x, y in lo + hi]
            rs.sort()
            ca, cb = None, None
            for x, y in rs:
                x, y = max(x, u0), min(y, u1)
                if x > y:
                    continue
                if ca is not None and x <= cb + 1:
                    cb = max(cb, y)
                    continue
                if ca is not None:
                    out.update((u, v) for u in range(ca, cb + 1))
                ca, cb = x, y
            if ca is not None:
                out.update((u, v) for u in range(ca, cb + 1))
    return out


def _to_rgba(c):
    if c == 0:
        return (0, 0, 0, 0)
    return ((c & 31) * 255 // 31, ((c >> 5) & 31) * 255 // 31, ((c >> 10) & 31) * 255 // 31, 255)


class Vram:
    def __init__(self, data, covered):
        self.data = bytearray(data)
        self.covered = covered            # tiles loaded from entry 0
        self.protected = set()            # halfwords (x, y) that hold a palette: never painted

    def protect(self, keys):
        """Mark the CLUT rows of these textures as untouchable (a UV box may cover them)."""
        for tp, clut in keys:
            _, _, mode, cx, cy = self._page((tp, clut))
            if mode in (0, 1):
                self.protected.update((cx + i, cy) for i in range(16 if mode == 0 else 256))

    @classmethod
    def from_container(cls, c, entry=0):
        data = bytearray(W * H * 2)
        tiles = _entry_tiles(c)[entry]
        blk = c["blocks"][entry][0]
        for k, t in enumerate(tiles):
            x0, y0 = _tile_xy(t)
            for r in range(32):
                o = ((y0 + r) * W + x0) * 2
                data[o:o + 64] = blk[k * TILE + r * 64:k * TILE + (r + 1) * 64]
        return cls(data, set(tiles))

    @classmethod
    def from_track(cls, t):
        return cls.from_container(t.container)

    def to_container(self, c):
        """Write every loaded tile back into every entry that carries it."""
        blocks = []
        for (v, s, d), tiles in zip(c["blocks"], _entry_tiles(c)):
            v = bytearray(v)
            for k, t in enumerate(tiles):
                if t not in self.covered:
                    continue
                x0, y0 = _tile_xy(t)
                for r in range(32):
                    o = ((y0 + r) * W + x0) * 2
                    v[k * TILE + r * 64:k * TILE + (r + 1) * 64] = self.data[o:o + 64]
            blocks.append((bytes(v), s, d))
        c["blocks"] = blocks

    def to_track(self, t):
        self.to_container(t.container)

    def _hw(self, x, y):
        return struct.unpack_from("<H", self.data, ((y & 511) * W + (x & 1023)) * 2)[0]

    def _set_hw(self, x, y, v):
        struct.pack_into("<H", self.data, ((y & 511) * W + (x & 1023)) * 2, v)

    @staticmethod
    def _page(key):
        tp, clut = key
        return (tp & 15) * 64, ((tp >> 4) & 1) * 256, (tp >> 7) & 3, (clut & 63) * 16, (clut >> 6) & 511

    def _index(self, key, u, v):
        bx, by, mode, _, _ = self._page(key)
        if mode == 0:
            return (self._hw(bx + u // 4, by + v) >> ((u & 3) * 4)) & 15
        if mode == 1:
            return (self._hw(bx + u // 2, by + v) >> ((u & 1) * 8)) & 255
        return None

    def _colour(self, key, u, v):
        bx, by, mode, cx, cy = self._page(key)
        i = self._index(key, u, v)
        return self._hw(bx + u, by + v) if i is None else self._hw(cx + i, cy)

    def read_texture(self, key, rect):
        u0, v0, w, h = rect
        bx, by, mode, cx, cy = self._page(key)
        if mode > 1:
            return [[_to_rgba(self._colour(key, u0 + x, v0 + y)) for x in range(w)] for y in range(h)]
        bits, per = (4, 4) if mode == 0 else (8, 2)             # of a texel, texels in a halfword
        colours, first = [_to_rgba(self._hw(cx + i, cy)) for i in range(1 << bits)], u0 // per
        places = [(u // per - first, u % per * bits) for u in range(u0, u0 + w)]
        out, last = [], (1 << bits) - 1
        for v in range(v0, v0 + h):
            row = [self._hw(bx + first + i, by + v) for i in range(places[-1][0] + 1)]
            out.append([colours[row[i] >> shift & last] for i, shift in places])
        return out

    def _in_tiles(self, x0, y0, x1, y1):
        """Halfword rectangle [x0,x1) x [y0,y1) lies fully in tiles of this circuit."""
        have = {_tile_xy(t) for t in self.covered}
        return all((tx, ty) in have for ty in range(y0 // 32 * 32, y1, 32)
                   for tx in range(x0 // 32 * 32, x1, 32))

    def editable(self, key, rect):
        """Texels and CLUT of this texture area belong to the circuit's own VRAM."""
        u0, v0, w, h = rect
        bx, by, mode, cx, cy = self._page(key)
        per = 4 if mode == 0 else 2 if mode == 1 else 1
        n = 16 if mode == 0 else 256
        return (self._in_tiles(bx + u0 // per, by + v0, bx + (u0 + w - 1) // per + 1, by + v0 + h)
                and (mode == 2 or self._in_tiles(cx, cy, cx + n, cy + 1)))

    def halfword_of(self, key, u, v):
        bx, by, mode, _, _ = self._page(key)
        per = 4 if mode == 0 else 2 if mode == 1 else 1
        return ((bx + u // per) & 1023, (by + v) & 511)

    def write_texture(self, key, rect, rows, covered=None):
        """Pixels -> nearest palette colour (ties: lowest index); alpha < 128 -> colour 0.
        Texels whose colour already matches keep their index (duplicate palette colours)."""
        u0, v0, w, h = rect
        if len(rows) != h or any(len(r) != w for r in rows):
            raise ValueError("texture %04x_%04x must be %dx%d pixels" % (key[0], key[1], w, h))
        bx, by, mode, cx, cy = self._page(key)
        if mode not in (0, 1):
            raise ValueError("texture %04x_%04x: 15-bit textures are not supported yet" % key)
        if not self.editable(key, rect):
            raise ValueError("texture %04x_%04x: texels or palette are outside this circuit's VRAM "
                             "(shared VRAM, not editable)" % key)
        n = 16 if mode == 0 else 256
        pal = [_to_rgba(self._hw(cx + i, cy)) for i in range(n)]
        for y, row in enumerate(rows):
            for x, px in enumerate(row):
                u, v = u0 + x, v0 + y
                if covered is not None and (u, v) not in covered:
                    continue
                want = (0, 0, 0, 0) if px[3] < 128 else tuple(px[:3]) + (255,)
                if pal[self._index(key, u, v)] == want:
                    continue
                if want[3] == 0:
                    cand = [i for i in range(n) if pal[i][3] == 0]
                    if not cand:
                        raise ValueError("texture %04x_%04x: palette has no transparent colour" % key)
                    idx = cand[0]
                else:
                    idx = min((i for i in range(n) if pal[i][3]),
                              key=lambda i: (sum((a - b) ** 2 for a, b in zip(pal[i][:3], want[:3])), i))
                if mode == 0:
                    hx, sh, mask = bx + u // 4, (u & 3) * 4, 15
                else:
                    hx, sh, mask = bx + u // 2, (u & 1) * 8, 255
                if (hx & 1023, (by + v) & 511) in self.protected:
                    continue
                old = self._hw(hx, by + v)
                self._set_hw(hx, by + v, (old & ~(mask << sh) & 0xFFFF) | (idx << sh))
