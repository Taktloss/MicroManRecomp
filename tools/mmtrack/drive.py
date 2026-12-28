"""Drivable floors with a surface (NOTES.md, "Strecken-Editor Teil 13: Spike Nähte" and part 14, bridges).

track.json "befahrbar": [{"name", "faces": [{"v": [[x, y, z]] * 3|4, ...}], "visible"?, "spezial"?,
"material"?, "section"?, "offen"?, "dicke"?}]. Every face that shows upwards and is at most MAX_SLOPE
steep becomes an invisible carrier polygon and a type-1 object of its own, built like the game's
one-polygon caps: an edge chain at +0x3C (cap_chain), no wall tree, box from the highest point down to the ground.
Open below ("offen"): a face with enough room under it (clearance, CLEAR) becomes a slab instead. Its box
ends "dicke" under the face's lowest point, and a level polygon there that shows down, with a wall chain at
+0x40, stops the heads of jumping figures. Faces with less room stay blocks: the feet of ramps. In a section of
its own a block with room under a part of it gets such an underside too (_block_bottom).
Drawing the faces of the visible entries (drawn) is decor's job. Messages are German.

- Up: Blender exports faces turning outwards, and convert.py only rotates; a face seen from above so
  turns clockwise in the game's x/y (its right-hand normal has z < 0, z grows downwards). The game
  stores caps the other way round (counter-clockwise, normal z < 0): rings are reversed here.
- The game ignores a floor more than CORNER_REACH above the section's upper corners (the figure
  falls through and bounces for ever): those corners are raised. Nor does it look for floors more
  than sections.CORNER_SIDE beside or sections.CORNER_BELOW under the section: such faces are errors.
- Own floors above each other: two at most, the upper one a slab with room under it (_check_overlaps).
- Open below: what hangs too low over a face is an error (headroom.py).
- The choice of the section: sections.py; for entries open below by the drive over the whole bridge: bridge.py.
- Where no section of the track will do for a bridge, trackdir builds again with one of its own for it
  (ownsection.py, Own): apply and check_bridges name such faces in lost, by their numbers (faces).
"""
import math
import struct
from typing import NamedTuple

from . import bridge, decor, gt, headroom, insert, objects, ownsection, sections, spatial
from .gt import FormatError
from .sections import (CLEAR, EDGE, OUTSIDE, STEP_WARN, _all, _centre, _corner_z, _deadly_beside, _edge, _ground,
                       _normal, _outline, _place, _plane, _points, _strays, _Track, _turn)
from .sprache import T, both

SPEZIAL = {"normal": 0, "schanze": 45, "schanze2": 46, "schanze3": 47, "toedlich": 1}
MAX_SLOPE = 60              # degrees; steeper faces are walls
CORNER_REACH = 1960         # of the section's upper corners
CORNER_RESERVE = 200
THICK_MIN, THICK_MAX, THICK = 20, 1000, 100     # "dicke": limits and default, as in Blender's convert.py


SHORT_CUT = T("Das Spiel kann die Fahrt über diese Fläche als Abkürzung werten, die Figur scheidet dann aus; "
              "Fläche verschieben oder teilen.")
SHORT_CUT_ELSE = T("Das Spiel kann die Fahrt über diese Fläche als Abkürzung werten, die Figur scheidet dann aus; "
                   "Fläche verschieben, teilen oder andere section angeben.")
OTHER_ROAD = T("Das Spiel wertet die Fahrt über diese Brücke als Abkürzung und die Figur scheidet aus; meist führt sie "
               "über einen anderen Teil der Strecke. Brücke verschieben oder Rampen feiner teilen.")
STRAYS = T("Die Figur scheidet auf dieser Brücke trotz eigenem Abschnitt aus. Meist hat die Fahrlinie dort zu "
           "viele Punkte: weiter auseinander setzen oder einige löschen; bei einem Umweg die Füße näher zusammen. "
           "Sonst stoßen an einem Fuß zwei Straßen aneinander: Fuß verschieben oder schmaler bauen.")
NO_ROOM = T("Unter keiner Fläche sind %d Einheiten Platz; alles bleibt massiv. Brücke höher legen oder dicke "
            "verringern.")
THIN = T("dicke unter %d; nach einem Sturz aus großer Höhe kann die Figur durchfallen.")
LONELY = T("Die Brücke hat keine Auffahrt; ob das Spiel sie als Abkürzung wertet, ist nicht geprüft. Lücke zwischen "
           "Rampe und Platte schließen oder die Stelle zur Probe fahren.")
BLIND = T("Von einer Seite konnte der Build die Auffahrt nicht prüfen; dort kann die Figur ausscheiden. Die Stelle "
          "von dieser Seite zur Probe fahren.")
LOW = T("Über der Brücke ist zu wenig Platz; ein Teil der Strecke hängt %d Einheiten oder weniger über der Fläche, die "
        "Figur bleibt hängen oder scheidet aus. Brücke verschieben oder niedriger bauen.")
IN_THE_WAY = T("Auf der Brücke steht ein Hindernis im Weg.")
BY_HAND = T("Diese Brücke braucht einen eigenen Streckenabschnitt; dafür section weglassen.")
SOLID_RAMP = T("Auf %s scheidet die Figur aus; für eine Kreuzung müssen auch die Rampen unten offen sein.")
CROSSING = T("Die Brücke kreuzt einen anderen Teil der Strecke und bekommt einen eigenen Abschnitt. Wer von ihr auf "
             "die fremde Straße fällt, scheidet aus.")
NO_TEMPLATE = T("Befahrbar: Die Strecke hat kein unsichtbares Dreieck als Vorlage.")
NARROW = T("Über %s sind nur %d Einheiten Platz, nötig sind %d; höher legen oder dicke verringern.")
STANDS_ON = T("steht massiv auf %s; Rampe neben der Fläche beginnen lassen oder unten offen setzen.")
STACKED = T("mehr als zwei eigene Böden übereinander gehen nicht.")
MISSED = T("Vor dieser Brücke kann die Figur auf %s ausscheiden; die Flächen dahinter sind nicht geprüft.")


class Floor(NamedTuple):
    """A face that was built. ring: undivided; open: whether its entry is open below; deadly: itself; slab: it has
    an underside because its entry is open and there is room (blocks may have one too, _block_bottom); blocked: its
    entry is open and a part of the track that stands on the ground is in the way on it (headroom.py)."""
    where: str
    ring: list
    section: int
    open: bool
    deadly: bool
    slab: bool
    blocked: bool = False


class Own(NamedTuple):
    """Sections of their own for bridges: the payload with them, still empty, and {number of a face: its section}."""
    payload: bytes
    sections: dict


def surface_word(a, material):
    return 0xC000 | material << 6 | a


def cap_chain(index, nv):
    """Edge chain (poly, flags, a, b) over one convex polygon (index from the section's polygon
    base), as on the original caps. Node k tests edge k of the ring (quads: 0-1-3-2); outside is
    free (a = -1), inside goes on to the next node, the last one holds the polygon. The polygon
    turns counter-clockwise in x/y."""
    if nv not in (3, 4):
        raise ValueError("nv must be 3 or 4")
    leaf = index if index < 0x8000 else index - 0x10000
    out = []
    for k in range(nv):
        e = k if nv == 3 else 4 + k
        fl = (e & 3) | ((e & 4) << 4) | 0x04
        if k == 0:
            fl |= 0x100
        if k == nv - 1:
            out.append((index, fl | 0x08 | 0x20 | (0x100 if nv == 4 else 0), -1, leaf))
        else:
            out.append((index, fl, -1, k + 1))
    return out


def _drivable(ring):
    x, y, z = _normal(*ring[:3])
    return z < 0 and 4 * z * z >= x * x + y * y + z * z         # cos(MAX_SLOPE) = 1/2


def _pieces(ring):
    """(the ring, or two triangles when it is a bent or not strictly convex quad; whether its edges
    cross in x/y). A flat upright quad stays whole, it is no floor anyway. Bent by up to 1 unit still
    counts as flat (rounding), as in Blender's export; both c against the plane a-b-d, from which the
    game takes the height (_carrier stores a, d, b first), and d against a-b-c. On long thin planes the
    two differ a lot."""
    if len(ring) == 3:
        return [ring], False
    a, b, c, d = ring
    turns = [_turn(ring[i - 1], ring[i], ring[(i + 1) % 4]) for i in range(4)]
    n, m = _normal(a, b, c), _normal(a, b, d)
    off = sum(n[k] * (d[k] - a[k]) for k in range(3))           # the same for c and m, but for the sign
    if off * off <= min(sum(v * v for v in n), sum(v * v for v in m)) and (
            min(turns) > 0 or max(turns) < 0 or not any(turns)):
        return [ring], False
    crossed = sum(t > 0 for t in turns) == 2 == sum(t < 0 for t in turns)
    area = turns[1] + turns[3]
    if turns[1] * area < 0 or turns[3] * area < 0:              # reflex corner b or d: cut there
        return [[a, b, d], [b, c, d]], crossed
    return [[a, b, c], [a, c, d]], crossed                      # as decor


def cut(v):
    """Corner numbers of the pieces of a face with the corners v, cut as its floor is: for decor.apply,
    which so draws the surface that is driven on."""
    return [[p[3] for p in piece] for piece in _pieces([tuple(p) + (i,) for i, p in enumerate(v)])[0]]


def _corners(f):
    """Corners of a face of track.json as tuples, None when malformed."""
    v = f.get("v") if isinstance(f, dict) else None
    if not isinstance(v, list) or len(v) not in (3, 4) or not all(decor._int3(p) for p in v):
        return None
    return [tuple(p) for p in v]


def drivable_faces(entry, where, errors):
    """Rings (3 or 4 corners, counter-clockwise in the game's x/y) of the entry's faces that become
    floor. Faces that show down or sideways or are too steep are left out; none left is an error."""
    out, first = [], len(errors)
    for i, f in enumerate(entry["faces"], 1):
        v = _corners(f)
        if v is None:
            errors.append(T("%s, Fläche %d: v muss 3 oder 4 Ecken [x, y, z] mit ganzen Zahlen haben.") % (where, i))
            continue
        pieces, crossed = _pieces(v)
        rings = [r[:1] + r[:0:-1] for r in pieces if _drivable(r)]
        if rings and crossed:
            errors.append(T("%s, Fläche %d: Die Kanten kreuzen sich.") % (where, i))
        out += rings
    if not out and len(errors) == first:
        errors.append(T("%s: keine Fläche ist befahrbar (flacher als %d° und nach oben)") % (where, MAX_SLOPE))
    return out


def _where(n, d):
    """How messages name entry d, the n-th of "befahrbar"."""
    return T("Befahrbar %s") % (d["name"] if isinstance(d, dict) and isinstance(d.get("name"), str) else n)


def drawn(drive):
    """[(where, entry)] of the entries to draw: all but "visible": false. For decor.apply (drawn) and the
    images they use; malformed entries are left out, apply reports them."""
    return [(_where(n, d), d) for n, d in enumerate(drive if isinstance(drive, list) else [], 1)
            if isinstance(d, dict) and isinstance(d.get("faces"), list) and d.get("visible") is not False]


def _entries(drive, errors):
    """[(where, entry, rings)] of the well-formed entries."""
    if drive is None:
        return []
    if not isinstance(drive, list):
        errors.append(T("befahrbar muss eine Liste sein."))
        return []
    out = []
    for n, d in enumerate(drive, 1):
        where = _where(n, d)
        if not isinstance(d, dict) or not isinstance(d.get("faces"), list):
            errors.append(T("%s: Feld faces (Liste von Flächen) fehlt.") % where)
            continue
        want, vis = d.get("section"), d.get("visible", True)
        if want is not None and (isinstance(want, bool) or not isinstance(want, int)):
            errors.append(T("%s: section muss eine ganze Zahl sein (%r).") % (where, want))
            continue
        if not isinstance(vis, bool):
            errors.append(T("%s: visible muss true oder false sein (%r).") % (where, vis))
            continue
        is_open, thick = d.get("offen", False), d.get("dicke", THICK)
        good = isinstance(thick, int) and not isinstance(thick, bool) and THICK_MIN <= thick <= THICK_MAX
        if not isinstance(is_open, bool):
            errors.append(T("%s: offen muss true oder false sein.") % where)
        if not good:
            errors.append(T("%s: dicke muss eine ganze Zahl von %d bis %d sein.") % (where, THICK_MIN, THICK_MAX))
        if not isinstance(is_open, bool) or not good:
            continue
        out.append((where, d, drivable_faces(d, where, errors)))
    return out


def faces(drive):
    """[bridge.Face] of all faces that become floor, in the order of apply's list chosen: the place of a face here
    is its number. It depends on track.json only. section: the one its entry names."""
    return [bridge.Face(where, ring, d.get("offen", False), d.get("spezial") == "toedlich", d.get("section"))
            for where, d, rings in _entries(drive, []) for ring in rings]


def bridges(drive, numbers):
    """[(numbers of its faces, those of them that go into a section of its own, problem or None)] of the whole
    bridges that the faces with the given numbers belong to. All faces of entries open below go into the section."""
    every, out = faces(drive), []
    for group in bridge.groups(every):
        if not set(numbers).intersection(group):
            continue
        own = [i for i in group if every[i].open and not every[i].deadly]
        by_hand = any(every[i].section is not None for i in own)
        out.append((group, own, T("%s: %s") % (every[own[0]].where, BY_HAND) if by_hand else None))
    return out


def own_sections(payload, every, crossings, errors):
    """Own with an empty section for each of the crossings [(group, own numbers)] (bridges) of the faces every, in
    their order, or None with a message in errors."""
    template, out = _templates(payload).get(0), {}
    if template is None:
        errors.append(NO_TEMPLATE)
        return None
    for _, own in crossings:
        try:
            payload, section = ownsection.append(payload, [every[i].ring for i in own], template)
        except FormatError as e:
            errors.append(T("%s: %s") % (every[own[0]].where, e))
            return None
        out.update(dict.fromkeys(own, section))
    return Own(payload, out)


def drawn_into(drive, sections):
    """{(k, i): section} for decor.apply: face i of entry k of drawn, both from 0, becomes a floor with a number in
    sections {number: section}."""
    out, number, k = {}, 0, 0
    for _, d, _ in _entries(drive, []):
        visible = d.get("visible") is not False
        for i, f in enumerate(d["faces"]):
            end = number + sum(map(_drivable, _pieces(_corners(f))[0]))
            if visible and number < end and number in sections:         # its pieces are in the same one
                out[k, i] = sections[number]
            number = end
        k += visible
    return out


def _overlap(p, q):
    """True when two convex counter-clockwise rings share an area in x/y (no edge separates them)."""
    if any(max(v[k] for v in a) <= min(v[k] for v in b) for a, b in ((p, q), (q, p)) for k in (0, 1)):
        return False
    return not any(all(_turn(a[i - 1], a[i], v) <= 0 for v in b) for a, b in ((p, q), (q, p)) for i in range(len(a)))


def _name(where):
    """The name alone, for messages about two entries."""
    return where[len("Befahrbar "):]


def _check_overlaps(floors, thickness, errors):
    """Errors for own floors above each other: the upper one has to be a slab with at least CLEAR between its
    underside and the lower one, and no place may have three. floors: all Floors of apply's plan, thickness: that of
    each one's entry. One message for two entries, about the place with the least room. Exact, in the part that
    two faces have in common; edges in common are none. A solid face has no room under it at all, also where it has
    an underside (_block_bottom). The order of the entries does not matter: the faces are taken by name."""
    every = sorted(zip(floors, thickness), key=lambda v: (v[0].where, v[0].ring, v[1]))
    planes = [_plane(f.ring[0], _normal(f.ring[0], f.ring[1], f.ring[-1])) for f, _ in every]      # as in clearance
    shared, pairs, stacks = [set() for _ in every], {}, set()

    def heights(i, piece):
        a, b, c = planes[i]
        return [a * x + b * y + c for x, y in piece[0]]
    for i, (f, _) in enumerate(every):
        for k, (g, _) in enumerate(every[:i]):
            piece = _overlap(f.ring, g.ring) and _all(([p[:2] for p in f.ring], []),
                                                      [(e, False) for e in _outline(g.ring)])
            if not piece:
                continue
            here, there = heights(i, piece), heights(k, piece)
            up, low = (i, k) if sum(here) <= sum(there) else (k, i)
            apart = [q - p for p, q in zip(here, there)]
            if min(apart) < 0 < max(apart) or not any(apart):       # one passes through the other or lies in it
                rank = 1, 0
            elif not every[up][0].slab:
                rank = 0, 0
            else:
                rank = 1, min(heights(low, piece)) - _bottom(every[up][0].ring, every[up][1])
            if rank < (1, CLEAR):
                found = rank, every[up][0].where, every[low][0].where
                pairs[g.where, f.where] = min(found, pairs.get((g.where, f.where), found))
            for m in shared[k] & shared[i]:
                both = _all(piece, [(e, False) for e in _outline(every[m][0].ring)])
                if both:
                    top = min((i, k, m), key=lambda n: (sum(heights(n, both)), n))
                    stacks.add(every[top][0].where)
            shared[i].add(k)
    for (hollow, room), up, low in pairs.values():
        errors.append(T("%s: %s") % (up, NARROW % (_name(low), max(0, math.floor(room)), CLEAR) if hollow else
                                  STANDS_ON % _name(low)))
    errors += [T("%s: %s") % (where, STACKED) for where in sorted(stacks)]


def _bottom(ring, thickness):
    """z of the underside of a slab: thickness under the face's lowest point."""
    return max(v[2] for v in ring) + thickness


def clearance(track, ring, thickness):
    """Room between the underside of a slab of the face and the highest real ground there, or None without any
    ground; a whole number, rounded down. Exact: every floor is cut with the face. It counts where it lies less
    than CLEAR above the face: ground just over the face does (no room, < 0), but not another storey, where a
    figure fits between. And only when that part reaches more than EDGE into the face, or a bridge that joins
    a plateau would be solid. A face with nothing left inside this margin has none."""
    face = _plane(ring[0], _normal(ring[0], ring[1], ring[-1]))                     # as the game's, see _carrier
    lo, hi = ([f(p[k] for p in ring) for k in (0, 1)] for f in (min, max))
    whole = [p[:2] for p in ring], []
    # all conditions are strict: what is left has an area
    inner = _all(whole, [(_edge(p, q, EDGE), False) for p, q in zip(ring, ring[1:] + ring[:1])]) or whole
    top = None
    for floor, n in track.ground.over(lo, hi):
        z = _plane(floor[0], n)
        near = z[0] - face[0], z[1] - face[1], z[2] - face[2] + CLEAR
        conditions = [(f, False) for f in _outline(floor) + [near]]
        if _all(inner, conditions):
            high = min(z[0] * x + z[1] * y + z[2] for x, y in _all(whole, conditions)[0])
            top = high if top is None else min(top, high)
    return None if top is None else math.floor(top) - _bottom(ring, thickness)


def _block_bottom(track, ring, thickness):
    """(z, hangs) of a solid face in a section of its own. z: how far down it reaches, to its lowest point or the
    lowest ground below, and 1 at least. The ground is the upper one at each of its points: the _points, the centre
    and the corners, all at least EDGE inside. Ground does not count from CLEAR under a slab of the face on: it is
    another road, or a slope with room under the face anyway. hangs: whether at one of the points none counts."""
    low, hangs = max(max(v[2] for v in ring), min(v[2] for v in ring) + 1), False
    deepest = _bottom(ring, thickness) + CLEAR
    inside = [_edge(p, q, EDGE) for p, q in zip(ring, ring[1:] + ring[:1])]
    inner = _all(([p[:2] for p in ring], []), [(f, True) for f in inside])
    a, n = ring[0], _normal(ring[0], ring[1], ring[-1])
    for x, y in (inner[0] if inner else []) + [_centre(ring)[:2]] + _points(ring):
        if any(f[0] * x + f[1] * y + f[2] < 0 for f in inside):
            continue
        z = a[2] - (n[0] * (x - a[0]) + n[1] * (y - a[1])) // n[2]
        ground = track.ground.under(x, y, z, CLEAR - 1)
        if ground is not None and ground[0] < deepest:
            low = max(low, ground[0])
        else:
            hangs = True
    return min(low, 32767), hangs


def _templates(payload):
    """{kind: raw} of the first invisible triangle (0) and quad (4) of the track."""
    out = {}
    for p in gt.Geometry(payload).polys():
        if p.kind in (0, 4):
            out.setdefault(p.kind, bytes(p.raw))
    return out


def _carrier(ring, raw, word):
    """The ring as an invisible polygon with the surface word."""
    p = gt.Poly(4 if len(ring) == 4 else 0, raw)
    p.vertices = [ring[0], ring[1], ring[3], ring[2]] if len(ring) == 4 else ring
    n = _normal(*p.vertices[:3])
    n2 = sum(c * c for c in n)
    # -n * 4096 / |n|, rounded to the nearest whole number without floats
    p.normal = tuple((math.isqrt(c * c * 8192 * 8192 // n2) + 1) // 2 * (-1 if c > 0 else 1) for c in n)
    p.surface_flags = word
    return p


def _underside(ring, z):
    """The ring's outline level at height z, turning the other way: it shows down."""
    return [(x, y, z) for x, y, _ in ring[:1] + ring[:0:-1]]


def _choose(track, plan):
    """The Floors of apply's plan, those of entries open below with the sections that bridge.choose finds."""
    floors = [p[0] for p in plan]
    if not any(f.open for f in floors):
        return floors
    got = bridge.choose(track, [bridge.Face(f.where, f.ring, f.open, f.deadly, f.section if settled else None)
                                for f, settled, *_ in plan])
    # None does not happen: a section that _place takes is usable. If it did, that one would stay
    return [f if s is None else f._replace(section=s) for f, s in zip(floors, got)]


def apply(payload, drive, materials, errors, patterns, nodes, chosen=None, own=None, lost=None):
    """payload with every drivable face built in; problems go to errors ("Befahrbar <name>: ...")
    and leave the payload unchanged. materials: entries of the track's material table
    (chunk 14); patterns: its surface types (chunk 20); nodes: the racing line its grids name.
    chosen: a list that gets a Floor for every face built, in the order of track.json; nothing when there
    are errors.
    own: the Own of bridges with a section of their own; the others are chosen as without it, from payload.
    lost: a dict that gets {number: message}, instead of an error, for faces open below that no section of the track
    holds; then the payload stays unchanged as well. Not for faces beside the track: no section helps there."""
    if not drive and (drive is None or isinstance(drive, list)):
        return payload
    first = len(errors)
    entries = _entries(drive, errors)
    track = _Track(payload, patterns, nodes)
    secs, top = track.secs, min(63, materials - 1)
    bodies = headroom.Bodies(track) if any(d.get("offen") for _, d, _ in entries) else None
    settled = own.sections if own else {}
    thickness = []  # of the faces in plan
    plan = []       # (Floor, whether its section is settled, surface word, ground z, z of the underside or None)
    gone, end = {}, 0
    for where, d, rings in entries:
        numbers = range(end, end + len(rings))
        end = numbers.stop
        spezial, material, want = d.get("spezial", "normal"), d.get("material", 0), d.get("section")
        if not isinstance(spezial, str) or spezial not in SPEZIAL:
            errors.append(T("%s: spezial muss normal, schanze, schanze2, schanze3 oder toedlich sein.") % where)
            continue
        if isinstance(material, bool) or not isinstance(material, int):
            errors.append(T("%s: material muss eine ganze Zahl sein (%r).") % (where, material))
            continue
        if not 0 <= material <= top:
            errors.append(T("%s: material %d gibt es nicht (Strecke hat 0 bis %d).") % (where, material, top))
            continue
        if want is not None and (not 0 <= want < len(secs) or not any(secs[want].cells)):
            errors.append(T("%s: Sektion %d gibt es nicht oder sie hat keine Polygone.") % (where, want))
            continue
        is_open, thick = d.get("offen", False), d.get("dicke", THICK)
        found = [(settled[i], None, None) if i in settled else
                 _place(track, r, want, spezial == "toedlich") for i, r in zip(numbers, rings)]
        problems = list(dict.fromkeys(p for _, _, p in found if p))
        if lost is not None and is_open and want is None and spezial != "toedlich":
            gone.update((i, T("%s: %s") % (where, p)) for i, (_, _, p) in zip(numbers, found) if p and p != OUTSIDE)
            errors.extend(T("%s: %s") % (where, p) for p in problems if p == OUTSIDE)
        else:
            errors.extend(T("%s: %s") % (where, p) for p in problems)
        if problems:
            continue
        over = [bodies.over(r) if is_open else None for r in rings]
        if headroom.HANGS in over:
            errors.append(T("%s: %s") % (where, LOW % headroom.HEAD))
            continue
        for i, (sec, ground, _), ring, body in zip(numbers, found, rings, over):
            below = None
            if is_open:
                room = clearance(track, ring, thick)
                if room is None or room >= CLEAR:
                    below = _bottom(ring, thick)
                    if below > 32767:
                        errors.append(T("%s: Die Unterseite läge mit z %d außerhalb -32768..32767; Fläche höher "
                                        "legen oder dicke verringern.") % (where, below))
                        break
            deadly, slab = spezial == "toedlich", below is not None
            if i in settled and not slab:
                ground, hangs = _block_bottom(track, ring, thick)
                if hangs:       # room to jump under it: an underside at its bottom, or a jump would end on the face
                    below = ground
            plan.append((Floor(where, ring, sec, is_open, deadly, slab, body is not None),
                         want is not None or not is_open or deadly or i in settled,
                         surface_word(SPEZIAL[spezial], material), ground, below))
            thickness.append(thick)
    if lost is not None:
        lost.update(gone)
    if len(errors) > first or gone:
        return payload
    # only now is the plan complete. Faces in gone get here in the run with a section of their own
    _check_overlaps([p[0] for p in plan], thickness, errors)
    if len(errors) > first:
        return payload
    templates = _templates(payload)
    if 0 not in templates:
        errors.append(NO_TEMPLATE)
        return payload
    built = _choose(track, plan)
    todo = {}       # {section: [(where, ring, surface word, ground z, z of the underside or None)]}
    for f, (old, _, word, ground, below) in zip(built, plan):
        if f.section != old.section:
            ground = sections.bottom(track, f.section, f.ring)
        todo.setdefault(f.section, []).append((f.where, f.ring, word, ground, below))
    out = own.payload if own else payload
    counts = [struct.unpack_from("<H", out, s.offset + 0x9E)[0] for s in spatial.sections(out)]
    for sec, faces in sorted(todo.items()):
        if 4 not in templates:                      # JETSKI has no invisible quad
            faces = [(w, t, *rest) for w, r, *rest in faces
                     for t in ([r] if len(r) == 3 else [r[:3], [r[0], r[2], r[3]]])]
        count = counts[sec]
        if count + len(faces) > objects.MAX_OBJECTS:
            errors.append(T("%s: Sektion %d hätte %d Objekte (Grenze %d).")
                          % (faces[objects.MAX_OBJECTS - count][0] if count < objects.MAX_OBJECTS else faces[0][0],
                             sec, count + len(faces), objects.MAX_OBJECTS))
            continue
        try:
            # tops and undersides in one list: a second one would move the first
            polys = [(r, word) for _, r, word, _, _ in faces]
            polys += [(_underside(r, z), surface_word(0, 0)) for _, r, _, _, z in faces if z is not None]
            out, offs = insert.add_polys(out, sec, [_carrier(r, templates[4 if len(r) == 4 else 0], word)
                                                    for r, word in polys])
            undersides = iter(offs[len(faces):])
            base = objects._base(spatial.sections(out)[sec])
            for (_, ring, _, ground, below), off in zip(faces, offs):
                lo = [min(v[k] for v in ring) for k in range(3)]
                hi = [max(v[k] for v in ring) for k in range(3)]
                hi[2] = min(32767, max(hi[2], lo[2] + 1, ground)) if below is None else below
                head = bytearray(objects.BOX_HEAD)
                struct.pack_into("<hhh", head, 0, *lo)
                struct.pack_into("<hhh", head, 8, *hi)
                struct.pack_into("<I", head, 0x3C, len(head))
                chain = cap_chain((off - base) // 4, len(ring))
                if below is not None:
                    struct.pack_into("<I", head, 0x40, len(head) + 8 * len(chain))
                    under, kind = next(undersides), 4 if len(ring) == 4 else 0
                    chain += objects._chain_tree([(under, kind, k) for k in range(len(ring))], base)
                out = objects.add_object(out, sec, head, chain)
        except FormatError as e:
            errors.append(T("Befahrbar: %s") % e)
            return payload
        buf = bytearray(out)
        want = min(v[2] for _, r, *_ in faces for v in r) + CORNER_REACH - CORNER_RESERVE
        for k in range(4):
            at = _corner_z(out, sec, k)
            struct.pack_into("<h", buf, at, min(want, struct.unpack_from("<h", out, at)[0]))
        out = bytes(buf)
    if len(errors) > first:
        return payload
    if chosen is not None:
        chosen += built
    return out


def _partly(face):
    """True when only some pieces of the face become floor because another one is too steep."""
    v = _corners(face)
    pieces = _pieces(v)[0] if v else []
    return any(map(_drivable, pieces)) and any(any(_normal(*p[:3])) and not _drivable(p) for p in pieces)


def check_bridges(before, chosen, patterns, nodes, errors, own=(), lost=None):
    """Drives over the faces of apply's list chosen (bridge.verdict) and returns what that says; an error for every
    entry open below on which the figure is eliminated. before: the payload apply was given, but its grids
    name nodes, the racing line of the built track. Nothing to drive on when no entry is open below.
    own: the numbers of all faces of bridges with a section of their own; before has these sections. There the solid
    faces must not eliminate either. lost: a dict that gets {number: message} instead of the errors about the other
    faces, where a section of its own may help (for those with a section by hand bridges then has a problem)."""
    if not any(f.open for f in chosen):
        return set(), set(), {}, set()
    every = [bridge.Face(f.where, f.ring, f.open, f.deadly, f.section) for f in chosen]
    found = bridge.verdict(sections._Track(before, patterns, nodes), every, [f.section for f in chosen])
    names = {}                                                  # of the bridges: their first entry open below
    for group in bridge.groups(every) if own else ():
        names.update(dict.fromkeys(group, next((chosen[i].where for i in group if chosen[i].open), None)))
    said = []
    for i in sorted(found[0]):
        f = chosen[i]
        if f.open:
            text = T("%s: %s") % (f.where, STRAYS if i in own else OTHER_ROAD)
            if i in own or lost is None:
                said.append(text)
            else:
                lost[i] = text
        elif i in own:
            said.append(T("%s: %s") % (names[i], SOLID_RAMP % f.where))
    errors += dict.fromkeys(said)
    return found


def step_hints(before, drive, chosen, patterns, nodes, found, crossed=()):
    """{(entry, kind): hint} for the entries drive ("befahrbar") of a track that was built without errors: every
    face of which only a part is floor, and at most one of each kind per entry. before, chosen, patterns, nodes:
    as for check_bridges, found: its result, crossed: its own.
    - Open below with a section of its own: what that means.
    - Open below: no face with enough room for a slab; a thin slab; faces without a way up (lonely), with one
      that could not be checked (blind) or behind a solid face on which the figure is eliminated (missed); a part
      of the track in the way.
    - Solid: a face the game may take for a shortcut, by the ground below it or by the drive over a bridge.
    - Both: deadly ground beside a face; an outer edge of a solid face (no other drivable face joins it, with an
      entry open below as the drive joins them, up to bridge.JOIN apart) that lies more than STEP_WARN above the
      floor plane under it."""
    entries = _entries(drive, [])
    if not entries:
        return {}
    track = _Track(before, patterns, nodes)
    killed, lonely, missed, blind = found
    faces = [f.ring for f in chosen]
    out, end = {}, 0
    for n, (where, d, rings) in enumerate(entries):
        first, end = end, end + len(rings)
        numbers, own = range(first, end), chosen[first:end]

        def hint(kind, text):
            out[n, kind] = T("%s: %s") % (where, text)
        for k, f in enumerate(d["faces"], 1):
            if _partly(f):
                hint(("partly", k), T("Fläche %d ist nur zum Teil befahrbar (ein Teil ist steiler als %d°).")
                     % (k, MAX_SLOPE))
        if d.get("offen"):
            if any(i in crossed for i in numbers):
                hint("crossing", CROSSING)
            if not any(f.slab for f in own):
                hint("room", NO_ROOM % CLEAR)
            elif d.get("dicke", THICK) < THICK:
                hint("thin", THIN % THICK)
            if any(f.blocked for f in own):
                hint("blocked", IN_THE_WAY)
            if lonely.intersection(numbers):
                hint("lonely", LONELY)
            if blind.intersection(numbers):
                hint("blind", BLIND)
            stops = sorted({k for i in numbers for k in missed.get(i, ())})
            if stops:
                hint("missed", MISSED % both(dict.fromkeys(chosen[k].where for k in stops)))
        elif d.get("spezial") != "toedlich":
            short = [f.ring for f in own if _strays(track, f.section, f.ring)[0]]
            if short or killed.intersection(numbers):
                # the automatic choice takes such a section only when there is no better one
                best = [_place(track, r, None)[0] for r in short] if d.get("section") is not None else []
                other = any(s is not None and not _strays(track, s, r)[0] for s, r in zip(best, short))
                hint("shortcut", SHORT_CUT_ELSE if other else SHORT_CUT)
        if d.get("spezial") != "toedlich" and any(_deadly_beside(track, f.section, f.ring, faces) for f in own):
            hint("beside", T("Neben der Fläche ist der Untergrund tödlich; die Figur kann beim Herunterfahren "
                             "ausscheiden."))
        for face, i in ((f, i) for f in own if not f.slab for i in range(len(f.ring))):
            a, b = face.ring[i - 1], face.ring[i]
            x, y, low = (a[0] + b[0]) // 2, (a[1] + b[1]) // 2, max(a[2], b[2])
            ground = _ground(track.floors, (x, y, low))
            if ground is None or ground[0] - low <= STEP_WARN:
                continue
            if any(bridge.common(a, b, f.ring[k - 1], f.ring[k], bridge.JOIN if face.open or f.open else 0, True)
                   for f in chosen if f is not face for k in range(len(f.ring))):
                continue
            hint("edge", T("Kante bei (%d, %d) liegt %d über dem Boden und wirkt als Wand.") % (x, y, ground[0] - low))
            break
    return out
