"""Build a track folder in a process of its own, as the command line does it, and install the package."""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import tomllib

from .project import MOD_ID

VERSION = "1.0.0"
REPOSITORY = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = "paket"               # in the track folder


class Exists(Exception):
    """A package with this ID is installed already."""


def _below(root, mod_id, version):
    """The folder of a package, which gets deleted and replaced: ValueError where it would be somewhere else."""
    goal = os.path.join(root, mod_id, version)
    if not MOD_ID.fullmatch(mod_id) or os.path.realpath(goal) != os.path.join(os.path.realpath(root), mod_id, version):
        raise ValueError("Der Paketordner %s liegt nicht in %s; dort wird nichts gebaut oder ersetzt." % (goal, root))
    return goal


def command(cue, folder, vorlage, mod_id, version, name):
    return [sys.executable, "-m", "tools.mmtrack", "pack", cue, vorlage, folder, "--out=" + os.path.join(folder, OUT),
            "--id=" + mod_id, "--version=" + version, "--name=" + name]


class Job:
    """mmtrack pack for a folder. The package that was there before goes first: after a failure there is none."""

    def __init__(self, cue, folder, vorlage, mod_id, version, name):
        self._package = _below(os.path.join(folder, OUT), mod_id, version)
        if os.path.isdir(self._package):
            shutil.rmtree(self._package)
        self._lines, self._done = [], None
        self._process = subprocess.Popen(
            command(cue, folder, vorlage, mod_id, version, name), cwd=REPOSITORY, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
            env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1"),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        threading.Thread(target=self._listen, daemon=True).start()

    def _listen(self):
        with self._process.stdout as out:
            for line in out:
                if line.strip():
                    self._lines.append(line.rstrip())
        self._done = self._process.wait() == 0 and os.path.isfile(os.path.join(self._package, "manifest.toml"))

    def status(self):
        done = self._done
        return {"fertig": done is not None, "ok": bool(done), "zeilen": list(self._lines),
                "paket": self._package if done else None}

    def stop(self):
        if self._process.poll() is None:
            self._process.terminate()


def _toml(path):
    try:
        with open(path, "rb") as fh:
            return tomllib.load(fh)
    except (OSError, ValueError):
        return {}


def _features(j):
    found = j.get("feature")
    return [f for f in found if isinstance(f, dict)] if isinstance(found, list) else []


def install(package, game_dir, replace=False):
    """Copies a package <id>/<version> into the game. {"ordner", "ersetzt_strecke": the IDs of other packages that are
    switched on and change the same circuit}. Exists where one is there and replace is not set."""
    mod_id, version = package.split(os.sep)[-2:]
    mods = os.path.join(game_dir, "mods")
    installed = os.path.join(mods, "installed")
    goal = _below(installed, mod_id, version)
    if os.path.lexists(os.path.join(installed, mod_id)) and not replace:
        raise Exists(mod_id)
    os.makedirs(os.path.dirname(goal), exist_ok=True)
    beside = tempfile.mkdtemp(prefix=".mmtrack-", dir=mods)         # the game never sees half a package
    try:
        shutil.copytree(package, os.path.join(beside, "neu"))
        if os.path.lexists(goal):
            os.rename(goal, os.path.join(beside, "alt"))
        os.rename(os.path.join(beside, "neu"), goal)
    finally:
        shutil.rmtree(beside, ignore_errors=True)
    own = {f.get("id") for f in _features(_toml(os.path.join(goal, "manifest.toml")))}
    others = {f.get("package_id") for f in _features(_toml(os.path.join(mods, "state.toml")))
              if f.get("enabled") is True and f.get("id") in own}
    return {"ordner": goal, "ersetzt_strecke": sorted(
        i for i in others if isinstance(i, str) and i != mod_id and os.path.isdir(os.path.join(installed, i)))}
