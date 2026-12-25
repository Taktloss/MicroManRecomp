"""The racing line in track.json (chunk 9), NOTES.md "Strecken-Editor Teil 7: Spike Fahrlinie".

Format (from part 7): racing_line is listed in driving order from node 0; every original node
carries "id" (its node number), new nodes have none. Folders from parts 1-6 list the nodes by
number with "next" and stay valid as long as the count does not change.

The game ties the line to the track: every chunk-0 section has a second grid (header +0xB0..+0xBC)
whose cells name the node one drives towards there, and the computer drivers only move on when
that number is the next node. A renumbered line therefore needs its grids relabelled (retag).
"""
import math
import struct

from . import blocks as blockmod, derive, gt, objects, spatial

MIN_POINTS, MAX_POINTS = 3, 255      # grid cells hold the node number in one byte, 0xFF = none
HEIGHT = 500            # line points farther above/below an obstacle's floor are on another level
MARGIN = 300            # detour distance from an obstacle (spike: AI strays up to ~200 off the line)
NO_NODE = 0xFF
FORK = ("Die Linie dieser Strecke hat eine Abzweigung; Punkte hinzufügen, löschen oder umsortieren "
        "geht hier nicht.")


class LineError(Exception):
    def __init__(self, messages):
        super().__init__("; ".join(messages))
        self.messages = messages


def walk(nodes):
    """Node numbers from node 0 along next; ValueError for forks or a broken cycle."""
    if any(n.b != -1 for n in nodes):
        raise ValueError("racing line has a fork")
    out, cur = [], 0
    for _ in range(len(nodes)):
        out.append(cur)
        cur = nodes[cur].next
        if not 0 <= cur < len(nodes):
            raise ValueError("node %d points at %d, which does not exist" % (out[-1], cur))
        if cur == 0:
            break
    if cur != 0 or len(out) != len(nodes):
        raise ValueError("racing line is not one closed loop through all nodes")
    return out


def to_json(nodes):
    """track.json entries: driving order with ids; lines with a fork keep the old format."""
    try:
        order = walk(nodes)
    except ValueError:
        return [{"x": n.x, "y": n.y, "z": n.z, "next": n.next} for n in nodes]
    return [{"id": i, "x": nodes[i].x, "y": nodes[i].y, "z": nodes[i].z} for i in order]


def _int(v, lo, hi):
    return not isinstance(v, bool) and isinstance(v, int) and lo <= v <= hi


def _old_format(entries):
    return any(isinstance(e, dict) and "next" in e for e in entries) and \
        not any(isinstance(e, dict) and "id" in e for e in entries)


def _coords(entries, errors):
    out = []
    for i, e in enumerate(entries, 1):
        if not isinstance(e, dict):
            errors.append("Punkt %d: Eintrag muss ein Objekt mit x, y, z sein." % i)
            out.append(None)
            continue
        xyz = [e.get(k) for k in ("x", "y", "z")]
        if not all(_int(v, -32768, 32767) for v in xyz):
            errors.append("Punkt %d: x, y, z müssen ganze Zahlen von -32768 bis 32767 sein (%r)." % (i, xyz))
            out.append(None)
        else:
            out.append(tuple(xyz))
    return out


def _distances(nodes):
    try:
        for n, d in zip(nodes, derive.racing_distances(nodes)):
            n.distance = d
    except ValueError as e:
        raise LineError([str(e)])


def _old(entries, orig):
    errors = []
    if len(entries) != len(orig) and any(n.b != -1 for n in orig):
        raise LineError([FORK])
    if len(entries) != len(orig):
        raise LineError(["Die Linie steht im alten Format (mit next) und hat %d Punkte statt %d. "
                         "Punkte hinzufügen oder löschen geht nur im neuen Format: die Strecke neu "
                         "exportieren oder in Blender neu importieren." % (len(entries), len(orig))])
    xyz = _coords(entries, errors)
    nodes = [gt.RacingNode(**vars(n)) for n in orig]
    changed = False
    for i, (n, e, p) in enumerate(zip(nodes, entries, xyz), 1):
        if p is None:
            continue
        nxt = e.get("next")
        if not _int(nxt, 0, len(nodes) - 1):
            errors.append("Punkt %d: next muss eine Punktnummer von 0 bis %d sein (%r)." % (i, len(nodes) - 1, nxt))
            continue
        if (n.x, n.y, n.z, n.next) != (*p, nxt):
            n.x, n.y, n.z, n.next = *p, nxt
            changed = True
    if errors:
        raise LineError(errors)
    if not changed:
        return None
    _distances(nodes)
    return nodes, list(range(len(nodes)))


def nodes(entries, orig):
    """(nodes, ids) for track.json entries, ids[i] = original number of node i (None = new);
    None when the line is unchanged. LineError lists every problem."""
    if not isinstance(entries, list):
        raise LineError(["racing_line muss eine Liste sein."])
    if entries == to_json(orig):
        return None
    if _old_format(entries):
        return _old(entries, orig)
    errors = []
    if not MIN_POINTS <= len(entries) <= MAX_POINTS:
        errors.append("Die Linie braucht mindestens %d und höchstens %d Punkte (%d)."
                      % (MIN_POINTS, MAX_POINTS, len(entries)))
    xyz = _coords(entries, errors)
    ids, seen = [], set()
    for i, e in enumerate(entries, 1):
        v = e.get("id") if isinstance(e, dict) else None
        if v is not None and not _int(v, 0, len(orig) - 1):
            errors.append("Punkt %d: id %r gibt es in der Strecke nicht (0 bis %d)." % (i, v, len(orig) - 1))
            v = None
        elif v is not None and v in seen:
            errors.append("Punkt %d: id %d kommt doppelt vor." % (i, v))
            v = None
        if v is not None:
            seen.add(v)
        ids.append(v)
    if entries and ids[0] != 0:
        errors.append("Punkt 0 (id 0, Start der Rundenzählung) muss als erster Punkt in der Liste stehen."
                      if 0 in ids else "Punkt 0 (id 0, Start der Rundenzählung) fehlt; er darf nicht gelöscht werden.")
    if errors:
        raise LineError(errors)
    try:
        order = walk(orig)
    except ValueError:
        order = None
    if ids == order or (order is None and ids == list(range(len(orig)))):
        out = [gt.RacingNode(**vars(n)) for n in orig]
        changed = False
        for i, p in zip(ids, xyz):
            n = out[i]
            if (n.x, n.y, n.z) != p:
                n.x, n.y, n.z = p
                changed = True
        if not changed:
            return None
        _distances(out)
        return out, list(range(len(out)))
    if order is None:
        raise LineError([FORK])
    out = []
    for k, (i, p) in enumerate(zip(ids, xyz)):
        src = orig[i] if i is not None else out[k - 1]
        out.append(gt.RacingNode(p[0], p[1], p[2], src.a, (k + 1) % len(ids), src.b, 0, src.w1, src.w2))
    _distances(out)
    return out, ids


def _grids(payload):
    """(record offset, local cell centre (x, y), to_local) for every labelled grid cell."""
    for s in spatial.sections(payload):
        w, h, nx, ny = struct.unpack_from("<4H", payload, s.offset + 0xB0)
        off = struct.unpack_from("<I", payload, s.offset + 0xB8)[0]
        if not off or not nx * ny or not w or not h:
            continue
        adj = struct.unpack_from("<3h", payload, s.offset + 0xBC)

        def local(p, s=s, adj=adj):
            v = s.to_local(p)
            return v[0] + adj[0], v[1] + adj[1]
        for k in range(nx * ny):
            at = s.offset + off + 8 * k
            if at + 8 > s.end:
                break
            yield at, ((k % nx + 0.5) * w, (k // nx + 0.5) * h), local


def _segment_d2(c, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    ln = dx * dx + dy * dy
    u = 0.0 if not ln else max(0.0, min(1.0, ((c[0] - a[0]) * dx + (c[1] - a[1]) * dy) / ln))
    return (a[0] + u * dx - c[0]) ** 2 + (a[1] + u * dy - c[1]) ** 2


def retag(payload, old, new, ids):
    """Chunk-0 payload whose grid cells name the new node numbers. A cell naming old node B lay
    on the old stretch "last kept node before B -> first kept node from B on"; it gets the end
    node of the nearest new piece of that stretch (distance in the grid plane). That goes for cells
    without road (bit 0) too: the game reads their node all the same (0x8002963C)."""
    if len(new) == len(old) and ids == list(range(len(old))):
        return payload
    newidx = {o: i for i, o in enumerate(ids) if o is not None}
    prev = {n.next: i for i, n in enumerate(old)}
    n = len(new)
    out = bytearray(payload)
    for at, centre, local in _grids(payload):
        tag = out[at + 2]
        if tag == NO_NODE or tag >= len(old):
            continue
        end = tag
        for _ in range(len(old)):
            if end in newidx:
                break
            end = old[end].next
        start = prev.get(tag, tag)
        for _ in range(len(old)):
            if start in newidx:
                break
            start = prev.get(start, start)
        i0, i1 = newidx[start], newidx[end]
        chain, k = [i0], i0
        while True:
            k = (k + 1) % n
            chain.append(k)
            if k == i1:
                break
        if len(chain) == 2:
            out[at + 2] = i1
            continue
        pts = [local((new[i].x, new[i].y, new[i].z)) for i in chain]
        best = min(range(len(chain) - 1), key=lambda s: (_segment_d2(centre, pts[s], pts[s + 1]), s))
        out[at + 2] = chain[best + 1]
    return bytes(out)




def normalize(entries, orig):
    """track.json entries in the new format (old format: same count required); LineError."""
    if isinstance(entries, list) and _old_format(entries):
        got = _old(entries, orig)
        return to_json(got[0] if got else orig)
    nodes(entries, orig)
    return entries


def context(orig_gt, j):
    """(floors, walls) for route: horizontal floor rects [(section, z, x0, y0, x1, y1)] after the
    floor heights of track.json, and the x/y rects of the original wall boxes. Boxes the original
    line runs through are steps and ramps the drivers cross, not walls (BATHROOM)."""
    t = gt.read(orig_gt)
    payload = objects.set_floors(t.chunk(0, 0).payload, j.get("floors", []), [])
    ns = t.racing_line(0)
    try:
        order = walk(ns)
    except ValueError:
        order = list(range(len(ns)))
    pts = [(ns[i].x, ns[i].y) for i in order]
    walls = []
    for o in objects.read(payload):
        r = (o.bbox[0], o.bbox[1], o.bbox[3], o.bbox[4]) if o.type in objects.BOX_TYPES else None
        if r and r not in walls and not any(_rect_hit(r, pts[i - 1], pts[i]) or
                                            (r[0] < pts[i][0] < r[2] and r[1] < pts[i][1] < r[3])
                                            for i in range(len(pts))):
            walls.append(r)
    return blockmod.floors_xy(payload), walls


# ---- geometry (x/y plane) ----

def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _hull(pts):
    """Convex hull, counter-clockwise, without collinear points."""
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and _cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and _cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def _offset(hull, m):
    """Convex polygon grown by m (edges moved out by m; sharp corners bevelled)."""
    n, out = len(hull), []
    for i in range(n):
        a, v, b = hull[i - 1], hull[i], hull[(i + 1) % n]
        n1, n2 = _normal(a, v), _normal(v, b)
        c = n1[0] * n2[0] + n1[1] * n2[1]
        if c < -0.5:                                 # sharper than 60 degrees: bevel
            out += [(v[0] + m * n1[0], v[1] + m * n1[1]), (v[0] + m * n2[0], v[1] + m * n2[1])]
        else:
            k = m / (1 + c)
            out.append((v[0] + k * (n1[0] + n2[0]), v[1] + k * (n1[1] + n2[1])))
    return out


def _normal(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    ln = math.hypot(dx, dy)
    return dy / ln, -dx / ln                          # outward for a counter-clockwise polygon


def _round_out(poly):
    cx = sum(p[0] for p in poly) / len(poly)
    cy = sum(p[1] for p in poly) / len(poly)
    out = []
    for x, y in poly:
        p = (math.floor(x) if x < cx else math.ceil(x), math.floor(y) if y < cy else math.ceil(y))
        if not out or out[-1] != p:
            out.append(p)
    return out


def _inside(poly, p):
    """Strictly inside a convex counter-clockwise polygon."""
    return all(_cross(poly[i - 1], poly[i], p) > 1e-6 for i in range(len(poly)))


def _clip(poly, p, q):
    """(t_in, t_out, edge_in, edge_out) of segment p->q in a convex ccw polygon, or None.
    Edge i runs from corner i to corner i+1."""
    t0, t1, e0, e1 = 0.0, 1.0, None, None
    d = (q[0] - p[0], q[1] - p[1])
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        nx, ny = _normal(a, b)
        num = (p[0] - a[0]) * nx + (p[1] - a[1]) * ny       # > 0: p outside this edge
        den = d[0] * nx + d[1] * ny
        if abs(den) < 1e-12:
            if num >= 0:
                return None
            continue
        t = -num / den
        if den < 0:
            if t > t0:
                t0, e0 = t, i
        elif t < t1:
            t1, e1 = t, i
        if t0 >= t1:
            return None
    return t0, t1, e0, e1


def _enters(poly, p, q):
    c = _clip(poly, p, q)
    return c is not None and (c[1] - c[0]) * math.hypot(q[0] - p[0], q[1] - p[1]) > 0.5


def _rect_hit(r, p, q):
    x0, y0, x1, y1 = r
    return _enters([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], p, q) if x0 < x1 and y0 < y1 else False


def _covered(rects, p, q):
    """Segment p->q lies wholly on the union of rects (closed)."""
    spans = []
    for x0, y0, x1, y1 in rects:
        t0, t1 = 0.0, 1.0
        for a, d, lo, hi in ((p[0], q[0] - p[0], x0, x1), (p[1], q[1] - p[1], y0, y1)):
            if d == 0:
                if not lo <= a <= hi:
                    t0, t1 = 1.0, 0.0
                continue
            u, v = (lo - a) / d, (hi - a) / d
            t0, t1 = max(t0, min(u, v)), min(t1, max(u, v))
        if t0 <= t1:
            spans.append((t0, t1))
    reach = 0.0
    ln = max(math.hypot(q[0] - p[0], q[1] - p[1]), 1.0)
    for a, b in sorted(spans):
        if a > reach + 0.5 / ln:
            return False
        reach = max(reach, b)
    return reach >= 1.0 - 0.5 / ln


def _polygon_crossed(ring, p, q):
    """Segment p->q runs through the inside of a simple polygon."""
    ts = [0.0, 1.0]
    d = (q[0] - p[0], q[1] - p[1])
    for i in range(len(ring)):
        a, b = ring[i - 1], ring[i]
        e = (b[0] - a[0], b[1] - a[1])
        den = d[0] * e[1] - d[1] * e[0]
        if den == 0:
            continue
        t = ((a[0] - p[0]) * e[1] - (a[1] - p[1]) * e[0]) / den
        u = ((a[0] - p[0]) * d[1] - (a[1] - p[1]) * d[0]) / den
        if 0 <= t <= 1 and 0 <= u <= 1:
            ts.append(t)
    ts.sort()
    for a, b in zip(ts, ts[1:]):
        if b - a < 1e-9:
            continue
        m = ((a + b) / 2 * d[0] + p[0], (a + b) / 2 * d[1] + p[1])
        if _in_ring(ring, m):
            return True
    return False


def _in_ring(ring, p):
    inside, on = False, False
    for i in range(len(ring)):
        a, b = ring[i - 1], ring[i]
        if _cross(a, b, p) == 0 and min(a[0], b[0]) <= p[0] <= max(a[0], b[0]) \
                and min(a[1], b[1]) <= p[1] <= max(a[1], b[1]):
            on = True
        if (a[1] > p[1]) != (b[1] > p[1]):
            x = a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if x > p[0]:
                inside = not inside
    return inside and not on


def _ring(b):
    try:
        ring = [(p[0], p[1]) for p in b["polygon"]]
        if any(isinstance(v, bool) or not isinstance(v, int) for p in ring for v in p):
            return None
    except (TypeError, IndexError, KeyError):
        return None
    if blockmod.problems(ring):
        return None
    pts = blockmod.clean(ring)
    return pts if len(pts) >= 3 else None


def _order(entries):
    """Entries in driving order: new format as listed, old format along next from index 0."""
    if not _old_format(entries):
        return list(range(len(entries)))
    out, cur = [], 0
    for _ in range(len(entries)):
        out.append(cur)
        nxt = entries[cur].get("next")
        if not _int(nxt, 0, len(entries) - 1) or nxt == 0 or nxt in out:
            break
        cur = nxt
    return out if len(out) == len(entries) else list(range(len(entries)))


def crossings(entries, blocks):
    """Hints for every line piece that runs through an obstacle of track.json."""
    if not isinstance(entries, list) or not isinstance(blocks, list) or len(entries) < 2:
        return []
    order = _order(entries)
    try:
        pts = [(entries[i]["x"], entries[i]["y"]) for i in order]
    except (TypeError, KeyError):
        return []
    out = []
    for n, b in enumerate(blocks, 1):
        ring = _ring(b) if isinstance(b, dict) else None
        if ring is None:
            continue
        for i in range(len(pts)):
            if _polygon_crossed(ring, pts[i], pts[(i + 1) % len(pts)]):
                out.append("Hinweis: Die Fahrlinie läuft durch Hindernis %d (zwischen Punkt %d und %d)."
                           % (n, i + 1, (i + 1) % len(pts) + 1))
    return out


# ---- automatic detour ----

class _Obstacle:
    def __init__(self, names, pts, section, z, margin):
        self.names = names
        hull = _hull(pts)
        self.corners = _round_out(_offset(hull, margin))
        self.test = _offset(hull, margin - 2)          # rounding moves an edge in by < 1.5
        self.section, self.z = section, z

    def __repr__(self):
        return "Hindernis %d" % self.names[0]


def _place(n, ring, b, floors):
    want = b.get("section")

    def on(f, p):
        return f[2] <= p[0] <= f[4] and f[3] <= p[1] <= f[5]
    full = [f for f in floors if (want is None or f[0] == want) and all(on(f, p) for p in ring)]
    if len(full) != 1:
        raise LineError(["Hindernis %d liegt nicht auf genau einer waagrechten Bodenebene; die Fahrlinie "
                         "kann nicht automatisch umgelegt werden." % n])
    return full[0][0], full[0][1]


def _obstacles(blocks, floors, margin):
    if not isinstance(blocks, list):
        raise LineError(["blocks muss eine Liste sein."])
    raw = []
    for n, b in enumerate(blocks, 1):
        ring = _ring(b) if isinstance(b, dict) else None
        if ring is None:
            raise LineError(["Hindernis %d ist ungültig; erst mit build prüfen." % n])
        raw.append(([n], ring, b))
    # obstacles whose grown outlines overlap on one floor become one (detour around both)
    groups = []
    for names, ring, b in raw:
        sec = _place(names[0], ring, b, floors)
        groups.append([names, list(ring), sec])
    merged = True
    while merged:
        merged = False
        for i in range(len(groups)):
            for k in range(i + 1, len(groups)):
                a, c = groups[i], groups[k]
                if a[2][0] != c[2][0]:
                    continue
                pa = _offset(_hull(a[1]), margin)
                pc = _offset(_hull(c[1]), margin)
                if _overlap(pa, pc):
                    groups[i] = [a[0] + c[0], a[1] + c[1], a[2]]
                    del groups[k]
                    merged = True
                    break
            if merged:
                break
    return [_Obstacle(sorted(g[0]), g[1], g[2][0], g[2][1], margin) for g in groups]


def _overlap(a, b):
    """Two convex polygons share inner area (separating axis test)."""
    for poly in (a, b):
        for i in range(len(poly)):
            n = _normal(poly[i - 1], poly[i])
            pa = [p[0] * n[0] + p[1] * n[1] for p in a]
            pb = [p[0] * n[0] + p[1] * n[1] for p in b]
            if max(pa) <= min(pb) + 1e-6 or max(pb) <= min(pa) + 1e-6:
                return False
    return True


def _level(ob, e):
    """The line point is on the obstacle's floor level (not a floor above or below it)."""
    return abs(e["z"] - ob.z) <= HEIGHT


def _bridge(ob, a, b, obs, walls, floors):
    """Points between a and b after the line points between them fell inside the obstacle: none
    when the straight piece is fine, else the shorter valid way round the obstacle's corners."""
    p, q = (a["x"], a["y"]), (b["x"], b["y"])
    if not _enters(ob.test, p, q) and _valid(ob, p, [], q, [ob], walls, floors):
        return []
    n = len(ob.corners)

    def near(v):
        return min(range(n), key=lambda i: (math.hypot(ob.corners[i][0] - v[0], ob.corners[i][1] - v[1]), i))
    i0, i1 = near(p), near(q)
    best = None
    for side, step in enumerate((1, -1)):
        path, i = [ob.corners[i0]], i0
        while i != i1:
            i = (i + step) % n
            path.append(ob.corners[i])
        path = _taut(ob, p, path, q)
        if _valid(ob, p, path, q, [ob], walls, floors) and not any(
                _enters(ob.test, u, v) for u, v in zip([p] + path, path + [q])):
            key = (_length([p] + path + [q]), side)
            if best is None or key < best[0]:
                best = (key, path)
    if best is None:
        raise LineError(["Hindernis %s blockiert die Fahrlinie, kein Platz zum Ausweichen."
                         % ", ".join(map(str, ob.names))])
    return [{"x": int(x), "y": int(y), "z": ob.z} for x, y in best[1]]


def _taut(ob, p, path, q):
    path = list(path)
    while len(path) > 1 and not _enters(ob.test, p, path[1]):
        path.pop(0)
    while len(path) > 1 and not _enters(ob.test, path[-2], q):
        path.pop()
    return path


def _valid(ob, p, path, q, obs, walls, floors):
    rects = [f[2:] for f in floors if f[0] == ob.section]
    on = [any(r[0] <= v[0] <= r[2] and r[1] <= v[1] <= r[3] for r in rects) for v in (p, q)]
    chain = [p] + path + [q]
    for i in range(len(chain) - 1):
        a, b = chain[i], chain[i + 1]
        if (i == 0 and not on[0]) or (i == len(chain) - 2 and not on[1]):
            pass
        elif not _covered(rects, a, b):
            return False
        others = [ob] if i == len(chain) - 2 else obs     # the next obstacle gets its own detour later
        if any(_enters(o.test, a, b) for o in others) or any(_rect_hit(w, a, b) for w in walls):
            return False
    return True


def _length(chain):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(chain, chain[1:]))


def _detour(ob, p, q, obs, walls, floors):
    c = _clip(ob.corners, p, q)
    n = len(ob.corners)
    if c is None or c[2] is None or c[3] is None:
        raise LineError(["%r: die Fahrlinie läuft am Hindernis entlang; bitte von Hand umlegen." % ob])
    e0, e1 = c[2], c[3]
    ccw = [ob.corners[(e0 + 1 + k) % n] for k in range((e1 - e0) % n)]
    cw = [ob.corners[(e0 - k) % n] for k in range((e0 - e1) % n)]
    best = None
    for side, path in enumerate((ccw, cw)):
        if not path:
            continue
        path = _taut(ob, p, path, q)
        if _valid(ob, p, path, q, obs, walls, floors):
            key = (_length([p] + path + [q]), side)
            if best is None or key < best[0]:
                best = (key, path)
    if best is None:
        raise LineError(["Hindernis %s blockiert die Fahrlinie, kein Platz zum Ausweichen."
                         % ", ".join(map(str, ob.names))])
    return best[1]


def route(entries, blocks, floors, walls, margin=MARGIN):
    """New track.json line (new format) that keeps margin away from every obstacle; LineError when
    a point 0 is too close, the line has a fork, or there is no room. Unchanged entries when clear."""
    if _old_format(entries):
        raise LineError([FORK])
    obs = _obstacles(blocks, floors, margin)
    out = [dict(e) for e in entries]
    for ob in obs:
        keep, gap = [], set()
        for e in out:
            if _level(ob, e) and _inside(ob.test, (e["x"], e["y"])):
                if e.get("id") == 0:
                    raise LineError(["Punkt 0 (Start der Rundenzählung) liegt im Hindernis %s oder näher "
                                     "als %d daran; Hindernis oder Punkt 0 verschieben." % (ob.names[0], margin)])
                gap.add(len(keep))
                continue
            keep.append(e)
        if len(keep) < MIN_POINTS:
            raise LineError(["Hindernis %d verdeckt fast die ganze Fahrlinie." % ob.names[0]])
        out = []
        for k, e in enumerate(keep):                  # a removed point leaves a gap: check or bridge it
            out.append(e)
            if (k + 1) % len(keep) in gap or (k + 1 == len(keep) and len(keep) in gap):
                out += _bridge(ob, e, keep[(k + 1) % len(keep)], obs, walls, floors)
    for _ in range(len(obs) + 2):
        changed, nxt = False, []
        for i, e in enumerate(out):
            nxt.append(e)
            p, f = (e["x"], e["y"]), out[(i + 1) % len(out)]
            q = (f["x"], f["y"])
            hits = []
            for ob in obs:
                c = _clip(ob.test, p, q)
                if _enters(ob.test, p, q):
                    t = (c[0] + c[1]) / 2                 # height of the line where it meets the obstacle
                    if abs(e["z"] + t * (f["z"] - e["z"]) - ob.z) <= HEIGHT:
                        hits.append((c[0], ob))
            if not hits:
                continue
            ob = min(hits, key=lambda h: h[0])[1]
            for x, y in _detour(ob, p, q, obs, walls, floors):
                nxt.append({"x": int(x), "y": int(y), "z": ob.z})
            changed = True
        out = nxt
        if not changed:
            break
    else:
        raise LineError(["Der Umweg um die Hindernisse findet kein Ende; die Linie bitte von Hand umlegen."])
    if len(out) > MAX_POINTS:
        raise LineError(["Mit Umweg hätte die Linie %d Punkte (höchstens %d)." % (len(out), MAX_POINTS)])
    return out if out != entries else entries
