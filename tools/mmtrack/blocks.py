"""Walls and obstacles drawn as footprints (track.json "blocks"), NOTES.md "Strecken-Editor Teil 4: Spike".

A footprint is a ring of (x, y) points in game coordinates. It is split into as few convex pieces
as ear clipping plus Hertel-Mehlhorn give; each piece becomes one wall box whose tree is a chain
over the piece's edges. The edges are carried by invisible polygons (kind 4 quads, kind 0
triangles) fanned from the piece's first corner. Pieces turn like the game's wall templates
(negative shoelace sum in game coordinates). Obstacles with "boden" stand on a drivable floor of their own project
(stand.py) and are built after those floors, all others before them. Messages are German.
"""
import math
import struct

from . import blockcut, gt, images as imgs, insert, objects, spatial, visual
from .gt import FormatError, Poly
from .sprache import T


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
        return [T("Die Punkte müssen ganze Zahlen [x, y] sein.")]
    bad = [v for p in pts for v in p if not -32768 <= v <= 32767]
    if bad:
        out.append(T("Wert %d liegt außerhalb -32768..32767.") % bad[0])
    if len(pts) < 3:
        out.append(T("Weniger als 3 Ecken (nach dem Entfernen doppelter Punkte und gerader Zwischenpunkte)."))
        return out
    if _area2(pts) == 0:
        out.append(T("Die Fläche ist 0."))
    n = len(pts)
    for i in range(n):
        for j in range(i + 1, n):
            if j == i + 1 or (i == 0 and j == n - 1):
                continue
            if _segments_touch(pts[i], pts[(i + 1) % n], pts[j], pts[(j + 1) % n]):
                out.append(T("Der Umriss schneidet oder berührt sich selbst (Kanten %d und %d).") % (i + 1, j + 1))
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


BELOW = "unten"             # the only value of "ebene"
HOLD = 60                   # so far before the drawn outline an obstacle on the road of a new track holds the middle of a
                            # figure: at the outline itself half of her would be in it


def grown(ring, by):
    """The outline with its edges moved out by so much, corners rounded; corners sharper than 60 degrees are cut off.
    The outline itself where nothing usable comes out."""
    pts = clean(ring)
    way, n, out = 1 if _area2(pts) > 0 else -1, len(pts), []
    sides = []
    for (x, y), (u, v) in zip(pts, pts[1:] + pts[:1]):
        far = math.sqrt((u - x) ** 2 + (v - y) ** 2)
        sides.append((way * (v - y) / far, way * (x - u) / far))
    for i, (x, y) in enumerate(pts):
        (a, b), (c, d) = sides[i - 1], sides[i]
        cos, out_ = a * c + b * d, way * _cross(pts[i - 1], pts[i], pts[(i + 1) % n]) > 0
        if out_ and cos < -0.5:
            out += [(round(x + by * a), round(y + by * b)), (round(x + by * c), round(y + by * d))]
        else:
            k = by / max(1 + cos, 1e-6)
            out.append((round(x + k * (a + c)), round(y + k * (b + d))))
    fine = all(abs(v) <= 32767 for p in out for v in p) and not problems(out) and _area2(out) * way > 0
    return clean(out) if fine else pts


def bodies(entries):
    """The blocks of a new track as the game tests them: "polygon" is where they hold figures, "gezeichnet" what is
    drawn. Those with "boden", broken ones and those that are like that already stay."""
    def body(b):
        if not isinstance(b, dict) or b.get("boden") is not None or "gezeichnet" in b or _read(b, "", []) is None:
            return b
        return dict(b, polygon=[list(p) for p in grown(b["polygon"], HOLD)], gezeichnet=b["polygon"])
    return [body(b) for b in entries] if isinstance(entries, list) else entries


def below(b):
    """Whether an entry stands on the lower way where the road of a new track leads over itself."""
    return b.get("ebene") == BELOW


def rings(entries, road):
    """[(outline, pieces of the road (road.Road) on whose storey it stands)] of those of the entries (bodies) that hold
    figures on the road."""
    from . import stand                             # see apply
    return [(b["polygon"], stand.pieces(road, clean(b["gezeichnet"]), below(b))) for b in entries
            if isinstance(b, dict) and "gezeichnet" in b] if isinstance(entries, list) else []


FINE = 200, 90              # largest pieces of its sides that the camera sees: the game paints by the middle depth of a face
ORDER = 20                  # base.ORDER of its faces: later than a figure behind it. Not under a bridge, which would
ORDER_BELOW = 17            # let it through: only a little later there
SUNK = 8                    # they go so far under the road, which has a hole there (base._around)
MAX_VISIBLE_HEIGHT = 3000     # drawn heights proven in game (NOTES.md, "Teil 5: Spike")
DEFAULT_HEIGHT = 754        # wall templates: box z from floor - 754 to floor
MARGIN = 245                # box prefilter margin in x/y (0x8008A1FC)
MAX_OVERLAP = 16            # prefilters over one point; the game keeps 34 hits, originals reach 14
IDENTITY = (4096, 0, 0, 0, 4096, 0, 0, 0, 4096)


def floors_xy(payload):
    """Horizontal floor planes (type 3 with the identity matrix): [(section, z, x0, y0, x1, y1)]."""
    out = []
    for o in objects.read(payload):
        if o.type != objects.FLOOR_TYPE:
            continue
        x, y, z, _, w, d = struct.unpack_from("<hhhHhh", payload, o.offset)
        if struct.unpack_from("<9h", payload, o.offset + 0x10) == IDENTITY:
            out.append((o.section, z, x, y, x + w, y + d))
    return out


def _carrier_poly(ring, z):
    verts = [ring[0], ring[1], ring[3], ring[2]] if len(ring) == 4 else list(ring)
    raw = b"".join(struct.pack("<hhhH", x, y, z, 0) for x, y in verts) + struct.pack("<hhhH", 0, 0, 4096, 0)
    return Poly(4 if len(ring) == 4 else 0, raw)


def _max_overlap(rects, new):
    """(count, (x, y)) of the most prefilter rectangles over one point inside a new rectangle.
    rects/new: [(x0, y0, x1, y1, weight)]."""
    best = (0, None)
    for r in new:
        near = [q for q in rects if q[0] <= r[2] and r[0] <= q[2] and q[1] <= r[3] and r[1] <= q[3]]
        xs = sorted({min(max(v, r[0]), r[2]) for q in near for v in (q[0], q[2])})
        ys = sorted({min(max(v, r[1]), r[3]) for q in near for v in (q[1], q[3])})
        for x in xs:
            col = [q for q in near if q[0] <= x <= q[2]]
            for y in ys:
                n = sum(q[4] for q in col if q[1] <= y <= q[3])
                if n > best[0]:
                    best = (n, (x, y))
    return best


def _box_rect(o):
    b = o.bbox
    return (b[0] - MARGIN, b[1] - MARGIN, b[3] + MARGIN, b[4] + MARGIN, 2 if o.type == 7 else 1)


def _read(b, name, errors):
    """(clean ring, height, section, visible, style) of an entry of blocks; None with messages in errors when
    something is wrong with it whatever the track looks like."""
    if not isinstance(b, dict) or not isinstance(b.get("polygon"), list):
        errors.append(T("%s: Feld polygon (Liste von [x, y]) fehlt.") % name)
        return None
    try:
        ring = [(p[0], p[1]) for p in b["polygon"]]
        if any(isinstance(v, bool) or not isinstance(v, int) for p in ring for v in p):
            raise TypeError
    except (TypeError, IndexError, KeyError):
        errors.append(T("%s: polygon braucht ganze Zahlen [x, y].") % name)
        return None
    h = b.get("height", DEFAULT_HEIGHT)
    if isinstance(h, bool) or not isinstance(h, int) or not 1 <= h <= 32767:
        errors.append(T("%s: height muss eine ganze Zahl von 1 bis 32767 sein (%r).") % (name, h))
        return None
    want = b.get("section")
    if want is not None and (isinstance(want, bool) or not isinstance(want, int)):
        errors.append(T("%s: section muss eine ganze Zahl sein (%r).") % (name, want))
        return None
    if b.get("boden") is not None and want is not None:
        errors.append(T("%s: boden und section gehen nicht zusammen; section weglassen.") % name)
        return None
    if b.get("ebene", BELOW) != BELOW:
        errors.append(T('%s: ebene kann nur "unten" sein (%r).') % (name, b["ebene"]))
        return None
    if "bodenhoehe" in b:
        z = b["bodenhoehe"]
        if isinstance(z, bool) or not isinstance(z, int) or not -32768 <= z <= 32767:
            errors.append(T("%s: bodenhoehe muss eine ganze Zahl von -32768 bis 32767 sein (%r).") % (name, z))
            return None
        if any(b.get(k) is not None for k in ("boden", "section", "ebene")):
            errors.append(T("%s: bodenhoehe geht nicht zusammen mit boden, section oder ebene.") % name)
            return None
    vis = b.get("visible", True)
    if not isinstance(vis, bool):
        errors.append(T("%s: visible muss true oder false sein (%r).") % (name, vis))
        return None
    style = b.get("style")
    if style is not None and not isinstance(style, str):
        errors.append(T("%s: style muss ein Name sein (%r).") % (name, style))
        return None
    if vis and h > MAX_VISIBLE_HEIGHT:
        errors.append(T("%s: sichtbare Hindernisse sind höchstens %d hoch (height %d); niedriger "
                        "bauen oder visible: false.") % (name, MAX_VISIBLE_HEIGHT, h))
        return None
    probs = problems(ring)
    if probs:
        errors.extend(T("%s: %s") % (name, p) for p in probs)
        return None
    return clean(ring), h, want, vis, style


def check(blocks, drive_entries):
    """Messages about the obstacles with "boden" that do not depend on the section their floor goes into: the entry
    itself and its place on the floor (stand.problem). apply finds them as well, but only once the floors are built."""
    from . import stand                             # see apply
    errors = []
    for n, b in enumerate(blocks if isinstance(blocks, list) else [], 1):
        if isinstance(b, dict) and b.get("boden") is not None and _read(b, T("Hindernis %d") % n, errors):
            problem = stand.problem(b, drive_entries)
            if problem is not None:
                errors.append(T("Hindernis %d: %s") % (n, problem))
    return errors


def _ground_under(planes, pts, want):
    """(section, z, None) of the horizontal floor plane (floors_xy) the outline lies on, or (None, None, problem).
    want: the section it has to belong to, or None."""
    def on(f, p):
        return f[2] <= p[0] <= f[4] and f[3] <= p[1] <= f[5]
    cand = [f for f in planes if (want is None or f[0] == want)]
    full = [f for f in cand if all(on(f, p) for p in pts)]
    if len(full) == 1:
        return full[0][0], full[0][1], None
    part = sorted({f[0] for f in cand if any(on(f, p) for p in pts)})
    if want is not None and not full:
        return None, None, T("liegt nicht ganz auf der Bodenebene von Sektion %d.") % want
    if len(part) > 1 and not full:
        return None, None, (T("liegt über mehreren Sektionen (%s). Ein Hindernis muss ganz auf einem Boden liegen; an "
                              "der Grenze teilen.") % ", ".join(map(str, part)))
    if not full:
        return None, None, T("liegt auf keiner waagrechten Bodenebene (oder ragt über ihren Rand).")
    return None, None, (T("liegt auf mehreren Bodenebenen (Sektionen %s); section angeben.")
                        % ", ".join(str(f[0]) for f in full))


def no_style(key, styles, colour):
    """What is wrong with the style of a visible obstacle, or None. key: None where the track has none to offer;
    styles, colour: visual.wall_styles and color_template of the track."""
    from . import images, visual
    if key is None:
        return T("Die Strecke hat keine Originalwand als Vorlage für sichtbare Wände; ein Muster oder eigenes Bild "
                 "wählen oder visible: false setzen.")
    if key.startswith(images.STYLE):
        return None
    if key.startswith(visual.COLOR):
        return None if colour else T("Die Strecke hat keine Vorlage für farbige Wände; ein Muster oder eigenes Bild "
                                     "wählen oder visible: false setzen.")
    return None if key in styles else T("Wandstil %s gibt es auf dieser Strecke nicht (vorhanden: %s).") % (
        key, ", ".join(sorted(styles) + ["farbe:RRGGBB"] * bool(colour)))


def apply(payload, blocks, errors, images=None, floors=None, source=None, drive_entries=None):
    """payload with the blocks of track.json built in as wall boxes; problems go to errors
    ("Hindernis N: ..."), and the payload is returned unchanged for blocks that fail.
    images: {name: images.Slot} for the wall style bild:<name>.
    floors None: the blocks without "boden". Else only those with it; floors: the drive.Floor of every face
    built into the payload, drive_entries: the "befahrbar" they come from, source: the gt.Geometry before any
    obstacle, for the wall styles. N counts all blocks either way."""
    from . import stand                             # here: it needs drive, and that needs this module
    from .ground import Ground
    images = images or {}
    if not isinstance(blocks, list):
        errors.append(T("blocks muss eine Liste sein."))
        return payload
    planes = floors_xy(payload) if floors is None else []
    new = stand.new_track(payload)
    every = Ground(payload) if floors is None and (new or any(isinstance(b, dict) and "bodenhoehe" in b for b in blocks)) else None
    touched = {}
    styles = orig = colour = None                   # from the original walls, read on first use
    for n, b in enumerate(blocks, 1):
        if (isinstance(b, dict) and b.get("boden") is not None) == (floors is None):
            continue
        name = T("Hindernis %d") % n
        got = _read(b, name, errors)
        if got is None:
            continue
        pts, h, want, vis, style = got
        road = every if new or "bodenhoehe" in b else None
        seen = clean(b["gezeichnet"]) if road is not None and "gezeichnet" in b else pts
        # z: of the box's lower edge, the lowest point of the floor; high: the highest, from which height counts
        on, boxes = None, None
        if road is not None:
            on, problem = stand.on_road(payload, road, pts, seen=seen, below=below(b),
                                        near=None if new else b["bodenhoehe"])
            if on is not None and on.most is not None and h > on.most:
                errors.append(stand.ROOF % (n, max(on.most, 0)))
                continue
            if on is not None:
                sec, z, high, boxes = on.section, on.low, on.high, on.boxes
        elif floors is None:
            sec, z, problem = _ground_under(planes, pts, want)
            high = z
        else:
            on, problem = stand.on_floor(b, drive_entries)
            if on is not None:
                sec, z, high = min(floors[i].section for i in on.faces), on.low, on.high
        if problem is not None:
            errors.append(T("%s: %s") % (name, problem))
            continue
        top = high - h
        if vis and z - top > MAX_VISIBLE_HEIGHT:
            errors.append(T("%s: sichtbare Hindernisse sind höchstens %d hoch (height %d, an der tiefsten Stelle %d); "
                            "niedriger bauen oder visible: false.") % (name, MAX_VISIBLE_HEIGHT, h, z - top))
            continue
        pieces = boxes or [(sec, p) for p in decompose(pts)]
        held = {i: struct.unpack_from("<H", payload, spatial.sections(payload)[i].offset + 0x9E)[0]
                + sum(k == i for k, _ in pieces) for i, _ in pieces}
        full = next((i for i in held if held[i] > objects.MAX_OBJECTS), None)
        if full is not None:
            errors.append(T("%s: Sektion %d hätte %d Objekte (Grenze %d).")
                          % (name, full, held[full], objects.MAX_OBJECTS))
            continue
        if not -32768 <= top:
            errors.append(T("%s: Oberkante z %d liegt außerhalb -32768..32767; height kleiner wählen.")
                          % (name, top))
            continue
        tmpl = rgb = None
        if vis:
            if styles is None:
                orig = source or gt.Geometry(payload)       # before any block: new walls never count
                styles = visual.wall_styles(orig)
                colour = visual.color_template(orig)
            key = style
            slot = None
            if key is None:
                key = (visual.nearest_wall_style(orig, seen) if styles
                       else visual.DEFAULT_COLOR if colour else None)
            wrong = no_style(key, styles, colour)
            if wrong:
                errors.append(T("%s: %s") % (name, wrong))
                continue
            if key.startswith(imgs.STYLE):
                slot = images.get(key[len(imgs.STYLE):])
                if slot is None:
                    errors.append(T("%s: Bild %s gibt es nicht (vorhanden: %s).")
                                  % (name, key[len(imgs.STYLE):], ", ".join(sorted(images)) or T("keine")))
                    continue
                tmpl = imgs.wall_template(orig, slot, z - top)
                if tmpl is None:
                    errors.append(T("%s: Die Strecke hat keine deckende texturierte Vorlage (Viereck) für "
                                    "Bilder; anderen Stil wählen.") % name)
                    continue
            else:
                try:
                    rgb = visual.parse_color(key)
                except ValueError as e:
                    errors.append(T("%s: %s") % (name, e))
                    continue
                tmpl = styles[key] if rgb is None else colour
        try:
            out = payload
            for part, piece in pieces:
                rings, edges = carriers(piece)
                out, offs = insert.add_polys(out, part, [_carrier_poly(r, z) for r in rings])
                chain = [(offs[j], 4 if len(rings[j]) == 4 else 0, k) for j, k in edges]
                xs, ys = [p[0] for p in piece], [p[1] for p in piece]
                out = objects.add_box(out, part, chain, (min(xs), min(ys), top, max(xs), max(ys), z))
            if tmpl is not None:
                polys = (visual.faces(seen, high, h, tmpl, rgb, on and on.at) if road is None else
                         visual.faces(seen, high, h, tmpl, rgb, lambda x, y: on.at(x, y) + SUNK, FINE))
                if slot is not None:
                    polys = blockcut.split(polys, slot)
                if road is not None:
                    for p in polys:
                        p.raw[visual.ORDER] = p.raw[visual.ORDER] & ~31 | (ORDER_BELOW if below(b) else ORDER)
                out, _ = insert.add_to_cell(out, sec, polys)
        except FormatError as e:
            errors.append(T("%s: %s") % (name, e))
            continue
        payload = out
        if road is not None:                    # the 34 hits count for every object alone (NOTES.md, part 13)
            continue
        touched.setdefault(sec, []).extend(
            (min(p[0] for p in pc) - MARGIN, min(p[1] for p in pc) - MARGIN,
             max(p[0] for p in pc) + MARGIN, max(p[1] for p in pc) + MARGIN, 1) for _, pc in pieces)
    for sec, new in sorted(touched.items()):
        rects = [_box_rect(o) for o in objects.read(payload) if o.section == sec and o.type in objects.BOX_TYPES]
        n, at = _max_overlap(rects, new)
        if n > MAX_OVERLAP:
            errors.append(T("Sektion %d: Bei (%d, %d) liegen %d Wand-Vorfilter übereinander (Grenze %d). "
                            "Das Spiel wertet nur 34 Treffer aus; Hindernisse weiter auseinander stellen "
                            "oder zu größeren Flächen zusammenfassen.") % (sec, at[0], at[1], n, MAX_OVERLAP))
    return payload
