"""The racing line in track.json (chunk 9), NOTES.md "Strecken-Editor Teil 7: Spike Fahrlinie".

Format (from part 7): racing_line is listed in driving order from node 0; every original node
carries "id" (its node number), new nodes have none. Folders from parts 1-6 list the nodes by
number with "next" and stay valid as long as the count does not change.

The game ties the line to the track: every chunk-0 section has a second grid (header +0xB0..+0xBC)
whose cells name the node one drives towards there, and the computer drivers only move on when
that number is the next node. A renumbered line therefore needs its grids relabelled (retag).
"""
import struct

from . import derive, gt, spatial

MIN_POINTS, MAX_POINTS = 3, 1000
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
    node of the nearest new piece of that stretch (distance in the grid plane)."""
    if len(new) == len(old) and ids == list(range(len(old))):
        return payload
    newidx = {o: i for i, o in enumerate(ids) if o is not None}
    prev = {n.next: i for i, n in enumerate(old)}
    n = len(new)
    out = bytearray(payload)
    for at, centre, local in _grids(payload):
        flags, tag = out[at], out[at + 2]
        if flags & 1 or tag == NO_NODE or tag >= len(old):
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


