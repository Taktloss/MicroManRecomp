"""A circuit of the game that is open in the editor, as data, like project.Project: the same methods, but no road that
could be drawn. What stands on it is edited, and which of its textures show an own picture ("tausch").

The state: {"art": "umbau", "stuetzen": [], "hindernisse", "deko", "bilder", "tausch": {texture: "bild:…"},
"einstellungen": {"linie": "auto", "aus" or "eigen", "menuname", "menubild"}}.
An obstacle that is put or moved here gets "bodenhoehe" (stand.py): that of the floor nearest to the racing line, or with
"unten" True or False that of the lower or upper one of two. Those nobody moved stay as they are.
"linie": "auto" is written with the first obstacle only: without one the line is that of the game anyway."""
import copy
import json
import math
import re
import struct

from . import (bahn, base, blocks, curve, gt, images, insert, limits, line, menu, objects, obstacles, schmuck, sicht, spatial, stand,
               start, trackdir, visual)
from .ground import Ground
from .project import (BROKEN_STATE, FORMAT, GONE, NO_PICTURE, ON_THE_GRID, LONGEST_NAME, Project,
                      ProjectError, Things, _need, _view)
from .sprache import T

LINES = "auto", "aus", "eigen"
APART = 200                 # floors that lie closer above each other are one to choose
PASSES = 1000               # so far beside a floor the line makes it a road
OBSTACLE, FACE = 1000, 105  # bytes that the build needs for one, measured on six circuits (up to 3000 for an obstacle)
LOW = 500                   # so far below the line an old obstacle does not stand on the road
NO_DISC = T("Die Strecke lässt sich nicht von der Disc lesen. Höhen sind nur geschätzt, gebaut werden kann so nicht. "
            "Unter „Ordner“ die Disc prüfen.")
DEEP = T("Hindernis %d steht tief unter der Straße. Einmal verschieben, dann steht es darauf.")


class _Drawn(Things):
    unten = None                        # on the floor at the line

    def __init__(self, project, state):
        _need(isinstance(state, dict), "zustand")
        s = state.get("einstellungen")
        _need(isinstance(s, dict) and s.get("linie") in LINES, "linie")
        if s["linie"] == "eigen" and project._props["linie"] != "eigen":
            raise ProjectError([GONE % T("Fahrlinie")])
        name = s.get("menuname")
        _need(name is None or isinstance(name, str) and len(name) <= LONGEST_NAME, "menuname")
        try:
            menu.wanted({"menue": {"bild": s.get("menubild")}})
        except menu.MenuError:
            _need(False, "menubild")
        beside = s.get("zusaetzlich", False)
        _need(isinstance(beside, bool), "zusaetzlich")
        self.settings = {"linie": s["linie"], "menuname": name, "menubild": s.get("menubild"), "zusaetzlich": beside}
        self.tausch = state.get("tausch", project._exchange)
        _need(isinstance(self.tausch, dict) and len(self.tausch) <= 1000 and all(
            isinstance(v, str) and v.startswith(images.STYLE) for v in self.tausch.values()), "tausch")
        self.road, self.places, self.lowest, self._look = project.way, [], project.lowest, project.look
        self._things(project, state)
        self.blocks, self.numbers = obstacles.merged(project.j.get("blocks"), [
            project.block(e) for e in self.obstacles])
        self._decorate(project, True)

    def look(self):
        return self._look()


class Umbau(Project):
    art = "umbau"

    def __init__(self, j, side, stock=None):
        """stock: (name of the track) -> its .GT, None where the disc cannot be read."""
        if not isinstance(j, dict):
            raise ProjectError([T("track.json muss ein Objekt sein.")])
        if not isinstance(j.get("track"), str) or not re.fullmatch("[A-Z0-9_]+", j["track"]):
            raise ProjectError([T("track.json nennt keine Strecke des Spiels (%r).") % (j.get("track"),)])
        self.j, self.notes, self._drawn, self._spots, self._chosen = j, [], None, {}, {}
        data = stock and stock(j["track"])
        self.track = track = gt.read(data) if data else None
        if track is None:
            self.notes.append(NO_DISC)
        self.payload = trackdir.ground_payload(track, j) if track else None
        self.ground = Ground(self.payload) if track else None
        orig = track.racing_line(0) if track else []
        nodes = bahn.nodes_of(j.get("racing_line"), orig)
        if not track:
            entries = j.get("racing_line")
            places = [e for e in entries if isinstance(e, dict) and curve._numbers([e.get(k) for k in "xyz"], 3)] \
                if isinstance(entries, list) else []
            nodes = [gt.RacingNode(e["x"], e["y"], e["z"], 1, (i + 1) % len(places), -1, 0, 4096, 4096)
                     for i, e in enumerate(places)]
        self.nodes = nodes
        self.way = bahn.Bahn(self.payload, nodes, self.ground or _Nothing()) if nodes else None
        self.lowest = max((p[2] for p in self.way.points), default=0) if self.way else 0
        self._sight = self._styles = None
        side = side if isinstance(side, dict) else {}
        self._stands(j, side)
        self._exchange = j["tausch"] if isinstance(j.get("tausch"), dict) else {}
        self._textures = None
        for e in self._obstacles:
            e["unten"] = self._side(e["eintrag"])
        by_hand = track is not None and nodes is not orig
        linie = "auto" if j.get("linie") == trackdir.AUTO else "eigen" if by_hand else "aus" if j.get("blocks") else "auto"
        try:
            name, picture = menu.wanted(j)
        except menu.MenuError as e:
            raise ProjectError(e.messages)
        self._props = {"linie": linie, "menuname": name, "menubild": picture, "zusaetzlich": menu.beside(j)}
        self.by_hand = {"linie": {}, "teile": []}

    # ---- the floor that an obstacle stands on

    def _floors(self, ring):
        """[z of the middle] of the floors that carry the outline, the upper one first, each APART from the next."""
        if self.ground is None:
            return []
        lo, hi = ([f(p[k] for p in ring) for k in (0, 1)] for f in (min, max))
        rings = [r if blocks._area2([p[:2] for p in r]) > 0 else r[::-1] for r, _ in self.ground.road(lo, hi)]
        rings += [[(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)] for z, _, x0, y0, x1, y1 in self.ground.planes
                  if x0 <= lo[0] and y0 <= lo[1] and x1 >= hi[0] and y1 >= hi[1]]
        drawn, out = [p[::-1] for p in blocks.decompose(ring)], []
        for numbers in stand.storeys(ring, rings, True):
            zs = list(stand._heights(drawn, stand._covered(drawn, {i: rings[i] for i in numbers}, 0)))
            z = stand.ground_at(self.ground, *self._middle(ring), round((min(zs) + max(zs)) / 2))
            if z is not None and (not out or z - out[-1] > APART):
                out.append(z)
        return out

    @staticmethod
    def _middle(ring):
        return [round((min(v) + max(v)) / 2) for v in ([p[k] for p in ring] for k in (0, 1))]

    def _pair(self, ring):
        """(z of the floor nearest to the line, z of the other one to choose from or None)."""
        key = tuple(map(tuple, ring))
        if key not in self._chosen:
            x, y = self._middle(ring)
            near = self.way.near(x, y) if self.way else 0
            found = self._floors(ring)
            if not found:
                z = stand.ground_at(self.ground, x, y, near) if self.ground else None
                got = round(near) if z is None else z, None
            else:
                i = min(range(len(found)), key=lambda i: abs(found[i] - near))
                own = found[i]                          # the others only where the line passes as well: below many a
                found = [z for z in found if z == own or self._passes(x, y, z)]     # circuit lies the floor of a room
                i = found.index(own)
                got = found[i], found[i + 1] if i + 1 < len(found) else found[i - 1] if i else None
            self._chosen[key] = got
        return self._chosen[key]

    def _passes(self, x, y, z):
        """Whether the line comes by a place at this height."""
        return self.way is not None and any(abs(p[2] - z) <= APART and math.dist(p[:2], (x, y)) <= PASSES
                                            for p in self.way.points)

    def _side(self, b):
        """"unten" for an entry of "blocks": None on the floor that it would get by itself."""
        got = blocks._read(b, "", [])
        if "bodenhoehe" not in b or not got:
            return None
        own, other = self._pair(got[0])
        if other is None or abs(b["bodenhoehe"] - own) <= abs(b["bodenhoehe"] - other):
            return None
        return other > own

    def block(self, e):
        """The entry of "blocks" for one of the state."""
        b, was = obstacles.block(dict(e, unten=False)), e["eintrag"]
        if was is not None and b.get("polygon") == was.get("polygon") and e["unten"] == self._side(was):
            if "ebene" in was:                          # means nothing here, but it was there
                b["ebene"] = was["ebene"]
            return b
        got = blocks._read({k: v for k, v in b.items() if k not in ("section", "ebene", "bodenhoehe")}, "", [])
        for key in "section", "ebene":
            b.pop(key, None)
        own, other = self._pair(got[0] if got else [tuple(p) for p in b["polygon"]])
        b["bodenhoehe"] = own if other is None or e["unten"] is None else (max if e["unten"] else min)(own, other)
        return b

    def _spot(self, b):
        """((lowest, highest) z of the floor under an entry of "blocks" or None, what the build says against it)."""
        key = json.dumps(b, sort_keys=True)
        if key not in self._spots:
            self._spots[key] = self._spot_of(b)
        return self._spots[key]

    def _spot_of(self, b):
        got = blocks._read(b, "", [])
        if got is None or self.ground is None:
            z = b.get("bodenhoehe")
            return (z, z) if type(z) is int else None, None
        entries = self.j.get("befahrbar")
        if "bodenhoehe" in b:
            on, said = stand.on_road(self.payload, self.ground, got[0], (), near=b["bodenhoehe"])
            return on and (on.low, on.high), said or self._full([s for s, _ in on.boxes])
        if b.get("boden") is not None:
            on, said = stand.on_floor(b, entries)
            return on and (on.low, on.high), said
        section, z, said = blocks._ground_under(blocks.floors_xy(self.payload), got[0], got[2])
        return (None, said) if z is None else ((z, z), self._full([section]))

    def _full(self, numbers):
        """Why sections of the circuit take no obstacle, or None."""
        secs = spatial.sections(self.payload)
        return next((insert.NO_ROOM % s for s in numbers if objects._base(secs[s]) is None), None)

    def _no_style(self, b):
        """What is wrong with the look of an obstacle, or None."""
        if self.track is None or b.get("visible") is False:
            return None
        if self._styles is None:
            geo = gt.Geometry(self.payload)
            self._styles = visual.wall_styles(geo), visual.color_template(geo)
        key = b.get("style")
        if key is None and any(self._styles):
            return None
        return blocks.no_style(key, *self._styles)

    def _ground(self, d, b):
        return self._spot(b)[0]

    # ---- as in Project

    def state(self):
        return copy.deepcopy({"art": self.art, "stuetzen": [], "einstellungen": self._props, "hindernisse": self._obstacles,
                              "deko": self._parts, "bilder": self._images, "tausch": self._exchange})

    def changed(self, state):
        d = self._draw(state)
        return d.settings != self._props or d.blocks != self.j.get("blocks") or d.decor != self.j.get("decor") \
            or d.tausch != self._exchange

    def _draw(self, state):
        try:
            key = json.dumps(state, sort_keys=True, allow_nan=False)
        except (TypeError, ValueError):
            raise ProjectError([BROKEN_STATE % "zustand"])
        if self._drawn is None or self._drawn[0] != key:
            self._drawn = key, _Drawn(self, state)
        return self._drawn[1]

    def _start(self, d=None):
        own = self.j.get("start")
        if own is None and self.track is not None:
            try:
                own = start.read(self.track)
            except gt.FormatError:                      # a circuit without a place to start
                pass
        if not (isinstance(own, dict) and curve._numbers([own.get(k) for k in ("x", "y", "z", "angle")], 4)):
            return None
        turn = math.radians(own["angle"])
        return {"ort": _view((own["x"], own["y"], own["z"])), "richtung": [math.cos(turn), -math.sin(turn) + 0.0]}

    def _line(self):
        return [_view((n.x, n.y, n.z)) for n in (self.nodes[i] for i in self._order())]

    def _order(self):
        try:
            return line._loop(self.nodes)
        except ValueError:
            return range(len(self.nodes))

    def shape(self, state):
        d = self._draw(state)
        bodies, faults = self._standing(d)
        parts, more = self._decorated(d)
        faults += more + self._exchanged(d)
        return {"art": self.art, "stuetzen": [], "gueltig": not faults, "laenge": int(self.way.length) if self.way else None,
                "mitte": [], "breiten": [], "links": [], "rechts": [], "stuetze": [], "waende": [], "hoehen": [],
                "wandhoehen": [], "teilung": [], "kreuzungen": [], "linie": self._line(), "start": self._start(),
                "hindernisse": bodies, "deko": parts, "fehler": faults}

    def _standing(self, d):
        out, faults, begin = [], [], self._start()
        grid = [] if begin is None else start.slots({
            "x": 1000 * begin["ort"][0], "y": -1000 * begin["ort"][1],
            "angle": math.degrees(math.atan2(-begin["richtung"][1], begin["richtung"][0]))})
        for i, (e, number) in enumerate(zip(d.obstacles, d.numbers)):
            b, name, said = d.blocks[number - 1], T("Hindernis %d") % number, []
            got = blocks._read(b, name, said)
            ring = got[0] if got else [tuple(p) for p in b["polygon"]]
            spot, wrong = self._spot(b) if got else (None, None)
            wrong = wrong or got and self._no_style(b)
            if wrong:
                said.append(T("%s: %s") % (name, wrong))
            elif spot and begin is not None and abs(spot[0] + 1000 * begin["ort"][2]) <= start.HEIGHT:
                said += [ON_THE_GRID % (name, n) for n, p in enumerate(grid, 1) if p in ring or line._in_ring(ring, p)][:1]
            own, other = self._pair(ring) if got else (b.get("bodenhoehe", 0), None)
            low, high = spot or (own, own)
            out.append({"nummer": number, "ring": [_view((*p, 0))[:2] for p in ring], "sperre": [_view((*p, 0))[:2] for p in ring],
                        "unten": -low / 1000, "oben": (e["hoehe"] - high) / 1000,
                        "darunter": other is not None and abs(low - max(own, other)) < abs(low - min(own, other)),
                        "ebenen": 1 if other is None else 2, "hoechstens": None, "fehler": bool(said)})
            faults += [{"text": m, "orte": [e["mitte"]], "stuetzen": [], "hindernisse": [i]} for m in said]
        return out, faults

    def _exchanged(self, d):
        """What is wrong with the exchange of textures."""
        if not d.tausch:
            return []
        said = []
        for name, style in sorted(d.tausch.items()):
            own = style[len(images.STYLE):]
            wrong = trackdir.no_exchange(name, *self.textures()) if self.track else None
            if wrong is None and own not in d.images:
                wrong = NO_PICTURE % (T("Textur %s") % name, own)
            elif wrong is None and isinstance(d.images[own], dict) and d.images[own].get("bloecke"):
                wrong = trackdir.IN_BLOCKS % (name, own)
            said += [{"text": wrong, "orte": [], "stuetzen": [], "textur": name}] if wrong else []
        return said

    def textures(self):
        """(names of the textures of the circuit, trackdir.exchangeable)."""
        if self._textures is None:
            self._textures = {trackdir._key_name(k) for k in trackdir._textures(self.track.geometry(0).polys())}, \
                trackdir.exchangeable(self.track)
        return self._textures

    def _camera(self):
        """bahn.cameras of the circuit, None where it has none."""
        presets = next((c.payload for c in self.track.entries[0] if c.type == 5), b"") if self.track else b""
        return bahn.cameras(self.payload, presets) if presets else None

    def look(self):
        if self._sight is None:
            self._sight = sicht.Look(self.way, at=self._camera())
        return self._sight

    def views(self):
        """[[how far beside, how high above, degrees where it looks to]] of the camera of the game at every place of the
        line that shape gives, as the page has them."""
        at, out = self._camera(), []
        for i in self._order():
            n = self.nodes[i]
            far, high, turn = struct.unpack_from("<2Hh", at(n.x, n.y, n.z) if at else base.CAMERA)
            out.append([far / 1000, high / 1000, 90 - turn * 360 / 4096])
        return out

    def follow(self, state, items=None):
        d = self._draw(state)
        out = {"linie": self._line(), "teile": [], "start": self._start(), "hinweise": [], "koerper": self._bodies(d),
               "umweg": d.settings["linie"] == "auto" and bool(d.blocks) and self.track is not None}
        for i, (e, number) in enumerate(zip(d.obstacles, d.numbers)):
            b, spot = d.blocks[number - 1], self._spot(d.blocks[number - 1])[0]
            if "bodenhoehe" not in b and spot and self.way and \
                    spot[0] - self.way.near(*self._middle(b["polygon"])) > LOW:
                out["hinweise"].append({"text": DEEP % number, "orte": [e["mitte"]], "stuetzen": [], "hindernisse": [i]})
        if self.way:
            out["hinweise"] += self._looks(d)
        return out

    def memory(self, state):
        d, name = self._draw(state), self.j["track"]
        if self.track is None or name not in limits.MEASURED_FREE:
            return None
        more = OBSTACLE * len(d.blocks or ()) + FACE * sum(
            len(p["faces"]) for p in d.decor or () if isinstance(p, dict) and isinstance(p.get("faces"), list))
        return "voll" if more > limits.max_data_growth_8mb(name) else "8mb" if more > limits.max_data_growth(name) else None

    def road(self, state):
        return None                                     # the picture for the track selection is the one of the game

    def result(self, state):
        d = self._draw(state)
        j = dict(self.j)                                # not copied through and through: the faces are thousands
        if d.blocks is not None:
            j["blocks"] = copy.deepcopy(d.blocks)
        if d.decor is not None:
            j["decor"] = copy.deepcopy(d.decor)
        new = {n: copy.deepcopy(e) for n, e in self.pictures(state).items() if n not in self._images}
        if new:
            j["images"] = {**copy.deepcopy(self._images), **new}
        if d.tausch != self._exchange:
            j.pop("tausch", None)
            if d.tausch:
                j["tausch"] = dict(d.tausch)
        if d.settings["linie"] == "auto":
            if d.blocks:
                j["linie"] = trackdir.AUTO
        elif d.settings["linie"] != self._props["linie"]:
            j.pop("linie", None)
        self._shown(j, d.settings)
        side = {"format": FORMAT, "name": self.name, "mod_id": self.mod_id}
        if d.obstacles:
            side["hindernisse"] = obstacles.for_side(d.obstacles)
        if d.parts:
            side["deko"] = schmuck.for_side(d.parts, d.made)
        return j, side


class _Nothing:
    """The ground of a circuit that cannot be read."""

    @staticmethod
    def column(x, y):
        return []
