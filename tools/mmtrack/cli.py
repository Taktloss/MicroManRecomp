"""python3 -m tools.mmtrack <command> ...   (run from the repository root)

  check <cue>   read and rewrite every circuit of the disc; must come back byte-identical
  pack <cue> <TRACK> <file.gt> --out DIR --id ID [--version V] [--name N]
                a changed circuit as a mod package DIR/<id>/<version>/ (copy it to
                <game>/mods/installed/ and enable it in the launcher's Mods page)

Exit codes: 0 ok, 1 mismatch, 2 bad input."""
import argparse
import sys

import os

from . import disc, gt, pack


def cmd_check(a):
    files = [f for f in disc.list_files(a.cue) if f.name.upper().endswith(".GT")]
    bad = []
    for f in files:
        data = disc.read_file(a.cue, f)
        try:
            t = gt.read(data, f.name)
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
    return 1 if bad else 0


def cmd_pack(a):
    sha = disc.image_sha256(a.cue)
    if sha != pack.PAL_DISC_SHA256:
        raise disc.DiscError("%s is not the supported disc (%s PAL); data track sha256 %s"
                             % (a.cue, pack.GAME_ID, sha))
    f = disc.find(a.cue, a.track if a.track.upper().endswith(".GT") else a.track + ".GT")
    try:
        with open(a.file, "rb") as fh:
            new = fh.read()
    except OSError as e:
        raise disc.DiscError(str(e))
    try:
        folder = pack.pack(new, f, disc.read_file(a.cue, f), sha, a.out, a.id, a.version,
                           a.name or "Circuit %s" % os.path.basename(f.name))
    except pack.PackError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    print("%s -> %s" % (a.file, folder))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="mmtrack", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("cue")
    c.set_defaults(fn=cmd_check)
    p = sub.add_parser("pack")
    p.add_argument("cue")
    p.add_argument("track")
    p.add_argument("file")
    p.add_argument("--out", required=True)
    p.add_argument("--id", required=True)
    p.add_argument("--version", default="1.0.0")
    p.add_argument("--name")
    p.set_defaults(fn=cmd_pack)
    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except disc.DiscError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
