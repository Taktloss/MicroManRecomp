"""Drive a track right from the editor, in a game folder of its own: links to the real one, copies of the settings, its
own memory cards. The real folder is only read."""
import os
import re
import shutil
import subprocess
import sys
import tomllib

from . import job, pack
from .store import PROGRAM
from .sprache import T

# tried with the game on 2026-12-27: these the game writes, or somebody might want them to stay as they are
COPIED = {"settings.toml", "input.ini", "keybinds.ini", "launcher-window.ini", "bios.cfg", "disc.cfg"}
LEFT_OUT = {"mods", "saves", "karten", "peerB", "psx_last_run_report.json", "overlay_captures.json",
            "overlay_captures.json.d", "psx_screenshot.png", "spiel.log",
            # of a folder the game was built in
            "generated", "CMakeFiles", "_deps", "Testing", "build.ninja", ".ninja_deps", ".ninja_log", "CMakeCache.txt",
            "cmake_install.cmake"}
CARDS, LOG = "karten", "spiel.log"
RAM8 = ((pack.RAM8_PACKAGE, pack.RAM8_FEATURE), ("psx.enhancement.8mb-ram", "8mb-ram"))
DIRECT = "mmr.direct", "direct"         # starts in a race on a circuit, in place of the menus
EXTRA = pack.EXTRA_PACKAGE, pack.EXTRA_FEATURE        # its option start: the circuit that DIRECT goes to
SPEED = "psx.enhancement.cd-speed", "cd-speed"
# the circuits in the order of the table in the game: the option of DIRECT counts them
TRACKS = ("BATH", "JETSKI", "DARKROOM", "GREENHOU", "FIGEIGHT", "FLYONBEE", "HANDHURD", "CROQUET", "SLICDICE", "TOYSWEEP",
          "KIDPARTY", "DIY", "CONSOLE", "SK8BOARD", "RUNONCAR", "DOMESTIC", "OPERATIN", "FROZENPO", "RAMPSTEP", "BATHROOM",
          "STUDENT", "LASER", "TRAIN1", "FLUME", "ROLLERCO", "WEBWARS", "WARGAME", "RESTAURA", "NURSERY", "SCALECTR",
          "SCAFFOLD", "BARBEQUE", "RATMAZE1", "JAP", "TURBOTUR", "TRAIN2", "RATMAZE2", "BONUS1", "BONUS2", "BONUS3",
          "BONUS4")
WAY = T("Im Spiel: TIME-TRIAL, Figur wählen, beim zweiten Spieler NO, TT FREE PLAY, dann %s.")
WAYS = {
    "RATMAZE1": T("Im Spiel: TIME-TRIAL, Figur wählen, beim zweiten Spieler NO, TT FREE PLAY, dann MICE N EASY (ist "
                  "schon ausgewählt)."),
    "SLICDICE": T("Im Spiel: TIME-TRIAL, Figur wählen, beim zweiten Spieler NO, TT FREE PLAY, dann BLADE RUNNERS "
                  "(dritte Reihe über MICE N EASY, ganz links)."),
    "TOYSWEEP": T("Im Spiel: TIME-TRIAL, Figur wählen, beim zweiten Spieler NO, TT FREE PLAY, dann ALL OVER THE SHOP "
                  "(dritte Reihe über MICE N EASY, zweite von links)."),
    "DIY": T("Im Spiel: TIME-TRIAL, Figur wählen, beim zweiten Spieler NO, TT FREE PLAY, dann BLUEPRINT SPRINT (dritte "
             "Reihe über MICE N EASY, ganz rechts)."),
    "SK8BOARD": T("Im Spiel: TIME-TRIAL, Figur wählen, beim zweiten Spieler NO, TT FREE PLAY, dann HALF PIPE DREAM "
                  "(oberste Reihe, zweite von links)."),
}


BESIDE = T("%s auf der zweiten Seite (L1 oder R1)")


def way(track, name, beside=False):
    """How to get to a circuit in the menu of the game. name: the one it has there. beside: on the second page."""
    if beside:
        return WAY % (BESIDE % name)
    return WAYS.get(track) or WAY % name


_games = []                 # subprocess.Popen


class PlayError(Exception):
    pass


# ---- mods/state.toml

def _set(part, key, value):
    """A table as text with key = value in it."""
    line = "%s = %s" % (key, value)
    new, n = re.subn(r"(?m)^\s*%s\s*=.*$" % key, lambda _: line, part, count=1)
    return new if n else part.rstrip("\n") + "\n" + line + "\n\n"


def state_for(text, mod_id, feature, ram8, track=None, place=None):
    """mods/state.toml (text, "" for none) with this circuit switched on and every other one off. All else stays.
    track: the game is to start right on this circuit, and to load faster. place: of a circuit beside the originals."""
    values = {} if track is None else {DIRECT: {"track": TRACKS.index(track)}, SPEED: {"multiplier": 8}}
    if place is not None:
        values[EXTRA] = {"start": place if track is not None else 0}
    try:
        return _state(text, mod_id, feature, ram8, values)
    except (tomllib.TOMLDecodeError, AttributeError, TypeError):
        return _state("", mod_id, feature, ram8, values)


def _values(part, values):
    """The table [feature.values] with these options in it, all of them texts (serialize_state, mod_packages.cpp)."""
    for k, v in values.items():
        part = _set(part, k, '"%s"' % v)
    return part


def _state(text, mod_id, feature, ram8, values):
    tomllib.loads(text)
    wanted = [(mod_id, feature), *(RAM8 if ram8 else ()), *values]
    open_ = {}                                          # options of the feature before that are not written yet
    packages, features, out = set(), set(), []
    textures = False
    for part in re.split(r"(?m)^(?=\[)", text):
        if textures and part.startswith("[feature.resources]"):
            continue                                    # the test folder has one of its own (_textures)
        if open_:
            if part.startswith("[feature.values]"):
                out.append(_values(part, open_))
                open_ = {}
                continue
            out.append(_values("[feature.values]\n", open_))
            open_ = {}
        if part.startswith("[[package]]"):
            i = tomllib.loads(part)["package"][0].get("id")
            packages.add(i)
            if i == mod_id:
                part = _set(part, "version", '"1.0.0"')
        elif part.startswith("[[feature]]"):
            e = tomllib.loads(part)["feature"][0]
            key = e.get("package_id"), e.get("id")
            textures = key == job.TEXTURES
            if key in wanted:
                features.add(key)
                part = _set(part, "enabled", "true")
                open_ = values.get(key, {})
            elif key[1].startswith(("circuit-", pack.EXTRA_CIRCUIT)):       # one of several in a package has more behind it
                part = _set(part, "enabled", "false")
        out.append(part)
    if open_:
        out.append(_values("\n[feature.values]\n", open_))
    out = "".join(out).rstrip("\n") or "format_version = 2"
    for i, _ in wanted:
        if i not in packages:
            out += '\n\n[[package]]\nid = "%s"\nversion = "1.0.0"' % i
    for key in wanted:
        if key not in features:
            out += '\n\n[[feature]]\npackage_id = "%s"\nid = "%s"\nenabled = true' % key
            if key in values:
                out += "\n" + _values("[feature.values]\n", values[key]).rstrip("\n")
    out += "\n"
    tomllib.loads(out)
    return out


# ---- the folder

def _link(source, goal):
    try:
        os.symlink(source, goal)
    except OSError:                                     # Windows without the right to do so
        (shutil.copytree if os.path.isdir(source) else shutil.copy2)(source, goal)


def _clear(folder, keep):
    for e in list(os.scandir(folder)):
        if e.name in keep:
            continue
        if e.is_dir(follow_symlinks=False):
            shutil.rmtree(e.path)                       # does not follow links either
        else:
            os.unlink(e.path)


def direct(game_dir):
    """Whether this game can start right on a circuit: the build puts the package and its plugin there together."""
    return os.path.isdir(os.path.join(game_dir, "mods", "bundled", DIRECT[0]))


def _textures(game, own, hd_dir):
    """The texture folder of the player in mods of the test folder, with the pictures of hd_dir in place of those that
    were installed for tracks. The game does not look into linked folders, so every file is linked."""
    packs = os.path.join(own, "texture-packs")
    root = os.path.join(packs, pack.GAME_ID)
    os.makedirs(root)
    there = os.path.join(game, "mods", "texture-packs")
    for e in os.scandir(there) if os.path.isdir(there) else ():
        if e.name != pack.GAME_ID:
            _link(e.path, os.path.join(packs, e.name))
    real, replacements = job.textures(game)
    for e in os.scandir(real) if os.path.isdir(real) else ():
        if e.name in ("config.yaml", "dumps"):          # what the game reads and writes there
            _link(e.path, os.path.join(root, e.name))
    goal, installed = os.path.join(root, "replacements"), os.path.join(replacements, job.OWN)
    os.makedirs(goal)
    new = job.large(hd_dir)
    for d, folders, files in os.walk(replacements):
        folders[:] = [n for n in folders if os.path.join(d, n) != installed]
        here = os.path.normpath(os.path.join(goal, os.path.relpath(d, replacements)))
        os.makedirs(here, exist_ok=True)
        for n in files:
            if n not in new:                            # where the game finds a name twice it shows neither
                _link(os.path.join(d, n), os.path.join(here, n))
    for n in new:
        os.makedirs(os.path.join(goal, job.OWN), exist_ok=True)
        shutil.copy2(os.path.join(hd_dir, n), os.path.join(goal, job.OWN, n))       # it may be built anew meanwhile


def prepare(game_dir, package_dir, run_dir, track=None, hd=None):
    """Makes the folder anew, except for its memory cards. package_dir: .../<id>/<version>. track: to start on.
    hd: the folder with the pictures of the track in full size."""
    game, run = os.path.realpath(game_dir), os.path.realpath(run_dir)
    if os.path.commonpath([game, run]) in (game, run):
        raise PlayError(T("Der Testordner darf nicht im Spielordner liegen und ihn nicht enthalten: %s") % run)
    mod_id, version = package_dir.split(os.sep)[-2:]
    with open(os.path.join(package_dir, "manifest.toml"), "rb") as fh:
        manifest = tomllib.load(fh)
    if job.needs_newer_game(manifest, game):
        raise PlayError(job.NEWER)
    os.makedirs(os.path.join(run, CARDS), exist_ok=True)
    _clear(run, {CARDS})
    for e in os.scandir(game):
        if e.name in COPIED:
            shutil.copy2(e.path, os.path.join(run, e.name))
        elif e.name not in LEFT_OUT:
            _link(e.path, os.path.join(run, e.name))
    mods, own = os.path.join(game, "mods"), os.path.join(run, "mods")
    os.makedirs(os.path.join(own, "installed"))
    text = ""
    for e in os.scandir(mods):
        if e.name == "state.toml":
            with open(e.path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        elif e.name not in ("installed", "texture-packs") and not e.name.startswith("."):
            _link(e.path, os.path.join(own, e.name))
    if os.path.isdir(os.path.join(mods, "installed")):
        for e in os.scandir(os.path.join(mods, "installed")):
            if e.name != mod_id:
                _link(e.path, os.path.join(own, "installed", e.name))
    shutil.copytree(package_dir, os.path.join(own, "installed", mod_id, version))   # it may be built anew meanwhile
    _textures(game, own, hd)
    place = next((int(p["id"].rsplit(".", 1)[1]) for p in manifest.get("plugin", [])
                  if p["id"].startswith(pack.EXTRA_PACKAGE + ".")), None)
    ram8 = any(r.get("package") == pack.RAM8_PACKAGE for r in manifest.get("requirement", []))
    with open(os.path.join(own, "state.toml"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(state_for(text, mod_id, manifest["feature"][0]["id"], ram8, track if direct(game) else None, place))


# ---- the game

def running(run_dir):
    """Whether a game runs in the folder, on Linux also one that an editor before this one started."""
    _games[:] = [p for p in _games if p.poll() is None]
    if _games:
        return True
    run = os.path.realpath(run_dir)
    for pid in filter(str.isdigit, os.listdir("/proc") if sys.platform == "linux" else ()):
        try:
            with open("/proc/%s/cmdline" % pid, "rb") as fh:
                if os.readlink("/proc/%s/cwd" % pid) == run and PROGRAM.encode() in fh.read():
                    return True
        except OSError:
            pass
    return False


def start(game_dir, cue, package_dir, run_dir, track=None, hd=None):
    """Prepares the folder and starts the game in it. It goes on when the editor ends."""
    if running(run_dir):
        raise PlayError(T("Das Spiel läuft noch. Erst schließen, dann neu fahren."))
    prepare(game_dir, package_dir, run_dir, track, hd)
    with open(os.path.join(run_dir, LOG), "wb") as log:
        p = subprocess.Popen(
            [os.path.join(run_dir, PROGRAM), "--no-launcher", "--game", "game.toml", "--disc", cue, "--memcard-dir",
             os.path.join(run_dir, CARDS)], cwd=run_dir, stdin=subprocess.DEVNULL, stdout=log,
            stderr=subprocess.STDOUT, start_new_session=True)
    _games.append(p)
    return p
