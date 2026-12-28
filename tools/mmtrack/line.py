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

from . import blocks as blockmod, bridge, derive, gt, headroom, objects, spatial
from .sections import CLEAR, STEP_WARN, _all, _edge, _normal as _normal3, _outline, _plane
from .sprache import T, listed

MIN_POINTS, MAX_POINTS = 3, 255      # grid cells hold the node number in one byte, 0xFF = none
HEIGHT = 500            # a line higher over an obstacle's floor stays at its height on the way round (FROZENPO)
NEXT = 100              # places along the line, this far apart, from which an obstacle has to be out of reach
GAP = 300               # so far behind the end of a road it goes on: the original line may cross a gap (STUDENT)
ROUNDING = 3            # the corners of obstacle, face and way round are rounded: so far a point may lie beside an edge
MARGIN = 300            # detour distance from an obstacle (spike: AI strays up to ~200 off the line)
NEAR = 2 * MARGIN       # so far apart a way round and the line it replaces fall at about the same place
EDGE = 400                 # so far a way round stays from an edge where a driver falls (SLICDICE: 150 to 275 were too few)
TURN = 40                  # a turn of so many degrees is a sharp one: a driver first goes on in an arc
RADIUS = 800               # of that arc: SLICDICE all fell at 600 and 700, 90 % of the original turns up to 70 have 900
AROUND = 50                # the ground is looked at in steps so far apart for that
WAYS = [(round(4096 * math.cos(k * math.pi / 8)), round(4096 * math.sin(k * math.pi / 8))) for k in range(16)]
NO_NODE = 0xFF
ROAD = -1               # stands for the section of an obstacle on the road of a new track, which goes over many
DOWN = T("Daneben geht es bei (%d, %d) von der Straße hinunter.")
FALLS = T("Hinweis: Der Umweg um Hindernis %s verlässt bei (%d, %d) die Straße, wie die Fahrlinie dort schon vorher; "
          "bitte im Spiel prüfen.")
CLOSE = T("Hinweis: Der Umweg um Hindernis %s führt bei (%d, %d) dicht an einer Kante entlang, dort können "
          "Computerfahrer hinunterfallen. Das Hindernis verschieben oder schmaler machen.")
SHARP = T("Hinweis: Der Umweg um Hindernis %s macht bei (%d, %d) eine scharfe Kurve vor einer Kante, dort können "
          "Computerfahrer hinunterfallen. Das Hindernis verschieben oder schmaler machen.")
UNDER = T("Hinweis: Die Fahrlinie führt unter Hindernis %s durch, darum wird sie nicht umgelegt. Soll sie auf dem "
          "Boden des Hindernisses fahren, zuerst ihre Punkte von Hand dort hinauf heben, dann noch einmal umlegen.")
OVER = T("Hinweis: Die Fahrlinie führt über Hindernis %s hinweg; es sperrt dort nicht, darum wird sie nicht umgelegt. "
         "Soll es sperren, höher machen, bis es durch die Straße der Fahrlinie ragt.")
WALL = T("Daneben steht bei (%d, %d) eine Wand.")
INTO = T("Hindernis %s: Die Fahrlinie läuft bei (%d, %d) durch %s; erst dort die Fahrlinie über die Brücke oder weiter "
         "an ihr vorbei legen oder die Brücke schließen, vorher gibt es keinen Umweg.")
OVER_EDGE = T("Hindernis %s: Die Fahrlinie läuft bei (%d, %d) über die Kante von %s; erst dort die Fahrlinie über die "
              "Brücke oder weiter an ihr vorbei legen oder die Brücke schließen, vorher gibt es keinen Umweg.")
ON_BRIDGE = T("Neben Hindernis %s ist auf %s kein Platz für die Fahrlinie; Hindernis schmaler oder Brücke breiter "
              "bauen.")
AT_FOOT = T("Neben Hindernis %s ist auf %s kein Platz für die Fahrlinie; Hindernis vom Fuß der Auffahrt weg "
            "verschieben, schmaler oder Brücke breiter bauen.")
AT_RAMP = T("Hindernis %s blockiert die Fahrlinie an der Auffahrt von %s, kein Platz zum Ausweichen; Hindernis vom Fuß "
            "der Auffahrt weg verschieben.")
BLOCKED = T("Hindernis %s blockiert die Fahrlinie, kein Platz zum Ausweichen.")
FORK = T("Die Linie dieser Strecke hat eine Abzweigung; Punkte hinzufügen, löschen oder umsortieren "
         "geht hier nicht.")


class LineError(Exception):
    """ob: the _Obstacle that route finds no way round."""
    def __init__(self, messages, ob=None):
        super().__init__("; ".join(messages))
        self.messages, self.ob = messages, ob


def walk(nodes):
    """Node numbers from node 0 along next; ValueError for forks or a broken cycle."""
    if any(n.b != -1 for n in nodes):
        raise ValueError("racing line has a fork")
    return _loop(nodes)


def _loop(nodes):
    """walk, over a fork along next."""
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
            errors.append(T("Punkt %d: Eintrag muss ein Objekt mit x, y, z sein.") % i)
            out.append(None)
            continue
        xyz = [e.get(k) for k in ("x", "y", "z")]
        if not all(_int(v, -32768, 32767) for v in xyz):
            errors.append(T("Punkt %d: x, y, z müssen ganze Zahlen von -32768 bis 32767 sein (%r).") % (i, xyz))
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
        raise LineError([T("Die Linie steht im alten Format (mit next) und hat %d Punkte statt %d. "
                           "Punkte hinzufügen oder löschen geht nur im neuen Format: die Strecke neu "
                           "exportieren oder in Blender neu importieren.") % (len(entries), len(orig))])
    xyz = _coords(entries, errors)
    nodes = [gt.RacingNode(**vars(n)) for n in orig]
    changed = False
    for i, (n, e, p) in enumerate(zip(nodes, entries, xyz), 1):
        if p is None:
            continue
        nxt = e.get("next")
        if not _int(nxt, 0, len(nodes) - 1):
            errors.append(T("Punkt %d: next muss eine Punktnummer von 0 bis %d sein (%r).") % (i, len(nodes) - 1, nxt))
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


def _forked(ids, orig):
    """The numbers of all points of a line with a fork: in the order of the numbers, every one with its own, or from
    Blender in driving order. A point without id is the one that was at its place there; deleted and drawn anew at
    the same place comes to the same line."""
    if ids == list(range(len(orig))):
        return ids
    try:
        order = _loop(orig)
    except ValueError:
        order = []
    if len(ids) != len(order) or any(i not in (None, o) for i, o in zip(ids, order)):
        raise LineError([FORK])
    return order


def nodes(entries, orig):
    """(nodes, ids) for track.json entries, ids[i] = original number of node i (None = new);
    None when the line is unchanged. LineError lists every problem."""
    if not isinstance(entries, list):
        raise LineError([T("racing_line muss eine Liste sein.")])
    if entries == to_json(orig):
        return None
    if _old_format(entries):
        return _old(entries, orig)
    errors = []
    if not MIN_POINTS <= len(entries) <= MAX_POINTS:
        errors.append(T("Die Linie braucht mindestens %d und höchstens %d Punkte (%d).")
                      % (MIN_POINTS, MAX_POINTS, len(entries)))
    xyz = _coords(entries, errors)
    ids, seen = [], set()
    for i, e in enumerate(entries, 1):
        v = e.get("id") if isinstance(e, dict) else None
        if v is not None and not _int(v, 0, len(orig) - 1):
            errors.append(T("Punkt %d: id %r gibt es in der Strecke nicht (0 bis %d).") % (i, v, len(orig) - 1))
            v = None
        elif v is not None and v in seen:
            errors.append(T("Punkt %d: id %d kommt doppelt vor.") % (i, v))
            v = None
        if v is not None:
            seen.add(v)
        ids.append(v)
    if entries and ids[0] != 0:
        errors.append(T("Punkt 0 (id 0, Start der Rundenzählung) muss als erster Punkt in der Liste stehen.")
                      if 0 in ids else
                      T("Punkt 0 (id 0, Start der Rundenzählung) fehlt; er darf nicht gelöscht werden."))
    if errors:
        raise LineError(errors)
    try:
        order = walk(orig)
    except ValueError:
        order = None
        ids = _forked(ids, orig)
    if order is None or ids == order:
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
    x, y = a[0] + u * dx - c[0], a[1] + u * dy - c[1]
    return x * x + y * y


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
    the drivers cross, not walls (BATHROOM). But a wall without a cap has a seventh value then, its outlines: a slanted
    wall fills only a part of its box (DOMESTIC), and nobody gets onto it. On a new track (base.py) every wall has them,
    and its other boxes are the road."""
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
    secs, polys = spatial.sections(payload), objects._poly_at(gt.Geometry(payload))
    new = stand.new_track(payload)
    for old, o in zip(objects.read(t.chunk(0, 0).payload), objects.read(payload)):
        if o.type not in objects.BOX_TYPES:
            continue
        # the original line met it at its old place
        r, rings = (old.bbox[0], old.bbox[1], old.bbox[3], old.bbox[4]), ()
        if new or any(_rect_hit(r, pts[i - 1], pts[i]) or (r[0] < pts[i][0] < r[2] and r[1] < pts[i][1] < r[3])
               for i in range(len(pts))):
            if list(o.trees) != [0x40]:
                continue
            rings = tuple(tuple(v[:2] for v in ring) for ring, _, _ in headroom._leaves(
                o, 0x40, objects._base(secs[o.section]), polys))
            if not rings:
                continue
        # on a cap figures stand, up to a step below its top they get onto it
        high = reach.get((o.section, o.index), o.bbox[2] + STEP_WARN + 1)
        lowest = o.bbox[5] + objects.Z_ABOVE if o.trees else high - 1
        wall = o.bbox[0], o.bbox[1], o.bbox[3], o.bbox[4], high, lowest, *([rings] if rings else [])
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
    if len(out) > 1 and out[0] == out[-1]:
        out.pop()                                       # an edge without a length has no direction (_normal)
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
                out.append(T("Hinweis: Die Fahrlinie läuft durch Hindernis %d (zwischen Punkt %d und %d).")
                           % (n, i + 1, (i + 1) % len(pts) + 1))
    return out


def _height(p, q, t):
    """z of the line piece p->q at its part t."""
    return p[2] + t * (q[2] - p[2])


# ---- driving over the floors ----

class _Face(NamedTuple):
    """A drivable face (drive.faces). group: number of its bridge (bridge.groups); near: _near of its ring; plane:
    z = a * x + b * y + c."""
    where: str
    ring: list
    group: int
    deadly: bool
    near: list
    plane: tuple


def _faces(faces):
    """{number in faces: _Face}."""
    return {i: _Face(faces[i].where, faces[i].ring, g, faces[i].deadly, _near(faces[i].ring),
                     _plane(faces[i].ring[0], _normal3(*faces[i].ring[:2], faces[i].ring[-1])))
            for g, numbers in enumerate(bridge.groups(faces)) for i in numbers}


def _near(ring):
    """The conditions (a, b, c), a * x + b * y + c >= 0, for a ring of either direction grown by half a joint, so that
    the floors of a road have no gaps between them (_joined)."""
    return _conditions(ring, bridge.JOIN // 2)


def _conditions(ring, more):
    if blockmod._area2([v[:2] for v in ring]) < 0:
        ring = ring[::-1]
    return [_edge(p, q, -more) for p, q in zip(ring, ring[1:] + ring[:1]) if p[:2] != q[:2]]


def _values(conditions, p, q):
    return [tuple(a * v[0] + b * v[1] + c for v in (p, q)) for a, b, c in conditions]


def _span(values):
    """(lo, hi), the part of 0..1 where all linear functions, given by their values at 0 and at 1, are >= 0; None
    without any, and for a mere point."""
    lo, hi = Fraction(0), Fraction(1)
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
    return (lo, hi) if lo < hi else None


def _point(a, b, t):
    return a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])


class _Over(NamedTuple):
    """A floor over the part lo..hi of a segment. z0, z1: its heights at the parts 0 and 1; face: the _Face, None for
    the original ground."""
    lo: Fraction
    hi: Fraction
    z0: Fraction
    z1: Fraction
    face: _Face

    def z(self, t):
        return self.z0 + t * (self.z1 - self.z0)


def _joined(over):
    """The floors [(span up to the edge (ROUNDING) or None, _Over with the span grown by half a joint)] over a segment
    as [_Over]: a floor reaches half a joint beyond its edge only as far as another one within a step of it goes on
    there. An outer edge is where the figure falls (RATMAZE1: a point 4 beside a ramp)."""
    out = []
    for i, (s, f) in enumerate(over):
        others = [g for k, (_, g) in enumerate(over) if k != i] if s != f[:2] else []

        def beyond(t0, t1):
            """Spans of the other floors at the height of f over its part t0..t1."""
            spans = [(max(t0, g.lo), min(t1, g.hi), g) for g in others]
            return [(u, v) for u, v, g in spans if u <= v and any(_step(f, g, t) for t in (u, v))]
        if s is None:                                   # along the joint
            lo, hi = f.hi, f.lo
            found = beyond(f.lo, f.hi)
        else:
            lo, hi = s
            found = beyond(f.lo, lo) + beyond(hi, f.hi)
        lo, hi = min([lo, *(u for u, _ in found)]), max([hi, *(v for _, v in found)])
        if lo < hi:
            out.append(f._replace(lo=lo, hi=hi))
    return out


class _Drive(NamedTuple):
    """What carries a figure along a segment. parts: [(t0, t1, _Over)]; ok: it gets to the end; by: the own face that
    stopped it or that it would fall from, None for the original ground."""
    parts: list
    ok: bool
    by: _Face

    def own(self):
        return any(f.face for _, _, f in self.parts)

    def end(self):
        """The height at which it gets to the end."""
        return self.parts[-1][2].z(1)


class _Fall(NamedTuple):
    """Where a figure leaves its floor at the height z. below: the floor right under it, None without any; land: the
    height at which it goes on, None when it does not; width: how far behind that place; piece: number of the piece of
    the way."""
    x: Fraction
    y: Fraction
    z: Fraction
    below: Fraction
    land: Fraction
    width: float
    piece: int

    def excused(self, line):
        """One of the falls of the original line is at about the same place, no smaller, and leads to the same height:
        the drivers get along there, or fall in the original as well. A gap that they cross excuses only a gap."""
        def like(f):
            return (math.hypot(self.x - f.x, self.y - f.y) <= NEAR and f.land is not None
                    and self.land - f.land <= STEP_WARN
                    and (f.below is None or self.below is not None and self._depth() - f._depth() <= STEP_WARN)
                    and self.width <= max(2 * f.width, bridge.JOIN))
        return self.land is not None and any(map(like, line))

    def _depth(self):
        return self.below - self.z


class _Ride(NamedTuple):
    """How a figure gets along a way (_Floors.ride). zs: its height at every point; ways: the _Drive.parts of every
    piece; end: the last height, None when it does not get there."""
    zs: list
    ways: list
    falls: list
    end: Fraction


class _Floors:
    """The original ground and the own faces together. ground: ground.Ground of the track as the build has it; without
    it only the level floors (context) are known."""

    def __init__(self, faces, floors, ground=None):
        self.faces, self.ground, self.known = faces, ground, {}
        self.level = [([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], (0, 0, 1))
                      for _, z, x0, y0, x1, y1 in floors]

    def to_edge(self, x, y, z, reach):
        """The way in x/y from a figure at x, y, z to the nearest place where the ground falls off, at most reach. What
        rises by more than a step holds it."""
        for u, v in WAYS:
            at = z
            for d in range(AROUND, reach, AROUND):
                ground = [c[0] - at for c in self.ground.column(x + d * u / 4096, y + d * v / 4096)]
                step = min(ground, key=abs, default=None)
                if step is None or abs(step) > STEP_WARN:
                    if not any(-CLEAR < g < 0 for g in ground):     # nothing holds it there
                        reach = d
                    break
                at += step
        return reach

    def arc(self, p, turn, heading, radius):
        """A figure that goes on from p in an arc through turn (radians) stays on its floor, or something holds it."""
        side, z = 1 if turn > 0 else -1, p[2]
        n = int(abs(turn) * radius) // AROUND + 1
        for i in range(1, n + 1):
            at = heading + turn * i / n
            ground = [c[0] - z for c in self.ground.column(
                p[0] + side * radius * (math.sin(at) - math.sin(heading)),
                p[1] - side * radius * (math.cos(at) - math.cos(heading)))]
            step = min(ground, key=abs, default=None)
            if step is None or abs(step) > STEP_WARN:
                return any(-CLEAR < g < 0 for g in ground)
            z += step
        return True

    def has_own(self, a, b):
        return any(_span(_values(f.near, a, b)) for f in self.faces)

    def over(self, a, b):
        """[_Over] of the segment a->b; for a == b of the point."""
        out = []
        for f in self.faces:
            s = _span(_values(f.near, a, b))
            if s:
                out.append((_span(_values(_conditions(f.ring, ROUNDING), a, b)), _Over(
                    *s, *(f.plane[0] * v[0] + f.plane[1] * v[1] + f.plane[2] for v in (a, b)), f)))
        lo, hi = ([f(a[k], b[k]) + d for k in (0, 1)] for f, d in ((min, -bridge.JOIN), (max, bridge.JOIN)))
        for ring, n in self.level if self.ground is None else self.ground.over(lo, hi):
            s = _span(_values(_near(ring), a, b))
            if s:
                pa, pb, pc = _plane(ring[0], n)
                out.append((_span(_values(_conditions(ring, ROUNDING), a, b)),
                            _Over(*s, *(pa * v[0] + pb * v[1] + pc for v in (a, b)), None)))
        return _joined(out)

    def at(self, p):
        """z of the floor that carries the line at its point p, or None without any: of the one next to the height of
        the line, which often lies beside the road (RATMAZE1: 168 below it), but a figure gets onto every step."""
        zs = [f.z0 for f in self.over(p, p)]
        if not zs:
            return None
        z = min(zs, key=lambda v: (abs(v - p[2]), v))
        while any(0 < z - v <= STEP_WARN for v in zs):
            z = min(v for v in zs if 0 < z - v <= STEP_WARN)
        return z

    def drive(self, a, b, z, t=Fraction(0)):
        """_Drive of a figure from the part t of a->b, where it stands at the height z, straight to b. It is always on
        the highest floor in reach: it gets onto what lies at most STEP_WARN over its feet, and at the end of a floor
        onto what lies at most STEP_WARN below. An own face that is higher, but leaves less than CLEAR below it, stops
        it: the side or the underside of a bridge. So does a deadly one under its feet."""
        over, parts = self.over(a, b), []
        now = min((f for f in over if f.lo <= t < f.hi and abs(f.z(t) - z) <= STEP_WARN), key=lambda f: f.z(t),
                  default=None)
        if now is None:
            return _Drive(parts, False, None)
        while not (now.face and now.face.deadly):
            found = min((e for f in over if f is not now for e in [_event(now, f, t)] if e),
                        key=lambda e: e[:3], default=None)
            if found:
                parts.append((t, found[0], now))
                t, stopped, _, f = found
                if stopped:
                    return _Drive(parts, False, f.face)
                now = f
                continue
            parts.append((t, now.hi, now))
            if now.hi == 1:
                return _Drive(parts, True, None)
            t = now.hi
            after = [f for f in over if f.lo <= t < f.hi and _step(now, f, t)]
            if not after:
                return _Drive(parts, False, now.face)
            now = min(after, key=lambda f: f.z(t))
        return _Drive(parts, False, now.face)

    def ride(self, chain, z):
        """_Ride over the points chain of a figure that stands at the height z on the first one. Other than in drive it
        goes on where the floor ends: beyond a gap when there is floor again within GAP, else on what lies below."""
        zs, ways, falls = [z], [], []
        for i, (a, b) in enumerate(zip(chain, chain[1:])):
            parts, t, ln = [], Fraction(0), math.hypot(b[0] - a[0], b[1] - a[1])
            while True:
                way = self.drive(a, b, z, t)
                parts += way.parts
                if way.ok:
                    break
                if way.parts:
                    t, z = way.parts[-1][1], way.parts[-1][2].z(way.parts[-1][1])
                lower = [(u, f.z(u), f) for f in self.over(a, b) if f.hi > t for u in [max(t, f.lo)]
                         if f.z(u) >= z - STEP_WARN]
                below = min((v for u, v, _ in lower if (u - t) * ln <= bridge.JOIN and v > z), default=None)
                to = None if way.by else min(
                    (e[:2] for e in lower if e[0] > t and (e[0] - t) * ln <= GAP and (below is None or e[1] < below)),
                    default=None) or min((e[:2] for e in lower if e[1] > z), default=None)
                falls.append(_Fall(*_point(a, b, t), z, below, to and to[1], to and float((to[0] - t) * ln), i))
                if to is None:
                    return _Ride(zs, ways + [parts], falls, None)
                t, z = to
            z = parts[-1][2].z(1)
            ways.append(parts)
            zs.append(z)
        return _Ride(zs, ways, falls, z)

    def fits(self, p, q):
        """(_Drive or None, True or False) of the line piece p->q: does a figure get from the floor that carries the
        line at p to the one that does at q?"""
        z, end = self.at(p), self.at(q)
        if z is None or end is None:
            return None, False
        way = self.drive(p, q, z)
        return way, way.ok and abs(way.end() - end) <= STEP_WARN

    def broken(self, line):
        """(x, y, face, over the edge or not) of the first place where the line over these points cannot be driven
        because of a bridge: it runs into the side or the underside of the face, lies below it, or leaves it over its
        edge. None without any."""
        for p, q in zip(line, line[1:]):
            z, end = self.at(p), self.at(q)
            if z is None or end is None:
                continue
            way = self.drive(p, q, z)
            face = way.parts[-1][2].face if way.parts else None
            if way.ok and abs(way.end() - end) > STEP_WARN:
                face = face or next((f.face for f in self.over(q, q) if f.face and f.z0 == end), None)
                if face:
                    return *q[:2], face, False
            if way.by and not way.by.deadly:
                x, y = _point(p, q, way.parts[-1][1])
                return round(x), round(y), way.by, way.by is face
        return None

    def carried(self, p, q):
        """[(t0, t1, _Over)] of the floors that carry the line piece p->q. When it cannot be driven from floor to floor
        those next to its height."""
        if (p, q) not in self.known:
            self.known[p, q] = self._carried(p, q)
        return self.known[p, q]

    def _carried(self, p, q):
        way, fits = self.fits(p, q)
        if fits:
            return way.parts
        over = self.over(p, q)
        n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) // NEXT))
        ts = sorted({Fraction(i, n) for i in range(n + 1)}.union(*((f.lo, f.hi) for f in over)))
        out = []
        for t0, t1 in zip(ts, ts[1:]):
            m = (t0 + t1) / 2
            here = [f for f in over if f.lo <= t0 and t1 <= f.hi]
            if here:
                out.append((t0, t1, min(here, key=lambda f: (abs(f.z(m) - _height(p, q, m)), f.z(m)))))
        return out


def _step(f, g, t):
    """The two floors are at most a step apart there. On the original ground that goes by the whole numbers which the
    game has (ground.Ground.column): FROZENPO has roads 75 and a bit apart."""
    a, b = f.z(t), g.z(t)
    return abs(a - b) <= STEP_WARN or not f.face and not g.face and abs(math.floor(a) - math.floor(b)) <= STEP_WARN


def _event(now, f, t):
    """(where, stopped, z, f) of the first place from t on where a figure on the floor now meets the higher floor f:
    gets onto it, or is stopped by it. None without any."""
    lo, hi = max(t, f.lo), min(now.hi, f.hi)
    if lo > hi or f.hi <= t:
        return None
    d0, d1 = now.z(lo) - f.z(lo), now.z(hi) - f.z(hi)               # how much higher f is
    reach = CLEAR if f.face else STEP_WARN
    if d0 <= 0:
        if d1 <= 0:
            return None
        at, d = lo + (hi - lo) * d0 / (d0 - d1), 0
    elif _step(now, f, lo):
        at, d = lo, 0
    elif d0 < reach:
        at, d = lo, d0
    elif d1 < reach:
        at, d = lo + (hi - lo) * (d0 - reach) / (d0 - d1), reach
    else:
        return None
    return at, d > STEP_WARN, f.z(at), f


# ---- automatic detour ----

class _Obstacle:
    """One or more obstacles that the line goes round together. stands: their Stands; z: of the floor below them, None
    on an own one and on the road of a new track (road); own: they stand on a bridge; floors: _Floors."""

    def __init__(self, stands, pts, z, own, floors, margin):
        self.stands, self.z, self.own, self.floors = stands, z, own, floors
        self.road = stands[0].on is not None and not own
        self.names = sorted(s.number for s in stands)
        hull = _hull(pts)
        self.corners = _round_out(_offset(hull, margin))
        self.test = _offset(hull, margin - 2)          # rounding moves an edge in by < 1.5
        # without an own face near it an obstacle counts by the height of the line alone, as before there were bridges
        self.near = own or self.road or any(_overlap([v[:2] for v in f.ring], self.test) for f in floors.faces)
        self.fault = None                              # where a way round could not be driven, from _worse
        self.least = None                              # (length, way, falls) that gets on no worse than the line (_way)
        self.falls = []                                # [(point before, point after, place)] of the ways taken so
        self.edge = 0                                  # so far a way round is to stay from an edge (route)
        self.close = []                                # [(point before, point after, place)] of ways nearer to one

    def __repr__(self):
        return T("Hindernis %d") % self.names[0]

    def meets(self, p, q, t0=0, t1=1):
        """True when the obstacle matters to the part t0..t1 of the line piece p->q, which lies within the margin.
        Without a bridge near it: it is a wall at one of the heights there. Else each part counts at the height of the
        floor that carries it: the line runs through the wall there, or a figure beside the line can get to it (_reached).
        LineError when that is on a floor through which the obstacle passes: no way round it is known there."""
        if not self.near:
            return self._by_height(p, q, t0, t1)
        t0, t1, out = Fraction(t0), Fraction(t1), False
        for a, b, f in self.floors.carried(p, q):
            a, b = max(a, t0), min(b, t1)
            if a <= b:
                for s in self.stands:
                    out = self._through(s, p, q, a, b, f) or self._reached(s, p, q, a, b, f) or out
        return out

    def _by_height(self, p, q, t0, t1):
        return any(s.touches(_height(p, q, t0), _height(p, q, t1)) for s in self.stands)

    def _through(self, s, p, q, a, b, f):
        """The part a..b of p->q, carried by f, runs through the outline of s where that is a wall."""
        for u, v in _crossed(s.ring, p, q):
            u, v = max(a, u), min(b, v)
            if u < v:
                z = [f.z(t) if f.face else _height(p, q, t) for t in (u, v)]
                if s.touches(*z):
                    self._refuse(s, _point(p, q, (u + v) / 2), min(z), f.face)
                    return True
        return False

    def _reached(self, s, p, q, a, b, f, ahead=False):
        """A figure gets from the part a..b of p->q, carried by f, straight to s where that is a wall. One on a bridge
        does not matter to a line on the ground beside the bridge. ahead: only where s does not lie behind it."""
        if self.own and not f.face:
            return False
        n = int((b - a) * math.hypot(q[0] - p[0], q[1] - p[1])) // NEXT + 1
        for t in [a + (b - a) * i / n for i in range(n + 1)]:
            v = tuple(round(k) for k in _point(p, q, t))
            to = _nearest(s.ring, v)
            if ahead and (to[0] - v[0]) * (q[0] - p[0]) + (to[1] - v[1]) * (q[1] - p[1]) < 0:
                continue
            way = self.floors.drive(v, to, f.z(t))
            if way.ok:
                z = way.end()
                if s.touches(z):
                    self._refuse(s, to, z, way.parts[-1][2].face)
                    return True
            elif not way.by and not way.own() and s.touches(_height(p, q, t)):
                return True                             # nothing of the project's own between them
        return False

    def passed(self, line):
        """True when the closed line passes the obstacle without a bridge near it although it has the height of a wall
        there: the road that carries the line is known everywhere within the margin, and nobody on it is held or gets to
        the wall ahead (WARGAME, where the line lies beside its road; KIDPARTY, where it runs over the obstacle on a
        road and falls down behind it)."""
        if self.near or self.floors.ground is None:
            return False
        for p, q in zip(line, line[1:] + line[:1]):
            c = _clip(self.test, p, q)
            if c is None:
                continue
            done = c[0]
            for a, b, f in self.floors.carried(p, q):
                a, b = max(a, c[0]), min(b, c[1])
                if a > b:
                    continue
                if a > done or any(self._reached(s, p, q, a, b, f, True) or any(
                        s.touches(f.z(max(a, u)), f.z(min(b, v))) for u, v in _crossed(s.ring, p, q)
                        if max(a, u) < min(b, v)) for s in self.stands):
                    return False
                done = b
            if done < c[1]:
                return False
        return True

    def _refuse(self, s, at, z, face):
        """LineError when the own face at the height z lies above the floor of the obstacle s."""
        from . import drive, limit                              # here: they need this module
        if face and (s.low if s.on is None else s.on.at(*at)) - z > STEP_WARN:
            raise LineError([listed([limit.THROUGH % (s.number, drive._name(face.where)), T(
                "Die Fahrlinie kann dort nicht automatisch umgelegt werden; Hindernis niedriger machen oder "
                "verschieben.")], " ")])

    def _foot(self):
        """The name of a bridge with a way up within the margin, or None: hardly any way round leads onto a ramp."""
        from . import drive                                     # here: it needs this module
        inside = [(e, False) for e in _outline([(*v, 0) for v in self.corners])]
        for f in self.floors.faces if self.near else ():
            part = _all(([v[:2] for v in f.ring], []), inside) if f.plane[:2] != (0, 0) else None
            for v in part[0] if part else ():
                z = f.plane[0] * v[0] + f.plane[1] * v[1] + f.plane[2]
                if any(not g.face and abs(g.z0 - z) <= STEP_WARN for g in self.floors.over(v, v)):
                    return drive._name(f.where)
        return None

    def no_room(self, line):
        """LineError: there is no way round. line: the points of the line that it was to replace."""
        from . import drive                                     # here: it needs this module
        names, foot, broken = ", ".join(map(str, self.names)), self._foot(), self.floors.broken(line)
        if broken:                                              # then no place beside the obstacle would help
            x, y, face, edge = broken
            return LineError([(OVER_EDGE if edge else INTO) % (names, x, y, drive._name(face.where))], self)
        if self.own:
            text = (AT_FOOT if foot else ON_BRIDGE) % (names, self.stands[0].on.name)
        else:
            text = AT_RAMP % (names, foot) if foot else BLOCKED % names
        why = [self.fault[2] % self.fault[:2]] if self.fault else []
        return LineError([listed([text, *why], " ")], self)


def _nearest(ring, p):
    """The point of a closed outline nearest to p, rounded; p itself when it lies inside."""
    if _in_ring(ring, p):
        return p
    best = None
    for a, b in zip(ring, ring[1:] + ring[:1]):
        d = b[0] - a[0], b[1] - a[1]
        t = max(0, min(1, Fraction((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1], d[0] ** 2 + d[1] ** 2)))
        v = _point(a, b, t)
        off = (v[0] - p[0]) ** 2 + (v[1] - p[1]) ** 2
        if best is None or off < best[0]:
            best = off, v
    return tuple(round(k) for k in best[1])


def _place(n, ring, b, floors):
    want = b.get("section")

    def on(f, p):
        return f[2] <= p[0] <= f[4] and f[3] <= p[1] <= f[5]
    full = [f for f in floors if (want is None or f[0] == want) and all(on(f, p) for p in ring)]
    if len(full) != 1:
        raise LineError([T("Hindernis %d liegt nicht auf genau einer waagrechten Bodenebene; die Fahrlinie "
                           "kann nicht automatisch umgelegt werden.") % n])
    return full[0][0], full[0][1]


def _obstacles(blocks, floors, margin, stands, own, over):
    from .stand import Stand                        # here: it needs this module
    if not isinstance(blocks, list):
        raise LineError([T("blocks muss eine Liste sein.")])
    known = {s.number: s for s in stands or ()}
    # obstacles whose grown outlines overlap on one floor become one (detour around both)
    groups = []                                     # [[stands], points, (section or ROAD, None) or (None, bridge), z]
    for n, b in enumerate(blocks, 1):
        ring, s = _ring(b) if isinstance(b, dict) else None, known.get(n)
        boden = ring is not None and b.get("boden") is not None
        if ring is None or stands is not None and s is None or boden and (s is None or s.on is None):
            raise LineError([T("Hindernis %d ist ungültig; erst mit build prüfen.") % n])
        if s is not None and s.on is not None and not boden:
            key, z = (ROAD, None), None
        elif boden:
            key, z = (None, own[s.on.faces[0]].group), None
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
                if a[2] != c[2] or a[2][0] in (None, ROAD) and not _side_by_side(a[0], c[0]):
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
    return [_Obstacle(sorted(g[0]), g[1], g[3], g[2][0] is None, over, margin) for g in groups]


def _side_by_side(a, c):
    """Obstacles on one bridge, or on the road, are on one level of it (it may cross over itself)."""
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
    """The line point e has to go: it lies too near to the obstacle, on its level. Near a bridge also when a piece of the
    line beside it is hit: no way round starts within the margin."""
    p = _at(e)
    return _inside(ob.test, p) and (
        ob.meets(p, p) or ob.near and any(_hit(ob, _at(u), _at(v)) for u, v in ((before, e), (e, after))))


def _rejoin(ob, line, flat, walls, floors):
    """Points between the first and the last point of line after those between them fell inside the obstacle: those of
    the straight piece (_way) when it is fine, else the shorter valid way round the obstacle's corners. flat: see
    _way."""
    p, q, ob.fault, ob.least = line[0], line[-1], None, None
    straight = None if _enters(ob.test, p, q) else _way(ob, line, [], [ob], walls, floors, flat)
    if straight is not None:
        return _entries(straight)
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
    return _shorter(ob, line, sides, [ob], walls, floors, flat, True)


def _shorter(ob, line, sides, obs, walls, floors, flat, strict=False):
    """The shorter valid way round the obstacle (_way) of those over the corners in sides, from the first to the last
    point of line, the piece it replaces. strict: it may not touch the obstacle's margin anywhere."""
    p, q = line[0], line[-1]

    def shortest(paths):
        best = None
        for number, path in enumerate(paths):
            if strict and any(_enters(ob.test, u, v) for u, v in zip([p] + path, path + [q])):
                continue
            key = 0, _length([p] + path + [q]), number
            if best is None or key < best[0]:
                way = _way(ob, line, path, obs, walls, floors, flat)
                if way is not None:
                    short, at = _short(ob, line, [p, *way, q])
                    key = short, *key[1:]
                    if best is None or key < best[0]:
                        best = key, way, at
        return best
    sides = [path for path in sides if path]
    best = shortest([_taut(ob, p, path, q) for path in sides])
    least = ob.least
    if best is None and (ob.floors.faces or ob.fault):  # a corner more may lead past the side of a ramp
        best = shortest([path[i:k] for path in sides for i in range(len(path)) for k in range(i + 1, len(path) + 1)])
    if best is None:
        best = least or ob.least
        if best is None:
            raise ob.no_room(line)
        ob.falls += best[2]
    elif best[2]:
        ob.close.append(best[2])
    return _entries(best[1])


def _short(ob, line, way):
    """(how much nearer way comes to an edge than ob.edge and than the piece of the line that it replaces, None or
    (point before, point after, place)) beside the obstacle."""
    if not ob.edge or ob.floors.ground is None:
        return 0, None
    (x0, y0), (x1, y1) = (tuple(f(v[k] for v in ob.corners) for k in (0, 1)) for f in (min, max))

    def nearest(pts):
        best = ob.edge, None
        for a, b in zip(pts, pts[1:]):
            n = int(math.hypot(b[0] - a[0], b[1] - a[1])) // NEXT + 1
            for i in range(n + 1):
                x, y, z = (a[k] + (b[k] - a[k]) * i / n for k in range(3))
                if x0 <= x <= x1 and y0 <= y <= y1:
                    d = ob.floors.to_edge(x, y, z, best[0])
                    if d < best[0]:
                        best = d, (tuple(a[:2]), tuple(b[:2]), (round(x), round(y)))
        return best
    (near, at), (before, _) = nearest(way), nearest(line)
    return (before - near, at) if near < before else (0, None)


def _entries(way):
    return [{"x": int(x), "y": int(y), "z": int(z)} for x, y, z in way]


def _taut(ob, p, path, q):
    path = list(path)
    while len(path) > 1 and not _enters(ob.test, p, path[1]):
        path.pop(0)
    while len(path) > 1 and not _enters(ob.test, path[-2], q):
        path.pop()
    return path


def _way(ob, line, path, obs, walls, floors, flat):
    """The points (x, y, z) of the way from the first point of line, the piece it replaces, over the corners path to the
    last one, or None when it leaves the floor of the obstacle, meets a wall or an obstacle or cannot be driven. flat:
    on the ground they lie on the floor of the obstacle, else at the height of the line. As soon as an own face lies
    under the way: _way_driven. When a figure does not get along it so, the points lie on the floors that it is really
    on, all the way from p (_Floors.ride): the line may drop from one road to another between two of its points, and
    then the height between them says nothing. Some original lines fall themselves (FROZENPO). A way that falls only
    where the line does, no deeper, is kept as ob.least, for where there is no other."""
    p, q = line[0], line[-1]
    chain = [p, *path, q]
    if ob.own or ob.road or any(ob.floors.has_own(u, v) for u, v in zip(chain, chain[1:])):
        return _way_driven(ob, p, path, q, obs, walls)
    z, total, gone = ob.z, _length(chain), 0
    way = []
    for u, v in zip(chain, path):
        gone += math.hypot(v[0] - u[0], v[1] - u[1])
        way.append((*v[:2], z if flat else round(_height(p, q, gone / total))))
    if not _valid(ob, p, way, q, obs, walls, floors):
        return None
    if _drivable(ob.floors, [p, *way, q], walls):
        return way
    start = ob.floors.at(p)
    if start is None:
        ob.fault = ob.fault or (*p[:2], DOWN)
        return None
    ride = ob.floors.ride(chain, start)
    fault = _worse(ob.floors, chain, ride, line, walls)
    if fault:
        ob.fault = ob.fault or fault
        return None
    end = ob.floors.at(q)
    # where the line gets up to a road without a floor that leads there (BATHROOM: a jump) its own heights know better
    if ride.falls or end is None or ride.end - end <= STEP_WARN:
        way = [(*v[:2], math.floor(z)) for v, z in zip(path, ride.zs[1:])]
    if not ride.falls and end is not None and abs(ride.end - end) <= STEP_WARN:
        return way
    ob.fault = ob.fault or (*(round(v) for v in (ride.falls[0][:2] if ride.falls else q[:2])), DOWN)
    key = _length(chain)
    if ob.least is None or key < ob.least[0]:
        ob.least = key, way, [(*(v[:2] for v in chain[f.piece:f.piece + 2]), (round(f.x), round(f.y))) for f in ride.falls]
    return None


def _worse(floors, chain, ride, line, walls):
    """(x, y, reason % (x, y)) of the first place at which a figure on the way round (ride) runs into a wall or gets on
    worse than on line, the piece it replaces: falls where that does not (_Fall.excused) or arrives at a height at
    which neither the line goes on nor a figure on it arrives. None without any."""
    before, end = floors.ride(line, ride.zs[0]), floors.at(line[-1])
    for i, (a, b) in enumerate(zip(chain, chain[1:])):
        t = _wall_on(ride.ways[i], a, b, [w for w in walls if len(w) == 7]) if i < len(ride.ways) else None
        if t is not None:
            return *(round(v) for v in _point(a, b, t)), WALL
        for f in ride.falls:
            if f.piece == i and not f.excused(before.falls):
                return round(f.x), round(f.y), DOWN
    if any(z is not None and abs(ride.end - z) <= STEP_WARN for z in (end, before.end)):
        return None
    return *line[-1][:2], DOWN


def _drivable(floors, line, walls):
    """A figure gets along every piece of a line, from the floor that carries it at one end to the one at the other.
    walls: _valid sees to those without outlines."""
    walls = [w for w in walls if len(w) == 7]
    return all((floors.ground is None or floors.fits(a, b)[1]) and _wall_on(floors.carried(a, b), a, b, walls) is None
               for a, b in zip(line, line[1:]))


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
        if _blocked(ob, a, b, obs, i == len(chain) - 2) or any(_rect_hit(w, a, b) for w in walls if len(w) < 7):
            return False
    return True


def _blocked(ob, a, b, obs, last):
    """The piece runs into the obstacle itself or into another one; behind the way round (last) the next one gets its
    own detour later."""
    try:
        return _enters(ob.test, a, b) or not last and any(_hit(o, a, b) for o in obs if o is not ob)
    except LineError:                                   # one through a bridge: maybe the other side is free
        return True


def _way_driven(ob, p, path, q, obs, walls):
    """_way where there are bridges: a figure drives it from floor to floor (_Floors.drive), from the one that carries
    the line at p to the one that does at q, and every point lies on the floor that carries it. Where the line would
    run more than STEP_WARN beside an own face it gets further points."""
    chain, last, end = [p[:2], *(v[:2] for v in path), q[:2]], len(path), ob.floors.at(q)
    for _ in range(MAX_POINTS):
        z = ob.floors.at(p)
        if z is None or end is None:
            return None
        zs, ways = [z], []
        for a, b in zip(chain, chain[1:]):
            way = ob.floors.drive(a, b, zs[-1])
            if not way.ok:
                return None
            ways.append(way)
            zs.append(way.end())
        if abs(zs[-1] - end) > STEP_WARN:
            return None
        bends = [_bend(way, *chain[i:i + 2], *zs[i:i + 2], ob.road) for i, way in enumerate(ways)]
        bends = [(i, v) for i, v in enumerate(bends) if v]
        if not bends:
            break
        for i, v in reversed(bends):
            chain.insert(i + 1, v)
            last += i < last
    else:
        return None
    pts = [p, *((*v, math.floor(z)) for v, z in zip(chain[1:-1], zs[1:-1])), q]
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        if _blocked(ob, a, b, obs, i >= last):
            return None
        t = _wall_on(ways[i].parts, a, b, walls)
        if t is not None:
            ob.fault = ob.fault or (*(round(v) for v in _point(a, b, t)), WALL)
            return None
    return pts[1:-1]


def _bend(way, a, b, z0, z1, road):
    """The point (x, y) of the segment a->b, driven as way says from the height z0 to z1, at the edge of an own face
    (road: of any floor) where a floor lies farthest from the straight line between them, or None when none does by
    more than STEP_WARN. Else a figure put back onto the line there would come out below the bridge."""
    edges = {t for _, _, f in way.parts if f.face for s in [_span(_values(_outline(f.face.ring), a, b))] if s for t in s}
    # where it gets from one floor to the next, up to half a joint beside the edge: a step has two sides
    steps = {t for (_, t, f), (_, _, g) in zip(way.parts, way.parts[1:]) if f.face or g.face or road}
    for ts in edges, steps:
        off = [(max(abs(f.z(t) - z0 - t * (z1 - z0)) for t0, t1, f in way.parts if t0 <= t <= t1), -t, v)
               for t in ts for v in [tuple(round(k) for k in _point(a, b, t))] if v not in (tuple(a), tuple(b))]
        if off and max(off)[0] > STEP_WARN:
            return max(off)[2]
    return None


def _wall_on(parts, a, b, walls):
    """The part of a->b, driven as parts say (_Drive), at which it runs into an original wall (context) that holds
    figures there, else None."""
    for w in walls:
        for u, v in _in_wall(w, a, b):
            if len(w) == 4:                                     # nothing known about its heights
                return u
            for t0, t1, f in parts:
                lo, hi = max(t0, u), min(t1, v)
                if lo <= hi:
                    z = f.z(lo), f.z(hi)
                    if w[4] <= max(z) and min(z) <= w[5]:
                        return lo
    return None


def _in_wall(w, a, b):
    """[(t0, t1)] of the parts of a->b in the outlines of a wall when they are known, else in its box."""
    if not _rect_hit(w, a, b):
        return []
    if len(w) < 7:
        return [_clip(_corners(w), a, b)[:2]]
    ln = math.hypot(b[0] - a[0], b[1] - a[1])
    return [(t0, t1) for ring in w[6] for t0, t1 in _crossed(ring, a, b) if (t1 - t0) * ln > 0.5]


def _length(chain):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(chain, chain[1:]))


def _detour(ob, p, q, obs, walls, floors, flat):
    c, ob.fault, ob.least = _clip(ob.corners, p, q), None, None
    n = len(ob.corners)
    if ob.near and (c is None or c[2] is None or c[3] is None):
        if _inside(ob.test, p) or _inside(ob.test, q):      # on another level
            raise ob.no_room([p, q])
        return _rejoin(ob, [p, q], flat, walls, floors)     # an end lies just at the margin
    if c is None or c[2] is None or c[3] is None:
        raise LineError([T("%s: die Fahrlinie läuft am Hindernis entlang; bitte von Hand umlegen.") % repr(ob)], ob)
    e0, e1 = c[2], c[3]
    ccw = [ob.corners[(e0 + 1 + k) % n] for k in range((e1 - e0) % n)]
    cw = [ob.corners[(e0 - k) % n] for k in range((e0 - e1) % n)]
    return _shorter(ob, [p, q], (ccw, cw), obs, walls, floors, flat)


def route(entries, blocks, floors, walls, margin=MARGIN, stands=None, faces=(), ground=None, hints=None, left=None,
          edge=0):
    """New track.json line (new format) that keeps margin away from every obstacle that is a wall at its height;
    LineError when a point 0 is too close, the line has a fork, or there is no room. Unchanged entries when clear.
    floors, walls: from context; stands: from stand.read, needed for obstacles with "boden" and for the floors above
    others; faces: drive.faces of "befahrbar"; ground: ground.Ground for the ways up to them, else only floors.
    Every piece of a way round can be driven at the height it has there, on the ground as far as the line itself could
    (_way_driven, _worse); hints: a list that gets a message for every place where the line falls and the way round as
    well, and for every obstacle that the line passes above or below. Where there is no way, but nobody on the line
    gets to the obstacle anyway, it stays. left: a list; then an obstacle without a way round it is left in the way, and
    the list gets the messages about it. edge: of the ways round one that stays so far from every edge of the ground is
    taken, or the one that comes least near to it, with a hint."""
    if _old_format(entries):
        raise LineError([FORK])
    own = _faces(list(faces))
    obs = _obstacles(blocks, floors, margin, stands, own, _Floors(list(own.values()), floors, ground))
    for ob in obs:
        ob.edge = edge
    while True:
        try:
            out = _routed(entries, obs, floors, walls, margin)
        except LineError as e:
            if e.ob is None or not e.ob.passed([_at(v) for v in entries]):
                if e.ob is None or left is None:
                    raise
                left += e.messages
            obs = [ob for ob in obs if ob is not e.ob]
            continue
        if hints is not None:
            hints += _falling(out, obs) + _sharp(entries, out, obs) + _missed(entries, obs)
        return out


def _falling(entries, obs):
    """Hints about the ways round that fall where the line did (_way) or lead along an edge (_short), as far as they are
    still part of the line."""
    pts = [(e["x"], e["y"]) for e in entries]
    pieces = set(zip(pts, pts[1:] + pts[:1]))
    return [text % (", ".join(map(str, ob.names)), *v) for text, ways in ((FALLS, "falls"), (CLOSE, "close")) for ob in obs
            for v in dict.fromkeys(at for a, b, at in getattr(ob, ways) if (a, b) in pieces)]


def _sharp(entries, out, obs):
    """Hints about the sharp turns that the ways round made, behind which the ground ends (route, edge): not where the
    line itself had about the same."""
    if not obs or not obs[0].edge or obs[0].floors.ground is None:
        return []

    def sharp(entries):
        pts = [_at(e) for e in entries]
        for a, p, b in zip(pts[-1:] + pts[:-1], pts, pts[1:] + pts[:1]):
            u, v = (p[0] - a[0], p[1] - a[1]), (b[0] - p[0], b[1] - p[1])
            turn = math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])
            if abs(turn) >= math.radians(TURN) and not obs[0].floors.arc(p, turn, math.atan2(u[1], u[0]), RADIUS):
                yield p, math.degrees(abs(turn))
    said, before = {}, dict(sharp(entries))
    for p, turn in sharp(out):
        if turn > before.get(p, -TURN) + TURN / 2:
            said.setdefault(min(obs, key=lambda ob: min(math.dist(p[:2], c[:2]) for c in ob.corners)), p)
    return [SHARP % (", ".join(map(str, ob.names)), *p[:2]) for ob, p in said.items()]


def _missed(entries, obs):
    """Hints about the obstacles that the line comes near to only at heights at which they are no wall. One of its
    roads may well cross another: no hint when a piece near the obstacle, a way round it say, is at the height."""
    out, pts = [], [_at(e) for e in entries]
    pieces = list(zip(pts, pts[1:] + pts[:1]))
    for ob in obs:
        if ob.road:                                     # what leads over it or below it is another way of the road
            continue
        wide = _offset(ob.corners, MARGIN)
        try:
            if any(ob._by_height(p, q, *c[:2]) or _hit(ob, p, q) for p, q in pieces for c in [_clip(wide, p, q)] if c):
                continue
        except LineError:                               # through a bridge: it is at the height of the line
            continue
        passes = [_height(p, q, (c[0] + c[1]) / 2) for p, q in pieces for c in [_clip(ob.test, p, q)] if c]
        if passes:                                      # smaller z is higher
            out.append((UNDER if min(passes) > max(s.low for s in ob.stands) else OVER) % ", ".join(map(str, ob.names)))
    return out


def _routed(entries, obs, floors, walls, margin):
    """route round obs."""
    out = [dict(e) for e in entries]
    for ob in obs:
        ob.falls, ob.close = [], []
    for ob in obs:
        keep, gap = [], {}                            # {number of the next point kept: those removed before it}
        for i, e in enumerate(out):
            if _in_the_way(ob, out[i - 1], e, out[(i + 1) % len(out)]):
                if e.get("id") == 0:
                    raise LineError([T("Punkt 0 (Start der Rundenzählung) liegt im Hindernis %s oder näher "
                                       "als %d daran; Hindernis oder Punkt 0 verschieben.")
                                           % (ob.names[0], margin)], ob)
                gap.setdefault(len(keep), []).append(_at(e))
                continue
            keep.append(e)
        if len(keep) < MIN_POINTS:
            raise LineError([T("Hindernis %d verdeckt fast die ganze Fahrlinie.") % ob.names[0]], ob)
        gap[0] = gap.pop(len(keep), []) + gap.get(0, [])
        out = []
        for k, e in enumerate(keep):                  # a removed point leaves a gap: check or bridge it
            out.append(e)
            nxt = (k + 1) % len(keep)
            if gap.get(nxt):
                out += _rejoin(ob, [_at(e), *gap[nxt], _at(keep[nxt])], _flat(ob, [v[2] for v in gap[nxt]]), walls, floors)
    for _ in range(len(obs) + 2):
        changed, nxt = False, []
        for i, e in enumerate(out):
            nxt.append(e)
            p, q = _at(e), _at(out[(i + 1) % len(out)])
            hits = [(*c, ob) for ob in obs for c in [_hit(ob, p, q)] if c]
            if not hits:
                continue
            t0, t1, ob = min(hits, key=lambda h: h[0])
            nxt += _detour(ob, p, q, obs, walls, floors, _flat(ob, [_height(p, q, (t0 + t1) / 2)]))
            changed = True
        out = nxt
        if not changed:
            break
    else:
        raise LineError([T("Der Umweg um die Hindernisse findet kein Ende; die Linie bitte von Hand umlegen.")])
    if len(out) > MAX_POINTS:
        raise LineError([T("Mit Umweg hätte die Linie %d Punkte (höchstens %d).") % (len(out), MAX_POINTS)])
    return out if out != entries else entries


def rerouted(orig_gt, j, hints=None, left=None):
    """(entries, new) for track.json j on the original .GT bytes: its racing line in the new format, and route of it
    (hints, left: see there).
    LineError also for what trackdir.write_json could not write afterwards."""
    from . import drive, stand, trackdir            # here: they need this module
    from .ground import Ground
    errors = trackdir.list_problems(j)
    if errors:
        raise LineError(errors)
    t = gt.read(orig_gt)
    floors, walls = context(orig_gt, j)
    entries, faces = normalize(j.get("racing_line"), t.racing_line(0)), drive.faces(j.get("befahrbar"))
    new = route(entries, j.get("blocks", []), floors, walls, stands=stand.read(orig_gt, j), faces=faces,
                ground=Ground(trackdir.ground_payload(t, j)), hints=hints, left=left,
                edge=0 if j.get("strasse") else EDGE)
    if new != entries and any(n.b != -1 for n in t.racing_line(0)):
        raise LineError([FORK])                     # the build takes no more and no fewer points there
    return entries, new


def _flat(ob, heights):
    """See _way: the line runs near the floor of the obstacle, not on a road high above it."""
    return ob.z is not None and any(abs(z - ob.z) <= HEIGHT for z in heights)
