"""A changed circuit as a mod package (psxrecomp docs/MOD_PACKAGES.md, file-backed [[overlay]]).

The package replaces the circuit's sectors while the disc is read; the ISO directory is not
changed, and the game takes position and size from it (CdSearchFile, NOTES.md). So the new
circuit may not be larger than the original and is padded to its size.

Deterministic: the same input gives byte-identical files (no timestamps, fixed order). For
netplay every player builds the package from the same source and the same disc."""
import hashlib
import os

from . import gt

GAME_ID = "SLES-01921"
PAL_DISC_SHA256 = "ddfdbf86e1c7b001ff6a9188ce11725a9555678861d488e420ecaa27d0a62166"   # data track
FORMAT_VERSION = 11


class PackError(Exception):
    pass


def _q(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def manifest(mod_id, version, name, disc_sha256, track, asset, offset, sha, expected):
    feature = "circuit-" + track.lower()
    lines = [
        "format_version = %d" % FORMAT_VERSION,
        "id = %s" % _q(mod_id),
        "version = %s" % _q(version),
        "name = %s" % _q(name),
        'author = "mmtrack"',
        "description = %s" % _q("Replaces the circuit %s. Built locally from your own disc; "
                                "for personal use. Netplay: every player needs the identical package." % track),
        'license = "Proprietary"',
        'resolver = "declarative"',
        "",
        "[[target]]",
        "game_id = %s" % _q(GAME_ID),
        "disc_sha256 = %s" % _q(disc_sha256),
        "",
        "[[feature]]",
        "id = %s" % _q(feature),
        "name = %s" % _q(name),
        "description = %s" % _q("Replaces %s.GT." % track),
        'group = "Circuits"',
        "default_enabled = false",
        "",
        "[[overlay]]",
        "feature = %s" % _q(feature),
        'target = "disc_user"',
        "offset = %d" % offset,
        "file = %s" % _q(asset),
        "sha256 = %s" % _q(sha),
        "expected_sha256 = %s" % _q(expected),
        "",
    ]
    return "\n".join(lines)


def pack(gt_bytes, original, original_bytes, disc_sha256, out_root, mod_id, version, name):
    """original: DiscFile of the replaced circuit; original_bytes: its stock bytes.
    Returns the package folder out_root/<mod_id>/<version>/."""
    if len(gt_bytes) > original.size:
        raise PackError("%s: die Strecke ist größer als das Original (%d > %d Bytes)"
                        % (original.name, len(gt_bytes), original.size))
    if len(original_bytes) != original.size:
        raise PackError("%s: stock bytes are %d, the directory says %d" % (original.name, len(original_bytes), original.size))
    try:
        gt.read(gt_bytes, "new circuit")
    except gt.FormatError as e:
        raise PackError("not a circuit file: %s" % e)
    asset_bytes = gt_bytes + b"\x00" * (original.size - len(gt_bytes))
    track = os.path.splitext(os.path.basename(original.name))[0].upper()
    asset = "assets/%s.GT" % track
    folder = os.path.join(out_root, mod_id, version)
    os.makedirs(os.path.join(folder, "assets"), exist_ok=True)
    with open(os.path.join(folder, asset), "wb") as fh:
        fh.write(asset_bytes)
    text = manifest(mod_id, version, name, disc_sha256, track, asset, original.lba * 2048,
                    hashlib.sha256(asset_bytes).hexdigest(), hashlib.sha256(original_bytes).hexdigest())
    with open(os.path.join(folder, "manifest.toml"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    return folder
