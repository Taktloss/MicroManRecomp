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
from fractions import Fraction
from typing import NamedTuple

from . import blocks as blockmod, bridge, derive, gt, objects, spatial
from .sections import EDGE, STEP_WARN, _all, _edge, _normal as _normal3, _outline, _plane

MIN_POINTS, MAX_POINTS = 3, 255      # grid cells hold the node number in one byte, 0xFF = none
HEIGHT = 500            # a line higher over an obstacle's floor stays at its height on the way round (FROZENPO)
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
    """(floors, walls) for route, on the ground as the build will have it (trackdir.ground_payload): horizontal floor
    rects [(section, z, x0, y0, x1, y1)] and the original wall boxes [(x0, y0, x1, y1, z of the highest feet it holds,
    z of the lowest)], highest > lowest when it holds nobody. Boxes the original line runs through are steps and ramps
    the drivers cross, not walls (BATHROOM)."""
    from . import stand, trackdir                   # here: they need this module
    t = gt.read(orig_gt)
    payload = trackdir.ground_payload(t, j)
    ns = t.racing_line(0)
    try:
        order = walk(ns)
    except ValueError:
        order = list(range(len(ns)))
    pts = [(ns[i].x, ns[i].y) for i in order]
    walls, reach = [], stand.original_walls(payload, j.get("befahrbar"))
    for old, o in zip(objects.read(t.chunk(0, 0).payload), objects.read(payload)):
        if o.type not in objects.BOX_TYPES:
            continue
        r = old.bbox[0], old.bbox[1], old.bbox[3], old.bbox[4]          # the original line met it at its old place
        if any(_rect_hit(r, pts[i - 1], pts[i]) or (r[0] < pts[i][0] < r[2] and r[1] < pts[i][1] < r[3])
               for i in range(len(pts))):
            continue
        # on a cap figures stand, up to a step below its top they get onto it
        high = reach.get((o.section, o.index), o.bbox[2] + STEP_WARN + 1)
        lowest = o.bbox[5] + objects.Z_ABOVE if o.trees else high - 1
        wall = o.bbox[0], o.bbox[1], o.bbox[3], o.bbox[4], high, lowest
        if wall not in walls:
            walls.append(wall)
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
    return r[0] < r[2] and r[1] < r[3] and _enters(_corners(r), p, q)


def _corners(r):
    return [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])]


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


def _crossed(ring, p, q):
    """[(t0, t1)] of the parts of the segment p->q that run through the inside of a simple polygon."""
    ts, out = [0.0, 1.0], []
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
            out.append((a, b))
    return out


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


def crossings(entries, blocks, stands=None):
    """Hints for every line piece that runs through an obstacle of track.json. With stands (stand.read) only where the
    obstacle is a wall at the height that the line has in it."""
    if not isinstance(entries, list) or not isinstance(blocks, list) or len(entries) < 2:
        return []
    order = _order(entries)
    try:
        pts = [(entries[i]["x"], entries[i]["y"], 0 if stands is None else entries[i]["z"]) for i in order]
    except (TypeError, KeyError):
        return []
    known = {s.number: s for s in stands or ()}
    out = []
    for n, b in enumerate(blocks, 1):
        ring = _ring(b) if isinstance(b, dict) else None
        if ring is None:
            continue
        for i in range(len(pts)):
            p, q = pts[i], pts[(i + 1) % len(pts)]
            if any(n not in known or known[n].touches(_height(p, q, t0), _height(p, q, t1))
                   for t0, t1 in _crossed(ring, p, q)):
                out.append("Hinweis: Die Fahrlinie läuft durch Hindernis %d (zwischen Punkt %d und %d)."
                           % (n, i + 1, (i + 1) % len(pts) + 1))
    return out


def _height(p, q, t):
    """z of the line piece p->q at its part t."""
    return p[2] + t * (q[2] - p[2])


# ---- own floors ----

class _Face(NamedTuple):
    """A drivable face that is not deadly (drive.faces). group: number of its bridge (bridge.groups); near, on: the
    conditions (a, b, c), a * x + b * y + c >= 0, for the ring grown by half a joint, so that the faces of a bridge
    have no gaps between them, and grown by EDGE; plane: z = a * x + b * y + c."""
    where: str
    ring: list
    group: int
    near: list
    on: list
    plane: tuple

    def at(self, p):
        return self.plane[0] * p[0] + self.plane[1] * p[1] + self.plane[2]


def _faces(faces):
    """{number in faces: _Face}."""
    out = {}
    for g, numbers in enumerate(bridge.groups(faces)):
        for i in numbers:
            f = faces[i]
            if not f.deadly:
                near, on = ([_edge(p, q, -m) for p, q in zip(f.ring, f.ring[1:] + f.ring[:1])]
                            for m in (bridge.JOIN // 2, EDGE))
                out[i] = _Face(f.where, f.ring, g, near, on, _plane(f.ring[0], _normal3(*f.ring[:2], f.ring[-1])))
    return out


def _values(conditions, p, q):
    return [tuple(a * v[0] + b * v[1] + c for v in (p, q)) for a, b, c in conditions]


def _span(values, t0=0, t1=1):
    """(lo, hi), the part of t0..t1 where all linear functions, given by their values at 0 and at 1, are >= 0; None
    without any, and for a mere point of a longer part."""
    lo, hi = t0, t1
    for v, w in values:
        if v == w:
            if v < 0:
                return None
            continue
        t = Fraction(-v) / (w - v)
        if w > v:
            lo = max(lo, t)
        else:
            hi = min(hi, t)
    return (lo, hi) if lo < hi or lo == hi and t0 == t1 else None


def _over(face, p):
    return _span(_values(face.on, p, p), 0, 0) is not None


def _ride(faces, start, a, b):
    """[(face, (lo, hi))]: the faces on which one gets along the segment a->b from the faces start, on which a lies,
    without a gap or a step higher than STEP_WARN, and the part of the segment over each."""
    spans = [(f, s) for f in faces for s in [_span(_values(f.near, a, b))] if s]
    out = [(f, s) for f, s in spans if f in start and s[0] == 0]
    for f, (lo, hi) in out:                                     # grows
        for g, s in spans:
            t0, t1 = max(lo, s[0]), min(hi, s[1])
            if t0 <= t1 and not any(g is h for h, _ in out):
                steps = [g.at(p) - f.at(p) for t in (t0, t1) for p in [_point(a, b, t)]]
                if steps[0] * steps[1] <= 0 or min(map(abs, steps)) <= STEP_WARN:
                    out.append((g, s))
    return out


def _point(a, b, t):
    return a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])


def _surface(ridden, a, b, t):
    """z of the highest of the faces of _ride at the part t of the segment."""
    return min(f.at(_point(a, b, t)) for f, (lo, hi) in ridden if lo <= t <= hi)


def _bends(ridden, a, b):
    """Points for the segment a->b where the faces of _ride lie more than STEP_WARN beside its height: at the ends of a
    ramp. Else a figure put back onto the line there would come out below the bridge."""
    ts = sorted({t for f, _ in ridden for s in [_span(_values(_outline(f.ring), a, b))] if s for t in s if 0 < t < 1})

    def between(t0, z0, t1, z1):
        off = [(abs(_surface(ridden, a, b, t) - z0 - (t - t0) / (t1 - t0) * (z1 - z0)), -t) for t in ts if t0 < t < t1]
        if not off or max(off)[0] <= STEP_WARN:
            return []
        t = -max(off)[1]
        x, y = (round(v) for v in _point(a, b, t))
        z = math.floor(_surface(ridden, a, b, t))
        return between(t0, z0, t, z) + [(x, y, z)] + between(t, z, t1, z1)
    return between(0, a[2], 1, b[2])


# ---- automatic detour ----

class _Obstacle:
    """One or more obstacles that the line goes round together. stands: their Stands; z: of the floor below them, None
    on an own one; faces: those of the bridge they stand on, None on the ground; own: all _Faces."""

    def __init__(self, stands, pts, z, faces, own, margin):
        self.stands, self.z, self.faces, self.own = stands, z, faces, own
        self.names = sorted(s.number for s in stands)
        hull = _hull(pts)
        self.corners = _round_out(_offset(hull, margin))
        self.test = _offset(hull, margin - 2)          # rounding moves an edge in by < 1.5

    def __repr__(self):
        return "Hindernis %d" % self.names[0]

    def meets(self, p, q, t0=0, t1=1):
        """True when the obstacle matters to the part t0..t1 of the line piece p->q, which lies within the margin: it is
        a wall at one of the heights there. One on a bridge does not matter to a line beside the bridge, and one on the
        ground not to a line on a bridge above it, unless it passes through that bridge."""
        if not any(s.touches(_height(p, q, t0), _height(p, q, t1)) for s in self.stands):
            return False
        if self.faces is not None:
            return any(_span(_values(f.on, p, q), t0, t1) for f in self.faces)
        above = self._above(p, q, t0, t1)
        return not above or self._pierced(above) is not None

    def _above(self, p, q, t0, t1):
        """The own faces that carry the line along the whole part, more than STEP_WARN over the floor of the obstacle, or
        []. A face carries it that lies at most STEP_WARN over it, as in Ground.under, however high the line is."""
        out = []
        for f in self.own:
            z = f.at(p), f.at(q)
            s = _span(_values(f.near, p, q) + [tuple(v - w[2] + STEP_WARN for v, w in zip(z, (p, q))),
                                               tuple(self.z - STEP_WARN - 1 - v for v in z)], t0, t1)
            if s:
                out.append((s, f))
        end = t0
        for (lo, hi), _ in sorted(out, key=lambda v: v[0]):
            if lo > end:
                return []
            end = max(end, hi)
        return [f for _, f in out] if out and end >= t1 else []

    def _pierced(self, faces):
        """(number of the obstacle, face) for the first one that is a wall on a bridge one of the faces belongs to, or
        None."""
        groups = {f.group for f in faces}
        for s in self.stands:
            for f in self.own:
                if f.group in groups:
                    for piece in blockmod.decompose(s.ring):
                        part = _all((piece, []), [(e, False) for e in _outline(f.ring)])
                        z = [f.at(v) for v in part[0]] if part else []
                        if z and s.touches(min(z), max(z)):
                            return s.number, f
        return None

    def refuse_pierced(self, p, q, t0=0, t1=1):
        """LineError when the obstacle stands on the ground and the line passes it on a bridge: no way round it is known
        there."""
        from . import drive, limit                              # here: they need this module
        found = self.faces is None and self._pierced(self._above(p, q, t0, t1))
        if found:
            raise LineError([limit.THROUGH % (found[0], drive._name(found[1].where)) +
                             " Die Fahrlinie kann dort nicht automatisch umgelegt werden."])

    def no_room(self):
        names = ", ".join(map(str, self.names))
        if self.faces is not None:
            return LineError(["Neben Hindernis %s ist auf %s kein Platz für die Fahrlinie; Hindernis schmaler oder "
                              "Brücke breiter bauen." % (names, self.stands[0].on.name)])
        return LineError(["Hindernis %s blockiert die Fahrlinie, kein Platz zum Ausweichen." % names])


def _place(n, ring, b, floors):
    want = b.get("section")

    def on(f, p):
        return f[2] <= p[0] <= f[4] and f[3] <= p[1] <= f[5]
    full = [f for f in floors if (want is None or f[0] == want) and all(on(f, p) for p in ring)]
    if len(full) != 1:
        raise LineError(["Hindernis %d liegt nicht auf genau einer waagrechten Bodenebene; die Fahrlinie "
                         "kann nicht automatisch umgelegt werden." % n])
    return full[0][0], full[0][1]


def _obstacles(blocks, floors, margin, stands, own):
    from .stand import Stand                        # here: it needs this module
    if not isinstance(blocks, list):
        raise LineError(["blocks muss eine Liste sein."])
    known = {s.number: s for s in stands or ()}
    # obstacles whose grown outlines overlap on one floor become one (detour around both)
    groups = []                                     # [[stands], points, (section, None) or (None, bridge), z]
    for n, b in enumerate(blocks, 1):
        ring, s = _ring(b) if isinstance(b, dict) else None, known.get(n)
        boden = ring is not None and b.get("boden") is not None
        if ring is None or stands is not None and s is None or boden and (s is None or s.on is None):
            raise LineError(["Hindernis %d ist ungültig; erst mit build prüfen." % n])
        if boden:
            key, z = (None, next((own[i].group for i in s.on.faces if i in own), None)), None
        else:
            section, z = _place(n, ring, b, floors)
            key = section, None
            if s is None:                           # without any floor above it
                top = z - b.get("height", blockmod.DEFAULT_HEIGHT)
                s = Stand(n, ring, section, None, z, top, top - objects.Z_BELOW)
        groups.append([[s], list(ring), key, z])
    merged = True
    while merged:
        merged = False
        for i in range(len(groups)):
            for k in range(i + 1, len(groups)):
                a, c = groups[i], groups[k]
                if a[2] != c[2] or a[2][0] is None and not _side_by_side(a[0], c[0]):
                    continue
                pa = _offset(_hull(a[1]), margin)
                pc = _offset(_hull(c[1]), margin)
                if _overlap(pa, pc):
                    groups[i] = [a[0] + c[0], a[1] + c[1], a[2], a[3]]
                    del groups[k]
                    merged = True
                    break
            if merged:
                break
    return [_Obstacle(sorted(g[0]), g[1], g[3], None if g[2][1] is None and g[3] is not None else
                      [f for f in own.values() if f.group == g[2][1]], list(own.values()), margin) for g in groups]


def _side_by_side(a, c):
    """Obstacles on one bridge are on one level of it (it may cross over itself)."""
    return any(s.touches(t.low) or t.touches(s.low) for s in a for t in c)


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


def _at(e):
    return e["x"], e["y"], e["z"]


def _hit(ob, p, q):
    """(t0, t1), the part of the line piece p->q within the margin of an obstacle that matters to it, or None."""
    c = _clip(ob.test, p, q)
    if c is None or (c[1] - c[0]) * math.hypot(q[0] - p[0], q[1] - p[1]) <= 0.5 or not ob.meets(p, q, *c[:2]):
        return None
    return c[:2]


def _in_the_way(ob, before, e, after):
    """The line point e has to go: it lies too near to the obstacle, on its level. On a bridge also the last point beside
    the bridge when the line goes on to it from there."""
    p = _at(e)
    if not _inside(ob.test, p):
        return False
    if ob.meets(p, p, 0, 0):
        ob.refuse_pierced(p, p, 0, 0)
        return True
    return ob.faces is not None and any(_hit(ob, _at(u), _at(v)) for u, v in ((before, e), (e, after)))


def _rejoin(ob, a, b, flat, walls, floors):
    """Points between a and b after the line points between them fell inside the obstacle: none
    when the straight piece is fine, else the shorter valid way round the obstacle's corners. flat: see _way."""
    p, q = _at(a), _at(b)
    if not _enters(ob.test, p, q) and _way(ob, p, [], q, [ob], walls, floors, flat) is not None:
        return []
    n = len(ob.corners)

    def near(v):
        return min(range(n), key=lambda i: (math.hypot(ob.corners[i][0] - v[0], ob.corners[i][1] - v[1]), i))
    i0, i1 = near(p), near(q)
    sides = []
    for step in (1, -1):
        path, i = [ob.corners[i0]], i0
        while i != i1:
            i = (i + step) % n
            path.append(ob.corners[i])
        sides.append(path)
    return _shorter(ob, p, sides, q, [ob], walls, floors, flat, True)


def _shorter(ob, p, sides, q, obs, walls, floors, flat, strict=False):
    """The shorter valid way round the obstacle (_way) of those over the corners in sides. strict: it may not touch the
    obstacle's margin anywhere."""
    best = None
    for side, path in enumerate(sides):
        if not path:
            continue
        path = _taut(ob, p, path, q)
        if strict and any(_enters(ob.test, u, v) for u, v in zip([p] + path, path + [q])):
            continue
        way = _way(ob, p, path, q, obs, walls, floors, flat)
        if way is not None:
            key = (_length([p] + path + [q]), side)
            if best is None or key < best[0]:
                best = (key, way)
    if best is None:
        raise ob.no_room()
    return [{"x": int(x), "y": int(y), "z": int(z)} for x, y, z in best[1]]


def _taut(ob, p, path, q):
    path = list(path)
    while len(path) > 1 and not _enters(ob.test, p, path[1]):
        path.pop(0)
    while len(path) > 1 and not _enters(ob.test, path[-2], q):
        path.pop()
    return path


def _way(ob, p, path, q, obs, walls, floors, flat):
    """The points (x, y, z) of the way from the line point p over the corners path to the line point q, or None when it
    leaves the floor of the obstacle or meets a wall or an obstacle. flat: on the ground they lie on the floor of the
    obstacle, else at the height of the line."""
    if ob.faces is not None:
        return _way_on_bridge(ob, p, path, q, obs, walls)
    ends, z, total, gone = [p, *path, q], ob.z, _length([p, *path, q]), 0
    way = []
    for u, v in zip(ends, path):
        gone += math.hypot(v[0] - u[0], v[1] - u[1])
        way.append((*v[:2], z if flat else round(_height(p, q, gone / total))))
    return way if _valid(ob, p, way, q, obs, walls, floors) else None


def _valid(ob, p, path, q, obs, walls, floors):
    section = ob.stands[0].section
    rects = [f[2:] for f in floors if f[0] == section]
    on = [any(r[0] <= v[0] <= r[2] and r[1] <= v[1] <= r[3] for r in rects) for v in (p, q)]
    chain = [p] + path + [q]
    for i in range(len(chain) - 1):
        a, b = chain[i], chain[i + 1]
        if (i == 0 and not on[0]) or (i == len(chain) - 2 and not on[1]):
            pass
        elif not _covered(rects, a, b):
            return False
        if _blocked(ob, a, b, obs, i == len(chain) - 2) or any(_rect_hit(w, a, b) for w in walls):
            return False
    return True


def _blocked(ob, a, b, obs, last):
    """The piece runs into the obstacle itself or into another one; behind the way round (last) the next one gets its
    own detour later."""
    return _enters(ob.test, a, b) or not last and any(_hit(o, a, b) for o in obs if o is not ob)


def _way_on_bridge(ob, p, path, q, obs, walls):
    """_way on own floors: it stays on the faces of the bridge and has their heights. Only at a line point p or q beside
    the bridge one piece may lie on none."""
    faces = ob.faces
    beside = [not any(_over(f, v) for f in faces) for v in (p, q)]
    if not path:
        spans = sorted(s for f in faces for s in [_span(_values(f.near, p, q))] if s)
        end = spans[0][0] if spans and beside[0] else 0
        for lo, hi in spans:
            if lo > end:
                return None
            end = max(end, hi)
        if spans and end < 1 and not beside[1] or _wall_on([(0, p[2], 1, q[2])], p, q, walls):
            return None
        return []
    # the level of the bridge that the obstacle stands on, where the bridge crosses over itself
    here = [(min(abs(f.at(path[0]) - s.on.at(*path[0])) for s in ob.stands), f) for f in faces if _over(f, path[0])]
    if not here:
        return None
    start = [f for off, f in here if off <= min(v for v, _ in here) + STEP_WARN]
    way = [(*path[0], math.floor(min(f.at(path[0]) for f in start)))]
    first = _leg(faces, start, way[0], p, beside[0], walls)
    if first is None or _blocked(ob, p, way[0], obs, False):
        return None
    for v in path[1:]:
        ridden = _ride(faces, start, way[-1], v)
        start = [f for f, (_, hi) in ridden if hi == 1 and _over(f, v)]
        if not start:
            return None
        u, v = way[-1], (*v, math.floor(min(f.at(v) for f in start)))
        if _blocked(ob, u, v, obs, False) or _wall_on(_profile(ridden, u, v), u, v, walls):
            return None
        way += _bends(ridden, u, v) + [v]
    last = _leg(faces, start, way[-1], q, beside[1], walls)
    if last is None or _blocked(ob, way[-1], q, obs, True):
        return None
    return first[::-1] + way + last


def _leg(faces, start, v, p, beside, walls):
    """The points of _bends on the piece from the corner v on the faces start to the line point p, or None when it
    leaves the bridge and p does not lie beside it, comes back to the bridge, or meets a wall."""
    ridden = _ride(faces, start, v, p)
    end = max((s[1] for _, s in ridden), default=0)
    if end < 1 and (not beside or any(s and s[1] > end for f in faces for s in [_span(_values(f.near, v, p))])):
        return None
    return None if _wall_on(_profile(ridden, v, p), v, p, walls) else _bends(ridden, v, p)


def _profile(ridden, a, b):
    """[(t0, z there, t1, z there)] of the heights along a->b: those of the faces, then straight on to b."""
    out = [(lo, f.at(_point(a, b, lo)), hi, f.at(_point(a, b, hi))) for f, (lo, hi) in ridden]
    end = max((s[1] for _, s in ridden), default=0)
    if end < 1:
        out.append((end, _surface(ridden, a, b, end) if ridden else a[2], 1, b[2]))
    return out


def _wall_on(profile, a, b, walls):
    """True when a->b with these heights runs into an original wall that holds figures there."""
    for w in walls:
        c = _clip(_corners(w), a, b) if _rect_hit(w, a, b) else None
        if c is None:
            continue
        if len(w) == 4:                                         # nothing known about its heights
            return True
        for t0, z0, t1, z1 in profile:
            lo, hi = max(t0, c[0]), min(t1, c[1])
            if lo <= hi:
                z = [z0 + (t - t0) / (t1 - t0) * (z1 - z0) for t in (lo, hi)]
                if w[4] <= max(z) and min(z) <= w[5]:
                    return True
    return False


def _length(chain):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(chain, chain[1:]))


def _detour(ob, p, q, obs, walls, floors, flat):
    c = _clip(ob.corners, p, q)
    n = len(ob.corners)
    if c is None or c[2] is None or c[3] is None:
        raise LineError(["%r: die Fahrlinie läuft am Hindernis entlang; bitte von Hand umlegen." % ob])
    e0, e1 = c[2], c[3]
    ccw = [ob.corners[(e0 + 1 + k) % n] for k in range((e1 - e0) % n)]
    cw = [ob.corners[(e0 - k) % n] for k in range((e0 - e1) % n)]
    return _shorter(ob, p, (ccw, cw), q, obs, walls, floors, flat)


def route(entries, blocks, floors, walls, margin=MARGIN, stands=None, faces=()):
    """New track.json line (new format) that keeps margin away from every obstacle that is a wall at its height;
    LineError when a point 0 is too close, the line has a fork, or there is no room. Unchanged entries when clear.
    floors, walls: from context; stands: from stand.read, needed for obstacles with "boden" and for the floors above
    others; faces: drive.faces of "befahrbar"."""
    if _old_format(entries):
        raise LineError([FORK])
    obs = _obstacles(blocks, floors, margin, stands, _faces(list(faces)))
    out = [dict(e) for e in entries]
    for ob in obs:
        keep, gap = [], {}                            # {number of the next point kept: heights of those removed}
        for i, e in enumerate(out):
            if _in_the_way(ob, out[i - 1], e, out[(i + 1) % len(out)]):
                if e.get("id") == 0:
                    raise LineError(["Punkt 0 (Start der Rundenzählung) liegt im Hindernis %s oder näher "
                                     "als %d daran; Hindernis oder Punkt 0 verschieben." % (ob.names[0], margin)])
                gap.setdefault(len(keep), []).append(e["z"])
                continue
            keep.append(e)
        if len(keep) < MIN_POINTS:
            raise LineError(["Hindernis %d verdeckt fast die ganze Fahrlinie." % ob.names[0]])
        gap.setdefault(0, []).extend(gap.pop(len(keep), []))
        out = []
        for k, e in enumerate(keep):                  # a removed point leaves a gap: check or bridge it
            out.append(e)
            nxt = (k + 1) % len(keep)
            if gap.get(nxt):
                out += _rejoin(ob, e, keep[nxt], _flat(ob, gap[nxt]), walls, floors)
    for _ in range(len(obs) + 2):
        changed, nxt = False, []
        for i, e in enumerate(out):
            nxt.append(e)
            p, q = _at(e), _at(out[(i + 1) % len(out)])
            hits = [(*c, ob) for ob in obs for c in [_hit(ob, p, q)] if c]
            if not hits:
                continue
            t0, t1, ob = min(hits, key=lambda h: h[0])
            ob.refuse_pierced(p, q, t0, t1)
            nxt += _detour(ob, p, q, obs, walls, floors, _flat(ob, [_height(p, q, (t0 + t1) / 2)]))
            changed = True
        out = nxt
        if not changed:
            break
    else:
        raise LineError(["Der Umweg um die Hindernisse findet kein Ende; die Linie bitte von Hand umlegen."])
    if len(out) > MAX_POINTS:
        raise LineError(["Mit Umweg hätte die Linie %d Punkte (höchstens %d)." % (len(out), MAX_POINTS)])
    return out if out != entries else entries


def _flat(ob, heights):
    """See _way: the line runs near the floor of the obstacle, not on a road high above it."""
    return ob.z is not None and any(abs(z - ob.z) <= HEIGHT for z in heights)
