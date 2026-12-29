"""Build a track folder in a process of its own, as the command line does it, and install the package."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import tomllib
import zipfile

from . import pack
from .pack import GAME_ID
from .project import MOD_ID
from .sprache import PASS_ON, T, unpacked

VERSION = "1.0.0"
REPOSITORY = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = "paket"               # in the track folder
HD = "-hd"                  # behind the ID: the folder with the pictures of the track in full size, beside the package
TEXTURES = "psx.enhancement.hd-textures", "hd-textures"
OWN = "mmtrack"             # in the replacements of the game: what install_hd puts there
LIST = "mmtrack.json"       # beside the replacements: {"strecken": {ID: [files in OWN]}}
_LARGE = re.compile(r"texupload-[\w-]+\.png\Z", re.ASCII)


class Exists(Exception):
    """A package with this ID is installed already."""


def _below(root, mod_id, version):
    """The folder of a package, which gets deleted and replaced: ValueError where it would be somewhere else."""
    goal = os.path.join(root, mod_id, version)
    if not MOD_ID.fullmatch(mod_id) or os.path.realpath(goal) != os.path.join(os.path.realpath(root), mod_id, version):
        raise ValueError(T("Der Paketordner %s liegt nicht in %s; dort wird nichts gebaut oder ersetzt.")
                % (goal, root))
    return goal


def command(cue, folder, vorlage, mod_id, version, name):
    return [sys.executable, "-m", "tools.mmtrack", "pack", cue, vorlage, folder, "--out=" + os.path.join(folder, OUT),
            "--id=" + mod_id, "--version=" + version, "--name=" + name]


class Job:
    """mmtrack pack for a folder. The package that was there before goes first: after a failure there is none."""

    def __init__(self, cue, folder, vorlage, mod_id, version, name):
        self._package = _below(os.path.join(folder, OUT), mod_id, version)
        self._hd = os.path.join(folder, OUT, mod_id + HD)
        for there in (self._package, self._hd):
            if os.path.islink(there):
                os.unlink(there)
            elif os.path.isdir(there):
                shutil.rmtree(there)
        self._lines, self._done = [], None
        self._process = subprocess.Popen(
            command(cue, folder, vorlage, mod_id, version, name), cwd=REPOSITORY, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
            env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", **{PASS_ON: "1"}),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        threading.Thread(target=self._listen, daemon=True).start()

    def _listen(self):
        with self._process.stdout as out:
            for line in out:
                if line.strip():
                    self._lines.append(unpacked(line.rstrip()))
        self._done = self._process.wait() == 0 and os.path.isfile(os.path.join(self._package, "manifest.toml"))

    def status(self):
        done = self._done
        return {"fertig": done is not None, "ok": bool(done), "zeilen": list(self._lines),
                "paket": self._package if done else None, "hd": self._hd if done and os.path.isdir(self._hd) else None}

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


PLACE = re.compile(r'(?m)^id = "%s\.(\d\d)"$' % re.escape(pack.EXTRA_PACKAGE))


NEWER = T("Für die zweite Seite der Streckenwahl braucht es eine neuere Fassung des Spiels. Das Spiel neu bauen oder den Haken „Zusätzlich zu den Originalen“ wegnehmen.")
FULL = T("Alle %d Plätze für zusätzliche Strecken sind belegt. Erst im Spiel eine löschen.") % pack.PLACES


def _places(installed, but=None):
    """{place on the second page: ID} of the installed packages with a circuit beside the originals."""
    out = {}
    for e in os.scandir(installed) if os.path.isdir(installed) else ():
        for v in os.scandir(e.path) if e.name != but and not e.name.startswith(".") and e.is_dir() else ():
            try:
                with open(os.path.join(v.path, "manifest.toml"), encoding="utf-8") as fh:
                    out.update((int(n), e.name) for n in PLACE.findall(fh.read()))
            except (OSError, ValueError):
                pass
    return out


def free_place(installed, mod_id):
    """The place of this package on the second page: the one it has there, else the first free one, None where all
    are taken."""
    taken = _places(installed, mod_id)
    had = [n for n, i in _places(installed).items() if i == mod_id and n not in taken]
    return next(iter(had or [n for n in range(1, pack.PLACES + 1) if n not in taken]), None)


def _on_free_place(package, installed, mod_id):
    """Gives a copied package with a circuit beside the originals the place that it had, else the first free one."""
    path = os.path.join(package, "manifest.toml")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    if not PLACE.search(text):
        return
    free = free_place(installed, mod_id)
    if not free:
        raise ValueError(FULL)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(PLACE.sub('id = "%s"' % pack.extra_id(free), text))


def needs_newer_game(manifest, game_dir):
    """Whether this package is for the second page of the track selection and the game does not have one yet."""
    return any(str(f.get("id")).startswith(pack.EXTRA_CIRCUIT) for f in _features(manifest)) and not os.path.isdir(
        os.path.join(game_dir, "mods", "bundled", pack.EXTRA_PACKAGE))


def install(package, game_dir, replace=False):
    """Copies a package <id>/<version> into the game. {"ordner", "ersetzt_strecke": the IDs of other packages that are
    switched on and change the same circuit}. Exists where one is there and replace is not set. A circuit beside the
    originals gets a place of its own; ValueError where there is none left."""
    mod_id, version = package.split(os.sep)[-2:]
    mods = os.path.join(game_dir, "mods")
    installed = os.path.join(mods, "installed")
    goal = _below(installed, mod_id, version)
    if os.path.lexists(os.path.join(installed, mod_id)) and not replace:
        raise Exists(mod_id)
    if needs_newer_game(_toml(os.path.join(package, "manifest.toml")), game_dir):
        raise ValueError(NEWER)
    os.makedirs(mods, exist_ok=True)
    beside = tempfile.mkdtemp(prefix=".mmtrack-", dir=mods)         # the game never sees half a package
    try:
        shutil.copytree(package, os.path.join(beside, "neu"))
        _on_free_place(os.path.join(beside, "neu"), installed, mod_id)
        os.makedirs(os.path.dirname(goal), exist_ok=True)
        if os.path.lexists(goal):
            os.rename(goal, os.path.join(beside, "alt"))
        os.rename(os.path.join(beside, "neu"), goal)
    finally:
        shutil.rmtree(beside, ignore_errors=True)
    own = {f.get("id") for f in _features(_toml(os.path.join(goal, "manifest.toml")))} - {pack.EXTRA_CIRCUIT}
    others = {f.get("package_id") for f in _features(_toml(os.path.join(mods, "state.toml")))
              if f.get("enabled") is True and f.get("id") in own}
    return {"ordner": goal, "ersetzt_strecke": sorted(
        i for i in others if isinstance(i, str) and i != mod_id and os.path.isdir(os.path.join(installed, i)))}


# ---- the package as one file

_RESERVED = re.compile(r"(?:con|prn|aux|nul|com\d|lpt\d)(?:\..*)?\Z", re.IGNORECASE)


def file_name(name, mod_id):
    """The name of the file for a track of this name, one that Windows and Android take as well."""
    name = " ".join(re.sub(r'[\\/:*?"<>|\x00-\x1f\x7f]', " ", name).split()).strip(" .")[:60].strip(" .")
    return (mod_id if not name or _RESERVED.match(name) else name) + ".psxmod"


def bundle(package, hd_dir, name, installed):
    """Packs a package <id>/<version> and its pictures into one file beside it, for the menu of the game on another
    device; gives its path. A circuit beside the originals gets a place that is free in this game: the app chooses
    one itself, the game on the PC takes the one that is written there. The same input gives the same bytes. It holds
    data of the disc, like the package itself."""
    out, mod_id = os.path.dirname(os.path.dirname(package)), os.path.basename(os.path.dirname(package))
    files = {}
    for folder, _, names in os.walk(package):
        for n in names:
            path = os.path.join(folder, n)
            files[os.path.relpath(path, package).replace(os.sep, "/")] = path
    files.update(("hd/" + n, os.path.join(hd_dir, n)) for n in large(hd_dir))
    with open(files["manifest.toml"], encoding="utf-8") as fh:
        text = fh.read()
    free = free_place(installed, mod_id)
    if free:
        text = PLACE.sub('id = "%s"' % pack.extra_id(free), text)
    return _zipped(os.path.join(out, file_name(name, mod_id)), text, files)


MOST_FILES, MOST_BYTES = 4096, 256 << 20         # that the menu of the game unpacks


def collect(tracks, out, name, mod_id, installed):
    """Packs several tracks [(package, hd_dir)] into one file in the folder out; gives its path. Each is a feature of its
    own, so each is switched on by itself; its ID comes from the track, so it stays switched on when the file is made
    again. ValueError where they do not go together. A picture that several tracks have is in it once."""
    if not MOD_ID.fullmatch(mod_id):
        raise ValueError(mod_id)
    taken = set(_places(installed, mod_id))
    free = iter([n for n in range(1, pack.PLACES + 1) if n not in taken])
    head, target, parts, files, features = None, None, [], {}, set()
    for package, hd_dir in tracks:
        track_id = os.path.basename(os.path.dirname(package))
        with open(os.path.join(package, "manifest.toml"), encoding="utf-8") as fh:
            top, _, body = fh.read().partition("[[feature]]\n")
        whole = tomllib.loads(top + "[[feature]]\n" + body)
        if target not in (None, whole["target"]):
            raise ValueError(T("Die Strecken sind für verschiedene Discs gebaut. Erst alle neu bauen."))
        head, target = head or top, whole["target"]
        old = whole["feature"][0]["id"]
        new = "%s-%s" % (old, track_id[:80].rstrip(".")) if old == pack.EXTRA_CIRCUIT else old
        if new in features:
            raise ValueError(T("Zwei der Strecken ersetzen dieselbe Strecke des Spiels, davon geht nur eine: %s")
                             % whole["feature"][0]["name"])
        features.add(new)
        body = "[[feature]]\n" + body.replace('id = "%s"\n' % old, 'id = "%s"\n' % new, 1)
        body = body.replace('\nfeature = "%s"\n' % old, '\nfeature = "%s"\n' % new)
        body = re.sub(r'(?m)^(default|file) = "assets/', lambda m: '%s = "assets/%s/' % (m[1], track_id), body)
        if PLACE.search(body):
            place = next(free, None)
            if not place:
                raise ValueError(FULL)
            body = PLACE.sub('id = "%s"' % pack.extra_id(place), body)
        parts.append(body.rstrip("\n") + "\n")
        assets = os.path.join(package, "assets")
        files.update(("assets/%s/%s" % (track_id, n), os.path.join(assets, n)) for n in os.listdir(assets))
        for n in large(hd_dir):
            files.setdefault("hd/" + n, os.path.join(hd_dir, n))
    for key, value in ("id", mod_id), ("name", name), ("description", "Several circuits. Built locally from your own disc; for "
                                                       "personal use. Netplay: every player needs the identical package."):
        head = re.sub("(?m)^%s = .*$" % key, lambda _: "%s = %s" % (key, pack._q(value)), head, count=1)
    if len(files) >= MOST_FILES or sum(map(os.path.getsize, files.values())) > MOST_BYTES:
        raise ValueError(T("Das wird für eine Datei zu groß. Weniger Strecken nehmen."))
    return _zipped(os.path.join(out, file_name(name, mod_id)), head + "\n".join(parts), files)


def _zipped(goal, manifest, files):
    """Writes the file goal with this manifest and files {name in it: path}: all of it or nothing."""
    files = {n: p for n, p in files.items() if n != "manifest.toml"}
    with tempfile.NamedTemporaryFile(dir=os.path.dirname(goal), prefix=".mmtrack-", delete=False) as fh:
        try:
            with zipfile.ZipFile(fh, "w", zipfile.ZIP_DEFLATED) as z:
                for n in ["manifest.toml", *sorted(files)]:
                    if n in files:
                        with open(files[n], "rb") as part:
                            data = part.read()
                    else:
                        data = manifest.encode()
                    entry = zipfile.ZipInfo(n)              # with a fixed date
                    entry.compress_type, entry.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
                    z.writestr(entry, data)
        except BaseException:
            os.unlink(fh.name)
            raise
    os.chmod(fh.name, 0o644)
    os.replace(fh.name, goal)
    return goal


# ---- pictures in full size

def _hd_feature(game_dir):
    features = _features(_toml(os.path.join(game_dir, "mods", "state.toml")))
    return next((f for f in features if (f.get("package_id"), f.get("id")) == TEXTURES), {})


def hd_on(game_dir):
    """Whether the player has switched on the HD textures."""
    return _hd_feature(game_dir).get("enabled") is True


def textures(game_dir):
    """(the texture folder of the game, the replacements in it): the one chosen in the menu, or that of the game."""
    chosen = _hd_feature(game_dir).get("resources")
    chosen = chosen.get("pack") if isinstance(chosen, dict) else None
    root = os.path.join(game_dir, chosen) if isinstance(chosen, str) and chosen else os.path.join(
        game_dir, "mods", "texture-packs", GAME_ID)
    root = os.path.normpath(root)
    if os.path.basename(root).lower() == "replacements":            # the game takes both (duckstation_texture_pack.cpp)
        return os.path.dirname(root), root
    return root, os.path.join(root, "replacements")


def large(hd_dir):
    """The names of the pictures in such a folder."""
    return sorted(n for n in os.listdir(hd_dir) if _LARGE.match(n)) if hd_dir and os.path.isdir(hd_dir) else []


def elsewhere(replacements):
    """The names of the files in it that did not come from here. Where the game finds a name twice it shows neither."""
    own = os.path.join(replacements, OWN)
    return {n for d, _, names in os.walk(replacements) if os.path.relpath(d, own).split(os.sep)[0] == os.pardir
            for n in names}


def install_hd(hd_dir, game_dir, mod_id):
    """The pictures of this track, in place of those it had, into the replacements of the game; how many. hd_dir: None
    for a track without. A picture that several tracks have lies there once, and goes with the last of them. Files that
    are not in LIST are not ours: they are neither replaced nor deleted. Tracks that are no longer installed count no
    more."""
    root, replacements = textures(game_dir)
    folder, listed = os.path.join(replacements, OWN), os.path.join(root, LIST)
    names = large(hd_dir)
    try:
        with open(listed, encoding="utf-8") as fh:
            tracks = json.load(fh)["strecken"]
        tracks = {k: [n for n in v if isinstance(n, str) and _LARGE.match(n)] for k, v in tracks.items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        tracks = {mod_id: [n for n in names if os.path.isfile(os.path.join(folder, n))]} if names else {}   # the list is lost
    if not names and mod_id not in tracks:
        return 0
    ours = {n for v in tracks.values() for n in v}
    os.makedirs(folder, exist_ok=True)
    names = [n for n in names if n in ours or not os.path.lexists(os.path.join(folder, n))]
    tracks[mod_id], foreign = names, elsewhere(replacements)
    tracks = {k: [n for n in v if n not in foreign] for k, v in tracks.items()
              if k == mod_id or os.path.isdir(os.path.join(game_dir, "mods", "installed", k))}
    names, tracks = tracks[mod_id], {k: v for k, v in tracks.items() if v}
    needed = {n for v in tracks.values() for n in v}
    text = json.dumps({"strecken": {k: tracks[k] for k in sorted(tracks)}}, indent=1)
    if ours - needed:
        write = dict(tracks, **{mod_id: sorted({*names, *(ours - needed)})})    # after a crash they are still known
        _replace(listed, json.dumps({"strecken": write}).encode())
    else:
        _replace(listed, text.encode())
    for n in names:
        with open(os.path.join(hd_dir, n), "rb") as fh:
            _replace(os.path.join(folder, n), fh.read())
    for n in ours - needed:
        if os.path.lexists(os.path.join(folder, n)):
            os.unlink(os.path.join(folder, n))
    _replace(listed, text.encode())
    return len(names)


def _replace(path, data):
    """Writes a file so that nobody sees half of it."""
    with tempfile.NamedTemporaryFile(dir=os.path.dirname(path), prefix=".mmtrack-", delete=False) as fh:
        fh.write(data)
    os.chmod(fh.name, 0o644)
    os.replace(fh.name, path)
