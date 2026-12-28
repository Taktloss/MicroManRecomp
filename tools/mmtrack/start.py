"""Start grid (part 8): chunk 11 node 0 anchors the whole grid (NOTES.md, "Startplätze").

Node 0: s16 x, y, z, then the start direction as a unit vector s16 dx, dy, dz (4096 = 1.0),
then 8 more bytes nobody here touches. The driver slots are fixed offsets in the game code,
turned with the direction; only the four measured ones are known (RATMAZE1, single race)."""
import math
import struct

from . import bridge, drive, gt, headroom, limit, line, objects, spatial, stand
from .ground import Ground
from .sections import ABYSS, EDGE, STEP_WARN, _inside, _normal, _plane
from .sprache import T

OFFSETS = ((14, -249), (-145, -70), (-16, -67), (9, 68))  # at direction +x, player first
HEIGHT = 500            # an obstacle or wall this far above/below the start is an error, else at most a hint (_verdict)
# No floor check: neither the floor planes nor the track polygons find the floor under the
# original grids reliably (29 resp. 14 of 41 tracks without a floor; NOTES.md, part 8).
NEAR = 2048             # start farther from racing line point 0 -> hint
TOL = 0.05              # degrees: an angle this close to the original counts as unchanged
NODE0 = struct.Struct("<6h")


# (as an error, as a hint)
IN_OBSTACLE = (T("Startplatz: Platz %d (%d, %d) steht in Hindernis %d."),
               T("Hinweis: Startplatz: Platz %d (%d, %d) steht in Hindernis %d; auch in der Höhe des Starts sperrt das "
                 "noch."))
IN_WALL = (T("Startplatz: Platz %d (%d, %d) steht in einer Wand der Strecke."),
           T("Hinweis: Startplatz: Platz %d (%d, %d) steht in einer Wand der Strecke; auch in der Höhe des Starts "
             "sperrt das noch."))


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
        raise StartError([T("Startplatz: start muss ein Objekt mit x, y, z und angle sein.")])
    errors = []
    out = {}
    for k in ("x", "y", "z"):
        v = s.get(k)
        if isinstance(v, bool) or not isinstance(v, int) or not -32768 <= v <= 32767:
            errors.append(T("Startplatz: %s muss eine ganze Zahl von -32768 bis 32767 sein (%r).") % (k, v))
        out[k] = v
    a = s.get("angle")
    if isinstance(a, bool) or not isinstance(a, (int, float)) or not math.isfinite(a):
        errors.append(T("Startplatz: angle muss eine Zahl in Grad sein (%r).") % (a,))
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


def _verdict(z, rough, top, reach, touches):
    """What a wall does to a start at the height z: "error", "hint" or None. rough: it lies within HEIGHT, the rule
    before part 16; what that finds stays an error unless a limit (limit.py) keeps the wall away from there. touches:
    the game tests it there; what only that finds is a hint, for such projects were built before."""
    if rough and not (reach is not None and top - limit.REACH <= z < reach):
        return "error"
    return "hint" if touches else None


def _outlines(payload):
    """{(section, index): [outline]} of the walls without a cap."""
    secs, polys = spatial.sections(payload), objects._poly_at(gt.Geometry(payload))
    return {(o.section, o.index): [[v[:2] for v in ring] for ring, _, _ in headroom._leaves(
        o, 0x40, objects._base(secs[o.section]), polys)] for o in objects.read(payload) if list(o.trees) == [0x40]}


def _under(faces, p):
    """{number of a face: its z at the point (x, y), rounded down} of the own faces (drive.faces) there."""
    out = {}
    for i, f in enumerate(faces):
        if _inside(f.ring, *p, EDGE):
            a, b, c = _plane(f.ring[0], _normal(f.ring[0], f.ring[1], f.ring[-1]))
            out[i] = math.floor(a * p[0] + b * p[1] + c)
    return out


def _beside(s, pts, faces, ground):
    """[number of the slot] of those beside the bridge on which the start stands: over none of its faces, and on no
    ground of the track either (Ground)."""
    on = {i for i, z in _under(faces, (s["x"], s["y"])).items() if abs(z - s["z"]) <= STEP_WARN}
    if not on:
        return []
    whole = {i for group in bridge.groups(faces) if on.intersection(group) for i in group}
    return [n for n, p in enumerate(pts, 1) if not whole.intersection(_under(faces, p))
            and not any(abs(g[0] - s["z"]) <= STEP_WARN for g in ground.column(*p))]


def _behind(s, pts, entries, faces, ground):
    """How many slots lie nearer to point 1 of the line than point 0 does. The game counts the way of a figure as the
    distance on the line up to the node ahead less the distance in space to it (0x8002958C); a rival who starts with
    more than nothing behind him gets a lap for free (true for 78 of 80 measured on RATMAZE1, never for the player).
    The slots are known to about 20 units, so near the limit this is a guess. Whole numbers only. The height is that
    of the floor on which the figure comes to stand, that of the start where none is known."""
    zero, one = ((e["x"], e["y"], e["z"]) for e in entries[:2])

    def square(p):
        return sum((a - b) ** 2 for a, b in zip(p, one))

    def stands(p):
        found = [*_under(faces, p).values(), *(g[0] for g in ground.column(*p))]
        return min((z for z in found if s["z"] - STEP_WARN <= z <= s["z"] + ABYSS), default=s["z"])
    return sum(square((*p, stands(p))) < square(zero) for p in pts)


def check(s, orig, orig_payload, stands, entries, drive_entries=None, ground=None, full=True):
    """(errors, hints) for the start s; orig = the original start (its slots excuse wall boxes the original grid already
    stands in at their old place: steps and ramps). orig_payload: the original track, for these; ground: the payload with
    the original ground and walls as the build has them (None: orig_payload); stands: the obstacles (stand.read);
    entries: the racing line in driving order; drive_entries: "befahrbar". full=False: obstacles only."""
    errors, hints = [], []
    pts = slots(s)
    z = s["z"]
    old = slots(orig)
    walls = []
    ground = orig_payload if ground is None else ground
    # on a new track the boxes of the road are no walls, and those beside a bend are larger than their walls
    outlines = _outlines(ground) if full and stand.new_track(ground) else None
    reach = stand.original_walls(ground, drive_entries) if full else {}
    for before, o in zip(objects.read(orig_payload), objects.read(ground)) if full else []:
        if o.type in objects.BOX_TYPES and o.bbox and (outlines is None or (o.section, o.index) in outlines):
            was = (before.bbox[0], before.bbox[1], before.bbox[3], before.bbox[4])
            r = (o.bbox[0], o.bbox[1], o.bbox[3], o.bbox[4])
            lo, hi = min(o.bbox[2], o.bbox[5]), max(o.bbox[2], o.bbox[5])
            high = reach.get((o.section, o.index))      # None: it has a cap, on which figures stand
            verdict = _verdict(z, lo - HEIGHT <= z <= hi + HEIGHT, lo, high,
                               high is not None and high <= z <= hi + limit.BELOW)
            if verdict and not any(_in_rect(p, was) for p in old):
                walls.append((r, verdict, outlines and outlines[o.section, o.index]))
    near = []
    for b in stands:
        # one on an own floor is new in part 16: there the rule of the game alone counts
        rough = b.touches(z) if b.on is not None else b.low is None or abs(b.low - z) <= HEIGHT
        verdict = _verdict(z, rough, b.top, b.reach, b.touches(z))
        if verdict:
            near.append((b, verdict))

    def say(verdict, texts, *values):
        (errors if verdict == "error" else hints).append(texts[verdict == "hint"] % values)
    for i, p in enumerate(pts, 1):
        for b, verdict in near:
            if line._in_ring(b.ring, p) or p in b.ring:
                say(verdict, IN_OBSTACLE, i, *p, b.number)
        found = [verdict for r, verdict, rings in walls if _in_rect(p, r) and (
            rings is None or any(line._in_ring(ring, p) for ring in rings))]
        if found:
            say(min(found), IN_WALL, i, *p)             # "error" before "hint"
    if not full:
        return errors, []
    faces, ground = drive.faces(drive_entries), Ground(ground)
    for i in _beside(s, pts, faces, ground):
        hints.append(T("Hinweis: Startplatz: Platz %d (%d, %d) steht neben der Brücke.") % (i, *pts[i - 1]))
    if entries:
        p0 = entries[0]
        d = math.hypot(p0["x"] - s["x"], p0["y"] - s["y"])
        if d > NEAR:
            hints.append(T("Hinweis: Der Start liegt %d Einheiten von Punkt 0 der Fahrlinie entfernt; "
                           "die Rundenzählung beginnt dort.") % d)
        count = _behind(s, pts, entries, faces, ground) if d <= NEAR and len(entries) > 1 else 0
        if count:
            hints.append(T("Hinweis: Bei %d von %d bekannten Startplätzen ist es zu Punkt 1 der Fahrlinie näher als "
                           "von Punkt 0 aus; Rivalen dort können schon beim Start eine Runde gutgeschrieben bekommen. "
                           "Start vor Punkt 0 setzen oder Punkt 0 in Fahrtrichtung weiter nach vorn legen.")
                               % (count, len(pts)))
        if len(entries) > 1:
            p1 = entries[1]
            want = _angle(p1["x"] - p0["x"], p1["y"] - p0["y"])
            diff = (s["angle"] - want) % 360
            if min(diff, 360 - diff) > 90:
                hints.append(T("Hinweis: Die Startrichtung weicht %d° von der Richtung der Fahrlinie "
                               "(Punkt 0 → 1) ab.") % round(min(diff, 360 - diff)))
    return errors, hints


def problems(orig_bytes, j):
    """(errors, hints) for track.json j against the original .GT bytes; for an unchanged start
    only the user's obstacles count (the original grid on its own floors and walls is not the
    user's to fix)."""
    if not isinstance(j, dict) or "start" not in j:
        return [], []
    from . import trackdir                          # here: it needs this module
    try:
        s = parse(j["start"])
        t = gt.read(orig_bytes)
        stands = stand.read(orig_bytes, j)
        if unchanged(t, s):          # only the user's own obstacles can be in the way
            return check(s, read(t), b"", stands, [], full=False)[0], []
        try:
            orig_line = t.racing_line(0)
            entries = line.normalize(j.get("racing_line", line.to_json(orig_line)), orig_line)
        except line.LineError:
            entries = []                   # the build reports the line itself
        return check(s, read(t), t.chunk(0, 0).payload, stands, entries, j.get("befahrbar"),
                     trackdir.ground_payload(t, j))
    except StartError as e:
        return e.messages, []
