"""Walls and obstacles drawn as footprints (track.json "blocks"), NOTES.md "Strecken-Editor Teil 4: Spike".

A footprint is a ring of (x, y) points in game coordinates. It is split into as few convex pieces
as ear clipping plus Hertel-Mehlhorn give; each piece becomes one wall box whose tree is a chain
over the piece's edges. The edges are carried by invisible polygons (kind 4 quads, kind 0
triangles) fanned from the piece's first corner. Pieces turn like the game's wall templates
(negative shoelace sum in game coordinates). Messages are German.
"""


def _area2(r):
    return sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r)))


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def clean(ring):
    """Ring without repeated neighbours (also last == first) and without collinear corners."""
    pts = [tuple(int(v) for v in p) for p in ring]
    changed = True
    while changed and pts:
        changed = False
        out = []
        for p in pts:
            if not out or out[-1] != p:
                out.append(p)
        while len(out) > 1 and out[0] == out[-1]:
            out.pop()
        n = len(out)
        if n >= 3:
            keep = [p for i, p in enumerate(out) if _cross(out[i - 1], p, out[(i + 1) % n]) != 0]
            if len(keep) != n:
                out, changed = keep, True
        pts = out
    return pts


def _segments_touch(a, b, c, d):
    def on(p, q, r):
        return min(p[0], r[0]) <= q[0] <= max(p[0], r[0]) and min(p[1], r[1]) <= q[1] <= max(p[1], r[1])
    d1, d2, d3, d4 = _cross(c, d, a), _cross(c, d, b), _cross(a, b, c), _cross(a, b, d)
    if ((d1 > 0) != (d2 > 0)) and d1 and d2 and ((d3 > 0) != (d4 > 0)) and d3 and d4:
        return True
    return ((d1 == 0 and on(c, a, d)) or (d2 == 0 and on(c, b, d)) or
            (d3 == 0 and on(a, c, b)) or (d4 == 0 and on(a, d, b)))


def problems(ring):
    """What makes the footprint unusable (empty list = fine), German, without prefix."""
    out = []
    try:
        pts = clean(ring)
    except (TypeError, ValueError):
        return ["Die Punkte müssen ganze Zahlen [x, y] sein."]
    bad = [v for p in pts for v in p if not -32768 <= v <= 32767]
    if bad:
        out.append("Wert %d liegt außerhalb -32768..32767." % bad[0])
    if len(pts) < 3:
        out.append("Weniger als 3 Ecken (nach dem Entfernen doppelter Punkte und gerader Zwischenpunkte).")
        return out
    if _area2(pts) == 0:
        out.append("Die Fläche ist 0.")
    n = len(pts)
    for i in range(n):
        for j in range(i + 1, n):
            if j == i + 1 or (i == 0 and j == n - 1):
                continue
            if _segments_touch(pts[i], pts[(i + 1) % n], pts[j], pts[(j + 1) % n]):
                out.append("Der Umriss schneidet oder berührt sich selbst (Kanten %d und %d)." % (i + 1, j + 1))
                return out
    return out


def _inside_or_on(p, a, b, c):
    return _cross(a, b, p) >= 0 and _cross(b, c, p) >= 0 and _cross(c, a, p) >= 0


def _triangulate(pts):
    """Ear clipping on a counter-clockwise ring: (triangles as index triples, diagonals in order)."""
    idx = list(range(len(pts)))
    tris, diags = [], []
    while len(idx) > 3:
        m = len(idx)
        for k in range(m):
            a, b, c = idx[k - 1], idx[k], idx[(k + 1) % m]
            if _cross(pts[a], pts[b], pts[c]) <= 0:
                continue
            if any(_inside_or_on(pts[q], pts[a], pts[b], pts[c]) for q in idx if q not in (a, b, c)):
                continue
            tris.append([a, b, c])
            diags.append((a, c))
            del idx[k]
            break
        else:
            raise ValueError("no ear found")
    tris.append(idx)
    return tris, diags


def _convex_at(pts, poly, v):
    n = len(poly)
    i = poly.index(v)
    return _cross(pts[poly[i - 1]], pts[v], pts[poly[(i + 1) % n]]) > 0


def decompose(ring):
    """Convex pieces (lists of (x, y)) that tile the footprint, turning like the game's templates."""
    pts = clean(ring)
    if _area2(pts) < 0:
        pts = pts[::-1]
    polys, diags = _triangulate(pts)
    for u, v in diags:
        a = next((p for p in polys if _has_edge(p, v, u)), None)
        b = next((p for p in polys if _has_edge(p, u, v)), None)
        if a is None or b is None or a is b:
            continue
        merged = _merge(a, b, u, v)
        if _convex_at(pts, merged, u) and _convex_at(pts, merged, v):
            polys = [p for p in polys if p is not a and p is not b] + [merged]
    return [_start_low([pts[i] for i in p][::-1]) for p in sorted(polys, key=sorted)]


def _start_low(q):
    k = q.index(min(q))
    return q[k:] + q[:k]


def _has_edge(p, u, v):
    n = len(p)
    return any(p[i] == u and p[(i + 1) % n] == v for i in range(n))


def _merge(a, b, u, v):
    """a holds the edge v->u, b holds u->v; the polygon without the shared edge."""
    i = a.index(u)
    ra = a[i:] + a[:i]                   # u ... v
    j = b.index(v)
    rb = b[j:] + b[:j]                   # v ... u
    return ra + rb[1:-1]


def carriers(piece):
    """Fan of carrier polygons from corner 0 ([0, i, i+1, i+2] quads, a last triangle when one
    corner is left) and, per edge of the piece in ring order, (carrier index, edge k in its ring)."""
    n = len(piece)
    polys, edges = [], []
    i = 1
    while i < n - 1:
        take = [0, i, i + 1, i + 2] if i + 2 <= n - 1 else [0, i, i + 1]
        j = len(polys)
        polys.append([piece[t] for t in take])
        m = len(take)
        for k in range(m):
            a, b = take[k], take[(k + 1) % m]
            if (b - a) % n == 1:
                edges.append((a, j, k))
        i = take[-1]
    edges.sort()
    return polys, [(j, k) for _, j, k in edges]
