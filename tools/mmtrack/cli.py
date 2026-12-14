"""python3 -m tools.mmtrack <command> ...   (run from the repository root)

  check <cue>   read and rewrite every circuit of the disc; must come back byte-identical

Exit codes: 0 ok, 1 mismatch, 2 bad input."""
import argparse
import sys

from . import disc, gt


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


def main(argv=None):
    ap = argparse.ArgumentParser(prog="mmtrack", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("cue")
    c.set_defaults(fn=cmd_check)
    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except disc.DiscError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
