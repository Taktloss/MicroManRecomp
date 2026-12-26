"""The ground of a track as the figures stand on it, by point: floor polygons (the leaves of the edge trees
behind +0x3C, all 41 tracks), horizontal planes (type 3) and endless horizontal planes (type 2: normal 4096 up,
z = -(s32 at +8), as far as the game tests the section, 0x80088E70). Planes that stand upright or slope are walls
or not known. Whole numbers only (sections.py uses this for the build)."""
import struct

from . import blocks, gt, objects, spatial

BUCKET = 1024
FINE = 128                  # column looks only at the polygons whose bounds touch this part of a bucket
MIN_UP = 2048               # stored normal z of 4096: at most 60 degrees steep
SIDE = 490                  # the game tests a section this far around its corners in x/y


class Ground:
    def __init__(self, payload):
        secs = spatial.sections(payload)
        polys = objects._poly_at(gt.Geometry(payload))
        self.planes = [(z, sec, x0, y0, x1, y1) for sec, z, x0, y0, x1, y1 in blocks.floors_xy(payload)]
        self.buckets = {}               # {(x, y) // BUCKET: [(ring, normal, section, surface type)]}
        self.fine = {}                  # {(x, y) // FINE: [(bounds x0, y0, x1, y1) + what is in the bucket]}
        self.columns = {}
        for o in objects.read(payload):
            sec = secs[o.section]
            if o.type == 2:
                normal = struct.unpack_from("<3h", payload, o.offset)
                if normal == (0, 0, -4096):
                    lo = struct.unpack_from("<hh", payload, sec.offset + 0x5C)
                    hi = struct.unpack_from("<hh", payload, sec.offset + 0x94)
                    self.planes.append((-struct.unpack_from("<i", payload, o.offset + 8)[0], o.section,
                                        lo[0] - SIDE, lo[1] - SIDE, hi[0] + SIDE, hi[1] + SIDE))
            base, nodes = objects._base(sec), o.trees.get(0x3C, ())
            leaves = {(a if side == "a" else b) & 0xFFFF
                      for f, k, side in o.leaves if f == 0x3C for _, _, a, b in [nodes[k]]}
            for leaf in sorted(leaves):
                p = polys.get(base + 4 * leaf)
                if p is not None and p.normal[2] <= -MIN_UP:
                    self._add(p, o.section)

    def _add(self, p, section):
        v = p.vertices
        ring = v if len(v) == 3 else [v[0], v[1], v[3], v[2]]
        u, w = [v[1][k] - v[0][k] for k in range(3)], [v[2][k] - v[0][k] for k in range(3)]
        n = u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]
        if not n[2]:
            return
        lo, hi = ([f(q[k] for q in ring) // BUCKET for k in (0, 1)] for f in (min, max))
        for i in range(lo[0], hi[0] + 1):
            for j in range(lo[1], hi[1] + 1):
                self.buckets.setdefault((i, j), []).append((ring, n, section, p.surface[0]))

    def column(self, x, y):
        """[(z, section, surface type of the polygon or 0)] over the point, the highest first."""
        out = self.columns.get((x, y))
        if out is None:
            out = [(z, sec, 0) for z, sec, x0, y0, x1, y1 in self.planes if x0 <= x <= x1 and y0 <= y <= y1]
            for x0, y0, x1, y1, ring, n, sec, a in self._around(x // FINE, y // FINE):
                if not (x0 <= x <= x1 and y0 <= y <= y1):
                    continue
                turns = [(q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0])
                         for p, q in zip(ring, ring[1:] + ring[:1])]
                if min(turns) >= 0 or max(turns) <= 0:
                    p = ring[0]
                    out.append((p[2] - (n[0] * (x - p[0]) + n[1] * (y - p[1])) // n[2], sec, a))
            out.sort()
            self.columns[x, y] = out
        return out

    def _around(self, i, j):
        """The polygons whose bounds touch the part i, j (FINE) of a bucket, with these bounds."""
        out = self.fine.get((i, j))
        if out is None:
            out, x, y = [], i * FINE, j * FINE
            for f in self.buckets.get((x // BUCKET, y // BUCKET), ()):
                xs, ys = [q[0] for q in f[0]], [q[1] for q in f[0]]
                if min(xs) < x + FINE and max(xs) >= x and min(ys) < y + FINE and max(ys) >= y:
                    out.append((min(xs), min(ys), max(xs), max(ys), *f))
            self.fine[i, j] = out
        return out

    def road(self, lo, hi):
        """[(ring, section)] of the floor polygons that the rectangle lo..hi may touch, sorted."""
        found = {id(f): f for i in range(lo[0] // BUCKET, hi[0] // BUCKET + 1)
                 for j in range(lo[1] // BUCKET, hi[1] // BUCKET + 1) for f in self.buckets.get((i, j), ())}
        return sorted((f[0], f[2]) for f in found.values() if all(
            min(p[k] for p in f[0]) <= hi[k] and max(p[k] for p in f[0]) >= lo[k] for k in (0, 1)))

    def over(self, lo, hi):
        """[(ring, normal)] of the floors that may share an area with the rectangle lo..hi (x, y): corners in
        their order around the floor (either way), and a normal of the plane from which column takes the height
        (it goes through the first corner)."""
        out = [([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], (0, 0, 1))
               for z, _, x0, y0, x1, y1 in self.planes]
        found = {id(f): f for i in range(lo[0] // BUCKET, hi[0] // BUCKET + 1)
                 for j in range(lo[1] // BUCKET, hi[1] // BUCKET + 1) for f in self.buckets.get((i, j), ())}
        out += [(ring, n) for ring, n, _, _ in found.values()]
        return [(ring, n) for ring, n in out if all(
            min(p[k] for p in ring) < hi[k] and max(p[k] for p in ring) > lo[k] for k in (0, 1))]

    def under(self, x, y, z, above):
        """(z, section, surface type) of the highest ground at most above over height z, or None."""
        return next((g for g in self.column(x, y) if g[0] >= z - above), None)
