"""Track folder: the editable form of one circuit (track.json + textures/*.png).

Export writes what part 2 lets you change: polygon vertices, UVs and colours (per list, in file
order), the racing line and the circuit's own textures. Build applies the folder to the
original .GT from the disc: changed polygons get their normal updated, the spatial index and
racing distances are recomputed, textures are mapped into the existing palettes. Anything the
folder cannot express (new polygons, other lists) is refused with a readable message.
Messages are German: they are shown to the person editing the circuit.
"""
import functools
import json
import math
import os
import re
import struct
from dataclasses import astuple
from typing import NamedTuple

from . import (base, blocks, bridge, cells, course, crossing, curve, decor, derive, drive, gt, hdpack, images, laps, limit, limits, line, muster,
               menu, objects, ownsection, png, respawn, road, room, sections, spatial, stand, start, visual, vram)
from .sprache import T, listed, without_hint

COARSE_NOTE = T("Die Strecke ist sehr groß; die Straße besteht darum aus größeren Flächen. Beine der Figuren können "
                "stellenweise verdeckt sein.")
FORMAT = 1
TWO_POINTS = T("%s: Diese Brücke ist eine Abkürzung: Ihre Auffahrten bei (%d, %d) und (%d, %d) verbinden Punkt %d und "
               "Punkt %d der Fahrlinie und lassen das Stück dazwischen aus. Fahrlinie über die Brücke legen oder die "
               "Brücke auf die eigene Straße zurückführen.")
ONE_POINT = T("%s: Diese Brücke ist eine Abkürzung: Ihre Auffahrten bei (%d, %d) und (%d, %d) gehören beide zu Punkt "
              "%d der Fahrlinie, aber über die Brücke ist der Weg viel kürzer als auf der Linie. Fahrlinie über die "
              "Brücke legen oder die Brücke verschieben.")
ONE_FOOT = T("Beide Stellen liegen am selben Fuß: Fuß verschieben oder schmaler bauen.")
NOT_EMPTY = T("Bei einer neuen Strecke (strasse) muss %s leer sein: Die Flächen der Vorlage gibt es dort nicht. Eigene "
              "Flächen gehören in decor oder befahrbar.")
OF_THE_TEMPLATE = "lists", "floors", "textures"          # fields of track.json that change what the original has
GRAZES = T("Streift die Brücke dort nur eine erhöhte Fläche, höher oder daneben bauen.")


class BuildError(Exception):
    def __init__(self, messages):
        self.messages = list(messages)
        super().__init__("\n".join(self.messages))


def _key_name(key):
    return "%04x_%04x" % key


def write_json(path, j):
    """Deterministic, diffable: sorted keys, integers only, one polygon / node per line."""
    def dump(x):
        return json.dumps(x, sort_keys=True, separators=(",", ":"))
    lines = ["{"]
    keys = sorted(j)
    for n, k in enumerate(keys):
        end = "," if n < len(keys) - 1 else ""
        v = j[k]
        if k == "lists":
            lines.append('"lists":[')
            for i, lst in enumerate(v):
                lines.append('{"polys":[')
                for q, p in enumerate(lst["polys"]):
                    lines.append(dump(p) + ("," if q < len(lst["polys"]) - 1 else ""))
                lines.append('],"start":%d}%s' % (lst["start"], "," if i < len(v) - 1 else ""))
            lines.append("]" + end)
        elif k == "blocks" and v:
            lines.append('"blocks":[')
            for i, b in enumerate(v):
                lines.append(dump(b) + ("," if i < len(v) - 1 else ""))
            lines.append("]" + end)
        elif k == "racing_line":
            lines.append('"racing_line":[')
            for i, node in enumerate(v):
                lines.append(dump(node) + ("," if i < len(v) - 1 else ""))
            lines.append("]" + end)
        else:
            lines.append("%s:%s%s" % (dump(k), dump(v), end))
    lines.append("}")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")


def list_problems(j):
    """Messages about "lists" that write_json cannot write."""
    lists = j.get("lists", [])
    if not isinstance(lists, list):
        return [T("lists muss eine Liste sein.")]
    return [T("Liste %d: erwartet {\"start\": …, \"polys\": [ … ]}.") % n for n, v in enumerate(lists, 1)
            if not isinstance(v, dict) or not isinstance(v.get("polys"), list) or type(v.get("start")) is not int]


def _poly_json(p):
    return {"kind": p.kind, "v": [list(v) for v in p.vertices],
            "uv": [list(u) for u in p.uv] if p.uv is not None else None,
            "rgb": [list(c) for c in p.colors] or None}


def _textures(polys):
    """{key: (rect, covered texels)} for every texture the polygons use."""
    groups = {}
    for p in polys:
        k = vram.texture_key(p)
        if k:
            groups.setdefault(k, []).append(p.uv)
    return {k: (vram.rect_for(uvs), vram.coverage(uvs)) for k, uvs in sorted(groups.items())}


def texture_rects(stock):
    """{style: (u0, v0, width, height)} of the textures of a circuit."""
    groups = {}
    for p in stock.geometry(0).polys():
        k = vram.texture_key(p)
        if k:
            groups.setdefault(k, []).append(p.uv)
    return {_key_name(k): tuple(vram.rect_for(uvs)) for k, uvs in groups.items()}


def stock_textures(stock):
    """[(style, width, height, rows)] of the textures that the faces of a circuit show, whole, as a new face shows them; the
    ones that look like something come first. Without those that shine through (shadows, cracks): a wall of them can hardly be
    seen. They belong to the game: to look at, never to be written anywhere."""
    v, out, polys = vram.Vram.from_track(stock), [], list(stock.geometry(0).polys())
    through = {vram.texture_key(p) for p in polys if visual._semi(p)}
    for key, (rect, _) in _textures(polys).items():
        if key not in through and v.editable(key, rect):
            out.append((_key_name(key), rect[2], rect[3], v.read_texture(key, rect)))
    return sorted(out, key=lambda t: (-min(t[1:3]), -t[1] * t[2], t[0]))


def stock_tiles(stock):
    """{style: {"groesse", "ecken"}} of the textures that obstacles can have: how large a piece of a wall with it is, 1 = 1000
    units, and where in the picture (0 to 1) its corners below left, below right, above left and above right are."""
    geo, out = stock.geometry(0), {}
    rects = {_key_name(k): rect for k, (rect, _) in _textures(geo.polys()).items()}
    for name, t in visual.wall_styles(geo).items():
        if t.uv is not None and name in rects and len(t.uv) == 4:
            u, v, w, h = rects[name]
            out[name] = {"groesse": [size / 1000 for size in t.size],
                         "ecken": [[(t.uv[c][0] - u) / max(1, w - 1), (t.uv[c][1] - v) / max(1, h - 1)]
                                   for c in ((0, 0), (1, 0), (0, 1), (1, 1))]}
    return out


def exchangeable(stock):
    """{style: (width, height, number of faces)} of the textures of a circuit that "tausch" can exchange, the one with
    the largest area first: all but those that shine through somewhere."""
    polys, area, count = list(stock.geometry(0).polys()), {}, {}
    through = {vram.texture_key(p) for p in polys if visual._semi(p)}
    for p in polys:
        key = vram.texture_key(p)
        if key and key not in through:
            v = p.vertices
            area[key] = area.get(key, 0) + sum(math.hypot(*sections._normal(*t)) for t in ([v[:3]] if p.nv == 3 else [v[:3], v[1:]]))
            count[key] = count.get(key, 0) + 1
    rects = texture_rects(stock)
    return {_key_name(k): (*rects[_key_name(k)][2:], count[k]) for k in sorted(area, key=lambda k: (-area[k], k))}


IN_BLOCKS = T("Textur %s: Bild %s hat bloecke; damit geht das Ersetzen nicht.")


def no_exchange(name, there, can):
    """Why a texture cannot be exchanged, or None. there: the names of those of the circuit, can: exchangeable."""
    if name not in there:
        return T("Textur %s gibt es auf dieser Strecke nicht.") % name
    return None if name in can else T("Textur %s scheint durch und lässt sich nicht ersetzen.") % name


def _exchanged(j, stock, slots, errors):
    """{key: (rect, images.Slot)} of "tausch": the textures of the circuit whose faces show an own picture."""
    want = j.get("tausch")
    if not want:
        if want not in (None, {}):
            errors.append(EXCHANGE)
        return {}
    if not isinstance(want, dict) or not all(isinstance(v, str) and v.startswith(images.STYLE) for v in want.values()):
        errors.append(EXCHANGE)
        return {}
    can, rects, out = exchangeable(stock), _textures(stock.geometry(0).polys()), {}
    there = {_key_name(k): k for k in rects}
    for name, style in sorted(want.items()):
        slot = slots.get(style[len(images.STYLE):])
        wrong = no_exchange(name, there, can)
        if wrong:
            errors.append(wrong)
        elif slot is None:
            errors.append(T("Textur %s: Bild %s gibt es nicht.") % (name, style[len(images.STYLE):]))
        elif slot.block:
            errors.append(IN_BLOCKS % (name, slot.name))
        else:
            out[there[name]] = rects[there[name]][0], slot
    return out


def _exchange(payload, own, swaps):
    """payload, in which the faces that own (their bytes) names show the own pictures of swaps (_exchanged). Anything
    built with the same texture has other corners and keeps it."""
    geo = gt.Geometry(payload)
    for p in geo.polys():
        if bytes(p.raw) not in own:
            continue
        (u0, v0, w, h), slot = swaps[vram.texture_key(p)]
        uv = [tuple(at + min(size - 1, max(0, round((c - c0) * (size - 1) / max(1, was - 1))))
                    for c, c0, was, at, size in ((u, u0, w, slot.u0, slot.w), (v, v0, h, slot.v0, slot.h))) for u, v in p.uv]
        o = p._tex()
        struct.pack_into("<H", p.raw, o + 2, slot.clut)
        struct.pack_into("<H", p.raw, o + 6, (p.tpage & ~0x019F & 0xFFFF) | slot.page | (slot.mode << 7))
        p.uv = uv
    return geo.encode()


def _shown(v, key, rect, cov):
    return [[px if (rect[0] + x, rect[1] + y) in cov else (0, 0, 0, 0) for x, px in enumerate(r)]
            for y, r in enumerate(v.read_texture(key, rect))]


def export(track, name, disc_sha256, out_dir):
    geo = track.geometry(0)
    v = vram.Vram.from_track(track)
    os.makedirs(os.path.join(out_dir, "textures"), exist_ok=True)
    textures = {}
    for key, (rect, cov) in _textures(geo.polys()).items():
        if not v.editable(key, rect):
            continue
        f = "textures/%s.png" % _key_name(key)
        png.write(os.path.join(out_dir, f), rect[2], rect[3], _shown(v, key, rect, cov))
        textures[_key_name(key)] = {"file": f, "rect": list(rect)}
    j = {"format": FORMAT, "track": name, "disc_sha256": disc_sha256,
         "lists": [{"start": pl.start, "polys": [_poly_json(p) for _, g in pl.groups for p in g]}
                   for pl in geo.lists()],
         "floors": objects.floors(geo.encode()),
         "racing_line": line.to_json(track.racing_line(0)),
         "textures": textures,
         "blocks": [],
         "decor": []}
    if [c for c in track.entries[0] if c.type == 11]:
        j["start"] = start.read(track)
    write_json(os.path.join(out_dir, "track.json"), j)


# ---- new tracks (part 17) ----

def original(stock, j, slots=None, tile=base.TILE):
    """The .GT that track.json j changes: the one on the disc (stock) itself, for a new track (j has "strasse") the
    empty one that base.py builds on it. BuildError with what is wrong with the road. Only "track" and "strasse" of j
    count, and where the figures fly its obstacles, which the line leads round. slots: {name: images.Slot} for own pictures on the road; without them they have a place that is not real,
    which only the build itself minds, as it alone minds that there is no road drawn below the obstacles."""
    if "strasse" not in j:
        return stock
    fixed = None if slots is None else tuple(astuple(s) for _, s in sorted(slots.items()))
    rings = [] if slots is None or not isinstance(j.get("blocks"), list) else [
        (tuple(got[0]), blocks.below(b)) for b in j["blocks"] for got in [blocks._read(b, "", [])] if got and got[3] and b.get("boden") is None]
    return _base(stock, json.dumps(j["strasse"], sort_keys=True), fixed, tuple(rings), tile, _past(stock, j))


LOW = 700                       # bees fly over obstacles up to this height: 1000 and more over the ground, now and then 800


def _past(stock, j):
    """The outlines of the obstacles that the line of a new track leads round in wide bows (base.Template.bow). Who flies has
    to; on the water there are none where a bow does not fit, or the road leads over itself, and line.rerouted does it."""
    bow = base.bow(stock)
    if not bow or not isinstance(j.get("blocks"), list) or "racing_line" in j:
        return ()
    flies = base.flies(stock)
    past = tuple(tuple(got[0]) for b in j["blocks"] for got in [blocks._read(b, "", [])]
                 if got and (got[1] > LOW or not flies) and b.get("boden") is None)
    if flies or not past:
        return past
    try:
        way = road.read(j["strasse"])
        if way.crossings or any(isinstance(b, dict) and b.get("boden") is not None for b in j["blocks"]):
            return ()
        course.line(way, past, bow)
    except road.RoadError:                          # of the road itself: base.build says it
        return ()
    return past


@functools.lru_cache(8)
def _base(stock, strasse, slots, rings, tile, past=()):
    strasse = json.loads(strasse)
    if slots is None:
        slots = [(n, 8, 8, 0, 0, 0, 0) for n in _road_images(strasse)]
    try:
        return base.build(stock, strasse, {s[0]: images.Slot(*s) for s in slots}, rings, tile, past)
    except road.RoadError as e:
        raise BuildError(e.messages)


def _road_images(strasse):
    """The names of the own pictures on the road."""
    looks = strasse.get("aussehen") if isinstance(strasse, dict) else None
    styles = [s for v in looks.values() if isinstance(v, list) for s in v] if isinstance(looks, dict) else []
    changes = strasse.get("belag") if isinstance(strasse, dict) else None
    styles += [e.get(p) for e in changes if isinstance(e, dict) for p in road.PARTS] if isinstance(changes, list) else []
    return _named(styles + room.styles(strasse))


def _named(styles):
    """The names of the own pictures among the styles."""
    return {s[len(images.STYLE):] for s in styles if isinstance(s, str) and s.startswith(images.STYLE)}


def whole(track, j):
    """track.json of a new track with the racing line and the start that it gets by itself (track: original) where it
    has none; any other as it is."""
    if "strasse" not in j:
        return j
    return {"racing_line": line.to_json(track.racing_line(0)), "start": start.read(track), **j}


def complete(orig, j, hints=None, detour=True):
    """track.json j as it is built on orig (original): a new track with what it gets by itself (whole), its obstacles
    as the game tests them (blocks.bodies), and its line, where it has none of its own, round them (detour).
    Only for computing, never for the file. line.LineError where there is no way round. hints: see line.route.
    A circuit of the game with "linie": "auto" gets its line round the obstacles as well; those without a way round stay
    in the way, which is a hint."""
    if "strasse" not in j:
        return _circuit(orig, j, hints)[0] if detour and j.get("linie") == AUTO else j
    new = dict(whole(gt.read(orig), j), blocks=blocks.bodies(j.get("blocks", [])))
    if detour and new["blocks"] and "racing_line" not in j and not base.flies(orig) and not _past(orig, j):     # there it was built round them
        try:
            new["racing_line"] = line.rerouted(orig, new, hints)[1]
        except line.LineError as e:
            if e.ob is None:
                raise
            raise line.LineError([TOO_NEAR % (e.ob.names[0], line.MARGIN) if m.startswith("Punkt 0 ") else
                                  listed([m, HELPS], " ")
                                  for m in e.messages], e.ob) from None
    return new


AUTO = "auto"
EXCHANGE = T("tausch muss eine Zuordnung Textur → bild:<Name> sein.")
FORKED = T("Diese Strecke hat eine gegabelte Fahrlinie. Die Computerfahrer weichen Hindernissen dort nicht von selbst "
           "aus.")


HINT = T("Hinweis: %s")


def _circuit(orig, j, hints=None):
    """(j with the line round its obstacles, what is wrong with it) for a circuit of the game. hints: gets both that and
    what line.route says about the ways round."""
    if not j.get("blocks"):
        return j, []
    left, more = [], []
    try:
        new = dict(j, racing_line=line.rerouted(orig, j, more, left)[1])
    except line.LineError as e:
        new, left = j, [FORKED if m == line.FORK else m for m in e.messages]
    if hints is not None:
        hints += [HINT % m for m in left] + more
    return new, left


def detour(stock, j):
    """What a track gets by itself beside its obstacles, for the editor: {"linie": [[x, y, z]], "teile", "fehler":
    [what is in the way]}, places as on the page (curve.to_view). stock: the .GT of the template, None without it."""
    out = {"linie": [], "teile": [], "fehler": []}
    if stock is None:
        return out
    if "strasse" not in j:
        if j.get("linie") == AUTO:
            hints = []
            new = _circuit(stock, j, hints)[0]
            out["fehler"] = [without_hint(m) for m in hints]
            out["linie"] = [list(curve.to_view((e["x"], e["y"], e["z"]))) for e in new["racing_line"]]
        return out
    try:
        orig = original(stock, j)
        try:
            built = complete(orig, j)
        except line.LineError as e:
            built, out["fehler"] = complete(orig, j, detour=False), e.messages
        else:
            out["linie"] = [list(curve.to_view((e["x"], e["y"], e["z"]))) for e in built["racing_line"]]
        t = gt.read(orig)
        items = next((c.payload for c in t.entries[0] if c.type == 6), b"")
        if "teile" not in j["strasse"]:
            items = _items(j, built["blocks"], items)
        out["teile"] = [list(curve.to_view(v[:3])) for v in course.ITEM.iter_unpack(items)]
    except (BuildError, road.RoadError, line.LineError) as e:
        out["fehler"] = out["fehler"] or e.messages
    return out


def _items(j, entries, stock):
    """Chunk 6 of a new track that has items by itself, beside its obstacles (complete)."""
    return course.items(road.read(j["strasse"]), j["strasse"], stock, blocks.rings(entries, road.read(j["strasse"])))[0] if stock else b""


NEAR_ROAD = 100             # so far over or under the road the line and the start still lie on it
LINE_OFF = T("Die Fahrlinie liegt mit 1 Punkt neben der Straße, zuerst bei (%d, %d).")
LINE_OFFS = T("Die Fahrlinie liegt mit %d Punkten neben der Straße, zuerst bei (%d, %d).")
ITEM_OFF = T("1 Sammelteil liegt neben der Straße, zuerst bei (%d, %d).")
ITEMS_OFF = T("%d Sammelteile liegen neben der Straße, zuerst bei (%d, %d).")
DEAL_AGAIN = T("Verschieben, oder „Sammelteile“ aus- und wieder einschalten, dann werden sie neu verteilt.")
OFF_ROAD = T("Entweder die Straße zurückformen oder den Knopf „Fahrlinie und Start automatisch“ drücken.")


AGAINST = T("Die Fahrlinie läuft gegen die Fahrtrichtung der Straße, so zählt keine Runde. Die Richtung der Straße "
            "wieder umdrehen oder den Knopf „Fahrlinie und Start automatisch“ drücken.")
NOT_ROUND = T("Die Fahrlinie führt nicht genau einmal um die Straße herum, so zählen die Runden nicht. Ihre Punkte der "
              "Reihe nach auf die Straße legen oder den Knopf „Fahrlinie und Start automatisch“ drücken.")


def _against(way, points):
    """What is wrong with the direction of a line of one's own [(x, y, z)] on a new road, or None."""
    turns = cells.laps_of(way, points)
    return None if turns == 1 else AGAINST if turns == -1 else NOT_ROUND


def off_road(way, j, manual):
    """Warnings about the racing line and the start of a new track, as far as the user made them (manual: the names of
    these fields), that do not lie on the road any more, and about items placed by hand. way: road.Road. Own floors
    carry them as well: a way over a bridge."""
    def lies(e):
        x, y, z = e["x"], e["y"], e["z"]
        spot = {"polygon": [[x - 1, y - 1], [x + 1, y - 1], [x + 1, y + 1], [x - 1, y + 1]]}
        on, own = way.height(x, y, z), j.get("befahrbar")
        return on is not None and abs(on - z) <= NEAR_ROAD or any(
            high - NEAR_ROAD <= z <= low + NEAR_ROAD for d in (own if isinstance(own, list) else [])
            if isinstance(d, dict) for got in [stand.reached(spot, d)] if got for low, high in [got])
    out = []
    if "racing_line" in manual:
        wrong = _against(way, [(e["x"], e["y"], e["z"]) for e in j["racing_line"]])
        off = [e for e in j["racing_line"] if not lies(e)]
        if wrong and (wrong == AGAINST or not off):
            out.append(wrong)
        if off:
            place = off[0]["x"], off[0]["y"]
            out.append(listed([LINE_OFF % place if len(off) == 1 else LINE_OFFS % (len(off), *place), OFF_ROAD], " "))
    if "start" in manual and not lies(j["start"]):
        out.append(listed([T("Der Start liegt bei (%d, %d) neben der Straße.")
                % (j["start"]["x"], j["start"]["y"]), OFF_ROAD],
                          " "))
    off = [e for e in j.get("strasse", {}).get("teile", []) if way.height(e["x"], e["y"]) is None and not lies(e)]
    if off:
        place = off[0]["x"], off[0]["y"]
        out.append(listed([ITEM_OFF % place if len(off) == 1 else ITEMS_OFF % (len(off), *place), DEAL_AGAIN], " "))
    return out


OWN = "textures/eigene"                             # as store.PICTURES
LOOKS = {"JETSKI": {"boden": "wasser", "wand": "fliesen"}}      # patterns a new track begins with instead of the colours


def new(template, stock, disc_sha256, out_dir):
    """A folder with a new track on the place of a template (base.TEMPLATES): an oval to go on from. stock: the .GT of
    the template."""
    if template not in base.TEMPLATES:
        raise BuildError([T("Vorlage %s gibt es nicht; als Vorlage gehen %s.") % (template, ", ".join(base.TEMPLATES))])
    path = os.path.join(out_dir, "track.json")
    if os.path.exists(path):
        raise BuildError([T("In %s liegt schon eine Strecke. Einen anderen Ordner wählen.") % out_dir])
    j = {"format": FORMAT, "track": template, "disc_sha256": disc_sha256, "lists": [], "floors": [], "textures": {},
         "blocks": [], "decor": [], "menue": {"zusaetzlich": True}, "strasse": road.oval()}
    if base.TEMPLATES[template].flies:              # as on the circuit of the game: lines on the ground
        j["strasse"]["wand"].update(links=False, rechts=False)
    looks = LOOKS.get(template, {})
    if looks:
        j["strasse"]["aussehen"] = {part: [images.STYLE + "muster_" + name] for part, name in looks.items()}
    original(stock, j)                              # the template is one that carries a road
    os.makedirs(os.path.join(out_dir, OWN) if looks else out_dir, exist_ok=True)
    for name in looks.values():                     # as store.add_pattern does it
        w, h, rows = muster.draw(name)
        file = "%s/muster_%s.png" % (OWN, name)
        png.write(os.path.join(out_dir, file), w, h, rows)
        j.setdefault("images", {})["muster_" + name] = {"file": file, "size": list(images.target_size(w, h))}
    write_json(path, j)


def poly_info(track):
    """What track.json does not say about each polygon, keyed (list, poly) in track.json order:
    {"walls": [(list, poly)] footprint polygons of wall boxes, "textures": {(list, poly): name},
    "styles": [wall style names for visible obstacles (visual.wall_styles)],
    "color": whether colour styles farbe:RRGGBB work (visual.color_template)}."""
    from .gt import TRACK_KINDS
    geo = track.geometry(0)
    refs = {r for o in objects.read(geo.encode()) for r in o.refs}
    walls, textures = [], {}
    for li, pl in enumerate(geo.lists()):
        q, pi = pl.start, 0
        for kind, polys in pl.groups:
            q += 4
            for p in polys:
                if q in refs:
                    walls.append((li, pi))
                k = vram.texture_key(p)
                if k:
                    textures[(li, pi)] = _key_name(k)
                q += TRACK_KINDS[kind][0]
                pi += 1
    return {"walls": walls, "textures": textures, "styles": list(visual.wall_styles(geo)),
            "color": visual.color_template(geo) is not None}


def read_json(track_dir):
    path = os.path.join(track_dir, "track.json")
    try:
        with open(path, encoding="utf-8") as fh:
            j = json.load(fh)
    except (OSError, ValueError) as e:
        raise BuildError([T("%s lässt sich nicht lesen: %s") % (path, e)])
    if not isinstance(j, dict):
        raise BuildError([T("%s: erwartet ein JSON-Objekt { … }, nicht %s.") % (path, type(j).__name__)])
    return j


def _ints(x, lo, hi, what, errors, n=None):
    try:
        vals = [int(a) for a in x]
    except (TypeError, ValueError, OverflowError):
        errors.append(T("%s: keine ganzen Zahlen (%r)") % (what, x))
        return None
    if n is not None and len(vals) != n:
        errors.append(T("%s: %d Werte statt %d (%r)") % (what, len(vals), n, x))
        return None
    if any(a != b for a, b in zip(vals, x)):
        errors.append(T("%s: keine ganzen Zahlen (%r)") % (what, x))
        return None
    bad = [a for a in vals if not lo <= a <= hi]
    if bad:
        errors.append(T("%s: Wert %d liegt außerhalb %d..%d") % (what, bad[0], lo, hi))
        return None
    return vals


def _apply_polys(geo, j, errors):
    lists = geo.lists()
    if not isinstance(j.get("lists", []), list):
        errors.append(T("lists muss eine Liste sein."))
        return
    if len(j.get("lists", [])) != len(lists):
        errors.append(T("Die Strecke hat %d Polygonlisten, der Ordner %d. Listen hinzufügen oder "
                        "entfernen geht noch nicht.") % (len(lists), len(j.get("lists", []))))
        return
    for li, (pl, jl) in enumerate(zip(lists, j["lists"]), 1):
        polys = [p for _, g in pl.groups for p in g]
        jp = jl.get("polys", []) if isinstance(jl, dict) else None
        if not isinstance(jp, list):
            errors.append(T("Liste %d: erwartet {\"start\": …, \"polys\": [ … ]}.") % li)
            continue
        if jl.get("start") != pl.start or len(jp) != len(polys):
            errors.append(T("Liste %d: %d Polygone im Ordner, %d in der Strecke. Polygone hinzufügen "
                            "oder entfernen geht noch nicht.") % (li, len(jp), len(polys)))
            continue
        for pi, (p, q) in enumerate(zip(polys, jp), 1):
            where = T("Liste %d, Polygon %d") % (li, pi)
            if not isinstance(q, dict) or any(q.get(k) is not None and not isinstance(q[k], list)
                                              for k in ("v", "uv", "rgb")):
                errors.append(T("%s: erwartet {\"kind\": …, \"v\": [ … ], \"uv\": [ … ], \"rgb\": [ … ]}.") % where)
                continue
            if q.get("kind") != p.kind:
                errors.append(T("%s: Art %r statt %d") % (where, q.get("kind"), p.kind))
                continue
            verts = q.get("v") or []
            if len(verts) != p.nv:
                errors.append(T("%s: %d Ecken statt %d") % (where, len(verts), p.nv))
                continue
            new = [_ints(v, -32768, 32767, where + T(" Ecke %d") % (k + 1), errors, 3) for k, v in enumerate(verts)]
            if None in new:
                continue
            new = [tuple(v) for v in new]
            old = p.vertices
            if new != old:
                try:
                    n = derive.update_normal(old, new, p.normal)
                except ValueError:
                    errors.append(T("%s: die Ecken liegen auf einer Linie (keine Fläche)") % where)
                    continue
                p.vertices, p.normal = new, n
            if p.uv is not None and q.get("uv") is not None:
                uv = [_ints(u, 0, 255, where + " UV", errors, 2) for u in q["uv"]]
                if None not in uv and len(uv) == p.nv:
                    p.uv = [tuple(u) for u in uv]
                elif None not in uv:
                    errors.append(T("%s: %d UVs statt %d") % (where, len(uv), p.nv))
            if p.colors and q.get("rgb") is not None:
                rgb = [_ints(c, 0, 255, where + " Farbe", errors, 3) for c in q["rgb"]]
                if None not in rgb and len(rgb) == len(p.colors):
                    p.colors = [tuple(c) for c in rgb]
                elif None not in rgb:
                    errors.append(T("%s: %d Farben statt %d") % (where, len(rgb), len(p.colors)))


def _apply_racing_line(t, j, original_bytes, errors, floors, walks):
    """Chunk 9 from track.json; a renumbered line relabels the chunk-0 grids of every entry, and so does a changed
    one along which a node has no cell (laps.py). Returns the function that does so with a chunk-0 payload of an
    entry (its number, payload), and the laps.Change of every entry. floors: the _Floors of the entries, walks: see
    laps._Lap."""
    old = t.racing_line(0)
    try:
        got = line.nodes(j.get("racing_line", []), old)
    except line.LineError as e:
        errors.extend(T("Ideallinie: %s") % m for m in e.messages)
        return None, []
    if got is None:
        return lambda e, payload: payload, []
    nodes, ids = got
    way = road.read(j["strasse"]) if "strasse" in j else None
    if way and _against(way, [(nodes[i].x, nodes[i].y, nodes[i].z) for i in line.walk(nodes)]) == AGAINST:
        errors.append(AGAINST)
        return None, []
    disc, changes, names, done = gt.read(original_bytes), [], [], {}
    obstacles = [[p[:2] for p in b["polygon"]] for b in j.get("blocks") or []]

    def relabel(e, payload):
        return laps.rename(line.retag(payload, old, nodes, ids), names[e])
    t.set_racing_line(nodes)
    for e in range(len(t.entries)):
        c = t.chunk(e, 0)
        c.payload = line.retag(c.payload, old, nodes, ids)
        changes.append(laps.Change(disc.chunk(e, 0).payload, old, nodes, ids, obstacles, walks))
        own = frozenset(floors[e].own.values()) if floors else frozenset()
        key = laps.shape(c.payload, True), laps.shape(changes[e].payload, True), own
        if key not in done:                             # the entries of many tracks are alike, and it takes its time
            done[key] = laps.mend(c.payload, nodes, changes[e], own)
            if way:                                     # and then every lane, not only those beside the line
                there = cells.Cells(laps.rename(c.payload, done[key]), way, base._parts(way), _on_road(j, way))
                done[key] = {**done[key], **there.mended(nodes)}
        names.append(done[key])
        c.payload = laps.rename(c.payload, names[e])
    return relabel, changes


def _on_road(j, way):
    """The obstacles on a new road where nobody drives, for cells.Cells; not those on own floors, under which one may."""
    return [([p[:2] for p in b["polygon"]], stand.pieces(
        way, blocks.clean(b.get("gezeichnet") or b["polygon"]), blocks.below(b)))
            for b in j.get("blocks") or [] if b.get("boden") is None]


class _Floors(NamedTuple):
    """The drivable floors of one entry of the file: the chunk-0 payload before drive.apply, the same with the
    empty sections of their own, the faces that were built and {number of a face: its own section}."""
    bare: bytes
    before: bytes
    chosen: list
    own: dict


def _rides(t, every, floors, relabel):
    """For every entry the bridge._Ride of the faces every (drive.faces) over the track without sections of
    their own: what the real ground names, with the racing line that was built."""
    return [bridge._Ride(sections._Track(relabel(e, f.bare), t.chunk(e, 20).payload, t.racing_line(e)), every)
            for e, f in enumerate(floors)]


def _more(t, j, floors, relabel, crossings, lost, errors):
    """crossings with the bridges that the faces in lost {number: message} belong to. An error for bridges that a
    section of their own does not help: without a way up in one of the entries the message in lost, with a section
    by hand that it has to go. Every call adds a bridge or gives an error, so build comes to an end."""
    out = list(crossings)
    rides = _rides(t, drive.faces(j["befahrbar"]), floors, relabel)
    for group, own, problem in drive.bridges(j["befahrbar"], lost):
        if (group, own) in crossings or not all(crossing.ways(ride, group) for ride in rides):
            errors += [m for m in dict.fromkeys(lost[i] for i in group if i in lost) if m not in errors]
        elif problem:
            errors.append(problem)
        else:
            out.append((group, own))
    return sorted(out)


def _shortcut(where, nodes, a, b):
    """The error for a bridge that is a shortcut between the ways up a and b."""
    m, n = crossing.numbers(nodes, a, b)
    text = ONE_POINT % (where, *a.point, *b.point, m) if m == n else TWO_POINTS % (where, *a.point, *b.point, m, n)
    return listed([text, GRAZES] + [ONE_FOOT] * (a.place == b.place), " ")


def _label(t, every, floors, relabel, crossings, errors):
    """Fills in the cells of the sections of their own, in the track and in the payloads for the drive over them;
    one error for every bridge that is a shortcut, though the entries of the file may name other nodes. every:
    drive.faces. Returns these payloads, with the racing line that was built."""
    befores, spares = [relabel(e, f.before) for e, f in enumerate(floors)], set()
    for e, ride in enumerate(_rides(t, every, floors, relabel) if crossings else ()):
        for group, own in crossings:
            spared = crossing.forbidden(ride, group)
            if spared:
                if own[0] not in spares:
                    errors.append(_shortcut(every[own[0]].where, ride.track.nodes, *spared))
                spares.add(own[0])
                continue
            nodes = crossing.labels(ride, group, ownsection.lattice([every[i].ring for i in own]))
            look = crossing.look(ride.track, crossing.ways(ride, group)[0])
            c = t.chunk(e, 0)
            c.payload, befores[e] = (ownsection.label(p, floors[e].own[own[0]], nodes, *look)
                                     for p in (c.payload, befores[e]))
    return befores


def _check_floors(t, j, floors, relabel, crossings, lost, errors, hints):
    """The drive over bridges and the hints about drivable floors, both on the racing line that was built.
    floors: the _Floors of every entry. The entries differ little (cells of the grids): what several of them say
    comes once. crossings: the bridges with a section of their own; lost: see drive.check_bridges."""
    if not floors:
        return
    befores = _label(t, drive.faces(j["befahrbar"]), floors, relabel, crossings, errors)
    if errors:
        return
    found, crossed = {}, {i for group, _ in crossings for i in group}
    for e, (before, chosen) in enumerate(zip(befores, (f.chosen for f in floors))):
        if hints is None and not any(f.open for f in chosen):
            continue
        args = t.chunk(e, 20).payload, t.racing_line(e)
        wrong, more = [], {}
        verdict = drive.check_bridges(before, chosen, *args, wrong, crossed, more)
        errors += [m for m in wrong if m not in errors]
        for i, m in more.items():
            lost.setdefault(i, m)
        if hints is not None:
            for k, m in drive.step_hints(before, j["befahrbar"], chosen, *args, verdict, crossed).items():
                found.setdefault(k, m)
    if not errors and not lost and hints is not None:
        hints += found.values()


def _apply_start(t, j, original_bytes, errors):
    """Chunk 11 node 0 from track.json "start"; problems that would put a driver into a wall or
    obstacle are errors (start.problems)."""
    if "start" not in j:
        return
    if len([c for c in t.entries[0] if c.type == 11]) != 1:
        errors.append(T("Startplatz: Diese Strecke hat keine Startdaten (Chunk 11)."))
        return
    errs, _ = start.problems(original_bytes, j)
    if errs:
        errors.extend(errs)
        return
    start.apply(t, start.parse(j["start"]))


def _apply_respawn(t, j, original_bytes, hints):
    """The rest of chunk 11, the places where figures are put back, for a changed racing line (respawn.py);
    with the original one only hints. Comes after everything that changes the ground, its cells or the start."""
    if len([c for c in t.entries[0] if c.type == 11]) != 1:
        return
    old = gt.read(original_bytes)
    same = t.racing_line(0) == old.racing_line(0)
    if same and all(t.chunk(e, 0).payload == old.chunk(e, 0).payload for e in range(len(t.entries))):
        return
    stands = stand.read(original_bytes, j)

    def track(t, e):
        return sections._Track(t.chunk(e, 0).payload, t.chunk(e, 20).payload, t.racing_line(e))
    after = [respawn.Places(track(t, e), stands) for e in range(len(t.entries))]
    before, payload = respawn.Places(track(old, 0)), t.chunk(0, 11).payload
    own = "strasse" in j and bool(j["blocks"])          # nobody knows its places yet: they may well move
    if same and not own:
        if hints is not None:
            hints += respawn.check(payload, before, after)
        return
    new = respawn.adapt(payload, before, after, hints, own)
    for e in range(len(t.entries)):         # the same in every entry, as on all tracks
        t.chunk(e, 11).payload = new


TEX_NAME = re.compile(r"[0-9a-f]{4}_[0-9a-f]{4}\Z")


def _check_textures(j, errors):
    """track.json "textures" as export writes it: {"tttt_cccc": {"file": str, "rect": [u, v, w, h]}}."""
    tex = j.get("textures", {})
    if not isinstance(tex, dict):
        errors.append(T("textures muss eine Zuordnung Name → {file, rect} sein."))
        return
    for name, e in sorted(tex.items()):
        if not TEX_NAME.match(name):
            errors.append(T("Textur %s: Name muss wie beim Export tttt_cccc sein (4 + 4 Hex-Ziffern, klein).") % name)
        elif not isinstance(e, dict) or not isinstance(e.get("file"), str):
            errors.append(T("Textur %s: braucht file (Pfad zum PNG) und rect.") % name)
        elif not (isinstance(e.get("rect"), list) and len(e["rect"]) == 4
                  and all(isinstance(x, int) and not isinstance(x, bool) for x in e["rect"])
                  and min(e["rect"][2:]) >= 1):
            errors.append(T("Textur %s: rect muss [u, v, Breite, Höhe] aus ganzen Zahlen sein; neu exportieren.")
                          % name)


def ground_payload(track, j):
    """The first entry's payload with the original ground as _build will have it, to look up heights (Blender): the
    polygons and walls moved, then the floor heights, as walls move together with their floor. Where the build
    refuses the polygons, those of the original; a floor height always counts, also one the build refuses."""
    before = out = track.chunk(0, 0).payload
    geo, errors = track.geometry(0), []
    _apply_polys(geo, j, errors)
    if not errors:
        try:
            out = objects.update(before, spatial.build(gt.Geometry(geo.encode())))
        except gt.FormatError:
            pass
    out = bytearray(out)
    listed = j.get("floors")
    want = {(f["section"], f["index"]): f["z"] for f in (listed if isinstance(listed, list) else [])
            if isinstance(f, dict) and all(type(f.get(k)) is int for k in ("section", "index", "z"))}
    for o in objects.read(before):
        z = want.get((o.section, o.index))
        if o.type == objects.FLOOR_TYPE and z is not None and -32768 <= z <= 32767:
            struct.pack_into("<h", out, o.offset + 4, z)
    return bytes(out)


def _apply_textures(t, j, track_dir, errors, exported):
    """A texel counts as painted where the PNG differs from what export wrote: the texel's
    colour where the original polygons cover it, transparent elsewhere (exported = _textures
    of the original geometry). So UV edits alone never change VRAM. Painted texels are
    written; one that another texture (other palette) also shows, now or before, is an
    error: painting it would change that texture too."""
    v = vram.Vram.from_track(t)
    used = _textures(t.geometry(0).polys())
    v.protect({**exported, **used})
    owners = {}
    for group in (exported, used):
        for key, (_, cov) in group.items():
            for u, w in cov:
                owners.setdefault(v.halfword_of(key, u, w), set()).add(key)
    changed = False
    for name, tex in sorted(j.get("textures", {}).items()):
        try:
            key = tuple(int(x, 16) for x in name.split("_"))
            rect = tuple(tex["rect"])
            w, h, rows = png.read(os.path.join(track_dir, tex["file"]))
        except (OSError, ValueError, KeyError, png.PngError) as e:
            errors.append(T("Textur %s: %s") % (name, e))
            continue
        if (w, h) != rect[2:]:
            errors.append(T("Textur %s: Bild ist %dx%d, erwartet %dx%d") % (name, w, h, rect[2], rect[3]))
            continue
        base_cov = exported.get(key, (None, set()))[1]
        cur = v.read_texture(key, rect)
        edits = set()
        for y in range(h):
            for x in range(w):
                uvp = (rect[0] + x, rect[1] + y)
                base = cur[y][x] if uvp in base_cov else (0, 0, 0, 0)
                px = rows[y][x]
                want = (0, 0, 0, 0) if px[3] < 128 else tuple(px[:3]) + (255,)
                if want != base:
                    edits.add(uvp)
        if not edits:
            continue
        clash = sorted({o for uvp in edits for o in owners.get(v.halfword_of(key, *uvp), ()) if o != key})
        if clash:
            errors.append(T("Textur %s: geänderte Pixel werden auch von Textur %s (andere Palette) "
                            "genutzt; dort würden sie sich mitändern.")
                                % (name, ", ".join(_key_name(c) for c in clash)))
            continue
        try:
            v.write_texture(key, rect, rows, covered=edits)
            changed = True
        except ValueError as e:
            errors.append(T("Textur %s: %s") % (name, e))
    if changed:
        v.to_track(t)


def _image_names(j):
    """Image names that a decor face, a drawn drivable face or a block style names (bild:<name>);
    malformed entries are skipped here, decor/drive/blocks report them."""
    styles = []
    decor_ = j.get("decor") if isinstance(j.get("decor"), list) else []
    blocks_ = j.get("blocks") if isinstance(j.get("blocks"), list) else []
    for d in decor_ + [d for _, d in drive.drawn(j.get("befahrbar"))]:
        if isinstance(d, dict) and isinstance(d.get("faces"), list):
            styles += [f.get("style") for f in d["faces"] if isinstance(f, dict)]
    styles += [b.get("style") for b in blocks_ if isinstance(b, dict)]
    styles += j["tausch"].values() if isinstance(j.get("tausch"), dict) else []
    return _road_images(j.get("strasse")) | _named(styles)


CREST = 15                  # degrees: over a sharper one figures fly more than 0.2 s (driven, part 17)
TAN_CREST = 0.2679491924
ONE_CREST = T("Hinweis: Die Straße hat eine Kuppe mit einem Knick von mehr als %d°: %s. Figuren heben dort ab und "
              "lassen sich kurz nicht lenken. Die Kuppe runder ziehen (mehr Punkte) oder flacher machen.")
CRESTS = T("Hinweis: Die Straße hat %d Kuppen mit einem Knick von mehr als %d°: %s. Figuren heben dort ab und lassen "
           "sich kurz nicht lenken. Die Kuppen runder ziehen (mehr Punkte) oder flacher machen.")
STEEP = 30                  # degrees
STEEPS = T("Hinweis: Steiler als %d° ist die Straße %s. So steil ist nicht erprobt; flacher ziehen oder dort zur Probe "
           "fahren.")
LOST = T("Hinweis: Bei %s kann das Spiel je nach Spur einen Punkt der Fahrlinie auslassen, dann zählt die Runde nicht. "
         "Die Kurve dort weiter ziehen, die Straße schmaler machen oder Punkte der Fahrlinie löschen.")
CIRCLES = T("Hinweis: Bei %s finden die Computerfahrer vielleicht nicht den richtigen Weg. Die Kurve dort weiter "
            "ziehen oder die Straße schmaler machen.")
BLOCKED = T("Hinweis: Neben einem Hindernis, bei %s, finden die Computerfahrer vielleicht nicht den richtigen Weg. Das "
            "Hindernis dort verschieben oder kleiner machen und einmal zur Probe fahren.")
TOO_NEAR = T("Hindernis %s steht zu nah an der Startlinie; mindestens %d davon weg rücken.")
HELPS = T("Das Hindernis verschieben oder schmaler machen oder die Straße verbreitern.")
CROWDED = T("Hinweis: Um %s liegen die Punkte der Fahrlinie zu dicht. Die Runden zählen, aber die Computerfahrer "
            "steuern dort vielleicht einen zu fernen Punkt an. Punkte weiter auseinander setzen oder welche löschen.")
FEW, APART = 3, 1500        # so many places in a hint, and what lies closer together is one
RECORDS = T("Hinweis: Rekorde und Turnier dieser Strecke zählt das Spiel für %s, deren Platz sie hat. Für neue "
            "Strecken am besten eine eigene Speicherkarte benutzen.")


def _and_more(places, more):
    """The first few places of a list; more: how a text goes on where there are others."""
    out = listed(places[:FEW])
    return more % out if len(places) > FEW else out


def _places(points):
    """The first of the places [(x, y)], in words."""
    found = []
    for p in points:
        if all(spatial.far(p, q) > APART for q in found):
            found.append(p)
    return _and_more(["(%d, %d)" % p for p in found], T("%s und weiteren Stellen"))


def _astray_hints(wrong, entries, by_hand):
    """Hints about places [(x, y)] where computer drivers may go astray; by_hand: the line is not the automatic one."""
    if by_hand:
        return [CROWDED % _places(wrong)] if wrong else []
    rings = [b["polygon"] for b in entries]
    near = [p for p in wrong if any(spatial.far(p, q) <= APART for ring in rings for q in ring)]
    rest = [p for p in wrong if p not in near]
    return [text % _places(some) for text, some in ((CIRCLES, rest), (BLOCKED, near)) if some]


def _lane_hints(way, t, j, manual, missed):
    """Hints about lanes on which a lap may not count, and about the way of the computer drivers. t: the built track,
    missed: laps.hints. Those hold where cells do not fit; where all fit no lap is lost, but nodes set too close
    together are named far from where they lie. About own floors only laps.hints knows."""
    lost, wrong, seen = [], [], set()
    for e in range(len(t.entries)):
        payload, nodes = t.chunk(e, 0).payload, t.racing_line(e)
        if payload in seen:
            continue
        seen.add(payload)
        there = cells.Cells(payload, way, base._parts(way), _on_road(j, way))
        lost += there.faults(nodes)
        if missed or "racing_line" not in manual:
            wrong += there.astray(nodes)
    out = [LOST % _places(lost)] if lost else []
    if lost or j.get("befahrbar"):
        out += missed
    if wrong and (not lost or "racing_line" not in manual):
        out += _astray_hints(wrong, j.get("blocks") or [], "racing_line" in manual)
    return out


def _road_hints(j, manual, t, missed):
    """Hints about a new track that was built (t). manual: see off_road, missed: laps.hints."""
    way = road.read(j["strasse"])
    out = [HINT % m for m in off_road(way, j, manual) + [p.text for p in way.remarks()]]
    out += _lane_hints(way, t, j, manual, missed)
    steep = sorted({i for i, ring in way.floors() for x, y, z in [sections._normal(*ring[:3])]
                    if 3 * (x * x + y * y) > z * z})                # tan 30 degrees, squared, is 1/3
    if steep:
        runs = [(way.points[r[0]][:2], way.points[(r[-1] + 1) % len(way.points)][:2]) for r in road._runs(way, steep)]
        out.append(STEEPS % (STEEP, _and_more([T("von (%d, %d) bis (%d, %d)") % (*a, *b) for a, b in runs],
                                              T("%s und an weiteren Stellen"))))
    points = [tuple(p[k] for k in ("x", "y", "z")) for p in j["strasse"]["punkte"]]
    steps = [(math.sqrt((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2), a[2] - b[2])          # length, up
             for a, b in zip(points, points[1:] + points[:1])]
    sharp = [i for i, (v, w) in enumerate(zip(steps[-1:] + steps, steps))
             if v[1] * w[0] - w[1] * v[0] > TAN_CREST * (v[0] * w[0] + v[1] * w[1])]
    if sharp:
        where = [T("Punkt %d bei (%d, %d)") % (i + 1, *points[i][:2]) for i in sharp]
        where = _and_more(where, T("%s und weitere"))
        out.append(ONE_CREST % (CREST, where) if len(sharp) == 1 else CRESTS % (len(sharp), CREST, where))
    return out if menu.beside(j) else out + [RECORDS % j["track"]]


def _prepared(track_dir, entries, errors):
    """images.prepare, but not again for the same files: a track is often built several times in a row."""
    try:
        files = [os.stat(os.path.join(track_dir, e["file"])) for _, e in sorted(entries.items())]
        key = track_dir, json.dumps(entries, sort_keys=True), tuple((f.st_ino, f.st_mtime_ns, f.st_size) for f in files)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return images.prepare(track_dir, entries, errors)           # it says what is wrong
    if key not in _READY:
        before = len(errors)
        got = images.prepare(track_dir, entries, errors)
        if len(errors) > before:
            return got
        _READY.clear()
        _READY[key] = got
    return _READY[key]


_READY = {}


def large_pictures(original_bytes, track_dir, out):
    """The pictures that a build of the folder uses, in full size for the HD textures of the game (hdpack), as files in
    out; how many. For a folder that can be built."""
    j, errors = read_json(track_dir), []
    slots, tiles = _prepare_images(gt.read(original_bytes), j, track_dir, errors)
    if errors:
        raise BuildError(errors)
    return hdpack.write(track_dir, j, tiles, slots, out)


def _prepare_images(t, j, track_dir, errors):
    """(slots, tiles) of the images that are used; unused entries cost no VRAM."""
    entries = j.get("images")
    if not entries:
        return {}, {}
    if isinstance(entries, dict):
        used = _image_names(j)
        entries = {n: v for n, v in entries.items() if n in used}
    prepared = _prepared(track_dir, entries, errors)
    if errors:
        return {}, {}
    return images.layout(prepared, images.free_tiles(t.container) + spare_tiles(t, j), errors)


def spare_tiles(stock, j):
    """images.spare_tiles for track.json j on the template stock: only for a new track without the background of the
    template, and never one of a texture that j names."""
    strasse = j.get("strasse")
    if not isinstance(strasse, dict) or strasse.get("hintergrund", True):
        return []
    text = json.dumps(j)
    keys = {vram.texture_key(p) for e in range(len(stock.entries)) for p in stock.geometry(e).polys()} - {None}
    return images.spare_tiles(stock, {k for k in keys if _key_name(k) in text})


def build(original_bytes, track_dir, hints=None):
    """New .GT bytes from the original on the disc and the folder; BuildError lists every problem. hints: a list that
    gets the hints about drivable floors (drive.step_hints) and about a new road (_road_hints).
    When the sections of the track will not do for a bridge, everything is built again with one of its own for it
    (part 15), as often as there are more such bridges.
    A new track that needs 8 MB only for the fine faces of its road gets coarse ones."""
    before = len(hints or ())
    fine = _whole_build(original_bytes, track_dir, hints, base.TILE)
    room = _room(original_bytes, track_dir)
    if room is None or _data(fine) <= room:
        return fine
    more = []
    try:
        coarse = _whole_build(original_bytes, track_dir, more, base.COARSE)
    except BuildError:
        return fine
    if _data(coarse) > room:
        return fine
    if hints is not None:
        hints[before:] = more + [COARSE_NOTE]
    return coarse


def _data(built):
    return max(len(d) for _, _, d in gt.read(built).container["blocks"])


def _room(original_bytes, track_dir):
    """Bytes the data block of a new track may have with 2 MB RAM; None for a circuit of the game or one unknown."""
    j = read_json(track_dir)
    try:
        return _data(original_bytes) + limits.max_data_growth(j["track"]) if "strasse" in j else None
    except KeyError:
        return None


def _whole_build(original_bytes, track_dir, hints, tile):
    crossings, walks = [], {}
    while True:
        built, crossings = _build(original_bytes, track_dir, crossings, hints, walks, tile)
        if built is not None:
            return built


def _build(original_bytes, track_dir, crossings, hints, walks, tile):
    """(new .GT bytes, crossings), or (None, crossings with at least one more) when other bridges need a section of
    their own as well. crossings: [(numbers of its faces, those that go into the section)], see drive.bridges.
    walks: what laps keeps."""
    j = read_json(track_dir)
    if j.get("format") != FORMAT:
        raise BuildError([T("track.json hat Format %r, dieses Werkzeug kann Format %d")
                          % (j.get("format"), FORMAT)])
    t = gt.read(original_bytes)
    errors = []
    _check_textures(j, errors)
    if errors:
        raise BuildError(errors)
    slots, tiles = _prepare_images(t, j, track_dir, errors)
    round_, no_way = [], []                     # about the way of the automatic line round the obstacles
    if "strasse" in j:
        errors += [NOT_EMPTY % k for k in OF_THE_TEMPLATE if j.get(k)]
    elif j.get("linie", AUTO) != AUTO:
        errors.append(T("linie kann nur \"auto\" sein (%r).") % (j["linie"],))
    if errors:
        raise BuildError(errors)
    if "strasse" in j:
        original_bytes = original(original_bytes, j, slots, tile)
        t = gt.read(original_bytes)
        manual = [k for k in ("racing_line", "start") if k in j]
        try:
            j = complete(original_bytes, j, round_)
        except line.LineError as e:             # what is wrong with the obstacles themselves says more
            j, no_way = complete(original_bytes, j, detour=False), e.messages
        if j["blocks"] and "teile" not in j["strasse"] and any(c.type == 6 for c in t.entries[0]):
            got = _items(j, j["blocks"], t.chunk(0, 6).payload)
            for e in range(len(t.entries)):
                t.chunk(e, 6).payload = got
    else:
        j = complete(original_bytes, j, round_)
    swaps = {} if "strasse" in j else _exchanged(j, t, slots, errors)
    if errors:
        raise BuildError(errors)
    stock = t.geometry(0)
    exported = _textures(stock.polys())
    # a new track has no textures of its own to paint, but its decor may use those of the template
    rects = j.get("textures", {}) if "strasse" not in j else {
        _key_name(k): {"rect": list(r)} for k, (r, _) in exported.items()}
    # problems of obstacles on own floors. early: those that no section changes; late: the section may change with
    # the next run
    floors, lost, early, late = [], {}, blocks.check(j.get("blocks"), j.get("befahrbar")), []
    through = []                        # hints about walls that stick through a floor or out from under it
    for e in range(len(t.entries)):
        geo = t.geometry(e)
        if [p.raw for p in geo.polys()] != [p.raw for p in stock.polys()]:
            errors.append(T("Eintrag %d hat andere Polygone als Eintrag 0; diese Strecke lässt sich "
                            "so noch nicht bearbeiten.") % e)
            break
        before = t.chunk(e, 0).payload
        if "strasse" not in j:
            _apply_polys(geo, j, errors)
        if errors:
            break
        t.set_geometry(e, geo)
        exchanged = {bytes(p.raw) for p in geo.polys() if vram.texture_key(p) in swaps} if swaps else ()
        try:
            new = spatial.build(gt.Geometry(t.chunk(e, 0).payload))
        except gt.FormatError as ex:
            errors.append(T("Räumlicher Index: %s. Zwei Polygonlisten liegen jetzt in derselben "
                            "Zelle (2048 Einheiten) oder eine Liste wurde zu weit verschoben.") % ex)
            break
        errors.extend(objects.check(before, new))       # walls follow their footprint polygons
        if errors:
            break
        into, count = None, None
        try:
            new = objects.update(before, new)
            if "floors" in j:
                new = objects.set_floors(new, j["floors"], errors)
            source = gt.Geometry(new)
            held = [struct.unpack_from("<H", new, s.offset + 0x9E)[0] for s in spatial.sections(new)]
            if not errors:
                new = blocks.apply(new, j.get("blocks", []), errors, images=slots)     # new walls and obstacles
            if not errors and j.get("befahrbar") not in (None, []):                    # new drivable floors
                bare, own, gone = new, None, {}
                count = len(spatial.sections(bare))
                if crossings:
                    own = drive.own_sections(bare, drive.faces(j["befahrbar"]), crossings, errors)
                    if errors:
                        break
                    t.chunk(e, 0).count += len(crossings)
                    into = drive.drawn_into(j["befahrbar"], own.sections)
                floors.append(_Floors(bare, own.payload if own else bare, [], own.sections if own else {}))
                new = drive.apply(bare, j["befahrbar"], len(t.chunk(e, 14).payload) // 16, errors,
                                  t.chunk(e, 20).payload, t.racing_line(e), floors[-1].chosen, own, gone)
                for i, m in gone.items():
                    lost.setdefault(i, m)
            if not errors and not lost:                                                # obstacles on these floors
                wrong = []
                new = blocks.apply(new, j.get("blocks", []), wrong, slots, floors[-1].chosen if floors else [], source,
                                   j.get("befahrbar"))
                late += [m for m in wrong if m not in early + late]
            # walls end below the floors above them: after all that builds walls or looks at their boxes
            if not errors and not lost and not early and not late:
                new, more = limit.apply(new, j.get("blocks"), j.get("befahrbar"), held)
                through += [m for m in more if m not in through]
            if not errors and not lost:                                                # drawn only
                new = decor.apply(new, j.get("decor", []), rects, errors, images=slots,
                                  drawn=drive.drawn(j.get("befahrbar")), cut=drive.cut, into=into, count=count,
                                  anywhere="strasse" in j)
                if exchanged and not errors:
                    new = _exchange(new, exchanged, swaps)
        except gt.FormatError as ex:
            errors.append(T("Wände/Boden: %s") % ex)
            break
        t.chunk(e, 0).payload = new
    if no_way:
        errors = errors or early + late or start.problems(original_bytes, j)[0] or no_way
    if not errors:
        relabel, changes = _apply_racing_line(t, j, original_bytes, errors, floors, walks)
    if not errors and not lost:
        _apply_start(t, j, original_bytes, errors)
    if not errors and not lost:
        _apply_textures(t, j, track_dir, errors, exported)
    if not errors and not lost:             # last: only a track that is built gets hints
        _check_floors(t, j, floors, relabel, crossings, lost, errors, None if early or late else hints)
    if not errors and not lost:
        errors += late
    if not errors and not lost and not early:
        if hints is not None:
            missed = list(dict.fromkeys(m for e, change in enumerate(changes)
                                        for m in laps.hints(t.chunk(e, 0).payload, t.racing_line(e), change)))
            hints += _road_hints(j, manual, t, missed) if "strasse" in j else []
            hints += round_ + through
            hints += [] if "strasse" in j else missed
        _apply_respawn(t, j, original_bytes, hints)
    if not errors and lost:
        crossings = _more(t, j, floors, relabel, crossings, lost, errors)
    if errors or early and not lost:        # else the next run says more
        raise BuildError(errors + early)
    if lost:
        return None, crossings
    images.install(t.container, tiles)      # same new tiles in every entry
    return gt.write(t), crossings       # the size limit is pack's job (parts 3a/3b)
