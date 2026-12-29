"""python3 -m tools.mmtrack <command> ...   (run from the repository root)

  check <cue>   read and rewrite every circuit of the disc; must come back byte-identical
  info <cue> <TRACK>
                lists, polygons, textures and racing line of one circuit
  export <cue> <TRACK> <DIR>
                the circuit as an editable track folder (track.json + textures/*.png)
  new <cue> <TEMPLATE> <DIR>
                a folder with a whole new track, an oval to go on from, on the place of a circuit of the game
  build <cue> <DIR> --out FILE.GT
                apply a track folder to the original circuit (checks everything first)
  line <cue> <DIR>
                lay the racing line of the computer drivers around the folder's obstacles
                (writes track.json; build and pack print where the line runs through one)
  pack <cue> <TRACK> <file.gt | DIR> --out DIR --id ID [--version V] [--name N]
                a changed circuit (or track folder) as a mod package DIR/<id>/<version>/
                (copy it to <game>/mods/installed/ and enable it in the launcher's Mods page)
  edit [--port N] [--kein-browser]
                draw a new track in the browser, build it and drive it

Exit codes: 0 ok, 1 mismatch, 2 bad input."""
import argparse
import json
import sys

import os

from . import base, disc, ghost, gt, images, job, line, menu, pack, stand, start, trackdir, vram
from .sprache import T, say


STOCK_CIRCUITS = 41


def cmd_check(a):
    files = [f for f in disc.list_files(a.cue) if f.name.upper().endswith(".GT")]
    bad = []
    containers = []
    for f in files:
        data = disc.read_file(a.cue, f)
        try:
            t = gt.read(data, f.name)
            containers.append(t.container)
            for e in range(len(t.entries)):
                t.set_geometry(e, t.geometry(e))
            ok = gt.write(t) == data
            why = "" if ok else "rewritten bytes differ"
        except gt.FormatError as e:
            ok, why = False, str(e)
        if not ok:
            bad.append(f.name)
            print("MISMATCH %s: %s" % (f.name, why))
    print("GT ok %d/%d" % (len(files) - len(bad), len(files)))
    tiles_bad = False
    if len(files) == STOCK_CIRCUITS and not bad:
        union = images.tile_union(containers)
        if union == images.ORIGINAL_TILES:
            print("tiles ok %d" % len(union))
        else:
            tiles_bad = True
            print("TILES MISMATCH: Disc %d Kacheln, Tabelle %d (nur Disc %s, nur Tabelle %s)"
                  % (len(union), len(images.ORIGINAL_TILES),
                     sorted("%04x" % t for t in union - images.ORIGINAL_TILES),
                     sorted("%04x" % t for t in images.ORIGINAL_TILES - union)))
    else:
        print("tiles: nicht geprüft (Vergleich nur mit allen %d Strecken der Disc)" % STOCK_CIRCUITS)
    return 1 if bad or tiles_bad else 0


def _track(cue, name):
    return disc.find(cue, name if name.upper().endswith(".GT") else name + ".GT")


def _bare(f):
    return os.path.basename(f.name).split(";")[0].rsplit(".", 1)[0].upper()


def cmd_info(a):
    f = _track(a.cue, a.track)
    t = gt.read(disc.read_file(a.cue, f), f.name)
    geo = t.geometry(0)
    keys = {vram.texture_key(p) for p in geo.polys()} - {None}
    print("%s: %d Bytes, %d MUNG-Einträge" % (_bare(f), f.size, len(t.entries)))
    print("  %d Polygonlisten, %d Polygone, %d Texturen" % (len(geo.lists()), len(geo.polys()), len(keys)))
    print("  Ideallinie: %d Punkte, Rundenlänge %d" % (len(t.racing_line(0)), t.racing_line(0)[0].distance))
    return 0


def cmd_export(a):
    if os.path.exists(os.path.join(a.dir, "track.json")):
        raise disc.DiscError("%s already holds a track.json; choose an empty folder" % a.dir)
    f = _track(a.cue, a.track)
    trackdir.export(gt.read(disc.read_file(a.cue, f), f.name), _bare(f), disc.image_sha256(a.cue), a.dir)
    print("%s -> %s" % (_bare(f), a.dir))
    return 0


def cmd_new(a):
    template = a.template.upper()
    try:
        f = _track(a.cue, template) if template in base.TEMPLATES else None         # else new says which there are
        trackdir.new(template, f and disc.read_file(a.cue, f), disc.image_sha256(a.cue), a.dir)
    except trackdir.BuildError as e:
        for m in e.messages:
            say(T("Fehler: %s") % m, sys.stderr)
        return 2
    print("%s -> %s" % (template, a.dir))
    return 0


def _build(cue, folder, hints):
    """(disc file, original bytes, new bytes) for a track folder; BuildError on any problem. hints: see
    trackdir.build."""
    j = trackdir.read_json(folder)
    sha = disc.image_sha256(cue)
    if j.get("disc_sha256") != sha:
        raise trackdir.BuildError([T("Der Ordner wurde von einer anderen Disc exportiert "
                                     "(sha256 %s, diese Disc %s).") % (j.get("disc_sha256"), sha)])
    f = _track(cue, str(j.get("track")))
    orig = disc.read_file(cue, f)
    return f, orig, trackdir.build(orig, folder, hints)


def cmd_build(a):
    hints = []
    try:
        _, orig, new = _build(a.cue, a.dir, hints)
    except trackdir.BuildError as e:
        for m in e.messages:
            say(T("Fehler: %s") % m, sys.stderr)
        return 2
    with open(a.out, "wb") as fh:
        fh.write(new)
    print("%s -> %s" % (a.dir, a.out))
    _hints(a.dir, orig, hints)
    return 0


BLOCK_HINT = T("Bilder mit Blöcken brauchen viele Flächen; weniger Blockbilder, kleinere Bilder oder 16 Farben "
               "ohne Blöcke verwenden.")


def _has_block_images(folder):
    """True if the folder's track.json has an image with "bloecke": true (anything unreadable: False)."""
    try:
        with open(os.path.join(folder, "track.json"), encoding="utf-8") as fh:
            imgs = json.load(fh).get("images")
    except (OSError, ValueError, AttributeError):
        return False
    return isinstance(imgs, dict) and any(isinstance(im, dict) and im.get("bloecke") is True
                                          for im in imgs.values())


def _hints(folder, orig, floors):
    """Prints the hints about a folder that was built; orig: the original on the disc; floors: those of the build."""
    j = trackdir.read_json(folder)
    if "strasse" in j:
        orig = trackdir.original(orig, j)
        j = trackdir.complete(orig, j)
    for m in line.crossings(j.get("racing_line", []), j.get("blocks", []), stand.read(orig, j)):
        say(m)
    for m in start.problems(orig, j)[1]:
        say(m)
    for m in floors:
        say(m)


def cmd_line(a):
    """Lay the racing line of a folder around its obstacles (writes track.json)."""
    sha = disc.image_sha256(a.cue)
    try:
        try:
            j = trackdir.read_json(a.dir)
        except trackdir.BuildError as e:
            raise line.LineError(e.messages)
        if not isinstance(j, dict):
            raise line.LineError([T("track.json muss ein Objekt sein.")])
        if j.get("disc_sha256") != sha:
            raise line.LineError([T("Der Ordner wurde von einer anderen Disc exportiert.")])
        orig = disc.read_file(a.cue, _track(a.cue, str(j.get("track"))))
        hints, before = [], j.get("racing_line")
        if "strasse" in j:
            try:
                orig = trackdir.original(orig, j)
            except trackdir.BuildError as e:
                raise line.LineError(e.messages)
        built = trackdir.complete(orig, j)              # its obstacles as the game tests them
        before = built.get("racing_line")
        entries, new = line.rerouted(orig, built, hints)
    except line.LineError as e:
        for m in e.messages:
            say(T("Fehler: %s") % m, sys.stderr)
        return 2
    added = sum("id" not in e for e in new) - sum("id" not in e for e in entries)
    removed = len(entries) + added - len(new)
    if new != before:                               # the automatic line of a new track stays automatic
        j["racing_line"] = new
        trackdir.write_json(os.path.join(a.dir, "track.json"), j)
    for m in hints:
        say(m)
    say(T("%d Umweg-Punkte eingefügt, %d entfernt") % (added, removed))
    return 0


def _record(folder, name, gt_bytes):
    """The time to beat at first of a circuit beside the originals, in 1/1000 s: its target time."""
    time = trackdir.read_json(folder).get("strasse", {}).get("zielzeit")
    return 10 * (time if time is not None else ghost.target(gt.read(gt_bytes).racing_line(0)[0].distance, name))


def _ghost(cue, folder, name, gt_bytes):
    """What pack takes as ghost for a new track: its target time and a figure that drives it; None for any other.
    gt_bytes: the track that was built."""
    j = trackdir.read_json(folder)
    if "strasse" not in j:
        return None
    f, nodes = disc.find(cue, name + ".TT"), gt.read(gt_bytes).racing_line(0)
    stock, time = disc.read_file(cue, f), j["strasse"].get("zielzeit")
    if time is None:
        time = ghost.target(nodes[0].distance, name)
    elif isinstance(time, bool) or not isinstance(time, int):
        raise ghost.GhostError(T("strasse: zielzeit muss eine ganze Zahl sein, in Hundertstelsekunden (%r).") % (time,))
    return f, stock, ghost.build(stock, nodes, time, name)


def _menu(cue, folder, name, title, record=None):
    """What pack takes as menu; prints the hints. title: the name of the package or None. With a record, in 1/1000 s,
    what pack_extra takes."""
    j = trackdir.read_json(folder)
    if record is None and "menue" not in j and not menu.own(j, folder):
        return None
    menu.wanted(j)                              # what is wrong with it needs no disc
    exe, mng = disc.find(cue, menu.EXE), disc.find(cue, menu.MNG)
    data = disc.read_file(cue, mng)
    if record is not None:
        shown, hints = menu.extra(folder, j, menu.read(disc.read_file(cue, exe), data, name), data, title, record)
        for m in hints:
            say(m)
        return shown
    shown, hints = menu.entry(folder, j, menu.read(disc.read_file(cue, exe), data, name), data, mng.lba * 2048, title)
    for m in hints:
        say(m)
    return shown


HD_README = """Diese Bilder gehören zur Strecke „%s“ und machen ihre Texturen scharf.

1. Die Bilder in den Ordner mods/texture-packs/%s/replacements des Spiels kopieren.
2. Im Startmenü unter Mods „HD Textures“ einschalten.

Ohne sie sieht die Strecke nur gröber aus, sonst ist alles gleich, auch im Netplay.
"""


def _large_pictures(orig, folder, out):
    """The own pictures in full size beside the package. Those of a build before go."""
    for n in job.large(out):
        os.unlink(os.path.join(out, n))
    n = trackdir.large_pictures(orig, folder, out)
    if n:
        with open(os.path.join(out, "LIESMICH.txt"), "w", encoding="utf-8") as fh:
            fh.write(HD_README % (os.path.basename(out)[:-len(job.HD)], pack.GAME_ID))
        say(T("Bilder in HD: %d Dateien in %s") % (n, out))
    elif os.path.isdir(out):
        if os.path.exists(os.path.join(out, "LIESMICH.txt")):
            os.unlink(os.path.join(out, "LIESMICH.txt"))
        if not os.listdir(out):
            os.rmdir(out)


def cmd_pack(a):
    sha = disc.image_sha256(a.cue)
    if sha != pack.PAL_DISC_SHA256:
        raise disc.DiscError("%s is not the supported disc (%s PAL); data track sha256 %s"
                             % (a.cue, pack.GAME_ID, sha))
    f = _track(a.cue, a.track)
    blocky, hints, more = False, [], {}
    if os.path.isdir(a.file):
        if a.ersetzen:
            a.platz = None
        elif a.platz is None and menu.beside(trackdir.read_json(a.file)):
            a.platz = job.free_place(a.out, a.id)
            if not a.platz:
                raise disc.DiscError(job.FULL)
        blocky = _has_block_images(a.file)
        try:
            built, orig, new = _build(a.cue, a.file, hints)
        except trackdir.BuildError as e:
            for m in e.messages:
                say(T("Fehler: %s") % m, sys.stderr)
            return 2
        if built.lba != f.lba:
            raise disc.DiscError("%s holds circuit %s, not %s" % (a.file, _bare(built), _bare(f)))
        _hints(a.file, orig, hints)
        j = trackdir.read_json(a.file)
        if not a.platz and "strasse" in j and menu.beside(j):       # it replaces the original although it says otherwise
            say(trackdir.RECORDS % _bare(f))
        try:
            driven = _ghost(a.cue, a.file, _bare(f), new)
        except ghost.GhostError as e:
            say(T("Fehler: %s") % e, sys.stderr)
            return 2
        if driven:
            more["ghost"] = driven
        try:
            shown = _menu(a.cue, a.file, _bare(f), a.name, _record(a.file, _bare(f), new) if a.platz else None)
        except menu.MenuError as e:
            for m in e.messages:
                say(T("Fehler: %s") % m, sys.stderr)
            return 2
        if shown:
            more["extra" if a.platz else "menu"] = shown
    elif a.platz:
        raise disc.DiscError("--platz needs a track folder")
    else:
        try:
            with open(a.file, "rb") as fh:
                new = fh.read()
        except OSError as e:
            raise disc.DiscError(str(e))
    try:
        what = new, f, disc.read_file(a.cue, f), sha, a.out, a.id, a.version, a.name or "Circuit %s" % _bare(f) + ".GT"
        folder = pack.pack_extra(*what, a.platz, **more) if a.platz else pack.pack(*what, **more)
    except pack.PackError as e:
        say(T("error: %s") % e, sys.stderr)
        if blocky:
            say(BLOCK_HINT, sys.stderr)
        return 2
    if os.path.isdir(a.file):
        _large_pictures(orig, a.file, os.path.join(a.out, a.id + job.HD))
    print("%s -> %s" % (a.file, folder))
    with open(os.path.join(folder, "manifest.toml"), encoding="utf-8") as fh:
        if pack.RAM8_FEATURE in fh.read():
            say(T("Hinweis: die Strecke ist größer als mit 2 MB RAM möglich; das Paket verlangt 8 MB RAM "
                    "(%s). Im Netplay brauchen es alle Spieler.") % pack.RAM8_PACKAGE)
            if blocky:
                say(BLOCK_HINT)
    return 0


def cmd_edit(a):
    from . import server                            # the web part of Python, which nothing else here needs
    return server.serve(a.port, not a.kein_browser)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="mmtrack", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("cue")
    c.set_defaults(fn=cmd_check)
    i = sub.add_parser("info")
    i.add_argument("cue")
    i.add_argument("track")
    i.set_defaults(fn=cmd_info)
    e = sub.add_parser("export")
    e.add_argument("cue")
    e.add_argument("track")
    e.add_argument("dir")
    e.set_defaults(fn=cmd_export)
    n = sub.add_parser("new")
    n.add_argument("cue")
    n.add_argument("template")
    n.add_argument("dir")
    n.set_defaults(fn=cmd_new)
    b = sub.add_parser("build")
    b.add_argument("cue")
    b.add_argument("dir")
    b.add_argument("--out", required=True)
    b.set_defaults(fn=cmd_build)
    ln = sub.add_parser("line")
    ln.add_argument("cue")
    ln.add_argument("dir")
    ln.set_defaults(fn=cmd_line)
    p = sub.add_parser("pack")
    p.add_argument("cue")
    p.add_argument("track")
    p.add_argument("file")
    p.add_argument("--out", required=True)
    p.add_argument("--id", required=True)
    p.add_argument("--version", default="1.0.0")
    p.add_argument("--name")
    p.add_argument("--platz", type=int, choices=range(1, pack.PLACES + 1), metavar="1-32", help="beside the originals, at this place of the second page")
    p.add_argument("--ersetzen", action="store_true", help="in place of the original, whatever the track says")
    p.set_defaults(fn=cmd_pack)
    ed = sub.add_parser("edit")
    ed.add_argument("--port", type=int, default=0)
    ed.add_argument("--kein-browser", action="store_true")
    ed.set_defaults(fn=cmd_edit)
    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except disc.DiscError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
