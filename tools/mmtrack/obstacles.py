"""The obstacles on the road of a new track as the editor without Blender holds them (project.py).

An entry of the state is a box or another outline with its middle, turn and size:
{"mitte": [x, y], "drehung": degrees, "breite": across, "laenge": along drehung, "form": None or [[dx, dy]] of an
outline that is no box, "hoehe", "stil", "unten": whether it stands on the lower way
where the road leads over itself, None on a circuit of the game for that of the line (umbau.py), "eintrag": the entry of "blocks" that it came from, or None}. mitte and form are
as on the page (1 = 1000 units, y upwards), the rest in units of the game. What nobody changed goes back as it was."""
import copy
import json
import math

from . import blocks, curve

FARTHEST = 1000             # of a place, as in project.py
MOST, LARGEST = 1000, 32767
MOST_TURN = 100000
PLACE = "mitte", "drehung", "breite", "laenge", "form"


def own(b):
    """Whether the entry of "blocks" is one of these: one that the build can read and that stands on the road."""
    return isinstance(b, dict) and b.get("boden") is None and blocks._read(b, "", []) is not None


def _corners(e):
    """[(x, y)] in units of the game, not rounded."""
    turn = math.radians(e["drehung"])
    c, n = math.cos(turn), math.sin(turn)
    a, b = e["laenge"] / 2000, e["breite"] / 2000
    ring = e["form"] or [(-a, -b), (a, -b), (a, b), (-a, b)]
    return [(1000 * (e["mitte"][0] + u * c - v * n), -1000 * (e["mitte"][1] + u * n + v * c)) for u, v in ring]


def outline(e):
    return [[round(v) for v in p] for p in _corners(e)]


def _place(ring):
    """Middle, turn and size of a clean ring."""
    pts = [(x / 1000, -y / 1000) for x, y in ring]
    if len(pts) == 4:
        way = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:] + pts[:1])]
        k = 0 if abs(way[0][0]) >= abs(way[0][1]) else 1
        u, v = (way[k][i] - way[k + 2 & 3][i] for i in (0, 1))              # both long sides together
        if u < 0 or u == 0 > v:
            u, v = -u, -v
        e = {"mitte": [sum(p[i] for p in ring) / k + 0.0 for i, k in ((0, 4000), (1, -4000))], "drehung": math.degrees(math.atan2(v, u)) + 0.0,
             "breite": max(1, round(500 * (math.hypot(*way[k ^ 1]) + math.hypot(*way[k ^ 1 ^ 2])))),
             "laenge": max(1, round(500 * math.hypot(u, v))), "form": None}
        if all(min(math.dist(p, q) for q in _corners(e)) <= 1.5 for p in ring):
            return e
    lo, hi = ([f(p[i] for p in pts) for i in (0, 1)] for f in (min, max))
    middle = [(a + b) / 2 + 0.0 for a, b in zip(lo, hi)]
    return {"mitte": middle, "drehung": 0.0, "breite": max(1, round(1000 * (hi[1] - lo[1]))),
            "laenge": max(1, round(1000 * (hi[0] - lo[0]))),
            "form": [[x - middle[0] + 0.0, y - middle[1] + 0.0] for x, y in pts]}


def _entry(b, known=()):
    got = blocks._read(b, "", [])
    place = dict(known).get(json.dumps(b["polygon"])) or _place(got[0])
    return {**copy.deepcopy(place), "hoehe": got[1], "stil": got[4], "unten": blocks.below(b), "eintrag": copy.deepcopy(b)}


def _need(ok, what):
    if not ok:
        raise ValueError("hindernisse: %s" % what)


def _whole(v, most):
    return isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= most


def _checked_place(e):
    _need(isinstance(e, dict), "Eintrag")
    _need(curve._numbers(e.get("mitte"), 2) and max(map(abs, e["mitte"])) <= FARTHEST, "mitte")
    _need(curve._numbers([e.get("drehung")], 1) and abs(e["drehung"]) <= MOST_TURN, "drehung")
    _need(_whole(e.get("breite"), LARGEST) and _whole(e.get("laenge"), LARGEST), "breite oder laenge")
    form = e.get("form")
    _need(form is None or isinstance(form, list) and 3 <= len(form) <= MOST and all(
        curve._numbers(p, 2) and max(map(abs, p)) <= FARTHEST for p in form), "form")
    return {"mitte": [v + 0.0 for v in e["mitte"]], "drehung": e["drehung"] + 0.0, "breite": e["breite"],
            "laenge": e["laenge"], "form": form and [[v + 0.0 for v in p] for p in form]}


def checked(entries, unten=False):
    """The entries of a state, unten: what a new one gets that does not say; ValueError with what is wrong."""
    _need(isinstance(entries, list) and len(entries) <= MOST, "Liste")
    out = []
    for e in entries:
        new, old = _checked_place(e), e.get("eintrag")
        _need(old is None or own(old), "eintrag")
        hidden = old is not None and old.get("visible") is False
        _need(_whole(e.get("hoehe"), LARGEST if hidden else blocks.MAX_VISIBLE_HEIGHT), "hoehe")
        style = e.get("stil")
        _need(style is None or isinstance(style, str) and 0 < len(style) <= 200, "stil")
        if style is not None and curve._color(style) and style != (old or {}).get("style"):
            style = style.lower()
        _need(e.get("unten") is None or isinstance(e["unten"], bool), "unten")
        out.append({**new, "hoehe": e["hoehe"], "stil": style, "unten": e.get("unten", unten), "eintrag": old})
    return out


def block(e):
    """The entry of "blocks" for one of the state."""
    old = e["eintrag"]
    if old is None:
        return {"polygon": outline(e), "height": e["hoehe"], **({} if e["stil"] is None else {"style": e["stil"]}),
                **({"ebene": blocks.BELOW} if e["unten"] else {})}
    out, was, ring = copy.deepcopy(old), _entry(old), outline(e)
    if any(e[k] != was[k] for k in PLACE) and sorted(ring) != sorted(map(list, blocks.clean(old["polygon"]))):
        out["polygon"] = ring
        out.pop("section", None)                    # that was where it stood before
    if e["hoehe"] != was["hoehe"]:
        out["height"] = e["hoehe"]
    if e["stil"] != was["stil"]:
        out["style"] = e["stil"]
        if e["stil"] is None:
            del out["style"]
    if e["unten"] != was["unten"]:
        out.pop("ebene", None)
        if e["unten"]:
            out["ebene"] = blocks.BELOW
    return out


def merged(old, new):
    """("blocks" old with its own obstacles replaced by new, [number of each in it]). What is none of these stays, and
    stays where it is: the build counts them."""
    if not isinstance(old, list):
        return (new, list(range(1, len(new) + 1))) if new else (old, [])
    out, numbers, left = [], [], list(new)
    for b in old:
        if not own(b):
            out.append(b)
        elif left:
            out.append(left.pop(0))
            numbers.append(len(out))
    return out + left, numbers + list(range(len(out) + 1, len(out) + len(left) + 1))


def from_file(entries, side):
    """The entries of a state for "blocks" of track.json. side: what for_side gave for them, or anything else."""
    known = {}
    for e in side if isinstance(side, list) else []:
        try:
            place = _checked_place(e)
        except ValueError:
            continue
        if outline(place) == e.get("polygon"):
            known[json.dumps(e["polygon"])] = place
    return [_entry(b, known) for b in entries if own(b)] if isinstance(entries, list) else []


def for_side(entries):
    """What editor.json keeps of them: turned again and again, a box made anew from its corners would change."""
    return [{**{k: copy.deepcopy(e[k]) for k in PLACE}, "polygon": outline(e)} for e in entries]
