"""Folders, settings and backups of the editor on the disk.

Everything is written to a file beside the real one, which then takes its place: whatever goes wrong meanwhile, there is
always a whole file. A track is only written where it really changed, so that one formatted by hand stays as it is."""
import hashlib
import json
import os
import re
import sys
import tempfile
import unicodedata

from . import disc, images, muster, obstacles, pack, png, portrait, schmuck, trackdir
from .project import MOD_ID, Project, ProjectError, opened as _project
from .sprache import T

PROGRAM = "Micro_Maniacs__Recompiled" + (".exe" if sys.platform == "win32" else "")
TRACK, SIDE = "track.json", "editor.json"
LONGEST_NAME = 60
UNREADABLE = object()       # of editor.json: something that Project takes for broken


class Conflict(Exception):
    """track.json is not the one that was opened any more."""


# ---- files

def _read(path):
    """The JSON of a file, None where it cannot be read."""
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _write(path, j, write=None):
    """write: like trackdir.write_json."""
    path = os.path.realpath(path)
    beside = path + ".neu"
    try:
        if write:
            write(beside, j)
        else:
            with open(beside, "w", encoding="utf-8", newline="\n") as fh:
                json.dump(j, fh, sort_keys=True, ensure_ascii=False)
                fh.write("\n")
        os.replace(beside, path)
    finally:
        if os.path.exists(beside):
            os.remove(beside)


def _file(folder):
    """(track.json, its stamp); ProjectError."""
    path = os.path.join(folder, TRACK)
    try:
        with open(path, "rb") as fh:
            data = fh.read()
        return json.loads(data.decode("utf-8")), hashlib.sha256(data).hexdigest()
    except (OSError, ValueError) as e:
        raise ProjectError([T("%s lässt sich nicht lesen: %s") % (path, e)])


# ---- settings

def config_dir():
    own = os.environ.get("MMTRACK_CONFIG")
    if own:
        return own
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "mmtrack")


def settings():
    """{"cue", "spiel", "strecken"} as far as they were set."""
    got = _read(os.path.join(config_dir(), SIDE))
    return got if isinstance(got, dict) else {}


def save_settings(s):
    os.makedirs(config_dir(), exist_ok=True)
    _write(os.path.join(config_dir(), SIDE), s)


def check_settings(cue, spiel, strecken):
    """Messages about what is wrong with the three paths."""
    out = []
    if not os.path.isfile(cue):
        out.append(T("Die Disc-Datei (.cue) gibt es nicht: %s") % cue)
    else:
        try:
            if disc.image_sha256(cue) != pack.PAL_DISC_SHA256:
                out.append(T("Das ist nicht die richtige Disc. Gebraucht wird Micro Maniacs PAL (%s).") % pack.GAME_ID)
        except (disc.DiscError, OSError, ValueError) as e:
            out.append(T("Die Disc lässt sich nicht lesen: %s") % e)
    if not os.path.isdir(spiel):
        out.append(T("Den Spielordner gibt es nicht: %s") % spiel)
    else:
        missing = [name for name, there in ((PROGRAM, os.path.isfile), ("game.toml", os.path.isfile),
                                            ("mods", os.path.isdir)) if not there(os.path.join(spiel, name))]
        if missing:
            out.append(T("Im Spielordner %s fehlt: %s.") % (spiel, ", ".join(missing)))
    if not os.path.isabs(strecken):
        out.append(T("Für die Strecken wird ein vollständiger Ordnerpfad gebraucht."))
    elif os.path.exists(strecken) and not os.path.isdir(strecken):
        out.append(T("Das ist kein Ordner: %s") % strecken)
    return out


# ---- names

def folder_name(name):
    """A name of a track as the name of its folder, on Linux and Windows."""
    name = re.sub(r'[/\\:*?"<>|\x00-\x1f\x7f]', "", name).lstrip(" .")[:LONGEST_NAME].rstrip(" .")
    if not name:
        raise ProjectError([T("Der Name taugt nicht als Ordnername; er braucht Buchstaben oder Ziffern.")])
    return name


def _plain(name):
    name = unicodedata.normalize("NFC", name).lower()
    for a, b in ("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"):
        name = name.replace(a, b)
    return name


def mod_id(name):
    short = re.sub("[^a-z0-9]", "", _plain(name))
    if not short:
        raise ProjectError([T("Der Name braucht mindestens einen Buchstaben von A bis Z oder eine Ziffer.")])
    return "mmtrack." + short


# ---- tracks

def tracks(root):
    """The track folders right below root; "art": "neu", or "umbau" for a circuit of the game."""
    try:
        folders = sorted(e.path for e in os.scandir(root) if e.is_dir())
    except OSError:
        return []
    out = []
    for folder in folders:
        j, side = _read(os.path.join(folder, TRACK)), _read(os.path.join(folder, SIDE))
        if isinstance(j, dict):
            name = side.get("name") if isinstance(side, dict) else None
            out.append({"ordner": folder, "name": name if isinstance(name, str) and name else os.path.basename(folder),
                        "vorlage": j.get("track"), "art": "neu" if "strasse" in j else "umbau"})
    return out


def stored_id(folder):
    """The mod ID that a track folder has, or None."""
    side = _read(os.path.join(folder, SIDE))
    got = side.get("mod_id") if isinstance(side, dict) else None
    return got if isinstance(got, str) and MOD_ID.fullmatch(got) else None


def load(folder, stock=None):
    """(Project or umbau.Umbau, stamp of track.json); ProjectError. stock: see project.opened."""
    j, stamp = _file(folder)
    side = os.path.join(folder, SIDE)
    got = _read(side)
    if got is None and os.path.exists(side):
        got = UNREADABLE
    problems = trackdir.list_problems(j) if isinstance(j, dict) else []
    if problems:
        raise ProjectError(problems)
    project = _project(j, got, stock)
    return project, stamp


def _merge(opened, mine, there, deep=("wand", "aussehen")):
    """What was changed since it was opened, in what is there now."""
    out = dict(there)
    for k in {**opened, **mine}:
        a, b, c = opened.get(k), mine.get(k), there.get(k)
        if k in deep and isinstance(b, dict) and isinstance(c, dict):
            out[k] = _merge(a if isinstance(a, dict) else {}, b, c)
        elif b != a or (k in mine) != (k in opened):
            out.pop(k, None)
            if k in mine:
                out[k] = b
    return out


def _decor(opened, mine, there, project, side):
    """"decor" and "images" of what is there now with what was changed here."""
    out = {}
    if opened.get("decor") != mine.get("decor"):
        gone = {e["eintrag"]["name"] for e in project.state()["deko"]}
        own = {e["name"] for e in side.get("deko", [])}
        theirs = there.get("decor") if isinstance(there.get("decor"), list) else []
        # what has got a name of ours meanwhile gives way: its faces are not lost, only called otherwise
        still = {e["eintrag"]["name"] for e in schmuck.from_file(theirs, project.side_parts())}
        names, kept = {d.get("name") for d in theirs if isinstance(d, dict)} | own, []
        for d in theirs:
            name = d.get("name") if isinstance(d, dict) else None
            if isinstance(name, str) and name in own | gone and name not in still:
                n = 2
                while "%s_b%d" % (name, n) in names:
                    n += 1
                d = dict(d, name="%s_b%d" % (name, n))
                names.add(d["name"])
            kept.append(d)
        out["decor"] = schmuck.merged(kept, gone, [d for d in mine["decor"] if d.get("name") in own])
    if opened.get("images") != mine.get("images"):
        theirs = there.get("images") if isinstance(there.get("images"), dict) else {}
        out["images"] = {**{n: e for n, e in mine["images"].items() if n not in (opened.get("images") or {})}, **theirs}
    return out


def save(folder, project, state, stamp, force=False):
    """The new stamp. Conflict where track.json is not the one of the stamp any more. With force the road of the state, or what stands on a circuit,
    goes into the file that is there now, with everything that the state changes; what else changed in it stays. After it the track has to be loaded again:
    project still holds the file as it was opened."""
    j, side = project.result(state)
    try:
        there, now = _file(folder)
    except ProjectError:
        there, now = None, None
    if now != stamp:
        if not force:
            raise Conflict(T("Die Strecke wurde inzwischen außerhalb des Editors geändert."))
        if isinstance(there, dict) and ("strasse" in there) == ("strasse" in j) and there.get("track") == j["track"] and \
                not trackdir.list_problems(there):
            line, opened = ("racing_line", "start"), project.j
            j, mine = dict(there), j
            if any(opened.get(k) != mine.get(k) for k in line):         # the two belong together
                j = {**{k: v for k, v in there.items() if k not in line}, **{k: mine[k] for k in line if k in mine}}
            if opened.get("blocks") != mine.get("blocks"):              # those from here, and what is not edited here
                j["blocks"] = obstacles.merged(there.get("blocks"), [b for b in mine["blocks"] if obstacles.own(b)])[0]
            j.update(_decor(opened, mine, there, project, side))
            shown = [f.get("menue", {}) for f in (opened, mine, there)]
            shown = _merge(*shown) if isinstance(shown[2], dict) else shown[1]
            j = {**{k: v for k, v in j.items() if k != "menue"}, **({"menue": shown} if shown else {})}
            j = _merge(*({k: f[k] for k in ("linie", "tausch") if k in f} for f in (opened, mine)), j, ("tausch",))
            strasse = mine.get("strasse")
            if strasse is not None:
                if isinstance(there["strasse"], dict):
                    j["strasse"] = dict(_merge(opened["strasse"], strasse, there["strasse"]), punkte=strasse["punkte"])
                try:
                    Project(j, side)
                except ProjectError:                # a road there that nobody can read
                    j["strasse"] = strasse
    if j != there:
        try:
            _write(os.path.join(folder, TRACK), j, trackdir.write_json)
        except (KeyError, TypeError) as e:
            raise ProjectError([T("track.json enthält Felder, die sich nicht speichern lassen (%r).") % e])
        now = _file(folder)[1]
    path = os.path.join(folder, SIDE)
    if side != _read(path) and (os.path.exists(path) or project.name or project.mod_id or project.changed(state)):
        _write(path, side)
    return now


def add_picture(folder, data):
    """Puts a PNG for the track selection into the folder; its name. Nothing that is there is written over."""
    n = 1
    while True:
        name = "menue.png" if n == 1 else "menue-%d.png" % n
        path = os.path.join(folder, name)
        try:
            with open(path, "xb") as fh:
                fh.write(data)
            break
        except FileExistsError:
            with open(path, "rb") as fh:
                if fh.read() == data:
                    return name
        n += 1
    try:
        portrait.own(path)
    except portrait.PortraitError as e:
        os.remove(path)
        raise ProjectError([str(e)])
    return name


PICTURES = "textures/eigene"
LARGEST = 2048              # pixels of a side; read in Python, larger ones would take minutes


def add_image(folder, name, data, taken=(), side=None):
    """Puts a PNG for roads, walls and decor into the folder; (name, its entry in "images"). Nothing that is there is
    written over: the same picture keeps its name, another one gets a number. taken: {name: entry} that are in use,
    wherever their files are. side: one of images.SIDES, how large it is at most without the HD textures."""
    name = re.sub(r"\.(png|jpe?g|webp|gif|bmp)$", "", _plain(name))
    name = re.sub("[^a-z0-9]+", "_", name).strip("_")[:32].strip("_") or "bild"
    if data[:8] != png.SIG or len(data) < 24:
        raise ProjectError([T("Das Bild ist kein PNG.")])
    w, h = (int.from_bytes(data[k:k + 4], "big") for k in (16, 20))
    if max(w, h) > LARGEST:
        raise ProjectError([T("Das Bild ist %d × %d groß; höchstens %d × %d.") % (w, h, LARGEST, LARGEST)])
    taken = dict(taken)
    os.makedirs(os.path.join(folder, PICTURES), exist_ok=True)
    n = 1
    while True:
        tail = "_%d" % n if n > 1 else ""
        own = name[:32 - len(tail)] + tail
        file = "%s/%s.png" % (PICTURES, own)
        path = os.path.join(folder, file)
        n += 1
        if own in taken and (not isinstance(taken[own], dict) or taken[own].get("file") != file):
            continue
        try:
            with open(path, "xb") as fh:
                fh.write(data)
            fresh = True
        except FileExistsError:
            with open(path, "rb") as fh:
                if fh.read() != data:
                    continue
            fresh = False
        try:
            w, h, _ = png.read(path)
        except (OSError, ValueError, png.PngError):
            if fresh:
                os.remove(path)
            raise ProjectError([T("Das Bild lässt sich nicht lesen; vielleicht ist die Datei beschädigt.")])
        if side is None:
            return own, {"file": file, "size": list(images.target_size(w, h))}
        return own, {"file": file, "size": list(images.target_size(w, h, side)), "seite": side}


def add_pattern(folder, name, taken=()):
    """The same for one of muster.NAMES."""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "muster.png")
        png.write(path, *muster.draw(name))
        with open(path, "rb") as fh:
            return add_image(folder, "muster_" + name, fh.read(), taken)


# ---- backups of what is not saved yet

def _backup(folder):
    return os.path.join(config_dir(), "sicherungen",
                        hashlib.sha256(os.path.realpath(folder).encode("utf-8", "surrogateescape")).hexdigest() + ".json")


def backup(folder, state, stamp, by_hand=None):
    path = _backup(folder)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    _write(path, {"zustand": state, "stand": stamp, "vonhand": by_hand or {}})


def backup_of(folder):
    """{"zustand": state, "stand": stamp of the track.json it belongs to, "vonhand": Project.by_hand}, or None."""
    got = _read(_backup(folder))
    if not isinstance(got, dict) or not {"zustand", "stand"} <= set(got):
        return None
    return dict(got, vonhand=got["vonhand"] if isinstance(got.get("vonhand"), dict) else {})


def drop_backup(folder):
    try:
        os.remove(_backup(folder))
    except FileNotFoundError:
        pass
