"""Cut finished polygons showing a block-palette image at its block borders (part 12).

A PS1 polygon has one CLUT, so a face showing an image with one palette per block (images.Slot.block)
is cut in UV space at u = u0 + block * k and v = v0 + block * k into pieces that each lie in one
block; every piece gets that block's CLUT. Cut points come from the two end points of the edge in a
fixed order with the same rounding (like visual._cut), so neighbouring pieces share their corners
exactly. After cutting, a piece's UVs are clamped into its block (block * k - 1 before a cut line,
block * k after it). Pieces keep the kind, winding, normal and all other bytes of their polygon.
"""
import struct
from fractions import Fraction

from . import gt


def _cut(a, b, axis, line):
    p, q = (a, b) if a < b else (b, a)
    t = Fraction(line - p[axis], q[axis] - p[axis])
    r = [p[k] + round((q[k] - p[k]) * t) for k in range(5)]
    r[axis] = line
    return tuple(r)


def _clip(poly, axis, line, keep_low):
    out = []
    for i in range(len(poly)):
        a, b = poly[i - 1], poly[i]
        ina = a[axis] <= line if keep_low else a[axis] >= line
        inb = b[axis] <= line if keep_low else b[axis] >= line
        if inb:
            if not ina:
                out.append(_cut(a, b, axis, line))
            out.append(b)
        elif ina:
            out.append(_cut(a, b, axis, line))
    clean = []
    for p in out:
        if not clean or clean[-1] != p:
            clean.append(p)
    if len(clean) > 1 and clean[0] == clean[-1]:
        clean.pop()
    return clean


def _area2(pts):
    """Twice the 3D area (squared length of the Newell normal; 0 for a degenerate polygon)."""
    n = [0, 0, 0]
    for i in range(len(pts)):
        a, b = pts[i - 1], pts[i]
        n[0] += (a[1] - b[1]) * (a[2] + b[2])
        n[1] += (a[2] - b[2]) * (a[0] + b[0])
        n[2] += (a[0] - b[0]) * (a[1] + b[1])
    return n[0] * n[0] + n[1] * n[1] + n[2] * n[2]


def _parts(p):
    """Rings of (x, y, z, u, v) as the GPU draws the polygon: a triangle, a quad whose corners and
    UVs are parallelograms as one ring 0-1-3-2, any other quad as triangles 0-1-2 and 1-3-2."""
    pts = [tuple(v) + tuple(t) for v, t in zip(p.vertices, p.uv)]
    if p.nv == 3:
        return [pts]
    if all(pts[0][k] + pts[3][k] == pts[1][k] + pts[2][k] for k in range(5)):
        return [[pts[0], pts[1], pts[3], pts[2]]]
    return [[pts[0], pts[1], pts[2]], [pts[1], pts[3], pts[2]]]


def _lines(lo, hi, start, size, block):
    return [start + block * k for k in range(1, -(-size // block)) if lo < start + block * k < hi]


def _slabs(rings, axis, lines):
    for line in lines:
        nxt = []
        for r in rings:
            for keep_low in (True, False):
                c = _clip(r, axis, line, keep_low)
                if len(c) >= 3:
                    nxt.append(c)
        rings = nxt
    return rings


def _block(slot, r):
    cols = -(-slot.w // slot.block)
    rows = -(-slot.h // slot.block)
    bx = (sum(Fraction(q[3]) for q in r) / len(r) - slot.u0) // slot.block
    by = (sum(Fraction(q[4]) for q in r) / len(r) - slot.v0) // slot.block
    return int(min(max(bx, 0), cols - 1)), int(min(max(by, 0), rows - 1)), cols


def _emit(p, ring, clut, lo_u, lo_v, block):
    def corner(q):
        return (q[0], q[1], q[2]), (min(max(q[3], lo_u), lo_u + block - 1), min(max(q[4], lo_v), lo_v + block - 1))

    if p.nv == 3:
        groups = [[ring[0], ring[i], ring[i + 1]] for i in range(1, len(ring) - 1)]
    else:
        groups = []
        i = 1
        while i < len(ring) - 1:
            take = [0, i, i + 1, i + 2] if i + 2 <= len(ring) - 1 else [0, i, i + 1, i + 1]
            q = [ring[t] for t in take]
            groups.append([q[0], q[1], q[3], q[2]])                 # stored 0-1-3-2
            i += 2
    out = []
    for g in groups:
        n = gt.Poly(p.kind, bytes(p.raw))
        cs = [corner(q) for q in g]
        n.vertices = [c[0] for c in cs]
        n.uv = [c[1] for c in cs]
        struct.pack_into("<H", n.raw, n._tex() + 2, clut)
        out.append(n)
    return out


def split(polys, slot):
    """polys cut at the block borders of slot (images.Slot); slot.block == 0: polys unchanged."""
    if not slot.block:
        return polys
    b = slot.block
    out = []
    for p in polys:
        us = [u for u, _ in p.uv]
        vs = [v for _, v in p.uv]
        if not _lines(min(us), max(us), slot.u0, slot.w, b) and not _lines(min(vs), max(vs), slot.v0, slot.h, b):
            r = [tuple(v) + tuple(t) for v, t in zip(p.vertices, p.uv)]
            bx, by, cols = _block(slot, r)
            lu, lv = slot.u0 + b * bx, slot.v0 + b * by
            n = gt.Poly(p.kind, bytes(p.raw))
            uv = [(min(max(u, lu), lu + b - 1), min(max(v, lv), lv + b - 1)) for u, v in p.uv]
            if uv != list(p.uv):                    # a corner on the next block's first line
                n.uv = uv
            struct.pack_into("<H", n.raw, n._tex() + 2, slot.cluts[by * cols + bx])
            out.append(n)
            continue
        for part in _parts(p):
            if _area2([q[:3] for q in part]) == 0:          # drawn as nothing (e.g. cap triangle 1-3-2)
                continue
            pu = [q[3] for q in part]
            pv = [q[4] for q in part]
            rings = _slabs([part], 3, _lines(min(pu), max(pu), slot.u0, slot.w, b))
            rings = _slabs(rings, 4, _lines(min(pv), max(pv), slot.v0, slot.h, b))
            keyed = []
            for r in rings:
                if _area2([q[:3] for q in r]) == 0:
                    continue
                bx, by, cols = _block(slot, r)
                keyed.append(((by, bx), r))
            for (by, bx), r in sorted(keyed, key=lambda kr: kr[0]):
                out += _emit(p, r, slot.cluts[by * cols + bx], slot.u0 + b * bx, slot.v0 + b * by, b)
    return out
