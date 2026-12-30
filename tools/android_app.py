#!/usr/bin/env python3
"""Builds the Android app with the game from the player's own disc and brings it onto a device (Linux only).

  tools/android_app.py check
  tools/android_app.py license                     Google's licence text and its SHA-1
  tools/android_app.py accept-license --sha1 H     only with the SHA-1 of the text that was shown
  tools/android_app.py fetch
  tools/android_app.py build --disc FILE --from PROGRAM_FOLDER
  tools/android_app.py devices
  tools/android_app.py push|install --from PROGRAM_FOLDER --serial S

Every line it writes is one JSON object: missing, license, progress, step, log, apk, device, error, and result at the
very end. The codes of error are fixed, the start menu has a text for each of them (menu/mm_text.inc).
With --vr yes, check, fetch, build, push and install are about the version for a headset (OpenXR), an app of its own;
build --saves FOLDER gives it the memory cards of that folder, for a device that has none yet.
With --stop-on-stdin-eof the work is cancelled as soon as the calling program is gone or closes the pipe.
MM_ANDROID_DEBUG=1 in the environment makes an app whose files the cable can read (adb shell run-as), for run.log.
The app holds the game: it is only for the player's own devices.
"""
from __future__ import annotations

import contextlib
import gzip
import hashlib
import http.client
import json
import os
import posixpath
import re
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Mapping

ROOT = Path(__file__).resolve().parent.parent
GOOGLE = "https://dl.google.com/android/repository/"
LICENSE_ID = "android-sdk-license"
MIN_JDK = 17
MIN_SDK, TARGET_SDK = 29, 34
APP, APP_VR = "MicroManiacs.apk", "MicroManiacsVR.apk"
ID_VR = "io.github.taktloss.micromaniacs.vr"
DOWNLOADS = "/sdcard/Download/"
KEY_PASS = "micromaniacs"       # guards nothing: whoever has the file can sign, therefore 0600
CHUNK = 1 << 20
PACK_LEVEL = 6
BUILD_BYTES = 1_300_000_000     # one architecture takes 0.7 to 0.9 GB, measured
SPARE_BYTES = 200_000_000


@dataclass(frozen=True)
class Package:
    id: str
    url: str
    size: int
    sha256: str
    target: str     # folder below own_tools()
    marker: str     # a file that is only there when it was unpacked whole

    @property
    def file(self) -> str:
        return self.url.rsplit("/", 1)[1] if self.target[:4] != "src/" else self.target[4:] + ".tar.gz"


SDK = (
    Package("platform-tools", GOOGLE + "platform-tools_r37.0.3-linux.zip", 9571024,
            "214548146cadb2ca3508143d8a1d4be4c59de5bb837253e3ede89ed74cf450d1", "platform-tools", "adb"),
    Package("platform", GOOGLE + "platform-36_r02.zip", 65878410,
            "37607369a28c5b640b3a7998868d45898ebcb777565a0e85f9acf36f29631d2e", "platforms/android-36", "android.jar"),
    Package("build-tools", GOOGLE + "build-tools_r36.1_linux.zip", 64195204,
            "a7b5889e4a79fcf3b0976bef40d401f4240fb1eed891d9d91169da1111e11d78", "build-tools/36.1.0", "apksigner"),
    Package("ndk", GOOGLE + "android-ndk-r28c-linux.zip", 722261334,
            "dfb20d396df28ca02a8c708314b814a4d961dc9074f9a161932746f815aa552f", "ndk/28.2.13676358",
            "build/cmake/android.toolchain.cmake"),
)
SOURCE_SIZES = {"SDL3": 15606216, "psx_libwebp": 3834766}
SOURCE_SIZES_VR = SOURCE_SIZES | {"psx_openxr_sdk": 723595}


class ToolError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


class UsageError(Exception):
    pass


# ---- cancelling ----------------------------------------------------------------------------------------------------

class Job:
    """The child that is running, so that cancelling reaches it and everything it started."""

    def __init__(self) -> None:
        self.cancelled = threading.Event()
        self.child: subprocess.Popen | None = None
        self.lock = threading.RLock()       # a signal may arrive while the child is being started

    def cancel(self, *_: object) -> None:
        self.cancelled.set()
        with self.lock:
            self._stop()

    def _stop(self) -> None:
        if self.child and self.child.poll() is None:
            try:
                os.killpg(self.child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

    def check(self) -> None:
        if self.cancelled.is_set():
            raise ToolError("cancelled", "cancelled")

    def run(self, cmd: list[str], env: Mapping[str, str], line: Callable[[str], None], cwd: Path | None = None) -> int:
        with self.lock:
            self.check()
            try:
                self.child = subprocess.Popen(cmd, env=dict(env), cwd=cwd, stdin=subprocess.DEVNULL,
                                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                              encoding="utf-8", errors="replace", start_new_session=True)
            except OSError as e:
                raise ToolError("compile", f"{cmd[0]}: {e}") from e
            if self.cancelled.is_set():
                self._stop()
        assert self.child.stdout
        with self.child.stdout as out:
            for text in out:
                line(text.rstrip("\n"))
        code = self.child.wait()
        self.check()
        return code


# ---- what is there -------------------------------------------------------------------------------------------------

def data_home(env: Mapping[str, str]) -> Path:
    return Path(env.get("HOME", "/nonexistent")) / ".local" / "share" / "micromaniacs-recomp"


def own_tools(env: Mapping[str, str]) -> Path:
    return data_home(env) / "android"


def sdk_dir(env: Mapping[str, str]) -> tuple[Path, bool]:
    """(folder, is it ours?). Someone else's SDK counts only when it is complete, and is never written to."""
    for c in (env.get("ANDROID_HOME"), env.get("HOME") and env["HOME"] + "/Android/Sdk"):
        if c and all((Path(c) / p.target / p.marker).is_file() for p in SDK):
            return Path(c), False
    return own_tools(env), True


def sources(root: Path, vr: bool = False) -> list[Package]:
    """What the game is built from beside this folder; names and checksums are those of the framework."""
    found, sizes = [], SOURCE_SIZES_VR if vr else SOURCE_SIZES
    text = (root / "psxrecomp" / "third_party" / "deps.manifest").read_text(encoding="utf-8")
    for line in text.splitlines():
        part = line.split()
        if len(part) >= 4 and part[0] in sizes and not line.startswith("#"):
            found.append(Package(part[0], part[3], sizes[part[0]], part[2],
                                 "src/" + part[1].removesuffix(".tar.gz"), "CMakeLists.txt"))
    if len(found) != len(sizes):
        raise ToolError("compile", "psxrecomp/third_party/deps.manifest: entries missing")
    return found


def to_fetch(root: Path, env: Mapping[str, str], vr: bool = False) -> list[Package]:
    wanted = (list(SDK) if sdk_dir(env)[1] else []) + sources(root, vr)
    return [p for p in wanted if not (own_tools(env) / p.target / p.marker).is_file()]


def java_tool(name: str, env: Mapping[str, str]) -> str | None:
    if env.get("JAVA_HOME"):
        there = Path(env["JAVA_HOME"]) / "bin" / name
        if there.is_file():
            return str(there)
    return shutil.which(name, path=env.get("PATH", ""))


def jdk_version(env: Mapping[str, str]) -> int:
    exe = java_tool("javac", env)
    if not exe:
        return 0
    try:
        r = subprocess.run([exe, "-version"], env=dict(env), stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           timeout=30)
    except (OSError, subprocess.SubprocessError):
        return 0
    m = re.search(r"javac (?:1\.)?(\d+)", r.stdout + r.stderr)
    return int(m.group(1)) if m else 0


def install_hint(names: Mapping[str, str], env: Mapping[str, str]) -> str:
    for tool, command in (("dnf", "sudo dnf install"), ("apt", "sudo apt install"), ("pacman", "sudo pacman -S")):
        if shutil.which(tool, path=env.get("PATH", "")):
            return f"{command} {names[tool]}"
    return ""


def license_accepted(env: Mapping[str, str]) -> bool:
    try:
        lines = (own_tools(env) / "licenses" / LICENSE_ID).read_text(encoding="ascii").split()
    except (OSError, UnicodeDecodeError):
        return False
    return bool(lines) and re.fullmatch(r"[0-9a-f]{40}", lines[0]) is not None


def check(root: Path, env: Mapping[str, str], vr: bool = False) -> list[dict]:
    out = []
    if not list((root / "generated").glob("*_dispatch.c")):
        out.append({"id": "code", "name": "generated/", "size": 0, "hint": ""})
    if jdk_version(env) < MIN_JDK:
        out.append({"id": "jdk", "name": f"Java {MIN_JDK}+", "size": 0, "hint": install_hint(
            {"dnf": "java-latest-openjdk-devel", "apt": "openjdk-21-jdk", "pacman": "jdk21-openjdk"}, env)})
    if any(not shutil.which(t, path=env.get("PATH", "")) for t in ("cmake", "ninja")):
        out.append({"id": "cmake", "name": "CMake, Ninja", "size": 0, "hint": install_hint(
            {"dnf": "cmake ninja-build", "apt": "cmake ninja-build", "pacman": "cmake ninja"}, env)})
    need = to_fetch(root, env, vr)
    if any(p in SDK for p in need) and not license_accepted(env):
        out.append({"id": "license", "name": LICENSE_ID, "size": 0, "hint": ""})
    for p in need:
        out.append({"id": p.id, "name": p.file, "size": p.size, "hint": p.url.split("/")[2]})
    return out


# ---- licence -------------------------------------------------------------------------------------------------------

def license_text(env: Mapping[str, str]) -> str:
    try:
        with urllib.request.urlopen(env.get("MM_ANDROID_REPO_XML") or GOOGLE + "repository2-3.xml", timeout=30) as r:
            tree = ET.fromstring(r.read())
    except (OSError, ValueError, http.client.HTTPException, ET.ParseError) as e:
        raise ToolError("offline", f"licence text: {getattr(e, 'reason', None) or e}") from e
    for el in tree.iter("license"):
        if el.get("id") == LICENSE_ID and el.text and el.text.strip():
            return el.text.strip()
    raise ToolError("offline", "licence text not found")


def license_sha1(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def accept_license(env: Mapping[str, str], sha1: str) -> None:
    if license_sha1(license_text(env)) != sha1.lower():
        raise ToolError("license", "the licence text has changed, please read it again")
    note = own_tools(env) / "licenses" / LICENSE_ID
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text(sha1.lower() + "\n", encoding="ascii")


# ---- fetching ------------------------------------------------------------------------------------------------------

def remove(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path, ignore_errors=True)
    else:
        path.unlink(missing_ok=True)


def unsafe(name: str) -> bool:
    return name.startswith("/") or "\\" in name or ".." in name.split("/")


def unsafe_link(name: str, target: str) -> bool:
    end = posixpath.normpath(posixpath.join(posixpath.dirname(name), target))
    return target.startswith("/") or "\\" in target or end == ".." or end.startswith("../")


def unpack(archive: Path, dest: Path, job: Job) -> None:
    """Without the one folder everything is in; nothing may land outside dest."""
    bad = ToolError("hash", f"{archive.name}: unusable archive")
    try:
        if zipfile.is_zipfile(archive):
            with zipfile.ZipFile(archive) as z:
                entries = [(i.filename.rstrip("/"), i.is_dir(), i.external_attr >> 16, i) for i in z.infolist()]
                links = {n: z.read(i).decode() for n, _, mode, i in entries if stat.S_ISLNK(mode)}
                _write(entries, links, lambda i: z.open(i), dest, bad, job)
        else:
            with tarfile.open(archive) as t:
                members = [m for m in t.getmembers() if m.isfile() or m.isdir() or m.issym()]
                entries = [(m.name.rstrip("/"), m.isdir(), m.mode, m) for m in members]
                links = {m.name: m.linkname for m in members if m.issym()}
                _write(entries, links, lambda m: t.extractfile(m), dest, bad, job)
    except (zipfile.BadZipFile, tarfile.TarError, EOFError, UnicodeDecodeError, NotImplementedError) as e:
        raise bad from e


def _write(entries: list, links: dict[str, str], read: Callable, dest: Path, bad: ToolError, job: Job) -> None:
    if any(unsafe(n) for n, *_ in entries) or any(unsafe_link(n, to) for n, to in links.items()):
        raise bad
    dest.mkdir(parents=True)
    for name, is_dir, mode, entry in entries:
        job.check()
        rest = name.partition("/")[2]
        if not rest:
            continue
        to = dest / rest
        if is_dir:
            to.mkdir(parents=True, exist_ok=True)
            continue
        to.parent.mkdir(parents=True, exist_ok=True)
        if name in links:
            to.symlink_to(links[name])
            continue
        with read(entry) as src, open(to, "wb") as out:
            shutil.copyfileobj(src, out, CHUNK)
        if mode & 0o111:
            to.chmod(0o755)


def fetch(root: Path, env: Mapping[str, str], emit: Callable[[dict], None], job: Job,
          vr: bool = False) -> None:
    need = to_fetch(root, env, vr)
    if any(p in SDK for p in need) and not license_accepted(env):
        raise ToolError("license", "Google's licence has not been accepted")
    tools = own_tools(env)
    room(tools, sum(p.size for p in need) * 5)      # packed and unpacked
    for p in need:
        target = tools / p.target
        part, new = tools / "download" / p.file, target.with_name(target.name + ".new")
        remove(new)
        part.parent.mkdir(parents=True, exist_ok=True)
        try:
            digest, done, last = hashlib.sha256(), 0, 0.0
            url = env["MM_ANDROID_URL_BASE"] + part.name if env.get("MM_ANDROID_URL_BASE") else p.url
            try:
                with urllib.request.urlopen(url, timeout=30) as r, open(part, "wb") as out:
                    while chunk := r.read(CHUNK):
                        job.check()
                        out.write(chunk)
                        digest.update(chunk)
                        done += len(chunk)
                        if time.monotonic() - last > 0.1:
                            last = time.monotonic()
                            emit({"event": "progress", "id": p.id, "done": done, "total": max(p.size, done)})
            except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError) as e:
                raise ToolError("offline", f"{part.name}: {getattr(e, 'reason', None) or e}") from e
            if digest.hexdigest() != p.sha256:
                raise ToolError("hash", f"{part.name}: wrong checksum")
            emit({"event": "progress", "id": p.id, "done": done, "total": done})
            unpack(part, new, job)
            if not (new / p.marker).is_file():
                raise ToolError("hash", f"{part.name}: {p.marker} is missing")
            remove(target)
            new.rename(target)
        finally:
            remove(part)
            remove(new)


# ---- building ------------------------------------------------------------------------------------------------------

def room(where: Path, need: int) -> None:
    while not where.exists():
        where = where.parent
    free = shutil.disk_usage(where).free
    if free < need:
        raise ToolError("no_space", f"{(need - free) // 1_000_000 + 1} MB")


def jobs(meminfo: str, cpus: int) -> int:
    """One compiler per 1.5 GB of free memory: the PC stays usable."""
    m = re.search(r"^MemAvailable:\s+(\d+) kB", meminfo, re.M)
    return max(1, min(cpus, int(m.group(1)) * 1024 // 1_500_000_000)) if m else 1


def disc_files(disc: Path) -> list[tuple[str, Path | bytes]]:
    """The disc under plain names: the original ones have spaces and commas."""
    if disc.suffix.lower() != ".cue":
        if not disc.is_file():
            raise ToolError("no_disc", str(disc))
        return [("disc/game" + disc.suffix.lower(), disc)]
    try:
        text = disc.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        raise ToolError("no_disc", f"{disc}: {e.strerror}") from e
    tracks: list[tuple[str, Path | bytes]] = []

    def rename(m: re.Match) -> str:
        there = disc.parent / m.group(2).strip('"')
        if not there.is_file():
            raise ToolError("no_disc", str(there))
        tracks.append((f"disc/track{len(tracks) + 1}{there.suffix.lower()}", there))
        return f'{m.group(1)}"{posixpath.basename(tracks[-1][0])}" {m.group(3)}'

    cue = re.sub(r'(?im)^(\s*FILE\s+)("[^"\n]+"|\S+)\s+(\w+)', rename, text)
    if not tracks:
        raise ToolError("no_disc", str(disc))
    return [("disc/game.cue", cue.encode("utf-8")), *tracks]


def game_toml(text: str) -> str:
    """The game's own settings, only that whoever holds a gamepad is player 1."""
    new, n = re.subn(r'(?m)^(\s*p1_device\s*=\s*)"[^"]*"', r'\1"auto"', text)
    if n > 1:
        raise ToolError("compile", "game.toml: p1_device is there more than once")
    if n == 0:
        new, n = re.subn(r"(?m)^\[controller\]\s*$", '[controller]\np1_device = "auto"', text)
        if n != 1:
            raise ToolError("compile", "game.toml: no [controller]")
    return new


def mods_state(text: str, most: int = 2) -> str:
    """The choice made on the PC; a phone draws at most twice as sharp until the player asks for more, a headset three times."""
    parts = re.split(r"(?m)^(?=\[\[)", text)
    for i, part in enumerate(parts):
        if 'package_id = "psx.enhancement.internal-resolution"' in part:
            parts[i] = re.sub(r'(?m)^(resolution\s*=\s*)"(\d+)x"',
                              lambda m: f'{m.group(1)}"{min(most, int(m.group(2)))}x"', part)
    return "".join(parts)


def language(program: Path) -> str:
    try:
        text = (program / "settings.toml").read_text(encoding="utf-8")
    except OSError:
        return "en"
    m = re.search(r'(?ms)^\[localization\].*?^\s*language\s*=\s*"(\w+)"', text)
    return m.group(1) if m else "en"


def file_hash(path: Path) -> str:
    with path.open("rb") as f:
        digest = hashlib.sha256()           # hashlib.file_digest needs Python 3.11
        while chunk := f.read(1 << 20):
            digest.update(chunk)
        return digest.hexdigest()


def game_files(root: Path, program: Path, built: Path, disc: Path,
               with_disc: bool = True, vr: bool = False, saves: Path | None = None) -> list[tuple[str, Path | bytes]]:
    """What the app unpacks into its folder on the first start (android/java/…/GameFiles.java)."""
    out: list[tuple[str, Path | bytes]] = disc_files(disc)
    args = ["--game", "game.toml", "--disc", out[0][0], "--no-launcher", "--memcard-dir", "saves"]
    out += [("args.txt", ("\n".join(args) + "\n").encode()),
            ("game.toml", game_toml((root / "game.toml").read_text(encoding="utf-8")).encode()),
            ("settings.toml", ('[video]\nrenderer = "opengl"\nfullscreen = 1\n\n[controller]\np1_device = "auto"\n\n'
                               f'[localization]\nlanguage = "{language(program)}"\n').encode())]
    if not with_disc:
        # The player brings the disc: the app names the files it wants and knows the right ones (GameFiles.missing).
        tracks = [(n, f) for n, f in out if isinstance(f, Path)]
        out = [(n, f) for n, f in out if not isinstance(f, Path)]
        out.append(("disc.txt", "".join(f"{f.stat().st_size} {file_hash(f)} {n}\t{f.name}\n" for n, f in tracks).encode()))
    if (root / "game_options.toml").is_file():
        out.append(("game_options.toml", root / "game_options.toml"))
    state = program / "mods" / "state.toml"
    chosen = state.read_text(encoding="utf-8") if state.is_file() else ""
    if chosen:
        out.append(("mods/state.toml", mods_state(chosen, 3 if vr else 2).encode()))
    out += [("saves/" + f.name, f) for f in sorted(saves.glob("*.mcd"))] if saves else []
    on = set(re.findall(r'(?m)^id = "([^"]+)"', chosen))
    folders = [(built / "bios", "bios"), (built / "assets", "assets"), (program / "figures", "figures")]
    folders += [(program / "mods" / d, "mods/" + d) for d in ("bundled", "bundled-textures", "texture-packs")]
    installed = program / "mods" / "installed"
    if installed.is_dir():
        folders += [(p, "mods/installed/" + p.name) for p in sorted(installed.iterdir()) if p.name in on]
    for folder, name in folders:
        for f in sorted(folder.rglob("*")) if folder.is_dir() else ():
            if f.is_file():
                out.append((f"{name}/{f.relative_to(folder).as_posix()}", f))
    return out


def keystore(env: Mapping[str, str], job: Job) -> Path:
    """One key for good: with another one Android refuses the update and the saves would be lost."""
    ks = data_home(env) / "app.keystore"
    if ks.is_file():
        return ks
    ks.parent.mkdir(parents=True, exist_ok=True)
    ks.parent.chmod(0o700)
    new = ks.with_name("app.keystore.new")
    remove(new)
    said: list[str] = []
    old = os.umask(0o077)
    try:
        code = job.run([java_tool("keytool", env) or "keytool", "-genkeypair", "-keystore", str(new), "-storetype",
                        "PKCS12", "-alias", "app", "-keyalg", "RSA", "-keysize", "3072", "-validity", "18250", "-dname",
                        "CN=Micro Maniacs Recomp", "-storepass", KEY_PASS, "-keypass", KEY_PASS, "-noprompt"],
                       env, said.append)
        if code or not new.is_file():
            raise ToolError("compile", "keytool: " + " ".join(said)[-300:])
        new.chmod(0o600)
        new.rename(ks)
    finally:
        os.umask(old)
        remove(new)
    return ks


def build(root: Path, env: Mapping[str, str], disc: Path, program: Path, emit: Callable[[dict], None], job: Job,
          abi: str = "arm64-v8a", with_disc: bool = True, vr: bool = False, saves: Path | None = None) -> Path:
    if not list((root / "generated").glob("*_dispatch.c")):
        raise ToolError("no_code", "generated/ is empty: set the game up on this PC first")
    if jdk_version(env) < MIN_JDK:
        raise ToolError("no_jdk", f"Java {MIN_JDK} or newer is missing")
    lacking = to_fetch(root, env, vr)
    if lacking:
        raise ToolError("no_tools", ", ".join(p.id for p in lacking))
    disc_bytes = sum(f.stat().st_size for _, f in disc_files(disc) if isinstance(f, Path))
    out, stage = root / "build" / "android" / (abi + "-vr" if vr else abi), root / "build" / "android" / "app"
    room(root, 3 * disc_bytes + SPARE_BYTES + (0 if (out / "libmain.so").is_file() else BUILD_BYTES))
    final = program / "android" / app_name(vr)
    room(program, disc_bytes + SPARE_BYTES)

    sdk, tools = sdk_dir(env)[0], own_tools(env)
    at = {p.id: sdk / p.target for p in SDK} | {p.id: tools / p.target for p in sources(root, vr)}
    child = dict(env, NINJA_STATUS="[%f/%t] ", LC_ALL="C.UTF-8")
    said: list[str] = []

    def line(text: str) -> None:
        m = re.match(r"\[(\d+)/(\d+)\] ", text)
        if m:
            emit({"event": "step", "name": "compile", "done": int(m.group(1)), "total": int(m.group(2))})
        elif text.strip():
            said.append(text)
            emit({"event": "log", "text": text})

    def run(*cmd: object) -> None:
        said.clear()
        if job.run(["nice", "-n", "15", *map(str, cmd)], child, line):
            errors = [s for s in said if re.search(r"\berror\b", s, re.I)] or said
            raise ToolError("compile", (errors[0] if errors else Path(str(cmd[0])).name)[:300])

    def step(name: str) -> None:
        job.check()
        emit({"event": "step", "name": name, "done": 0, "total": 0})

    step("prepare")
    out.mkdir(parents=True, exist_ok=True)
    run("cmake", "-S", root, "-B", out, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
        f"-DCMAKE_TOOLCHAIN_FILE={at['ndk'] / 'build/cmake/android.toolchain.cmake'}", f"-DANDROID_ABI={abi}",
        f"-DANDROID_PLATFORM=android-{MIN_SDK}", "-DPSXRECOMP_REQUIRE_GAME_C=ON", "-DPSX_SDL3_FETCH=ON",
        "-DPSX_ZLIB_FETCH=ON", f"-DFETCHCONTENT_SOURCE_DIR_SDL3={at['SDL3']}",
        f"-DFETCHCONTENT_SOURCE_DIR_PSX_LIBWEBP={at['psx_libwebp']}",
        *(["-DPSX_OPENXR=ON", f"-DFETCHCONTENT_SOURCE_DIR_PSX_OPENXR_SDK={at['psx_openxr_sdk']}"] if vr else []))
    try:
        meminfo = Path("/proc/meminfo").read_text(encoding="ascii")
    except OSError:
        meminfo = ""
    run("ninja", "-C", out, "-j", jobs(meminfo, os.cpu_count() or 1), "psx-runtime")

    step("java")
    remove(stage)
    classes = stage / "classes"
    classes.mkdir(parents=True)
    bt, platform = at["build-tools"], at["platform"] / "android.jar"
    java = [*(at["SDL3"] / "android-project/app/src/main/java").rglob("*.java"), *(root / "android/java").rglob("*.java")]
    run(bt / "aapt2", "compile", "--dir", root / "android/res", "-o", stage / "res.zip")
    run(bt / "aapt2", "link", "-I", platform, "--manifest", root / ("android/AndroidManifest-vr.xml" if vr else "android/AndroidManifest.xml"),
        *(["--rename-manifest-package", ID_VR] if vr else []),
        *(["--debug-mode"] if env.get("MM_ANDROID_DEBUG") else []), "--min-sdk-version",
        MIN_SDK, "--target-sdk-version", TARGET_SDK, "--version-code", 1, "--version-name", "1.0", "--java",
        stage / "gen", "-o", stage / "base.apk", stage / "res.zip")
    run(java_tool("javac", env), "-nowarn", "-encoding", "UTF-8", "-source", 17, "-target", 17, "-cp", platform,
        "-d", classes, *java, *(stage / "gen").rglob("*.java"))
    run(bt / "d8", "--release", "--min-api", MIN_SDK, "--lib", platform, "--output", stage, *classes.rglob("*.class"))
    strip = next((at["ndk"] / "toolchains/llvm/prebuilt").glob("*/bin/llvm-strip"))
    libs = [out / "libmain.so", next((out / "_deps").glob("sdl3-build/libSDL3.so"))]
    for lib in libs:
        run(strip, "--strip-unneeded", "-o", stage / lib.name, lib)

    files = game_files(root, program, out, disc, with_disc, vr, saves)
    packed, aligned, signed = stage / "packed.apk", stage / "aligned.apk", stage / final.name
    shutil.move(stage / "base.apk", packed)
    total = sum(f.stat().st_size if isinstance(f, Path) else len(f) for _, f in files)
    done, last, listed = 0, 0.0, []
    with zipfile.ZipFile(packed, "a", zipfile.ZIP_STORED) as z:
        z.write(stage / "classes.dex", "classes.dex", zipfile.ZIP_DEFLATED)
        for lib in libs:
            z.write(stage / lib.name, f"lib/{abi}/{lib.name}")
        for name, what in files:
            digest, size = hashlib.sha256(), 0
            # The disc is packed on its own, not by the zip: the app can then read it as a stream (StartActivity.asset).
            pack = isinstance(what, Path) and name.startswith("disc/")
            with (z.open(zipfile.ZipInfo("assets/" + name + (".gz" if pack else "")), "w") as inside,
                  gzip.GzipFile("", "wb", PACK_LEVEL, inside, mtime=0) if pack else contextlib.nullcontext(inside) as to):
                for chunk in chunks(what):
                    job.check()
                    to.write(chunk)
                    digest.update(chunk)
                    size += len(chunk)
                    done += len(chunk)
                    if time.monotonic() - last > 0.1:
                        last = time.monotonic()
                        emit({"event": "step", "name": "pack", "done": done, "total": total})
            listed.append(f"{size} {digest.hexdigest()} {name}\n")
        z.writestr("assets/files.txt", "".join(listed))
    step("sign")
    run(bt / "zipalign", "-f", "-P", 16, 4, packed, aligned)
    packed.unlink()
    run(bt / "apksigner", "sign", "--ks", keystore(env, job), "--ks-key-alias", "app", "--ks-pass", "pass:" + KEY_PASS,
        "--v4-signing-enabled", "false", "--out", signed, aligned)
    aligned.unlink()
    final.parent.mkdir(parents=True, exist_ok=True)
    new = final.with_name(final.name + ".new")
    try:
        shutil.move(signed, new)
        job.check()
        new.replace(final)
    finally:
        remove(new)
    remove(stage)
    emit({"event": "apk", "path": str(final), "size": final.stat().st_size})
    return final


def chunks(what: Path | bytes) -> Iterable[bytes]:
    if isinstance(what, bytes):
        yield what
        return
    with open(what, "rb") as f:
        while chunk := f.read(CHUNK):
            yield chunk


# ---- the device ----------------------------------------------------------------------------------------------------

def adb(env: Mapping[str, str], job: Job, *args: str) -> tuple[int, str]:
    own = sdk_dir(env)[0] / "platform-tools" / "adb"
    exe = str(own) if own.is_file() else shutil.which("adb", path=env.get("PATH", ""))
    if not exe:
        raise ToolError("no_tools", "adb")
    said: list[str] = []
    code = job.run([exe, *args], env, said.append)
    return code, "\n".join(said)


def devices(env: Mapping[str, str], emit: Callable[[dict], None], job: Job) -> None:
    code, text = adb(env, job, "devices")
    if code:
        raise ToolError("no_device", text.strip()[-200:])
    found = re.findall(r"(?m)^(\S+)\t(no permissions|\S+)", text)
    if not found:
        raise ToolError("no_device", "no device is connected")
    for serial, state in found:
        name = ""
        for prop in ("ro.product.marketname", "ro.product.model") if state == "device" else ():
            name = name or adb(env, job, "-s", serial, "shell", "getprop", prop)[1].strip()
        hint = state if state in ("device", "unauthorized", "offline", "no permissions") else "offline"
        emit({"event": "device", "serial": serial, "name": name or serial, "state": state,
              "hint": "" if hint == "device" else hint.replace(" ", "_")})


def app_name(vr: bool) -> str:
    return APP_VR if vr else APP


def built(program: Path, vr: bool = False) -> Path:
    apk = program / "android" / app_name(vr)
    if not apk.is_file():
        raise ToolError("no_app", str(apk))
    return apk


def gone(text: str) -> bool:
    return bool(re.search(r"device .*not found|no devices|device offline|unauthorized|protocol fault|closed", text))


def push(env: Mapping[str, str], program: Path, serial: str, job: Job, vr: bool = False) -> None:
    """For devices that refuse an installation over the cable: there the file is tapped in Downloads."""
    apk = built(program, vr)
    there = DOWNLOADS + apk.name
    code, text = adb(env, job, "-s", serial, "push", str(apk), there)
    if code:
        full = "No space left" in text
        raise ToolError("device_full" if full else "no_device" if gone(text) else "short_copy", text.strip()[-200:])
    size = adb(env, job, "-s", serial, "shell", "stat", "-c", "%s", there)[1].strip()
    if size != str(apk.stat().st_size):
        raise ToolError("short_copy", f"{size} of {apk.stat().st_size} bytes")


def install(env: Mapping[str, str], program: Path, serial: str, job: Job, vr: bool = False) -> None:
    code, text = adb(env, job, "-s", serial, "install", "-r", str(built(program, vr)))
    if not code and "Success" in text:
        return
    m = re.search(r"INSTALL_[A-Z_]+", text)
    why = m.group(0) if m else ""
    known = {"INSTALL_FAILED_USER_RESTRICTED": "blocked", "INSTALL_FAILED_VERIFICATION_FAILURE": "blocked",
             "INSTALL_FAILED_UPDATE_INCOMPATIBLE": "other_key", "INSTALL_FAILED_INSUFFICIENT_STORAGE": "device_full"}
    raise ToolError(known.get(why, "no_device" if gone(text) else "install"), why or text.strip()[-200:])


# ---- command line --------------------------------------------------------------------------------------------------

def options(argv: list[str], known: Iterable[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    rest = list(argv)
    while rest:
        name = rest.pop(0)
        if name not in known or not rest:
            raise UsageError(f"unknown or incomplete option: {name}")
        out[name[2:]] = rest.pop(0)
    return out


def need(opts: dict[str, str], *names: str) -> list[str]:
    for n in names:
        if not opts.get(n):
            raise UsageError(f"--{n} is missing")
    return [opts[n] for n in names]


def main(argv: list[str], root: Path = ROOT, env: Mapping[str, str] | None = None, stdin: int = 0) -> int:
    env = os.environ if env is None else env
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    lock, job = threading.Lock(), Job()

    def emit(obj: dict) -> None:
        with lock:
            try:
                sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
                sys.stdout.flush()
            except BrokenPipeError:
                job.cancelled.set()

    if "--stop-on-stdin-eof" in argv:
        argv = [a for a in argv if a != "--stop-on-stdin-eof"]

        def watch() -> None:
            try:
                while os.read(stdin, 256):
                    pass
            except OSError:
                pass
            job.cancel()
        threading.Thread(target=watch, daemon=True).start()
    if threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGTERM, job.cancel)
        signal.signal(signal.SIGINT, job.cancel)

    what, code = argv[0], 0
    try:
        opts = options(argv[1:], ("--sha1", "--disc", "--from", "--serial", "--abi", "--with-disc", "--vr", "--saves"))
        vr = opts.get("vr", "no") == "yes"
        if what == "check":
            for m in check(root, env, vr):
                emit({"event": "missing", **m})
        elif what == "license":
            text = license_text(env)
            emit({"event": "license", "text": text, "sha1": license_sha1(text)})
        elif what == "accept-license":
            accept_license(env, *need(opts, "sha1"))
        elif what == "fetch":
            fetch(root, env, emit, job, vr)
        elif what == "build":
            disc, program = need(opts, "disc", "from")
            with_disc = opts.get("with-disc", "yes") != "no"
            if vr and not with_disc:
                raise UsageError("a headset has no page to choose the disc on: --vr yes needs it in the app")
            build(root, env, Path(disc).resolve(), Path(program).resolve(), emit, job, opts.get("abi", "arm64-v8a"),
                  with_disc, vr, Path(opts["saves"]).resolve() if opts.get("saves") else None)
        elif what == "devices":
            late = threading.Timer(20, job.cancel)      # a device that does not answer must not hold the menu
            late.daemon = True
            late.start()
            devices(env, emit, job)
            late.cancel()
        elif what in ("push", "install"):
            program, serial = need(opts, "from", "serial")
            (push if what == "push" else install)(env, Path(program).resolve(), serial, job, vr)
        else:
            raise UsageError(f"unknown command: {what}")
    except UsageError as e:
        code = 2
        emit({"event": "error", "code": "usage", "message": str(e)})
    except ToolError as e:
        code = 1
        cancelled = job.cancelled.is_set()
        emit({"event": "error", "code": "cancelled" if cancelled else e.code, "message": str(e)})
    except OSError as e:
        code = 1
        emit({"event": "error", "code": "no_space" if e.errno == 28 else "io", "message": str(e)})
    emit({"event": "result", "code": code})
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
