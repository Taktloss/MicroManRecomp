"""The editor for new tracks in the browser: mmtrack edit.

A server for one page on this computer. It listens on 127.0.0.1 only, and answers only to who knows the password that
is in the address of the page; it writes nowhere but in track folders, its settings and, when asked to install, in the
mods of the game. It ends by itself some time after the last page was closed: every page keeps GET /api/lebt open."""
import base64
import binascii
import hmac
import json
import os
import re
import secrets
import shutil
import string
import struct
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import webbrowser
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import (base, blocks, bruecke, curve, disc, gt, halfpipe, hdpack, images, job, kulisse, limits, menu, muster, obstacles, pack, play, png, portrait,
               project, road, room, schmuck, store, trackdir)
from .aside import Aside, Gone
from .kulisse import mean, pixels
from .project import ProjectError
from .sprache import LANGUAGES, T, Text, language, translate

PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "editor")
FILES = {"/": "index.html", **{"/" + n: n for n in ("stil.css", "sprache.js", "api.js", "modell.js", "hindernisse.js",
                                                   "kreuzungen.js", "deko.js", "moebel.js", "auswahl.js", "nahtlos.js", "kulisse.js",
                                                   "ansicht.js", "ansicht3d.js", "raum.js", "profil.js", "modus.js",
                                                   "panel.js", "dialoge.js", "app.js", "zeichen.svg",
                                                   *("sprachen/%s.json" % s for s in LANGUAGES if s != "de"))}}
EXAMPLES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "beispiele")
COLLECTION = os.path.join(os.path.dirname(os.path.abspath(__file__)), "texturen")
ABOUT, PREVIEW = "beispiel.json", "menue.png"       # of an example: what only it has, and its picture for the menu
VIEWS = "beides", "2d", "3d"    # the first one until the user chooses
MODES = "einfach", "normal", "experte"      # until the user chooses: the first one, or the last one if set up before there were modes
FAILED = {"Fehler: %s", "error: %s"}    # before a line of the build that says why it did not work
KINDS = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".json": "application/json",
         ".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp"}
POLICY = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
LARGEST = 12 << 20          # body of a request: a picture of 1024 x 1024 in base64 fits
BROWSERS = "brave-browser", "google-chrome", "chromium", "chromium-browser", "microsoft-edge"
NAMES = {"RATMAZE1": "Mice N Easy", "SLICDICE": "Blade Runners", "TOYSWEEP": "All Over The Shop",
         "DIY": "Blueprint Sprint", "SK8BOARD": "Half Pipe Dream", "FLYONBEE": "Apiary Japery",
         "JETSKI": "Jet Set Go! (Jetski)"}
ABOUT_TEMPLATE = {"JETSKI": T("Alle fahren Jetski. Sie rutschen in Kurven und hüpfen auf den Wellen: Breite Straßen und weite Kurven fahren sich "
                              "besser. Waffen gibt es hier nicht.")}


PICTURE_LOST = T("Das Bild „%s“ fehlt oder ist beschädigt (%s im Ordner der Strecke). Bei „Aussehen“ ein anderes "
                 "wählen oder die Datei zurücklegen.")


class Refused(Exception):
    def __init__(self, *messages):
        self.messages = list(messages)
        super().__init__("\n".join(self.messages))


def _text(args, key):
    v = args.get(key)
    if not isinstance(v, str) or "\0" in v:
        raise Refused(T("Die Anfrage ist unvollständig: %s fehlt.") % key)
    return v


def examples():
    """[{"id", "name", "text": {language: a sentence}, "bild"}] of the tracks that come with the editor."""
    out = []
    try:
        keys = [e.name for e in os.scandir(EXAMPLES) if e.is_dir()]
    except OSError:
        return []
    for key in keys:
        try:
            with open(os.path.join(EXAMPLES, key, ABOUT), encoding="utf-8") as fh:
                j = json.load(fh)
            out.append((j["platz"], {"id": key, "name": j["name"], "text": j["text"], "bild": "/beispiele/%s.png" % key}))
        except FileNotFoundError:               # some other folder
            continue
    return [e for _, e in sorted(out, key=lambda e: (e[0], e[1]["id"]))]


def collection():
    """[{"id", "art", "foto", "name": {language: name}, "bild"}] of the pictures that come with the editor."""
    try:
        with open(os.path.join(COLLECTION, "texturen.json"), encoding="utf-8") as fh:
            return [dict(t, bild="/sammlung/%s.webp" % t["id"]) for t in json.load(fh)]
    except FileNotFoundError:
        return []


def stock(name):
    """What else comes with the editor, made of pictures of the collection. raeume.json: [{"id", "name", "boden", "wand", "masse", and
    maybe "licht", "moebel": {"reihen", "frei"}, see einrichtung in moebel.js}]; moebel.json: [{"id", "name", "form", "masse", "stile", and maybe
    "wand", "unter"}], see room.py for them."""
    try:
        with open(os.path.join(COLLECTION, name), encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return []


class Later:
    """An answer that takes a while: work() while others are answered, then done(what it gave) as the answer."""

    def __init__(self, work, done):
        self.work, self.done = work, done


class Editor:
    """What the page can ask for: the methods named do_...; one at a time."""

    first = 1                       # second of a game that is watched

    def __init__(self):
        self._open = {}             # folder: (Project, stamp)
        self._jobs = {}             # number: (folder, Job, Project, stamp)
        self._items = {}            # template: payload of chunk 6
        self._places = {}           # template: menu.Places
        self._originals = None      # the answer of do_originale
        self._scenery = {}          # circuit: kulisse.textures; only here, never on the disk
        self._stock = {}            # template: its .GT
        self._tracks = {}           # template: gt.Track
        self._textures = {}         # template: trackdir.stock_textures; only here, never on the disk
        self._pixels = {}           # (path, time, size) of a picture: what the page gets of it, None for a broken one
        self.aside = Aside(trackdir.detour)

    def busy(self):
        return any(not j.status()["fertig"] for _, j, _, _ in list(self._jobs.values()))

    def close(self):
        self.aside.close()
        for _, j, _, _ in self._jobs.values():
            j.stop()

    # ---- helpers

    def _setting(self, key):
        v = store.settings().get(key)
        if not isinstance(v, str):
            raise Refused(T("Zuerst einrichten: Disc, Spielordner und Ordner für die Strecken wählen."))
        return v

    def _folder(self, args):
        folder = _text(args, "ordner")
        if folder not in self._open and folder not in [t["ordner"] for t in store.tracks(self._setting("strecken"))]:
            raise Refused(T("Diese Strecke gibt es im Streckenordner nicht: %s") % folder)
        return folder

    def _load(self, folder):
        p, stamp = store.load(folder, self._stock_of)
        if folder in self._open:                    # undo reaches back behind a saving
            p.remember(self._open[folder][0].by_hand)
        if not p.name:
            p.name = os.path.basename(folder)
        if not p.mod_id:
            try:
                p.mod_id = self._free_id(store.mod_id(p.name), folder)
            except ProjectError:
                p.mod_id = self._free_id("mmtrack.strecke", folder)
        p.rects = lambda: self._rects(p.j["track"])
        self._open[folder] = p, stamp
        return p, stamp

    def _project(self, args):
        """(folder, Project, stamp), opened if it is not yet."""
        folder = self._folder(args)
        return (folder, *(self._open.get(folder) or self._load(folder)))

    def _ids(self, but=None):
        return {i for t in store.tracks(self._setting("strecken")) if t["ordner"] != but
                for i in [store.stored_id(t["ordner"])] if i}

    def _free_id(self, mod_id, but=None):
        taken, n, out = self._ids(but), 1, mod_id
        while out in taken:
            n += 1
            out = "%s%d" % (mod_id, n)
        return out

    def _template(self, template):
        """The .GT of a template from the disc."""
        if template not in self._stock:
            cue = self._setting("cue")
            self._stock[template] = disc.read_file(cue, disc.find(cue, template + ".GT"))
        return self._stock[template]

    def _stock_of(self, track):
        """The .GT of a circuit, None where the disc cannot be read."""
        try:
            return self._template(track)
        except (disc.DiscError, OSError, Refused):
            return None

    def _menu_files(self):
        cue = self._setting("cue")
        return [disc.read_file(cue, disc.find(cue, name)) for name in (menu.EXE, menu.MNG)]

    def _track(self, template):
        """The template as gt.Track, None without the disc."""
        if template not in self._tracks:
            try:
                self._tracks[template] = gt.read(self._template(template))
            except (disc.DiscError, gt.FormatError, OSError, Refused):
                return None
        return self._tracks[template]

    def _chunk(self, template):
        if template not in self._items:
            t = self._track(template)
            if t is None:
                return None
            self._items[template] = next((c.payload for c in t.entries[0] if c.type == 6), b"")
        return self._items[template]

    def _rects(self, template):
        t = self._track(template)
        return {} if t is None else trackdir.texture_rects(t)

    def _picture(self, folder, entry):
        """{"b", "h", "punkte", "farbe"} of an entry of "images", None where it cannot be read."""
        file = entry.get("file") if isinstance(entry, dict) else None
        if not isinstance(file, str) or "\0" in file:
            return None
        path = os.path.join(folder, file)
        try:
            about = os.stat(path)
            side = entry.get("seite") if entry.get("seite") in images.SIDES else images.MAX_SIDE
            key = path, about.st_mtime_ns, about.st_size, side
            if key not in self._pixels:
                try:
                    w, h, rows = images.shrink(*png.read(path), side)
                    self._pixels[key] = {"b": w, "h": h, "punkte": pixels(rows), "farbe": mean(rows),
                                         "hd": bool(hdpack.factor(*png.size(path), side))}
                except (ValueError, png.PngError):
                    self._pixels[key] = None
            return self._pixels[key]
        except OSError:
            return None

    def _full(self, folder, p, state):
        """({"belegt", "frei"} or None, messages) about the own pictures: whether they are there and have room."""
        out = [{"text": PICTURE_LOST % (n, e.get("file") if isinstance(e, dict) else "?"), "orte": [], "stuetzen": [],
                "bilder": True} for n, e in p.pictures(state).items() if self._picture(folder, e) is None]
        t = self._track(p.j["track"])
        room, more = (None, []) if t is None else p.room(state, t)
        return room, out + more

    def _place(self, template):
        """The menu.Places of a template, None without the disc."""
        if template not in self._places:
            try:
                self._places[template] = menu.read(*self._menu_files(), template)
            except (disc.DiscError, menu.MenuError, OSError, Refused):
                return None
        return self._places[template]

    @staticmethod
    def _colours(folder, j):
        """{style: "#rrggbb"} of the own pictures on road, walls and obstacles."""
        files = j.get("images")
        used = {images.STYLE + n for n in trackdir._road_images(j.get("strasse"))}
        used |= {b["style"] for b in j.get("blocks") or [] if obstacles.own(b) and isinstance(b.get("style"), str)}
        out = {}
        for style in (s for s in used if s.startswith(images.STYLE)):
            e = files.get(style[len(images.STYLE):]) if isinstance(files, dict) else None
            name = e.get("file") if isinstance(e, dict) else None
            out[style] = "#%02x%02x%02x" % (portrait.mean(os.path.join(folder, name)) if isinstance(name, str)
                                            else portrait.GREY)
        return out

    # ---- settings

    @staticmethod
    def _whole(s):
        return all(isinstance(s.get(k), str) for k in ("cue", "spiel", "strecken"))

    def _mode(self, s):
        """How much the page shows, of settings."""
        mode = s.get("modus")
        return mode if mode in MODES else MODES[-1] if self._whole(s) else MODES[0]

    def do_start(self, args):
        s = store.settings()
        view, spoken = s.get("ansicht"), s.get("sprache")
        whole, mode, usual = self._whole(s), self._mode(s), road.oval()
        s = {k: s[k] for k in ("cue", "spiel", "strecken")} if whole else None
        game = os.environ.get("MMTRACK_GAME") or os.path.join(job.REPOSITORY, "build-release")
        cue = os.environ.get("MMTRACK_CUE", "")             # both from the menu of the game
        far, high, turn, _ = struct.unpack("<2H2h", base.CAMERA)
        return {"einstellungen": s, "fehler": store.check_settings(**s) if s else [],
                "vorschlag": {"cue": cue if os.path.isfile(cue) else "", "spiel": game if os.path.isfile(os.path.join(game, store.PROGRAM)) else "",
                              "strecken": os.path.join(os.path.expanduser("~"), "strecken")},
                "vorlagen": [{"id": k, "name": NAMES[k], "text": ABOUT_TEMPLATE.get(k, "")} for k in base.TEMPLATES],
                "grenzen": {"xy": [road.MIN_XY, road.MAX_XY], "z": [road.MIN_Z, 0],
                            "breite": [road.MIN_WIDTH, road.MAX_WIDTH], "zielzeit": [1, curve.LONGEST],
                            "hindernis": [1, blocks.MAX_VISIBLE_HEIGHT], "ueber": [-schmuck.OVER, schmuck.OVER],
                            "deko": schmuck.MOST, "halfpipe": {"winkel": list(halfpipe.ANGLE), "hoehe": list(halfpipe.HEIGHT)},
                            "raum": {"rand": [*room.NEAR_FAR, room.MARGIN], "tiefe": [*room.DEPTH, room.UNDER], "moebel": room.PIECES,
                                     "masse": room.SIZE, "hoehe": room.UP},
                            "kacheln": {"boden": base.TILE, "wand": base.WALL_TILE, "hinten": base.BACK_TILE, "hintenhoch": base.BACK_FINE},
                            "kamera": [far / 1000, high / 1000, turn * 360 / 4096]},
                "teile": [{"art": k, "name": v.label, "masse": {n: list(q) for n, q in v.sizes.items()}, "stile": v.looks,
                           "wahl": {n: list(q) for n, q in v.options.items()}, "drehung": v.turn}
                          for k, v in schmuck.PARTS.items()],
                "muster": [{"id": k, "name": v} for k, v in muster.NAMES.items()],
                "ueblich": {"breite": usual["punkte"][0]["breite"], "hoehe": usual["wand"]["hoehe"]},
                "ansicht": view if view in VIEWS else VIEWS[0], "modus": mode,
                "sprache": spoken if spoken in LANGUAGES else None}

    def do_einrichten(self, args):
        s = {k: _text(args, k) for k in ("cue", "spiel", "strecken")}
        problems = store.check_settings(**s)
        if problems:
            raise Refused(*problems)
        os.makedirs(s["strecken"], exist_ok=True)
        known = store.settings()
        store.save_settings(dict(known, modus=self._mode(known), **s))      # who begins now is set up from here on
        self._open.clear()
        self._items.clear()
        self._stock.clear()
        self._tracks.clear()
        self._textures.clear()
        self._places.clear()
        self._scenery.clear()
        self._originals = None
        return {}

    def do_ansicht(self, args):
        view = _text(args, "ansicht")
        if view not in VIEWS:
            raise Refused(T("Diese Ansicht gibt es nicht."))
        store.save_settings(dict(store.settings(), ansicht=view))
        return {}

    def do_modus(self, args):
        """How many settings the page shows; of the track it changes nothing."""
        mode = _text(args, "modus")
        if mode not in MODES:
            raise Refused(T("Diesen Modus gibt es nicht."))
        store.save_settings(dict(store.settings(), modus=mode))
        return {}

    def do_sprache(self, args):
        """Remembers the language for the next time. What an answer is in says every request (Handler._language)."""
        spoken = _text(args, "sprache")
        if spoken not in LANGUAGES:
            raise Refused(T("Diese Sprache gibt es nicht."))
        store.save_settings(dict(store.settings(), sprache=spoken))
        return {}

    def do_ordner(self, args):
        path = os.path.abspath(_text(args, "pfad") or os.path.expanduser("~"))
        with os.scandir(path) as entries:
            found = sorted(((e.name, e.is_dir()) for e in entries if not e.name.startswith(".")),
                           key=lambda e: e[0].lower())
        above = os.path.dirname(path)
        return {"pfad": path, "eltern": above if above != path else None, "ordner": [n for n, d in found if d],
                "cue": [n for n, d in found if not d and n.lower().endswith(".cue")]}

    # ---- tracks

    def _called(self, track):
        """What the game calls a circuit, or its short name without the disc."""
        if track in NAMES:
            return NAMES[track]
        try:
            return next((t["name"] for t in self.do_originale(None)["strecken"] if t["id"] == track), track)
        except (disc.DiscError, OSError, Refused):
            return track

    def do_liste(self, args):
        return {"strecken": [dict(t, strecke=self._called(t["vorlage"])) for t in store.tracks(self._setting("strecken"))]}

    def do_originale(self, args):
        """The circuits of the game, with the names that the game shows, which has capitals only."""
        if self._originals is None:
            files = self._menu_files()
            try:
                self._originals = {"strecken": sorted(({"id": t, "name": string.capwords(menu.read(*files, t).name)}
                                                       for t in limits.MEASURED_FREE), key=lambda t: t["name"])}
            except menu.MenuError as e:
                raise Refused(*e.messages)
        return self._originals

    def do_neu(self, args):
        template = _text(args, "vorlage")

        def make(cue, folder):
            stock = disc.read_file(cue, disc.find(cue, template + ".GT")) if template in base.TEMPLATES else None
            trackdir.new(template, stock, disc.image_sha256(cue), folder)
        return self._made(args, make)

    def do_umbauen(self, args):
        """A folder with a circuit of the game as it is, to go on from."""
        track = _text(args, "track")
        if track not in limits.MEASURED_FREE:
            raise Refused(T("Diese Strecke gibt es im Spiel nicht: %s") % track)

        def make(cue, folder):
            beside = tempfile.mkdtemp(prefix=".mmtrack-", dir=os.path.dirname(folder))      # never half a folder
            try:
                trackdir.export(gt.read(self._template(track)), track, disc.image_sha256(cue), beside)
                j = trackdir.read_json(beside)
                trackdir.write_json(os.path.join(beside, "track.json"), dict(j, menue={"zusaetzlich": track not in limits.BONUS}))
                os.chmod(beside, 0o755)
                os.rename(beside, folder)
            except gt.FormatError as e:
                raise Refused(T("%s.GT auf der Disc ist nicht lesbar: %s") % (track, e))
            finally:
                shutil.rmtree(beside, ignore_errors=True)
        return self._made(args, make)

    def do_beispiele(self, args):
        return {"beispiele": examples()}

    def do_beispiel(self, args):
        """A copy of an example among the own tracks, to drive and to change."""
        key = _text(args, "beispiel")
        about = next((e for e in examples() if e["id"] == key), None)
        if about is None:
            raise Refused(T("Dieses Beispiel gibt es nicht: %s") % key)
        root, name, n = self._setting("strecken"), about["name"], 1
        while os.path.lexists(os.path.join(root, store.folder_name(name))):
            n += 1
            name = "%s %d" % (about["name"], n)

        def make(cue, folder):
            beside = tempfile.mkdtemp(prefix=".mmtrack-", dir=root)                     # never half a folder
            try:
                shutil.copytree(os.path.join(EXAMPLES, key), beside, dirs_exist_ok=True, copy_function=shutil.copyfile,
                                ignore=lambda at, names: {ABOUT} & set(names))
                store.load(beside, self._stock_of)
                os.chmod(beside, 0o755)
                os.rename(beside, folder)
            finally:
                shutil.rmtree(beside, ignore_errors=True)
        return self._made({"name": name}, make)

    def _made(self, args, make):
        """make(cue, folder), then the answer of do_oeffnen."""
        name = _text(args, "name").strip()
        folder = os.path.join(self._setting("strecken"), store.folder_name(name))
        if args.get("mod_id"):
            mod_id = _text(args, "mod_id")
            if not project.MOD_ID.fullmatch(mod_id):
                raise Refused(T("Die Mod-ID darf nur a–z, 0–9 und dazwischen Punkt, Strich und Unterstrich haben."))
            if mod_id in self._ids():
                raise Refused(T("Die Mod-ID %s hat schon eine andere Strecke.") % mod_id)
        else:
            mod_id = self._free_id(store.mod_id(name))
        if os.path.lexists(folder):
            raise Refused(T("Eine Strecke oder einen Ordner mit diesem Namen gibt es schon: %s") % folder)
        cue = self._setting("cue")
        make(cue, folder)
        p, stamp = store.load(folder, self._stock_of)
        p.name, p.mod_id = name, mod_id
        store.save(folder, p, p.state(), stamp)
        return self.do_oeffnen({"ordner": folder})

    def do_oeffnen(self, args):
        folder = self._folder(args)
        p, stamp = self._load(folder)
        state, kept = p.state(), store.backup_of(folder)
        if kept:
            p.remember(kept.pop("vonhand"))
            try:
                kept = kept if p.changed(kept["zustand"]) else None
            except ProjectError:
                kept = None
        if kept:                                            # from before there were obstacles: those of the file
            for key in "hindernisse", "deko", "bilder":
                kept["zustand"].setdefault(key, state[key])
            if "tausch" in state:
                kept["zustand"].setdefault("tausch", state["tausch"])
        return {"ordner": folder, "art": p.art, "name": p.name, "vorlage": p.j["track"],
                "strecke": self._called(p.j["track"]), "mod_id": p.mod_id, "stand": stamp, "zustand": state,
                "nur_ersatz": p.j["track"] in limits.BONUS, "notizen": p.notes, "fremd": p.foreign(), "farben": self._colours(folder, p.j),
                "form": p.shape(state), "sicherung": kept}

    def do_form(self, args):
        return dict(self._project(args)[1].shape(args.get("zustand")), nr=args.get("nr"))

    def do_bruecke(self, args):
        """The crossing with this number becomes a bridge, or its two ways change places. What is in the way is an answer
        like any other: the page shows it beside the button."""
        p, number = self._project(args)[1], args.get("nummer")
        if p.art != "neu":
            raise Refused(T("Brücken gibt es im Editor nur auf neuen Strecken."))
        try:
            made = bruecke.build(p, args.get("zustand"), number - 1 if type(number) is int else -1,
                                 args.get("tauschen") is True)
        except bruecke.BridgeError as e:
            return {"nr": args.get("nr"), "fehler": e.messages}
        return {"nr": args.get("nr"), "zustand": made}

    def do_folgen(self, args):
        folder, p, _ = self._project(args)
        out = p.follow(args.get("zustand"), self._chunk(p.j["track"]))
        room, faults = self._full(folder, p, args.get("zustand"))
        if p.art == "neu":
            out["raum"] = p.surroundings(args.get("zustand"), self._track(p.j["track"]))
        return dict(out, platz=room, fehler=faults, gueltig=not faults, speicher=p.memory(args.get("zustand")), nr=args.get("nr"))

    def do_kulisse(self, args):
        """The circuit of the game to draw, or the pictures on the ground of the template, once for every opening. Later: it takes a second."""
        p = self._project(args)[1]
        track = self._track(p.j["track"]) if p.art == "neu" else p.track or self._track(p.j["track"])
        if p.art == "neu":                          # what is round it comes with every "folgen"
            return {"stuecke": [], "texturen": kulisse.ground_textures(track) if track else [], "blicke": []}
        if track is None:
            raise Refused(T("Die Strecke steht auf der Disc, und die ist nicht lesbar. Unter „Ordner“ die Disc "
                            "prüfen."))
        ready = self._scenery.get(p.j["track"])

        def work():
            return kulisse.pieces(track, p.j, p.way.points if p.way else ()), ready or kulisse.textures(track)

        def done(got):
            self._scenery[p.j["track"]] = got[1]
            return {"stuecke": got[0], "texturen": got[1], "blicke": p.views()}
        return Later(work, done)

    def do_linie(self, args):
        """The automatic line round the obstacles, and the items beside them. It takes a second or more: Later."""
        p, state = self._project(args)[1], args.get("zustand")
        j = p.result(state)[0]
        stock = self._stock_of(j["track"])

        def done(got):
            return dict(got, nr=args.get("nr"), fehler=[p.message(m, state) for m in got["fehler"]])
        return Later(lambda: self.aside.ask(stock, j), done)

    def do_menue(self, args):
        """What the track selection of the game will show; the picture as base64 of its pixels, three bytes each."""
        folder, p, _ = self._project(args)
        state = args.get("zustand")
        j, way = p.result(state)[0], p.road(state)
        shown = menu.preview(folder, j, way, self._place(j["track"]), p.name)
        rows = shown.pop("bild")
        return dict(shown, nr=args.get("nr"), ordner=folder, bild=rows and base64.b64encode(
            bytes(c for row in rows for pixel in row for c in pixel)).decode())

    def do_menuebild(self, args):
        folder = self._folder(args)
        try:
            data = base64.b64decode(_text(args, "png"), validate=True)
        except (binascii.Error, ValueError):
            raise Refused(T("Das Bild ist nicht lesbar."))
        return {"bild": store.add_picture(folder, data)}

    # ---- own pictures, patterns, textures of the template

    def _added(self, args, add):
        """add(folder, taken) -> (name, entry). Names of the state and of the file keep their pictures."""
        folder, p, _ = self._project(args)
        there = args.get("bilder") if isinstance(args.get("bilder"), dict) else {}
        name, entry = add(folder, {**there, **p.state()["bilder"]})
        return {"stil": images.STYLE + name, "eintrag": entry}

    def do_muster(self, args):
        name = _text(args, "name")
        if name not in muster.NAMES:
            raise Refused(T("Dieses Muster gibt es nicht."))
        return self._added(args, lambda folder, taken: store.add_pattern(folder, name, taken))

    def do_bild(self, args):
        name = _text(args, "name")
        try:
            data = base64.b64decode(_text(args, "png"), validate=True)
        except (binascii.Error, ValueError):
            raise Refused(T("Das Bild ist nicht lesbar."))
        side = args.get("seite")
        if side is not None and (type(side) is not int or side not in images.SIDES):
            raise Refused(T("Die Anfrage ist unvollständig: %s fehlt.") % "seite")
        return self._added(args, lambda folder, taken: store.add_image(folder, name, data, taken, side))

    def do_bilder(self, args):
        """What own pictures look like. bilder: {name: entry} of a state."""
        folder, p, _ = self._project(args)
        entries = project._pictures(args.get("bilder"), p.state()["bilder"])
        return {"bilder": {images.STYLE + n: self._picture(folder, e) for n, e in entries.items()}}

    def do_musterbilder(self, args):
        """What the patterns look like, for the choice; nothing is put into a folder."""
        out = []
        for name in muster.NAMES:
            if name not in self._pixels:
                w, h, rows = muster.draw(name)
                self._pixels[name] = {"id": name, "b": w, "h": h, "punkte": pixels(rows)}
            out.append(self._pixels[name])
        return {"muster": out}

    def do_sammlung(self, args):
        """The page fetches a chosen picture itself and gives it back as an own one (do_bild)."""
        return {"sammlung": collection(), "raeume": stock("raeume.json"), "moebel": stock("moebel.json")}

    def do_texturen(self, args):
        """The textures of the template, from the disc of the user to the page and nowhere else. Later: it takes a second."""
        template = self._project(args)[1].j["track"]
        t = self._track(template)
        if t is None:
            raise Refused(T("Die Texturen der Vorlage stehen auf der Disc, und die ist nicht lesbar."))
        ready = self._textures.get(template)

        def work():
            on_walls = ready or trackdir.stock_tiles(t)
            return ready or [{"stil": s, "b": w, "h": h, "punkte": pixels(rows), "farbe": mean(rows), "kachel": on_walls.get(s)}
                             for s, w, h, rows in trackdir.stock_textures(t)]

        def done(got):
            self._textures[template] = got
            return {"texturen": got}
        return Later(work, done)

    def do_speichern(self, args):
        folder, p, _ = self._project(args)
        try:
            store.save(folder, p, args.get("zustand"), _text(args, "stand"), args.get("trotzdem") is True)
        except store.Conflict:
            return {"konflikt": True}
        store.drop_backup(folder)
        return {"stand": self._load(folder)[1]}

    def do_sichern(self, args):
        folder, p, stamp = self._project(args)
        if p.changed(args.get("zustand")):
            store.backup(folder, args["zustand"], stamp, p.by_hand)
        else:
            store.drop_backup(folder)
        return {}

    def do_sicherung_weg(self, args):
        store.drop_backup(self._folder(args))
        return {}

    # ---- build, install

    def do_bauen(self, args):
        folder = self._folder(args)
        if any(f == folder and not j.status()["fertig"] for f, j, _, _ in self._jobs.values()):
            raise Refused(T("Diese Strecke wird gerade schon gebaut."))
        p, stamp = self._load(folder)               # what is saved counts
        shape = p.shape(p.state())
        if not shape["gueltig"]:
            raise Refused(*(m["text"] for m in shape["fehler"]))
        faults = self._full(folder, p, p.state())[1]
        if faults:
            raise Refused(*(m["text"] for m in faults))
        self._jobs = {n: e for n, e in self._jobs.items() if e[0] != folder}
        n = secrets.token_hex(8)
        try:
            built = job.Job(self._setting("cue"), folder, p.j["track"], p.mod_id, job.VERSION, p.name)
        except ValueError as e:
            raise Refused(str(e))
        self._jobs[n] = folder, built, p, stamp
        return {"auftrag": n}

    def do_notizen(self, args):
        """What do_oeffnen said about the track, once more for a page that changes its language."""
        return {"notizen": self._project(args)[1].notes}

    @staticmethod
    def _line(p, state, line):
        """A line of the build as a message."""
        failed = isinstance(line, Text) and line.key in FAILED
        got = p.message(line.args[0] if failed else line, state)
        return dict(got, art="fehler") if failed else got

    def do_auftrag(self, args):
        entry = self._jobs.get(_text(args, "auftrag"))
        if not entry:
            raise Refused(T("Diesen Bau gibt es nicht mehr."))
        _, j, p, _ = entry
        got, state = j.status(), p.state()
        return dict(got, zeilen=[self._line(p, state, m) for m in got["zeilen"]],
                    hd_aus=bool(got["hd"]) and not job.hd_on(self._setting("spiel")))

    def _package(self, folder):
        """The package that was built from what is saved now, and the folder with its pictures in HD or None."""
        stamp = store.load(folder)[1]
        for f, j, _, built in self._jobs.values():
            got = j.status()
            if f == folder and built == stamp and got["paket"]:
                return got["paket"], got["hd"]
        raise Refused(T("Zuerst bauen: Von diesem Stand der Strecke gibt es noch kein Paket."))

    def do_installieren(self, args):
        package, hd = self._package(self._folder(args))
        game = self._setting("spiel")
        try:
            got = job.install(package, game, args.get("ersetzen") is True)
            job.install_hd(hd, game, package.split(os.sep)[-2])
            return got
        except job.Exists:
            return {"vorhanden": True}
        except ValueError as e:
            raise Refused(str(e))

    def do_datei(self, args):
        """The package that was built as one file, for the menu of the game on another device."""
        folder = self._folder(args)
        package, hd = self._package(folder)
        return {"datei": job.bundle(package, hd, self._load(folder)[0].name, os.path.join(self._setting("spiel"), "mods", "installed"))}

    def do_gebaut(self, args):
        """Whether there is a package of what is saved."""
        try:
            self._package(self._folder(args))
            return {"gebaut": True}
        except Refused:
            return {"gebaut": False}

    def do_paket(self, args):
        """Several tracks that were built in one file, in the folder of the tracks."""
        folders, name = args.get("ordner"), " ".join(_text(args, "name").split())
        if not isinstance(folders, list) or len(folders) < 2 or len({*map(str, folders)}) != len(folders):
            raise Refused(T("Mindestens zwei verschiedene Strecken wählen."))
        built = [self._package(self._folder({"ordner": f})) for f in folders]
        try:
            mod_id = store.mod_id(name).replace("mmtrack.", "mmtrack.paket.", 1)
            return {"datei": job.collect(built, self._setting("strecken"), name, mod_id,
                                         os.path.join(self._setting("spiel"), "mods", "installed"))}
        except ProjectError as e:
            raise Refused(*e.messages)
        except ValueError as e:
            raise Refused(str(e))

    def do_fahren(self, args):
        folder = self._folder(args)
        (package, hd), run = self._package(folder), os.path.join(store.config_dir(), "testspiel")
        try:
            game = play.start(self._setting("spiel"), self._setting("cue"), package, run,
                              self._open[folder][0].j["track"], hd)
        except play.PlayError as e:
            raise Refused(str(e))
        try:
            code = game.wait(self.first)            # one that cannot start ends at once
        except subprocess.TimeoutExpired:
            code = 0
        if code:
            raise Refused(T("Das Spiel ist gleich wieder ausgegangen (%d). Was es gesagt hat, steht in %s.") % (
                code, os.path.join(run, play.LOG)))
        return {"laeuft": True, "strecke": self._way(folder, self._open[folder][0]),
                "direkt": play.direct(self._setting("spiel"))}

    def _way(self, folder, p):
        """The way to the track in the menu, by the name that stands there."""
        track, name = p.j["track"], menu.wanted(p.j)[0]
        places, beside = self._place(track), menu.beside(p.j)
        if places and beside:
            places = replace(places, room=menu.LONGEST)
        if places and (beside or menu.own(p.j, folder)):
            name = menu.choose(name, places, p.name, os.path.basename(folder))[0]
        called = self._called(track)
        if beside:
            return play.way(track, name or p.name, True)
        return play.way(track, T("%s (umgebaut: %s)") % (name, called) if name and name != called else called)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True          # else every answer waits 40 ms for the page to confirm its head
    wbufsize = -1
    timeout = 60
    server_version, sys_version = "mmtrack", ""

    def log_message(self, *args):
        pass

    def _send(self, status, body, kind="application/json", close=False):
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Security-Policy", POLICY)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        if close:
            self.send_header("Connection", "close")
            self.close_connection = True
        self.end_headers()
        self.wfile.write(body)
        self.wfile.flush()

    def _json(self, status, j, close=False):
        self._send(status, json.dumps(translate(j, self._language())).encode(), close=close)

    def _language(self):
        """The language that the page wants this answer in: two pages may have two."""
        return language(self.headers.get("X-MMTrack-Sprache"))

    def _refuse(self, status, message):
        """Before the request was read: what is left of it goes away unread, as far as it is not endless."""
        try:
            left = min(int(self.headers.get("Content-Length") or 0), 4 * LARGEST)
            while left > 0:
                got = self.rfile.read(min(left, 1 << 16))
                if not got:
                    break
                left -= len(got)
        except (ValueError, OSError):
            pass
        self._json(status, {"fehler": [message]}, close=True)

    def _own_host(self):
        here = "127.0.0.1:%d" % self.server.server_address[1]
        return self.headers.get("Host") == here and self.headers.get("Origin") in (None, "http://" + here)

    def _allowed(self):
        given = (self.headers.get("X-MMTrack") or "").encode("utf-8", "replace")
        return self._own_host() and hmac.compare_digest(given, self.server.token.encode())

    def do_GET(self):
        if self.path == "/api/lebt":
            return self._live() if self._allowed() else self._refuse(403, T("Nicht erlaubt."))
        if not self._own_host():
            return self._refuse(403, T("Nicht erlaubt."))
        name = FILES.get(self.path)
        path = os.path.join(PAGE, name or "")
        example = next((e["id"] for e in examples() if e["bild"] == self.path), None) if name is None else None
        if example:
            name, path = PREVIEW, os.path.join(EXAMPLES, example, PREVIEW)
        elif name is None and self.path.startswith("/sammlung/"):
            name = next((t["id"] + ".webp" for t in collection() if t["bild"] == self.path), "")
            path = os.path.join(COLLECTION, name)
        try:
            with open(path, "rb") as fh:
                body = fh.read()
        except OSError:
            return self._refuse(404, T("Gibt es nicht."))
        self._send(200, body, KINDS[os.path.splitext(name)[1]])

    def _live(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        with self.server.page():
            try:
                while not self.server.ended.is_set():
                    self.wfile.write(b"\n")
                    self.wfile.flush()
                    self.server.ended.wait(self.server.beat)
            except OSError:
                pass

    def do_POST(self):
        if not self._allowed():
            return self._refuse(403, T("Nicht erlaubt."))
        do = getattr(self.server.editor, "do_" + self.path[5:], None) if re.fullmatch("/api/[a-z_]+", self.path) else None
        if do is None:
            return self._refuse(404, T("Gibt es nicht."))
        size = self.headers.get("Content-Length") or ""
        if not (size.isascii() and size.isdigit()):
            return self._refuse(400, T("Die Länge der Anfrage fehlt."))
        if int(size) > LARGEST:
            return self._refuse(413, T("Die Anfrage ist zu groß."))
        try:
            args = json.loads(self.rfile.read(int(size)).decode("utf-8"))
        except (ValueError, RecursionError):
            args = None
        if not isinstance(args, dict):
            return self._json(400, {"fehler": [T("Die Anfrage ist nicht lesbar.")]})
        status = 200
        try:
            with self.server.one:
                out = do(args)
            if isinstance(out, Later):
                got = out.work()
                with self.server.one:
                    out = out.done(got)
        except (Refused, ProjectError, trackdir.BuildError) as e:
            status, out = 400, {"fehler": e.messages}
        except (disc.DiscError, OSError, Gone) as e:
            status, out = 400, {"fehler": [str(e)]}
        except Exception as e:          # a mistake in here: the page says so, and the user can still save
            traceback.print_exc()
            status, out = 500, {"fehler": [T("Fehler im Editor: %s: %s") % (type(e).__name__, e)]}
        self._json(status, out)


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, token, port, beat, leave, grace):
        super().__init__(("127.0.0.1", port), Handler)
        self.token, self.beat, self.leave, self.grace = token, beat, leave, grace
        self.editor, self.one, self.ended = Editor(), threading.Lock(), threading.Event()
        self._count, self._pages, self._last = threading.Lock(), 0, time.monotonic()

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], OSError):          # a page that was closed is no error
            super().handle_error(request, client_address)

    def page(self):
        return _Page(self)

    def _watch(self):
        begun = time.monotonic()
        while not self.ended.wait(min(1, self.leave / 4)):
            now = time.monotonic()
            if self.editor.busy() or self._pages:
                with self._count:
                    self._last = now
            elif now - begun > self.grace and now - self._last > self.leave:
                self.shutdown()
                return

    def run(self):
        """Until nobody needs it any more, or shutdown."""
        threading.Thread(target=self._watch, daemon=True).start()
        try:
            self.serve_forever(poll_interval=0.1)
        finally:
            self.ended.set()
            self.editor.close()
            self.server_close()


class _Page:
    """A page that is open, for as long as the with goes."""

    def __init__(self, server):
        self._server = server

    def _add(self, n):
        with self._server._count:
            self._server._pages += n
            self._server._last = time.monotonic()

    def __enter__(self):
        self._add(1)

    def __exit__(self, *_):
        self._add(-1)


def make(token, port=0, beat=5, leave=30, grace=120):
    """beat: seconds between the signs of life to a page; leave: how long the server waits after the last page was
    closed; grace: how long for the first."""
    return Server(token, port, beat, leave, grace)


def _browse(url):
    """In a window of its own where there is a browser that can do it."""
    for name in BROWSERS:
        program = shutil.which(name)
        if program:
            try:
                subprocess.Popen([program, "--app=" + url], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
                return
            except OSError:
                pass
    webbrowser.open(url)


def serve(port=0, open_browser=True):
    token = secrets.token_urlsafe(32)
    try:
        server = make(token, port)
    except OSError as e:
        print("Fehler: Der Editor kann nicht starten: %s" % e, file=sys.stderr)
        return 2
    url = "http://127.0.0.1:%d/#%s" % (server.server_address[1], token)
    print("Strecken-Editor: %s\nEr endet von selbst, wenn das Fenster zu ist (oder mit Strg+C)." % url, flush=True)
    if open_browser:
        _browse(url)
    try:
        server.run()
    except KeyboardInterrupt:
        pass
    return 0
