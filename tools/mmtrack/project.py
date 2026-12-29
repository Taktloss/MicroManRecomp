"""A new track that is open in the editor, as data: no files, no server, no clock, so that it could run in a browser too.

The state is what the page edits: the points of the curve (curve.py) and the settings of the road. Everything the page
shows of the road is computed here from it. All places in it are to_view: 1 = 1000 units, y and height upwards.

Beside track.json lies editor.json: the points with their handles, name and mod ID, and the hash of the "punkte" they
belong to. track.json always counts: where the two do not fit together, the points are made anew from it.
"herkunft" (curve.curve_marks) is from the first time the points were made and stays the same for ever, so that the
same points give the same cross-sections after every opening.
"""
import copy
import hashlib
import json
import math
import re

from . import (base, blocks, course, curve, drive, images, halfpipe, kulisse, menu, obstacles, road, room, schmuck, sicht, stand,
               start, trackdir, visual)
from .line import _in_ring
from .sprache import T, Text

FORMAT = 1
KINDS = "AUTO", "ALIGNED", "FREE", "VECTOR"
FARTHEST = 1000             # of a place in the state; more is no slip of the mouse
MOST_POINTS = 1000
MOST_WIDTH = 32767
LONGEST_NAME = 200          # for the track selection, before it is cleaned
MOD_ID = re.compile(r"[a-z0-9]+([._-][a-z0-9]+)*")          # it becomes the name of a folder
REBUILT = {True: T("Die Straße wurde außerhalb des Editors geändert. Ihre Punkte sind aus track.json neu entstanden."),
           False: T("editor.json ist nicht lesbar. Die Punkte der Straße sind aus track.json neu entstanden.")}
BROKEN_STATE = T("Die Angaben zur Straße sind unvollständig oder ungültig (%s).")
BROKEN_LINE = T("Fahrlinie oder Start in track.json sind kaputt. „Fahrlinie und Start automatisch“ macht sie neu.")
GONE = T("Was von Hand gesetzt war (%s), ist nicht mehr da. Rechts „automatisch“ wählen.")
ON_THE_GRID = T("%s: steht auf Startplatz %d; verschieben.")
CROWDED = T("Die Deko hat %d Flächen, höchstens %d gehen; Teile löschen oder große Bodenflächen kleiner machen.")
NO_PICTURE = T("%s: Das Bild „%s“ gibt es in dieser Strecke nicht; ein anderes wählen.")
BEHIND = T("%d Deko-Teile stehen hinter der Wand des Raums.")
OUTSIDE = T("Punkt %d: Die Straße liegt hier weit außerhalb des erlaubten Bereichs; den Punkt zurückziehen.")


class ProjectError(Exception):
    def __init__(self, messages):
        self.messages = list(messages)
        super().__init__("\n".join(self.messages))


def _view(p):
    return list(curve.to_view(p))


def _hash(punkte):
    return hashlib.sha256(json.dumps(punkte, sort_keys=True).encode()).hexdigest()


def _need(ok, what):
    if not ok:
        raise ProjectError([BROKEN_STATE % what])


def _place(p):
    """[x, y, z] as floats, never -0.0: a page gives them back like that."""
    _need(curve._numbers(p, 3) and max(map(abs, p)) <= FARTHEST, "ort %r" % (p,))
    return [float(c) + 0.0 for c in p]


def _anchor(e):
    _need(isinstance(e, dict), "stuetzen %r" % (e,))
    kinds, radius = e.get("art"), e.get("radius")
    _need(isinstance(kinds, list) and len(kinds) == 2 and all(k in KINDS for k in kinds), "art %r" % (kinds,))
    _need(curve._numbers([radius], 1) and 0 < radius <= FARTHEST, "radius %r" % (radius,))
    return _place(e.get("ort")), _place(e.get("links")), _place(e.get("rechts")), float(radius), tuple(kinds)


def _anchors(entries):
    _need(isinstance(entries, list) and 3 <= len(entries) <= MOST_POINTS, "stuetzen")
    return [_anchor(e) for e in entries]


def _surfaces(entries):
    """[{"boden", "wand": style} or None] of the points: what the road has from there on."""
    out = [e.get("belag") for e in entries]
    for b in out:
        _need(b is None or isinstance(b, dict) and set(b) <= {*road.PARTS, road.FORM} and all(
            isinstance(v, str) and v for v in b.values()) and (
            b.get(road.FORM, road.WHOLE) == road.WHOLE or halfpipe.read(b[road.FORM])), "belag")
    return [{k: v.lower() if curve._color(v) else v for k, v in b.items()} if b else None for b in out]


def _entries(anchors, surfaces=None):
    out = [{"ort": list(co), "links": list(left), "rechts": list(right), "radius": radius, "art": list(kinds)}
           for co, left, right, radius, kinds in anchors]
    for e, b in zip(out, surfaces or ()):
        if b:
            e["belag"] = dict(b)
    return out


def _game(co):
    return curve._place(co, "ort", [])


def with_new(before, surfaces, anchors):
    """The surfaces for anchors, which are those before with new ones in between."""
    rest, out = list(zip(before, surfaces)), []
    for a in anchors:
        same = rest and tuple(a[0][:2]) == tuple(rest[0][0][0][:2])
        out.append(rest.pop(0)[1] if same else None)
    return out


def _whole(v, low, high):
    return isinstance(v, int) and not isinstance(v, bool) and low <= v <= high


def _settings(s):
    _need(isinstance(s, dict), "einstellungen")
    s = {k: s.get(k) for k in ("breite", "hoehe", "links", "rechts", "hintergrund", "boden", "wand", "zielzeit", "teile",
                               "linie", "menuname", "menubild", "raum")} | {"zusaetzlich": s.get("zusaetzlich", False)}
    for key, ok in (("breite", _whole(s["breite"], 1, MOST_WIDTH)), ("hoehe", _whole(s["hoehe"], -32768, 32767)),
                    ("zielzeit", s["zielzeit"] is None or _whole(s["zielzeit"], 1, curve.LONGEST)),
                    ("teile", s["teile"] in ("auto", "aus", "eigen")), ("linie", s["linie"] in ("auto", "eigen")),
                    ("menuname", s["menuname"] is None or isinstance(s["menuname"], str)
                     and len(s["menuname"]) <= LONGEST_NAME)):
        _need(ok, key)
    for key in ("links", "rechts", "hintergrund", "zusaetzlich"):
        _need(isinstance(s[key], bool), key)
    try:
        menu.wanted({"menue": {"bild": s["menubild"]}})
    except menu.MenuError:
        _need(False, "menubild")
    for key in curve.ROAD_PARTS:
        _need(isinstance(s[key], list) and 1 <= len(s[key]) <= 2 and all(isinstance(v, str) and v for v in s[key]), key)
        s[key] = [v.lower() if curve._color(v) else v for v in s[key]]
    return s


def _pictures(entries, own):
    """"bilder" of a state: entries of "images". own: those of the file, which may be anything."""
    _need(isinstance(entries, dict) and len(entries) <= 1000, "bilder")
    for name, e in entries.items():
        if name in own and e == own[name]:
            continue
        file = e.get("file") if isinstance(e, dict) else None
        _need(images.NAME_RE.match(name) and isinstance(file, str) and images._size_ok(e.get("size"))
              and not re.search(r"^[/\\]|:|\0|(^|[/\\])\.\.([/\\]|$)", file), "bilder %r" % (name,))
    return entries


def _marks(known):
    """herkunft from a file as curve_marks gives it."""
    _need(isinstance(known, dict) and _whole(known.get("breite"), 1, MOST_WIDTH), "herkunft")
    points, marks = known.get("punkte"), known.get("stuetzen")
    _need(isinstance(points, list) and points and all(
        isinstance(p, dict) and all(_whole(p.get(k), -32768, 32767) for k in ("x", "y", "z", "breite")) for p in points),
        "herkunft")
    _need(isinstance(marks, list) and marks and all(isinstance(m, list) and len(m) == 5 and _whole(
        m[0], 0, len(points) - 1) and curve._numbers(m[4:], 1) for m in marks), "herkunft")
    return {"punkte": points, "breite": known["breite"],
            "stuetzen": [[i, *map(_place, places), float(radius)] for i, *places, radius in marks]}


def floors_near(r, pieces=None):
    """A function that gives the floors of the road that an outline may touch, counter-clockwise; pieces: only of these."""
    floors = [(ring, [f(p[k] for p in ring) for f in (min, max) for k in (0, 1)])
              for ring in stand._turned([ring for i, ring in r.carriers() if pieces is None or i in pieces])
              if blocks._area2([p[:2] for p in ring])]

    def near(outline):
        x, y = zip(*outline)
        return [ring for ring, box in floors if box[0] <= max(x) and box[2] >= min(x)
                and box[1] <= max(y) and box[3] >= min(y)]
    return near


class Things:
    """What stands on a track, of a state: obstacles, parts, images. Those who have it give road, lowest (z of what stands
    beside everything)."""
    strasse, tausch = None, {}          # each of one kind of track only
    unten = False                       # of an obstacle that does not say which of two storeys it stands on

    def _things(self, project, state):
        try:
            self.obstacles = obstacles.checked(state.get("hindernisse", project._obstacles), self.unten)
            self.parts = schmuck.checked(state.get("deko", project._parts))
        except ValueError as e:
            raise ProjectError([BROKEN_STATE % e])
        self.images = {**_pictures(state.get("bilder", project._images), project._images), **project._images}

    def _decorate(self, project, same):
        """built[i]: the schmuck.Built of a part, or why there is none; made[i]: its entry of "decor". What nobody
        changed keeps the faces of the file as long as the road is that of the file (same)."""
        old = project.j.get("decor")
        own = {e["eintrag"]["name"]: e for e in project._parts}
        there = {d["name"]: d for d in old if isinstance(d, dict) and d.get("name") in own} if own else {}
        others = [d["name"] for d in old if isinstance(d, dict) and isinstance(d.get("name"), str)
                  and d["name"] not in own] if isinstance(old, list) else []
        self.names, self.built, self.made = schmuck.names(self.parts, others), [], []
        sizes = {images.STYLE + n: (0, 0, *e["size"]) for n, e in self.images.items()
                 if isinstance(e, dict) and images._size_ok(e.get("size"))}
        if any(not s.startswith((images.STYLE, visual.COLOR)) for e in self.parts for s in e["stile"].values()):
            sizes.update(project.rects())
        kept = {}
        for e, name in zip(self.parts, self.names):
            got = None
            if self.road is not None:
                base = schmuck.foot(e, self.road)
                key = json.dumps([{k: v for k, v in e.items() if k != "eintrag"}, base,
                                  [sizes.get(s) for s in e["stile"].values()]])
                got = kept.get(key) or project._built.get(key)
                if got is None:
                    try:
                        got = schmuck.raised(e, base, sizes)
                        got = got, _faces_view(got.faces, sizes)
                    except ValueError as error:
                        got = str(error), None
                kept[key] = got
            self.built.append(got)
            if e == own.get(name) and same:
                faces = there[name]["faces"]
            elif got and got[1] is not None:
                faces = got[0].faces
            else:                                   # what cannot be built waits as it was
                faces = there[name]["faces"] if name in there else []
            self.made.append({"name": name, "faces": faces})
        project._built = kept
        self.decor = schmuck.merged(old, set(own), self.made)


class _Drawn(Things):
    """The road of a state as far as it can be computed."""

    def __init__(self, project, state):
        _need(isinstance(state, dict), "zustand")
        self.anchors = curve.settle(_anchors(state.get("stuetzen")))
        self.anchors = [(list(co), [c + 0.0 for c in left], [c + 0.0 for c in right], radius, kinds)
                        for co, left, right, radius, kinds in self.anchors]
        self.settings = _settings(state.get("einstellungen"))
        self.surfaces = _surfaces(state["stuetzen"])
        self.strasse = project._strasse(self.anchors, self.settings, self.surfaces)
        self.road, self.problems = road.survey(self.strasse)
        self.places = self.strasse["punkte"]
        self._assign(project)
        self.lowest = max(p["z"] for p in self.places)
        self._things(project, state)
        self.near = None if self.road is None else floors_near(self.road)
        self._over = self.road and floors_near(self.road, {i for c in self.road.crossings for i in c.upper})
        self._two = {}
        self.blocks, self.numbers = obstacles.merged(project.j.get("blocks"), [
            self._block(e, project) for e in self.obstacles])
        self._decorate(project, self.places == project.j["strasse"]["punkte"])

    def look(self):
        return sicht.Look(self.road)

    def two(self, outline):
        """Whether both storeys of the road carry the outline."""
        key = tuple(map(tuple, outline))
        if key not in self._two:
            self._two[key] = bool(self._over(outline)) and len(stand.storeys(outline, self.near(outline))) > 1
        return self._two[key]

    def _block(self, e, project):
        """Its entry of "blocks". The storey is only written where there are two to choose from; what nobody changed
        stays."""
        b = obstacles.block(e)
        if "ebene" not in b or self.near is None or b == e["eintrag"] and self.places == project.j["strasse"]["punkte"]:
            return b
        got = blocks._read(b, "", [])
        if got and not self.two(got[0]):
            del b["ebene"]
        return b

    def _assign(self, project):
        """begins[i]: the anchor before cross-section i; nearest[i]: the one nearest to it along the road."""
        if self.places == project.j["strasse"]["punkte"]:       # those of the file, which need not be the curve's
            pieces = curve.sample_pieces([a[:4] for a in self.anchors], True)
        else:
            pieces = curve.sample_pieces([a[:4] for a in self.anchors], True, project._known)
        spots, n = [(co, k) for k, piece in enumerate(pieces) for co, _ in piece], len(self.anchors)
        along = [0.0]
        for (a, _), (b, _) in zip(spots, spots[1:] + spots[:1]):
            along.append(along[-1] + math.dist(a, b))
        first = {}
        for i, (_, k) in enumerate(spots):
            first.setdefault(k, along[i])
        first[n] = along[-1]
        self.begins, self.nearest, at, last = [], [], 0, None
        for p in self.places:                   # they follow each other like the spots, some of which were left out
            co = curve.to_view((p["x"], p["y"], p["z"]))
            reach = along[at] + 1 + 3 * math.dist(co, last or co)       # beyond may be the other way at a crossing
            best, last = at, co
            for i in range(at, len(spots)):
                if along[i] > reach:
                    break
                far = math.dist(spots[i][0], co)
                if far < math.dist(spots[best][0], co):
                    best = i
                if far < 0.002:
                    break
            at, k = best, spots[best][1]
            self.begins.append(k)
            self.nearest.append(k if along[best] - first[k] <= first[k + 1] - along[best] else (k + 1) % n)

    def problem(self, p):
        """A road.Problem as a message: its cross-sections become the anchors nearest to them."""
        near, places = [self.nearest[i] for i in p.places], self.places
        text = p.text.swapped({road.NAME % (i + 1, places[i]["x"], places[i]["y"]): T("Punkt %d") % (k + 1)
                               for i, k in zip(p.places, near)})
        if "{" in text and near:
            text = OUTSIDE % (near[0] + 1)
        text = road.at_one(text)
        return {"text": text, "orte": [_view((q["x"], q["y"]) + (0,))[:2] for q in (self.places[i] for i in p.places)],
                "stuetzen": list(dict.fromkeys(near))}


def _faces_view(faces, sizes):
    """The faces of a part for the page; "uv" from 0 to 1, None for a picture that lies once over the whole face."""
    out = []
    for f in faces:
        uv = f.get("uv")
        if uv is not None:
            u0, v0, w, h = sizes[f["style"]]
            uv = [[(u - u0) / max(1, w - 1), (v - v0) / max(1, h - 1)] for u, v in uv]
        out.append({"v": [_view(p) for p in f["v"]], "stil": f["style"], "uv": uv})
    return out


def opened(j, side, stock=None):
    """The Project of track.json j, for a circuit of the game umbau.Umbau. stock: (its name) -> the .GT, None without the
    disc."""
    if isinstance(j, dict) and "strasse" not in j:
        from . import umbau                             # here: it needs this module
        return umbau.Umbau(j, side, stock)
    return Project(j, side)


class Project:
    def __init__(self, j, side):
        """j: track.json, side: editor.json or None; ProjectError for a track that cannot be edited here."""
        if not isinstance(j, dict):
            raise ProjectError([T("track.json muss ein Objekt sein.")])
        if j.get("track") not in base.TEMPLATES:
            raise ProjectError([T("Vorlage %s gibt es nicht; als Vorlage gehen %s.") % (
                j.get("track"), ", ".join(base.TEMPLATES))])
        self.j, self.notes, self._drawn, self._lying = j, [], None, {}
        strasse = j["strasse"]
        points, _, problems = road._parse(strasse)
        if isinstance(strasse, dict) and isinstance(strasse.get("punkte"), list):       # places beyond the map are
            problems = [p for p in problems if not (p.places and self._whole_point(p.places[0]))]       # still places
        if problems:
            raise ProjectError([p.text for p in problems])
        if not points:
            raise ProjectError([T("strasse: punkte ist leer.")])
        side_there, side = side is not None, side if isinstance(side, dict) else {}
        self._stands(j, side)
        width = None
        if side_there:
            try:
                _need(side.get("format") == FORMAT, "format")
                fits = side.get("punkte_sha256") == _hash(strasse["punkte"])
                anchors, known, width = _anchors(side.get("stuetzen")), _marks(side.get("herkunft")), side.get("breite")
                _need(_whole(width, 1, MOST_WIDTH), "breite")
                if not fits:
                    width = None
                    self.notes.append(REBUILT[True])
            except ProjectError:
                width = None
                self.notes.append(REBUILT[False])
        if width is None:
            if len(points) < 3:
                raise ProjectError([T("Die Straße hat %d Punkte, das ist zu wenig zum Bearbeiten.") % len(points)])
            fit = curve.fit_curve(strasse)
            anchors = _anchors(_entries([(*p, kinds) for _, p, kinds in fit]))
            known = curve.curve_marks(strasse, [i for i, _, _ in fit], [a[:4] for a in anchors])
        self._anchors, self._known, self._surfaces = anchors, known, [None] * len(anchors)
        wrong = road.belag(strasse)
        if wrong:
            raise ProjectError(wrong)
        for e in strasse.get("belag", []):
            k = min(range(len(anchors)), key=lambda i: math.dist(_game(anchors[i][0]), e["ab"]))
            self._surfaces[k] = {**(self._surfaces[k] or {}), **{part: e[part] for part in (*road.PARTS, road.FORM) if part in e}}
        self._surfaces = _surfaces([{"belag": b} for b in self._surfaces])
        try:
            props = curve.road_props(strasse, pair=True)
        except curve.CurveError as e:
            raise ProjectError(e.messages)
        self._material = props.pop("material")
        if width is not None:
            props["breite"] = width
        items = strasse.get("teile")
        props["teile"] = "auto" if items is None else "eigen" if items else "aus"
        props["linie"] = "eigen" if "racing_line" in j or "start" in j else "auto"
        try:
            props["menuname"], props["menubild"] = menu.wanted(j)
        except menu.MenuError as e:
            raise ProjectError(e.messages)
        props["zusaetzlich"], props["raum"] = menu.beside(j), strasse.get("raum")
        self._props = props
        self.by_hand = {"linie": {k: copy.deepcopy(j[k]) for k in ("racing_line", "start") if k in j},
                        "teile": copy.deepcopy(items or [])}

    def _stands(self, j, side):
        """What both kinds of track have. side: editor.json or {}."""
        self.name, self.mod_id = (v if isinstance(v, str) and v else None for v in (side.get("name"), side.get("mod_id")))
        if self.mod_id and not MOD_ID.fullmatch(self.mod_id):
            self.mod_id = None
        self._obstacles = obstacles.from_file(j.get("blocks"), side.get("hindernisse"))
        self._images = j["images"] if isinstance(j.get("images"), dict) else {}
        self._parts, self._built = schmuck.from_file(j.get("decor"), side.get("deko")), {}
        self.rects = dict           # () -> {style: (u0, v0, width, height)} of the textures of the template, if known

    def remember(self, by_hand):
        """by_hand of this track as it was open before: for a state from before the saving that dropped it."""
        self.by_hand, self._drawn = {k: v or by_hand.get(k) or v for k, v in self.by_hand.items()}, None

    def _whole_point(self, i):
        p = self.j["strasse"]["punkte"][i]
        return isinstance(p, dict) and all(isinstance(p.get(k), int) and not isinstance(p[k], bool)
                                           for k in ("x", "y", "z", "breite"))

    art = "neu"

    def state(self):
        return copy.deepcopy({"stuetzen": _entries(self._anchors, self._surfaces), "einstellungen": self._props,
                              "hindernisse": self._obstacles, "deko": self._parts, "bilder": self._images})

    def changed(self, state):
        d = self._draw(state)
        return d.anchors != self._anchors or d.surfaces != self._surfaces or d.settings != self._props or d.blocks != self.j.get("blocks") \
            or d.decor != self.j.get("decor")

    def _strasse(self, anchors, settings, surfaces):
        old = self.j["strasse"]
        for key, what in ("linie", T("Fahrlinie oder Start")), ("teile", T("Sammelteile")):
            if settings[key] == "eigen" and not self.by_hand[key]:
                raise ProjectError([GONE % what])
        line = curve.sample_line([a[:4] for a in anchors], True, self._known)
        out = curve.road_from_curve([("Straße", True, line)], dict(settings, material=self._material), [], old, pair=True,
                                    keep=[_game(a[0]) for a, b in zip(anchors, surfaces) if b])
        same = anchors == self._anchors and settings["breite"] == self._props["breite"]
        if same and (surfaces == self._surfaces or not any(surfaces)):
            out["punkte"] = old["punkte"]
        if not same or surfaces != self._surfaces:
            out["belag"] = [{"ab": _game(a[0]), **b} for a, b in zip(anchors, surfaces) if b]
            if not out["belag"]:
                del out["belag"]
        out.pop("raum", None)
        if settings["raum"] is not None:
            out.update(raum=copy.deepcopy(settings["raum"]), hintergrund=False)
        if settings["teile"] == "aus":
            out["teile"] = []
        elif settings["teile"] == "eigen":
            out["teile"] = self.by_hand["teile"]
        return out

    def _draw(self, state):
        """The state drawn; the last one is kept, for a page asks several things about the same."""
        try:
            key = json.dumps(state, sort_keys=True, allow_nan=False)
        except (TypeError, ValueError):
            raise ProjectError([BROKEN_STATE % "zustand"])
        if self._drawn is None or self._drawn[0] != key:
            self._drawn = key, _Drawn(self, state)
        return self._drawn[1]

    def _start(self, d):
        """Where the race begins: {"ort", "richtung"}, or None."""
        own = self.by_hand["linie"].get("start") if d.settings["linie"] == "eigen" else None
        if own is not None:
            if not (isinstance(own, dict) and curve._numbers([own.get(k) for k in ("x", "y", "z", "angle")], 4)):
                return None
            turn = math.radians(own["angle"])
            return {"ort": _view((own["x"], own["y"], own["z"])), "richtung": [math.cos(turn), -math.sin(turn) + 0.0]}
        if d.road is None:
            return None
        u, v = d.road.way(0)
        size = math.hypot(u, v) or 1.0
        return {"ort": _view(d.road.at(0)), "richtung": [u / size, -v / size + 0.0]}

    def shape(self, state):
        """What the page draws while the user drags: the road, its walls and what is wrong with it."""
        d = self._draw(state)
        r = d.road
        bodies, faults = self._standing(d)
        parts, more = self._decorated(d)
        faults += more + [{"text": m, "orte": [], "stuetzen": []} for m in self._room_faults(d)]
        walls = [] if r is None else r.seen_walls()
        looks, flat = road.styles(d.strasse), base.TEMPLATES[self.j["track"]].flies
        if flat and r is not None:                      # the lines on the ground: walls without height
            walls = sorted(walls + [(i, side, [p[:2] for p in ring], 0, 0) for i, side, ring in r.lines()], key=lambda w: w[:2])
            looks.update(links=True, rechts=True)
        return {"stuetzen": _entries(d.anchors, d.surfaces), "stile": looks, "gueltig": r is not None and not d.problems and not faults,
                "laenge": None if r is None else int(r.length),
                "mitte": [_view((p["x"], p["y"], p["z"])) for p in d.places], "breiten": [p["breite"] for p in d.places],
                # as far as it is drawn: up to the walls, which stand a little behind the edges
                "links": [] if r is None else [_view(p) for p in r.seen_left],
                "rechts": [] if r is None else [_view(p) for p in r.seen_right], "stuetze": list(d.begins),
                "waende": [[_view((*p, 0))[:2] for p in ring] for _, _, ring, _, _ in walls],
                # as they are drawn: along the road. low and high are those of the bodies one runs into
                "hoehen": [[-r.points[k % len(r.points)][2] / 1000 for k in (i, i + 1)] for i, _, _, _, _ in walls],
                "wandhoehen": [[r.seen_heights()[side][k % len(r.points)] / 1000 if side in r.sides else 0 for k in (i, i + 1)]
                               for i, side, _, _, _ in walls],
                "teilung": [] if r is None else self._cuts(r),
                "quer": self._across(r), "halfpipe": not flat,     # bees do not touch the road
                "start": self._start(d), "hindernisse": bodies, "deko": parts, "kreuzungen": [] if r is None else [
                    {"nummer": k, "ort": _view((*c.place, 0))[:2], "oben": c.upper, "unten": c.lower, "luft": c.room,
                     "fehlt": max(0, road.ROOM - c.room)} for k, c in enumerate(r.crossings, 1)],
                "fehler": [dict(d.problem(p), **self._crossing(r, p)) for p in d.problems] + faults}

    @staticmethod
    def _crossing(r, p):
        """{"kreuzung": its number} for the message that a crossing has too little room."""
        for k, c in enumerate(r.crossings if r is not None and len(p.places) == 2 else [], 1):
            if c.room < road.ROOM and any({*p.places} == {*pair} for pair in c.pairs):
                return {"kreuzung": k}
        return {}

    def _standing(self, d):
        """([{"nummer", "ring", "sperre", "unten", "oben", "darunter", "ebenen", "hoechstens", "fehler"}] of the
        obstacles, messages about them). unten, oben: heights; darunter: it stands on the lower of two storeys; ebenen:
        1 or 2 to choose from; hoechstens: how high it may be there, None for as high as anywhere."""
        out, faults, begin = [], [], self._start(d)
        grid = [] if begin is None else start.slots({
            "x": 1000 * begin["ort"][0], "y": -1000 * begin["ort"][1],
            "angle": math.degrees(math.atan2(-begin["richtung"][1], begin["richtung"][0]))})
        lying, lowest = {}, max(p["z"] for p in d.places)
        for i, (e, number) in enumerate(zip(d.obstacles, d.numbers)):
            b, name, said = d.blocks[number - 1], T("Hindernis %d") % number, []
            got = blocks._read(b, name, said)
            seen = got[0] if got else [tuple(p) for p in b["polygon"]]
            body, spot = blocks.grown(seen, blocks.HOLD) if got else seen, None
            if got and d.road is not None:
                near, below = d.near(body), blocks.below(b)
                key = json.dumps([seen, near, below])
                spot = lying[key] = self._lying[key] if key in self._lying else stand.lie(body, seen, near, below)
                if spot is None:
                    said.append(T("%s: %s") % (name, stand.BESIDE % stand.THE_ROAD))
                elif begin is not None and abs(spot[0] + 1000 * begin["ort"][2]) <= start.HEIGHT:
                    said += [ON_THE_GRID % (name, n) for n, p in enumerate(grid, 1)
                             if p in body or _in_ring(body, p)][:1]
                if spot and spot[2] is not None and got[1] > spot[2]:
                    said.append(stand.ROOF % (number, max(spot[2], 0)))
            low, high = spot and spot[:2] or got and self._ground(d, b) or (lowest, lowest)
            two = bool(got) and d.road is not None and d.two(seen)
            out.append({"nummer": number, "ring": [_view((*p, 0))[:2] for p in seen],
                        "sperre": [_view((*p, 0))[:2] for p in body],
                        "unten": -low / 1000, "oben": (e["hoehe"] - high) / 1000, "darunter": e["unten"],
                        "ebenen": 2 if two else 1, "hoechstens": None if not spot or spot[2] is None else max(spot[2], 0),
                        "fehler": bool(said)})
            faults += [{"text": m, "orte": [e["mitte"]], "stuetzen": [], "hindernisse": [i]} for m in said]
        self._lying = lying                             # of this road only; the next one keeps what did not change
        return out, faults

    def _decorated(self, d):
        """([{"umriss", "ort", "drehung", "flaechen", "titel", "fehler"}] of the parts, messages about them)."""
        out, faults, lowest = [], [], d.lowest
        for i, (e, name, got) in enumerate(zip(d.parts, d.names, d.built)):
            title, said = schmuck.title(e["art"], name), []
            if got and got[1] is not None:
                b, faces = got
                out.append({"umriss": [_view((*p, 0))[:2] for p in b.outline], "ort": _view(b.place), "drehung": b.angle,
                            "flaechen": faces})
            else:
                said += [Text(got[0].key, (title, *got[0].args[1:]))] if got else []
                x, y = e["mitte"]
                out.append({"umriss": [[x + a, y + b] for a, b in ((-.2, -.2), (.2, -.2), (.2, .2), (-.2, .2))],
                            "ort": [x, y, -lowest / 1000], "drehung": e["drehung"], "flaechen": []})
            said += [NO_PICTURE % (title, s[len(images.STYLE):]) for s in dict.fromkeys(e["stile"].values())
                     if s.startswith(images.STYLE) and s[len(images.STYLE):] not in d.images]
            out[-1].update(titel=title, fehler=bool(said))
            faults += [{"text": m, "orte": [out[-1]["ort"][:2]], "stuetzen": [], "deko": [i]} for m in said]
        faces = sum(len(m["faces"]) for m in d.made)
        if faces > schmuck.MOST_FACES:
            faults.append({"text": CROWDED % (faces, schmuck.MOST_FACES), "orte": [], "stuetzen": [], "deko": []})
        return out, faults

    @staticmethod
    def _sizes(d):
        """The pictures as room.check wants them."""
        return {n: (*e["size"], e.get("bloecke") is True) for n, e in d.images.items() if isinstance(e, dict) and images._size_ok(e.get("size"))}

    def _room_faults(self, d):
        raum = d.strasse.get("raum")
        return [] if raum is None else room.check(raum, d.road and d.road.points, self._sizes(d))

    def surroundings(self, state, template):
        """What is drawn round the track, like kulisse.pieces: its room or the ground of the template (gt.Track or None)."""
        d = self._draw(state)
        if d.road is None:
            return []
        if "raum" in d.strasse:
            return [] if self._room_faults(d) else kulisse.room_pieces(d.road.points, d.strasse["raum"], self._sizes(d))
        return kulisse.ground_pieces(template, d.road.points) if template and d.strasse.get("hintergrund", True) else []

    def pictures(self, state):
        """{name: entry} of the own pictures that the state shows."""
        d = self._draw(state)
        return {n: d.images[n] for n in sorted(self._used(d)) if n in d.images}

    @staticmethod
    def _used(d):
        return trackdir._image_names({"strasse": d.strasse, "blocks": d.blocks, "decor": d.made, "tausch": d.tausch})

    def side_parts(self):
        """"deko" of editor.json as it was opened."""
        return [{**e, **e["eintrag"]} for e in self._parts]

    def room(self, state, stock):
        """({"belegt", "frei"} in tiles, messages) with the pictures of the state and what else the track shows."""
        j = self.result(state)[0]
        entries = j.get("images") if isinstance(j.get("images"), dict) else {}
        taken, free, errors = images.room(stock.container, entries, trackdir._image_names(j),
                                          trackdir.spare_tiles(stock, j))
        return {"belegt": taken, "frei": free}, [{"text": m, "orte": [], "stuetzen": [], "bilder": True} for m in errors]

    @staticmethod
    def _across(r):
        """{piece: [[place, ...] at its first point, at its last]} across the road from left to right, where it is a half pipe."""
        if r is None or not r.banks:
            return {}
        n = len(r.points)
        lines = [r.seen_left, *r.banks.lines[1:-1], r.seen_right]
        lines[0], lines[-1] = ([(*p[:2], q[2]) for p, q in zip(rim, line)] for rim, line in (
            (r.seen_left, r.banks.lines[1]), (r.seen_right, r.banks.lines[-2])))
        return {str(i): [[_view(line[k % n]) for line in lines] for k in (i, i + 1)] for i in sorted(r.banks.pieces)}

    @staticmethod
    def _cuts(r):
        """For every piece of the road how its floor is cut: 0 whole, 1 from left[i] to right[i + 1], 2 the other way."""
        out, n = [0] * len(r.points), len(r.points)
        seen = set()
        for i, ring in r.floors():
            if len(ring) == 3 and i not in seen:
                out[i] = 1 if ring[2] == r.right[(i + 1) % n] else 2
            seen.add(i)
        return out

    def follow(self, state, items):
        """What takes longer or needs the disc, for when the user lets go: racing line, items and warnings about them.
        items: the payload of chunk 6 of the template, None without the disc. umweg: the line goes round obstacles; it is
        not here yet."""
        d = self._draw(state)
        out = {"linie": [], "teile": [], "start": self._start(d), "hinweise": [], "koerper": self._bodies(d),
               "umweg": d.settings["linie"] == "auto" and bool(d.obstacles)}
        if d.road is None or d.problems:
            return out
        j, manual = self.result(state)[0], []
        try:
            if d.settings["linie"] == "eigen":
                manual = [k for k in ("racing_line", "start") if k in j]
            if "racing_line" in manual:
                out["linie"] = [_view((e["x"], e["y"], e["z"])) for e in j["racing_line"]]
            elif not out["umweg"]:                      # else it takes a while: trackdir.detour
                out["linie"] = [_view((n.x, n.y, n.z)) for n in course.line(d.road)]
            teile = j["strasse"]["teile"] if "teile" in j["strasse"] else course.default_items(
                d.road, items or b"", blocks.rings(blocks.bodies(d.blocks), d.road))
            out["teile"] = [_view((e["x"], e["y"], e["z"])) for e in teile]
            out["hinweise"] = [d.problem(p) for p in d.road.remarks()] + [
                self.message(m, state) for m in trackdir.off_road(d.road, j, manual)] + self._looks(d) + self._behind(d) + self._in_road(d)
        except road.RoadError as e:
            out["hinweise"] = [self.message(m, state) for m in e.messages]
        except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError):        # of a file made by hand
            out.update(linie=[], hinweise=[{"text": BROKEN_LINE, "orte": [], "stuetzen": []}])
        return out

    @staticmethod
    def _looks(d):
        """Hints about parts that hide the figures, stand in their way or are never seen."""
        look = d.look() if d.parts else None
        return [{"text": m, "orte": [e["mitte"]], "stuetzen": [], "deko": [i]}
                for i, (e, name, made) in enumerate(zip(d.parts, d.names, d.made))
                for m in look.hints(schmuck.title(e["art"], name), e["art"], made["faces"])]

    def _behind(self, d):
        """The hint about parts that the walls of the room hide."""
        if "raum" not in d.strasse or self._room_faults(d):
            return []
        x0, y0, x1, y1 = (v / 1000 for v in room.bounds(d.road.points, d.strasse["raum"]))
        out = [i for i, e in enumerate(d.parts) if not (x0 <= e["mitte"][0] <= x1 and y0 <= -e["mitte"][1] <= y1)]
        return [{"text": BEHIND % len(out), "orte": [d.parts[i]["mitte"] for i in out], "stuetzen": [], "deko": out}] if out else []

    def _in_road(self, d):
        """Hints about furniture that stands where the road is."""
        if "raum" not in d.strasse or self._room_faults(d):
            return []
        points, raum = d.road.points, d.strasse["raum"]
        spots = room.places(points, raum)
        return [{"text": m, "orte": [_view(((x0 + x1) / 2, (y0 + y1) / 2, 0))], "stuetzen": [], "moebel": [i]}
                for i, m in room.in_road(points, raum) for x0, y0, x1, y1, *_ in [spots[i]]]

    def memory(self, state):
        """"8mb" or "voll" where the package needs more memory than the game has; None: not known to."""
        return None

    def road(self, state):
        """The road of the state, None while something is wrong with it."""
        d = self._draw(state)
        return None if d.problems else d.road

    def foreign(self):
        """Outlines [[x, y]] of what was built in Blender, so that nobody pulls the road away from under it."""
        out = []

        def add(ring):
            if self._ring(ring, 2):
                out.append([_view((*p[:2], 0))[:2] for p in ring])
        for b in self._others():
            add(b.get("polygon"))
        for part in self._built_elsewhere():
            for face in self._list(part, "faces"):
                add(face.get("v"))
        return out

    def _built_elsewhere(self):
        """The decor that is not in the state, and the own floors."""
        own = {e["eintrag"]["name"] for e in self._parts}
        return [d for d in self._list(self.j, "decor") if not (isinstance(d.get("name"), str) and d["name"] in own)] + \
            self._list(self.j, "befahrbar")

    def _others(self):
        """The obstacles that are not in the state: on bridges, and broken ones."""
        return [b for b in self._list(self.j, "blocks") if not obstacles.own(b)]

    def _bodies(self, d):
        """What was built in Blender with its heights: {"ring", "unten", "oben"} of obstacles, {"flaeche"} of the rest."""
        out, lowest = [], d.lowest
        for b in self._others():
            ring, high = b.get("polygon"), b.get("height")
            if not self._ring(ring, 2):
                continue
            low, top = self._ground(d, b) or (lowest, lowest)
            high = high if _whole(high, 1, 32767) else blocks.DEFAULT_HEIGHT
            out.append({"ring": [_view((*p[:2], 0))[:2] for p in ring], "unten": -low / 1000, "oben": (high - top) / 1000})
        for part in self._built_elsewhere():
            out += [{"flaeche": [_view(p[:3]) for p in f["v"]]} for f in self._list(part, "faces")
                    if self._ring(f.get("v"), 3)]
        return out

    def _ground(self, d, b):
        """(lowest, highest) z of the ground below an obstacle, as the build takes it (blocks.apply), None beside all."""
        road = d.road
        if blocks._read(b, "", []) is not None:
            if b.get("boden") is not None:
                on, _ = stand.on_floor(b, self.j.get("befahrbar"))
                if on is not None:
                    return on.low, on.high
                own = [e for e in self._list(self.j, "befahrbar") if e.get("name") == b["boden"]]
                got = stand.under(b, [f.ring for f in drive.faces(own)])        # reaches over its edge
                if got:
                    return tuple(map(float, got))
            x, y = ([p[k] for p in b["polygon"]] for k in (0, 1))
            near = [] if road is None else [
                r for _, r in road.carriers() if min(p[0] for p in r) <= max(x) and max(p[0] for p in r) >= min(x)
                and min(p[1] for p in r) <= max(y) and max(p[1] for p in r) >= min(y) and blocks._area2([p[:2] for p in r])]
            got = stand.under(b, near) if near else None
            return got and tuple(map(float, got))
        found = [z for p in b["polygon"] for z in [road and road.height(*p[:2])] if z is not None]
        return (max(found), min(found)) if found else None

    @staticmethod
    def _ring(ring, n):
        return isinstance(ring, list) and len(ring) > 2 and all(isinstance(p, list) and curve._numbers(p[:n], n) for p in ring)

    @staticmethod
    def _list(e, key):
        return [v for v in e.get(key) or [] if isinstance(v, dict)] if isinstance(e.get(key), list) else []

    def result(self, state):
        """(track.json, editor.json) of the state. Also a road with faults can be saved."""
        d = self._draw(state)
        j = dict(copy.deepcopy(self.j), strasse=copy.deepcopy(d.strasse))
        for key in ("racing_line", "start"):
            j.pop(key, None)
        if d.blocks is not None:
            j["blocks"] = copy.deepcopy(d.blocks)
        if d.decor is not None:
            j["decor"] = copy.deepcopy(d.decor)
        new = {n: copy.deepcopy(e) for n, e in self.pictures(state).items() if n not in self._images}
        if new:
            j["images"] = {**copy.deepcopy(self._images), **new}
        if d.settings["linie"] == "eigen":
            j.update(copy.deepcopy(self.by_hand["linie"]))
        self._shown(j, d.settings)
        side = {"format": FORMAT, "name": self.name, "mod_id": self.mod_id, "breite": d.settings["breite"],
                "stuetzen": _entries(d.anchors, d.surfaces), "herkunft": copy.deepcopy(self._known),
                "punkte_sha256": _hash(j["strasse"]["punkte"])}
        if d.obstacles:
            side["hindernisse"] = obstacles.for_side(d.obstacles)
        if d.parts:
            side["deko"] = schmuck.for_side(d.parts, d.made)
        return j, side

    def _shown(self, j, settings):
        """Name, picture and place for the track selection, into track.json j."""
        def of(s):
            return {"name": s["menuname"], "bild": s["menubild"], "zusaetzlich": s["zusaetzlich"] or None}
        shown = of(settings)
        if shown != of(self._props):
            kept = {k: v for k, v in j.pop("menue", {}).items() if k not in shown}
            kept.update((k, v) for k, v in shown.items() if v is not None)
            if kept:
                j["menue"] = kept

    def message(self, text, state):
        """A line that the build prints: its places are the "(x, y)" in it, named by the anchors nearest to them."""
        d, near = self._draw(state), []
        parts = list(dict.fromkeys(d.names.index(n) for n in re.findall(r"\bDeko (\w+)", text) if n in d.names))
        if isinstance(text, Text):
            text = text.swapped({"Deko " + d.names[i]: schmuck.title(d.parts[i]["art"], d.names[i]) for i in parts})
        else:                                           # what some other program said
            for i in parts:
                text = re.sub(r"\bDeko %s\b" % d.names[i], schmuck.title(d.parts[i]["art"], d.names[i]), text)
        places = [(int(x), int(y)) for x, y in re.findall(r"\((-?\d+), (-?\d+)\)", text)]
        for x, y in places if d.places else ():
            i = min(range(len(d.places)), key=lambda i: math.hypot(d.places[i]["x"] - x, d.places[i]["y"] - y))
            near.append(d.nearest[i])
        out = {"text": text, "orte": [_view((*p, 0))[:2] for p in places], "stuetzen": list(dict.fromkeys(near))}
        named = [int(n) for n in re.findall(r"\bHindernis (\d+)", text)]
        named = [d.numbers.index(n) for n in dict.fromkeys(named) if n in d.numbers]
        if named:
            out["hindernisse"] = named
            out["orte"] = out["orte"] or [d.obstacles[i]["mitte"] for i in named]
        if parts:
            out["deko"] = parts
            out["orte"] = out["orte"] or [d.parts[i]["mitte"] for i in parts]
        return out
