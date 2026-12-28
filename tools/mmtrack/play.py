"""Drive a track right from the editor, in a game folder of its own: links to the real one, copies of the settings, its
own memory cards. The real folder is only read."""
import os
import re
import shutil
import subprocess
import sys
import tomllib

from . import pack
from .store import PROGRAM

# tried with the game on 2026-12-27: these the game writes, or somebody might want them to stay as they are
COPIED = {"settings.toml", "input.ini", "keybinds.ini", "launcher-window.ini", "bios.cfg", "disc.cfg"}
LEFT_OUT = {"mods", "saves", "karten", "peerB", "psx_last_run_report.json", "overlay_captures.json",
            "overlay_captures.json.d", "psx_screenshot.png", "spiel.log",
            # of a folder the game was built in
            "generated", "CMakeFiles", "_deps", "Testing", "build.ninja", ".ninja_deps", ".ninja_log", "CMakeCache.txt",
            "cmake_install.cmake"}
CARDS, LOG = "karten", "spiel.log"
RAM8 = ((pack.RAM8_PACKAGE, pack.RAM8_FEATURE), ("psx.enhancement.8mb-ram", "8mb-ram"))
WAY = "Im Spiel: TIME-TRIAL, Figur wählen, beim zweiten Spieler NO, TT FREE PLAY, dann "
WAYS = {
    "RATMAZE1": WAY + "MICE N EASY (ist schon ausgewählt).",
    "SLICDICE": WAY + "BLADE RUNNERS (dritte Reihe über MICE N EASY, ganz links).",
    "TOYSWEEP": WAY + "ALL OVER THE SHOP (dritte Reihe über MICE N EASY, zweite von links).",
    "DIY": WAY + "BLUEPRINT SPRINT (dritte Reihe über MICE N EASY, ganz rechts).",
    "SK8BOARD": WAY + "HALF PIPE DREAM (oberste Reihe, zweite von links).",
}


def way(track, name):
    """How to get to a circuit in the menu of the game. name: the one it has there."""
    return WAYS.get(track) or WAY + "%s." % name


_games = []                 # subprocess.Popen


class PlayError(Exception):
    pass


# ---- mods/state.toml

def _set(part, key, value):
    """A table as text with key = value in it."""
    line = "%s = %s" % (key, value)
    new, n = re.subn(r"(?m)^\s*%s\s*=.*$" % key, lambda _: line, part, count=1)
    return new if n else part.rstrip("\n") + "\n" + line + "\n\n"


def state_for(text, mod_id, feature, ram8):
    """mods/state.toml (text, "" for none) with this circuit switched on and every other one off. All else stays."""
    try:
        return _state(text, mod_id, feature, ram8)
    except (tomllib.TOMLDecodeError, AttributeError, TypeError):
        return _state("", mod_id, feature, ram8)


def _state(text, mod_id, feature, ram8):
    tomllib.loads(text)
    wanted = [(mod_id, feature), *(RAM8 if ram8 else ())]
    packages, features, out = set(), set(), []
    for part in re.split(r"(?m)^(?=\[)", text):
        if part.startswith("[[package]]"):
            i = tomllib.loads(part)["package"][0].get("id")
            packages.add(i)
            if i == mod_id:
                part = _set(part, "version", '"1.0.0"')
        elif part.startswith("[[feature]]"):
            e = tomllib.loads(part)["feature"][0]
            key = e.get("package_id"), e.get("id")
            if key in wanted:
                features.add(key)
                part = _set(part, "enabled", "true")
            elif key[1].startswith("circuit-"):
                part = _set(part, "enabled", "false")
        out.append(part)
    out = "".join(out).rstrip("\n") or "format_version = 2"
    for i, _ in wanted:
        if i not in packages:
            out += '\n\n[[package]]\nid = "%s"\nversion = "1.0.0"' % i
    for key in wanted:
        if key not in features:
            out += '\n\n[[feature]]\npackage_id = "%s"\nid = "%s"\nenabled = true' % key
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


def prepare(game_dir, package_dir, run_dir):
    """Makes the folder anew, except for its memory cards. package_dir: .../<id>/<version>."""
    game, run = os.path.realpath(game_dir), os.path.realpath(run_dir)
    if os.path.commonpath([game, run]) in (game, run):
        raise PlayError("Der Testordner darf nicht im Spielordner liegen und ihn nicht enthalten: %s" % run)
    mod_id, version = package_dir.split(os.sep)[-2:]
    with open(os.path.join(package_dir, "manifest.toml"), "rb") as fh:
        manifest = tomllib.load(fh)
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
        elif e.name != "installed" and not e.name.startswith("."):
            _link(e.path, os.path.join(own, e.name))
    if os.path.isdir(os.path.join(mods, "installed")):
        for e in os.scandir(os.path.join(mods, "installed")):
            if e.name != mod_id:
                _link(e.path, os.path.join(own, "installed", e.name))
    shutil.copytree(package_dir, os.path.join(own, "installed", mod_id, version))   # it may be built anew meanwhile
    ram8 = any(r.get("package") == pack.RAM8_PACKAGE for r in manifest.get("requirement", []))
    with open(os.path.join(own, "state.toml"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(state_for(text, mod_id, manifest["feature"][0]["id"], ram8))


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


def start(game_dir, cue, package_dir, run_dir):
    """Prepares the folder and starts the game in it. It goes on when the editor ends."""
    if running(run_dir):
        raise PlayError("Das Spiel läuft noch. Erst schließen, dann neu fahren.")
    prepare(game_dir, package_dir, run_dir)
    with open(os.path.join(run_dir, LOG), "wb") as log:
        p = subprocess.Popen(
            [os.path.join(run_dir, PROGRAM), "--no-launcher", "--game", "game.toml", "--disc", cue, "--memcard-dir",
             os.path.join(run_dir, CARDS)], cwd=run_dir, stdin=subprocess.DEVNULL, stdout=log,
            stderr=subprocess.STDOUT, start_new_session=True)
    _games.append(p)
    return p
