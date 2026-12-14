"""Files on the user's disc image (CUE + MODE2/2352 or 2048-byte data track).

Reuses the framework's ISO 9660 reader (psxrecomp/tools/extract_overlays.py) read-only."""
import hashlib
import os
import re
from dataclasses import dataclass

import extract_overlays as eo


class DiscError(Exception):
    pass


@dataclass(frozen=True)
class DiscFile:
    name: str       # e.g. "MANIACS/TRACK/BATH.GT"
    lba: int
    size: int


def data_track(cue_path):
    """(bin path, raw) of the FIRST data track; the ISO 9660 file system lives there."""
    folder = os.path.dirname(os.path.abspath(cue_path))
    cur = None
    try:
        with open(cue_path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                m = re.match(r'\s*FILE\s+"([^"]+)"\s+BINARY', line, re.I)
                if m:
                    cur = os.path.join(folder, m.group(1))
                t = re.match(r"\s*TRACK\s+\d+\s+MODE\d/(\d+)", line, re.I)
                if t and cur:
                    return cur, int(t.group(1)) == 2352
    except OSError as e:
        raise DiscError("cannot read %s: %s" % (cue_path, e))
    raise DiscError("%s: no data track" % cue_path)


def _open(cue_path):
    path, raw = data_track(cue_path)
    if not os.path.isfile(path):
        raise DiscError("data track not found: %s" % path)
    return eo.DiscReader(path, raw)


def list_files(cue_path):
    d = _open(cue_path)
    try:
        return [DiscFile(p, lba, size) for p, lba, size in eo.enumerate_files(d)]
    except ValueError as e:
        raise DiscError("%s: %s" % (cue_path, e))
    finally:
        d.close()


def find(cue_path, name):
    """A file by its full path or bare name, case-insensitive."""
    want = name.upper()
    hits = [f for f in list_files(cue_path) if f.name.upper() == want or f.name.upper().endswith("/" + want)]
    if len(hits) != 1:
        raise DiscError("%s: %s on the disc" % (name, "not found" if not hits else "ambiguous"))
    return hits[0]


def read_file(cue_path, f):
    d = _open(cue_path)
    try:
        return d.read_file_bytes(f.lba, f.size)
    finally:
        d.close()


def image_sha256(cue_path):
    """The identity mod targets use as disc_sha256: for a CUE, the SHA-256 of its data-track
    file (psxrecomp runtime/include/disc_content_hash.h, disc_content_sha256)."""
    path, _ = data_track(cue_path)
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()
