"""Start grid (part 8): chunk 11 node 0 anchors the whole grid (NOTES.md, "Startplätze").

Node 0: s16 x, y, z, then the start direction as a unit vector s16 dx, dy, dz (4096 = 1.0),
then 8 more bytes nobody here touches. The driver slots are fixed offsets in the game code,
turned with the direction; only the four measured ones are known (RATMAZE1, single race)."""
import math
import struct

from . import blocks as blockmod, gt, line, objects

OFFSETS = ((14, -249), (-145, -70), (-16, -67), (9, 68))  # at direction +x, player first
HEIGHT = 500            # a block or wall farther above/below the start is another level
# No floor check: neither the floor planes nor the track polygons find the floor under the
# original grids reliably (29 resp. 14 of 41 tracks without a floor; NOTES.md, part 8).
NEAR = 2048             # start farther from racing line point 0 -> hint
TOL = 0.05              # degrees: an angle this close to the original counts as unchanged
NODE0 = struct.Struct("<6h")


class StartError(Exception):
    def __init__(self, messages):
        super().__init__("; ".join(messages))
        self.messages = messages


def _angle(dx, dy):
    return math.degrees(math.atan2(dy, dx)) % 360


def _node0(t, entry=0):
    c = t.chunk(entry, 11)
    if c.count < 1 or len(c.payload) < 20:
        raise gt.FormatError("chunk 11 holds no start node")
    return NODE0.unpack_from(c.payload, 0)


def read(t):
    x, y, z, dx, dy, _ = _node0(t)
    return {"x": x, "y": y, "z": z, "angle": round(_angle(dx, dy), 1)}


def parse(s):
    if not isinstance(s, dict):
        raise StartError(["Startplatz: start muss ein Objekt mit x, y, z und angle sein."])
    errors = []
    out = {}
    for k in ("x", "y", "z"):
        v = s.get(k)
        if isinstance(v, bool) or not isinstance(v, int) or not -32768 <= v <= 32767:
            errors.append("Startplatz: %s muss eine ganze Zahl von -32768 bis 32767 sein (%r)." % (k, v))
        out[k] = v
    a = s.get("angle")
    if isinstance(a, bool) or not isinstance(a, (int, float)) or not math.isfinite(a):
        errors.append("Startplatz: angle muss eine Zahl in Grad sein (%r)." % (a,))
    out["angle"] = a
    if errors:
        raise StartError(errors)
    return out


def slots(s):
    r = math.radians(s["angle"])
    c, n = math.cos(r), math.sin(r)
    return [(int(round(s["x"] + ox * c - oy * n)), int(round(s["y"] + ox * n + oy * c))) for ox, oy in OFFSETS]


def _same_angle(a, b):
    d = (a - b) % 360
    return min(d, 360 - d) <= TOL


def unchanged(t, s):
    x, y, z, dx, dy, _ = _node0(t)
    return (s["x"], s["y"], s["z"]) == (x, y, z) and _same_angle(s["angle"], _angle(dx, dy))


def apply(t, s):
    """Writes the start into node 0 of every entry; False (nothing touched) when s is None or
    equals the original."""
    if s is None or unchanged(t, s):
        return False
    dz = _node0(t)[5]
    h = math.sqrt(max(0, 4096 * 4096 - dz * dz))
    r = math.radians(s["angle"])
    new = NODE0.pack(s["x"], s["y"], s["z"], int(round(h * math.cos(r))), int(round(h * math.sin(r))), dz)
    for e in range(len(t.entries)):
        c = t.chunk(e, 11)
        c.payload = new + c.payload[NODE0.size:]
    return True


def _in_rect(p, r):
    return r[0] <= p[0] <= r[2] and r[1] <= p[1] <= r[3]


def rings(blocks, floors):
    """[(number, ring, z of its floor, height)] of the obstacles; z None: not on one floor, counts on every level."""
    out = []
    for n, b in enumerate(blocks or [], 1):
        ring = line._ring(b) if isinstance(b, dict) else None
        if ring is None:
            continue                       # the build reports broken blocks itself
        try:
            level = line._place(n, ring, b, floors)[1]
        except line.LineError:
            level = None
        out.append((n, ring, level, b.get("height", blockmod.DEFAULT_HEIGHT)))
    return out


def check(s, orig, orig_payload, floors, blocks, entries, full=True):
    """(errors, hints) for the start s; orig = the original start (its slots excuse wall boxes
    the original grid already stands in: steps and ramps). full=False: obstacles only."""
    errors, hints = [], []
    pts = slots(s)
    z = s["z"]
    old = slots(orig)
    walls = []
    for o in objects.read(orig_payload) if full else []:
        if o.type in objects.BOX_TYPES and o.bbox:
            r = (o.bbox[0], o.bbox[1], o.bbox[3], o.bbox[4])
            lo, hi = min(o.bbox[2], o.bbox[5]), max(o.bbox[2], o.bbox[5])
            if lo - HEIGHT <= z <= hi + HEIGHT and not any(_in_rect(p, r) for p in old):
                walls.append(r)
    near = [(n, ring) for n, ring, level, _ in rings(blocks, floors) if level is None or abs(level - z) <= HEIGHT]
    for i, p in enumerate(pts, 1):
        for n, ring in near:
            if line._in_ring(ring, p) or p in ring:
                errors.append("Startplatz: Platz %d (%d, %d) steht in Hindernis %d." % (i, p[0], p[1], n))
        if any(_in_rect(p, r) for r in walls):
            errors.append("Startplatz: Platz %d (%d, %d) steht in einer Wand der Strecke." % (i, p[0], p[1]))
    if full and entries:
        p0 = entries[0]
        d = math.hypot(p0["x"] - s["x"], p0["y"] - s["y"])
        if d > NEAR:
            hints.append("Hinweis: Der Start liegt %d Einheiten von Punkt 0 der Fahrlinie entfernt; "
                         "die Rundenzählung beginnt dort." % d)
        if len(entries) > 1:
            p1 = entries[1]
            want = _angle(p1["x"] - p0["x"], p1["y"] - p0["y"])
            diff = (s["angle"] - want) % 360
            if min(diff, 360 - diff) > 90:
                hints.append("Hinweis: Die Startrichtung weicht %d° von der Richtung der Fahrlinie "
                             "(Punkt 0 → 1) ab." % round(min(diff, 360 - diff)))
    return errors, hints


def problems(orig_bytes, j):
    """(errors, hints) for track.json j against the original .GT bytes; for an unchanged start
    only the user's obstacles count (the original grid on its own floors and walls is not the
    user's to fix)."""
    if not isinstance(j, dict) or "start" not in j:
        return [], []
    try:
        s = parse(j["start"])
        t = gt.read(orig_bytes)
        floors, _ = line.context(orig_bytes, j)
        if unchanged(t, s):          # only the user's own obstacles can be in the way
            return check(s, read(t), b"", floors, j.get("blocks", []), [], full=False)[0], []
        try:
            orig_line = t.racing_line(0)
            entries = line.normalize(j.get("racing_line", line.to_json(orig_line)), orig_line)
        except line.LineError:
            entries = []                   # the build reports the line itself
        return check(s, read(t), t.chunk(0, 0).payload, floors, j.get("blocks", []), entries)
    except StartError as e:
        return e.messages, []
