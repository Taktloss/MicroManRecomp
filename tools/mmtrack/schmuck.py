"""Ready-made decor of the editor without Blender (part 23): a part with settings becomes faces of "decor".

An entry of the state is {"art": one of PARTS, "mitte": [x, y] as on the page (1 = 1000 units, y upwards), "drehung":
degrees, "ueber": how far its foot is above the nearest road, "masse": {size: units}, "stile": {look: style},
"wahl": {option: value}, "eintrag": {"name", "flaechen"} it came from in "decor", or None}. The faces are only drawn.

Corners of a quad come as top left, top right, bottom right, bottom left as seen from the side that shows: so decor.faces
lays a picture on them the right way round."""
import hashlib
import json
import math
from typing import NamedTuple

from . import curve, decor
from .sprache import T

FARTHEST = 1000             # of a place in the state, as in project.py
MOST = 500                  # parts
MOST_FACES = 2000           # of all parts; in one picture they cost the game no speed (driven)
OVER = 5000
PIECE = 1000                # edges of the faces, at most; decor.MAX_EDGE leaves room for rounding
FREE = 700                  # below the beam of an arch
LOW = 160                   # pieces of the posts of an arch: a higher one, painted by its middle, comes through the wall
BESIDE = 60                 # so far its posts stand from the walls
POST = 160
SUNK = 600                  # so far a ground with "ueber" 0 lies below the lowest road; at 200 it shows through (driven)
FAR = T("%s: ragt über den Rand der Karte hinaus; näher zur Strecke schieben.")
BROWN = "farbe:6b4526"


class Part(NamedTuple):
    label: str
    sizes: dict             # {name: (least, most, preset)}
    looks: dict             # {name: preset style}
    options: dict = {}      # {name: (values), the first is preset}
    turn: float = None      # preset, None: along the road


PARTS = {
    "laubbaum": Part(T("Laubbaum"), {"groesse": (200, 3000, 900)}, {"bild": "bild:muster_laub"}, turn=0.0),
    "busch": Part(T("Busch"), {"groesse": (100, 1500, 350)}, {"bild": "bild:muster_busch"}, turn=0.0),
    "nadelbaum": Part(T("Nadelbaum"), {"breite": (100, 2000, 600), "hoehe": (200, 4000, 900)},
                      {"nadeln": "farbe:2f8f3a", "stamm": BROWN}, turn=0.0),
    "haus": Part(T("Haus"), {"breite": (200, 6000, 1200), "laenge": (200, 6000, 1200), "hoehe": (200, 4000, 900)},
                 {"wand": "bild:muster_ziegel", "dach": "farbe:a03020"}, {"dach": ("spitz", "flach")}),
    "kiste": Part(T("Kiste"), {"breite": (50, 6000, 400), "laenge": (50, 6000, 400), "hoehe": (50, 6000, 400)},
                  {"seiten": "bild:muster_holz", "oben": "bild:muster_holz"}),
    "saeule": Part(T("Säule"), {"breite": (50, 2000, 300), "hoehe": (50, 4000, 900)},
                   {"seiten": "farbe:c8c0b0", "oben": "farbe:c8c0b0"}, turn=0.0),
    "schild": Part(T("Schild"), {"breite": (100, 3000, 800), "hoehe": (100, 2000, 400)},
                   {"bild": "bild:muster_karo", "pfosten": BROWN}, {"pfosten": ("mit", "ohne")}, -45.0),   # to the camera
    "bogen": Part(T("Bogen"), {"hoehe": (800, 3000, 1100), "balken": (50, 1000, 300)},
                  {"balken": "bild:muster_karo", "pfosten": "farbe:3060c0"}),
    "zaun": Part(T("Zaun"), {"laenge": (100, 8000, 1000), "hoehe": (50, 1000, 250)}, {"bild": "farbe:967850"}),
    "boden": Part(T("Bodenfläche"), {"breite": (500, 30000, 4000), "laenge": (500, 30000, 4000)},
                  {"bild": "bild:muster_gras"}, turn=0.0),
}


class Built(NamedTuple):
    faces: list             # as in "decor"
    outline: list           # [(x, y)] from above
    place: tuple            # (x, y, z) of the middle of the foot
    angle: float            # degrees, as it really stands


def _need(ok, what):
    if not ok:
        raise ValueError(what)


def _int(v, low, high):
    return isinstance(v, int) and not isinstance(v, bool) and low <= v <= high


def style(v):
    """A style as the state holds it; ValueError."""
    _need(isinstance(v, str) and 0 < len(v) <= 200, "stil")
    return v.lower() if curve._color(v) else v


def checked(entries):
    """The entries of a state; ValueError with what is wrong."""
    _need(isinstance(entries, list) and len(entries) <= MOST, "deko")
    out = []
    for e in entries:
        _need(isinstance(e, dict) and isinstance(e.get("art"), str) and e["art"] in PARTS, "art")
        part = PARTS[e["art"]]
        _need(curve._numbers(e.get("mitte"), 2) and max(map(abs, e["mitte"])) <= FARTHEST, "mitte")
        _need(curve._numbers([e.get("drehung")], 1) and abs(e["drehung"]) <= 100000, "drehung")
        _need(_int(e.get("ueber"), -OVER, OVER), "ueber")
        sizes, looks, options = e.get("masse"), e.get("stile"), e.get("wahl")
        _need(isinstance(sizes, dict) and sizes.keys() == part.sizes.keys() and all(
            _int(sizes[k], low, high) for k, (low, high, _) in part.sizes.items()), "masse")
        _need(isinstance(looks, dict) and looks.keys() == part.looks.keys(), "stile")
        _need(isinstance(options, dict) and options.keys() == part.options.keys() and all(
            options[k] in v for k, v in part.options.items()), "wahl")
        old = e.get("eintrag")
        _need(old is None or isinstance(old, dict) and all(isinstance(old.get(k), str) for k in ("name", "flaechen")), "eintrag")
        out.append({"art": e["art"], "mitte": [v + 0.0 for v in e["mitte"]], "drehung": e["drehung"] + 0.0,
                    "ueber": e["ueber"], "masse": {k: sizes[k] for k in part.sizes},
                    "stile": {k: style(looks[k]) for k in part.looks}, "wahl": {k: options[k] for k in part.options},
                    "eintrag": old and {k: old[k] for k in ("name", "flaechen")}})
    return out


# ---- the road beside it

def _nearest(road, x, y):
    """(piece, 0..1 along it) of the middle line nearest to a place; where two ways lead over each other, of the upper."""
    n, found = len(road.points), []
    for i in range(n):
        a, b = road.points[i], road.points[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy)))
        found.append(((a[0] + dx * t - x) ** 2 + (a[1] + dy * t - y) ** 2, i, t))
    best = min(found)
    if road.crossings and road.height(x, y) is not None:
        on = {i for i, ring in road.floors() if road._in(ring, x, y)}
        above = [f for f in found if f[1] in on and any(f[1] in c.upper for c in road.crossings)]
        best = min(above, default=best)
    return best[1:]


def _middle(road, i, t):
    a, b = road.points[i], road.points[(i + 1) % len(road.points)]
    return tuple(p + (q - p) * t for p, q in zip(a[:3], b[:3]))


def ground(road, x, y):
    """z of the road under a place, or of the one nearest to it."""
    z = road.height(x, y)
    return road.beside(x, y, _middle(road, *_nearest(road, x, y))[2]) if z is None else z


# ---- faces

class _Maker:
    def __init__(self, x, y, z, turn, sizes):
        a = math.radians(turn)
        self.at, self.c, self.s, self.sizes, self.faces = (x, y, z), math.cos(a), math.sin(a), sizes, []

    def spot(self, p):
        """(along, across to the left, up) as a corner of the game."""
        u, v, h = p
        return [round(self.at[0] + u * self.c - v * self.s), round(self.at[1] - u * self.s - v * self.c),
                round(self.at[2] - h)]

    def add(self, ring, look, uv=None):
        face = {"v": [self.spot(p) for p in ring], "style": look}
        if uv is not None and look in self.sizes:
            u0, v0, w, h = self.sizes[look]
            uv = [[u0 + round((w - 1) * u), v0 + round((h - 1) * v)] for u, v in uv]
            if uv != [list(c) for c in decor._rect_uv(self.sizes[look], len(ring))]:    # left out as Blender's export does
                face["uv"] = uv
        if decor.normal(face["v"]) is not None:
            self.faces.append(face)

    def quad(self, a, b, c, d, look, whole=False, part=None):
        """whole: a picture lies once over all of it instead of once over every piece. part: only this much of its height."""
        n, m = (max(1, math.ceil(max(math.dist(*e) for e in edges) / PIECE))
                for edges in (((a, b), (d, c)), ((a, d), (b, c))))

        def at(i, j):
            i, j = i / n, j / m
            return tuple((p * (1 - i) + q * i) * (1 - j) + (s * (1 - i) + r * i) * j for p, q, r, s in zip(a, b, c, d))
        for i in range(n):
            for j in range(m):
                corners = (i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)
                self.add([at(*k) for k in corners], look, [(k[0] / n, k[1] / m) for k in corners] if whole else
                         part and [(p, part[q]) for p, q in ((0, 0), (1, 0), (1, 1), (0, 1))])

    def triangle(self, top, right, left, look):
        if max(math.dist(top, right), math.dist(right, left), math.dist(left, top)) > PIECE:
            p, q, r = (tuple((s + t) / 2 for s, t in zip(*e)) for e in ((top, right), (right, left), (left, top)))
            for t in ((top, p, r), (p, right, q), (r, q, left), (q, r, p)):
                self.triangle(*t, look)
        else:
            self.add([top, right, left], look, [(.5, 0), (1, 1), (0, 1)])

    def ring(self, foot, low, high, look, whole=False, part=None):
        """Sides over a ring of (u, v), counter-clockwise from above."""
        for (a, b), (c, d) in zip(foot, foot[1:] + foot[:1]):
            self.quad((a, b, high), (c, d, high), (c, d, low), (a, b, low), look, whole, part)

    def flat(self, u0, v0, u1, v1, h, look):
        self.quad((u0, v1, h), (u1, v1, h), (u1, v0, h), (u0, v0, h), look)

    def box(self, u0, v0, u1, v1, low, high, sides, top, whole=False):
        self.ring([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], low, high, sides, whole)
        if top:
            self.flat(u0, v0, u1, v1, high, top)


def _crossed(m, size, look, *_):
    a = size["groesse"] / 2
    m.quad((-a, 0, 2 * a), (a, 0, 2 * a), (a, 0, 0), (-a, 0, 0), look["bild"], True)
    m.quad((0, -a, 2 * a), (0, a, 2 * a), (0, a, 0), (0, -a, 0), look["bild"], True)
    return a, a


def _fir(m, size, look, *_):
    a, h = size["breite"] / 2, size["hoehe"]
    m.box(-a / 5, -a / 5, a / 5, a / 5, 0, h * .25, look["stamm"], None)
    for low, high, r in ((.2, .7, a), (.5, 1, a * .7)):
        foot = [(-r, -r), (r, -r), (r, r), (-r, r)]
        for p, q in zip(foot, foot[1:] + foot[:1]):
            m.triangle((0, 0, h * high), (*q, h * low), (*p, h * low), look["nadeln"])
    return a, a


def _house(m, size, look, option):
    a, b, h = size["laenge"] / 2, size["breite"] / 2, size["hoehe"]
    if option["dach"] == "flach":
        m.box(-a, -b, a, b, 0, h, look["wand"], look["dach"])
        return a, b
    eave = h - min(.7 * b, h / 2)
    m.box(-a, -b, a, b, 0, eave, look["wand"], None)
    m.triangle((a, 0, h), (a, b, eave), (a, -b, eave), look["wand"])
    m.triangle((-a, 0, h), (-a, -b, eave), (-a, b, eave), look["wand"])
    u, v, low = a + 40, b + 40, eave - 40 * (h - eave) / b
    m.quad((-u, 0, h), (u, 0, h), (u, -v, low), (-u, -v, low), look["dach"])
    m.quad((u, 0, h), (-u, 0, h), (-u, v, low), (u, v, low), look["dach"])
    return u, v


def _box(m, size, look, *_):
    a, b = size["laenge"] / 2, size["breite"] / 2
    m.box(-a, -b, a, b, 0, size["hoehe"], look["seiten"], look["oben"])
    return a, b


def _column(m, size, look, *_):
    a, h = size["breite"] / 2, size["hoehe"]
    k = a * math.tan(math.pi / 8)
    foot = [(-k, -a), (k, -a), (a, -k), (a, k), (k, a), (-k, a), (-a, k), (-a, -k)]
    m.ring(foot, 0, h, look["seiten"])
    for ring in ((5, 4, 1, 0), (4, 3, 2, 1), (6, 5, 0, 7)):
        m.quad(*((*foot[i], h) for i in ring), look["oben"])
    return a, a


def _sign(m, size, look, option):
    a, low = size["breite"] / 2, 300 if option["pfosten"] == "mit" else 0
    if low:
        for u in (-a * .8, a * .8):
            m.box(u - 20, -20, u + 20, 20, 0, low, look["pfosten"], None)
    m.quad((-a, 0, low + size["hoehe"]), (a, 0, low + size["hoehe"]), (a, 0, low), (-a, 0, low), look["bild"], True)
    return a, 30


def _fence(m, size, look, *_):
    a, h = size["laenge"] / 2, size["hoehe"]

    def plane(u0, u1, low, high):
        m.quad((u0, 0, high), (u1, 0, high), (u1, 0, low), (u0, 0, low), look["bild"])
    if not curve._color(look["bild"]):
        plane(-a, a, 0, h)
    else:
        n = math.ceil(2 * a / 400)
        for i in range(n + 1):
            u = -a + 25 + (2 * a - 50) * i / n
            plane(u - 25, u + 25, 0, h)
        for low, high in ((.3, .45), (.7, .85)):
            plane(-a, a, h * low, h * high)
    return a, 30


def _floor(m, size, look, *_):
    a, b = size["laenge"] / 2, size["breite"] / 2
    m.flat(-a, -b, a, b, 0, look["bild"])
    return a, b


def _arch(m, size, look, right, left):
    """right, left: how far the road with its walls goes to both sides."""
    beam, r, l = size["balken"], right + BESIDE, left + BESIDE
    low, w = max(size["hoehe"] - beam, FREE), POST / 2
    for a, b in ((-r - POST, -r), (l, l + POST)):
        for i in range(n := math.ceil(low / PIECE)):        # the picture lies there n times, each cut into low pieces
            for k in range(cuts := math.ceil(low / n / LOW)):
                from_, to = ((i + q / cuts) * low / n for q in (k, k + 1))
                m.ring([(-w, a), (w, a), (w, b), (-w, b)], from_, to, look["pfosten"], part=(1 - (k + 1) / cuts, 1 - k / cuts))
    m.box(-w, -r - POST, w, l + POST, low, low + beam, look["balken"], look["balken"], True)
    return r + POST, l + POST


MAKERS = {"laubbaum": _crossed, "busch": _crossed, "nadelbaum": _fir, "haus": _house, "kiste": _box, "saeule": _column,
          "schild": _sign, "zaun": _fence, "boden": _floor}


def foot(e, road):
    """What a part takes from the road, as numbers: two roads with the same one give the same part. (x, y, z, turn) and
    of an arch also how far the road goes to its right and to its left."""
    x, y, turn = 1000 * e["mitte"][0], -1000 * e["mitte"][1], e["drehung"]
    if e["art"] == "boden":
        return x, y, max(p[2] for p in road.points) + SUNK - e["ueber"], turn
    if e["art"] != "bogen":
        return x, y, ground(road, x, y) - e["ueber"], turn
    i, t = _nearest(road, x, y)
    k = (i + 1) % len(road.points)
    x, y, z = _middle(road, i, t)
    a, b = road.points[i], road.points[k]
    turn = math.degrees(math.atan2(a[1] - b[1], b[0] - a[0])) + 0.0
    m, reach = _Maker(x, y, z, turn, {}), []
    for side, sign, edge in (("rechts", -1, road.right), ("links", 1, road.left)):
        rim = road._outer[side] if side in road.sides else edge
        reach.append(max(sign * -((rim[j][0] - x) * m.s + (rim[j][1] - y) * m.c) for j in (i, k)))
    return x, y, z - e["ueber"], turn, *reach


def build(e, road, sizes=None):
    """The part on the road (road.Road). sizes: {style: (u0, v0, width, height)} of the pictures as decor counts their
    places. ValueError(FAR) where it leaves the map."""
    return raised(e, foot(e, road), sizes)


def raised(e, base, sizes=None):
    """The same on what foot gave."""
    x, y, z, turn, *reach = base
    m = _Maker(x, y, z, turn, sizes or {})
    if reach:
        r, l = _arch(m, e["masse"], e["stile"], *reach)
        outline = [(-POST / 2, -r), (POST / 2, -r), (POST / 2, l), (-POST / 2, l)]
    else:
        a, b = MAKERS[e["art"]](m, e["masse"], e["stile"], e["wahl"])
        outline = [(-a, -b), (a, -b), (a, b), (-a, b)]
    faces = [f for f in m.faces if all(abs(c + .5) < 32768 for v in f["v"] for c in v)]
    if not faces or len(faces) < len(m.faces) and e["art"] != "boden":          # of a ground the rest will do
        raise ValueError(FAR % PARTS[e["art"]].label)
    return Built(faces, [tuple(m.spot((*p, 0))[:2]) for p in outline], tuple(m.spot((0, 0, 0))), turn)


# ---- the state and "decor"

def digest(faces):
    return hashlib.sha256(json.dumps(faces, sort_keys=True).encode()).hexdigest()


def from_file(entries, side):
    """The parts of a state for "decor" of track.json. side: what for_side gave for them, or anything else. A part is
    only what is still as it was saved; whatever was changed elsewhere belongs to nobody here."""
    known = {}
    for e in side if isinstance(side, list) else []:
        try:
            key = e["name"], e["flaechen"]
            known[key] = checked([dict(e, eintrag={"name": key[0], "flaechen": key[1]})])[0]
        except (KeyError, TypeError, ValueError):
            continue
    out = []
    entries = entries if known and isinstance(entries, list) else []
    every = [d.get("name") for d in entries if isinstance(d, dict)]
    for d in entries:
        key = _key(d)
        if key in known and every.count(key[0]) == 1:
            out.append(known.pop(key))
    return out


def _key(d):
    if isinstance(d, dict) and d.keys() == {"name", "faces"} and isinstance(d["name"], str) and isinstance(d["faces"], list):
        return d["name"], digest(d["faces"])
    return None


def names(parts, others):
    """The name in "decor" of every part. others: names that are taken. Who has one keeps it."""
    taken, out = set(others), [None] * len(parts)
    for i, e in enumerate(parts):
        name = e["eintrag"] and e["eintrag"]["name"]
        if name and name not in taken:
            out[i] = name
            taken.add(name)
    for i, e in enumerate(parts):
        n = 1
        while out[i] is None:
            name = "%s_%d" % (e["art"], n)
            if name not in taken:
                out[i] = name
                taken.add(name)
            n += 1
    return out


def merged(old, gone, new):
    """"decor" old with the parts in it replaced. gone: the names of those that are parts, new: entries of "decor" for
    the parts that are there now. Everything else stays, and stays where it is."""
    if not isinstance(old, list):
        return new if new else old
    left, out = {d["name"]: d for d in new}, []
    for d in old:
        name = d.get("name") if isinstance(d, dict) else None
        if not isinstance(name, str) or name not in gone:
            out.append(d)
        elif name in left:
            out.append(left.pop(name))
    return out + list(left.values())


def for_side(parts, made):
    """What editor.json keeps of them. made: their entries of "decor"."""
    return [{**{k: v for k, v in e.items() if k != "eintrag"}, "name": d["name"], "flaechen": digest(d["faces"])}
            for e, d in zip(parts, made)]


def title(art, name):
    """What a message calls a part."""
    number = name.rsplit("_", 1)[-1]
    return T("%s %s") % (PARTS[art].label, number if number.isdigit() else name)
