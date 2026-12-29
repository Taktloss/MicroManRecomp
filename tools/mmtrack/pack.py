"""A changed circuit as a mod package (psxrecomp docs/MOD_PACKAGES.md).

Up to the original file size: a file-backed [[overlay]]. It replaces the circuit's sectors while
the disc is read; the ISO directory is not changed, and the game takes position and size from it
(CdSearchFile, NOTES.md), so the circuit is padded to the original size.

Larger: the package ships the circuit as a hidden, verified [[resource]] and enables the
trusted plugin mmr.track.<name> (mods/plugins/mmr_tracks.c). It puts the file behind the disc
end and points the directory entry at it (psx_mod_replace_disc_file).

A new track also brings its target time and ghost (ghost.py): the .TT file, always as large as the
original, as a further [[overlay]] of the same feature, beside either form.

Either way the data block, the part the game keeps in its heap, may only grow by
limits.max_data_growth(); the sound part may not grow, the VRAM part only by tiles at positions
other stock circuits use and this one leaves free (images.free_tiles, part 10).

Deterministic: the same input gives byte-identical files (no timestamps, fixed order). For
netplay every player builds the package from the same source and the same disc."""
import hashlib
import os
import struct

from . import gt, images, limits, vram
from .sprache import T

GAME_ID = "SLES-01921"
PAL_DISC_SHA256 = "ddfdbf86e1c7b001ff6a9188ce11725a9555678861d488e420ecaa27d0a62166"   # data track
FORMAT_VERSION = 11


class PackError(Exception):
    pass


def _q(s):
    """TOML basic string: backslash, quote and control characters escaped."""
    return '"' + "".join("\\u%04x" % ord(ch) if ord(ch) < 0x20 or ord(ch) == 0x7F
                         else "\\" + ch if ch in '\\"' else ch for ch in s) + '"'


def plugin_id(track):
    return "mmr.track." + track.lower()


def _head(mod_id, version, name, disc_sha256, track, feature, ram8=False):
    need = " Requires 8 MB RAM (mmr.ram8, enabled automatically)." if ram8 else ""
    return [
        "format_version = %d" % FORMAT_VERSION,
        "id = %s" % _q(mod_id),
        "version = %s" % _q(version),
        "name = %s" % _q(name),
        'author = "mmtrack"',
        "description = %s" % _q("Replaces the circuit %s. Built locally from your own disc; "
                                "for personal use. Netplay: every player needs the identical package.%s" % (track, need)),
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
        "description = %s" % _q("Replaces %s.GT.%s" % (track, need)),
        'group = "Circuits"',
        "default_enabled = false",
        "",
    ]


def _overlay(feature, asset, offset, sha, expected):
    return [
        "[[overlay]]",
        "feature = %s" % _q(feature),
        'target = "disc_user"',
        "offset = %d" % offset,
        "file = %s" % _q(asset),
        "sha256 = %s" % _q(sha),
        "expected_sha256 = %s" % _q(expected),
        "",
    ]


def _menu(track, menu):
    """([(asset, bytes)], manifest text) of a menu.Entry."""
    feature, lines = "circuit-" + track.lower(), []
    for asset, offset, old, new in menu.overlays:
        lines += _overlay(feature, asset, offset, hashlib.sha256(new).hexdigest(), hashlib.sha256(old).hexdigest())
    for address, old, new in menu.patches:
        lines += [
            "[[patch]]",
            "feature = %s" % _q(feature),
            'target = "main_exe"',
            "address = 0x%08x" % address,
            "expected = %s" % _q(old.hex(" ")),
            "replace = %s" % _q(new.hex(" ")),
            "",
        ]
    return [(asset, new) for asset, _, _, new in menu.overlays], "\n" + "\n".join(lines)


def manifest(mod_id, version, name, disc_sha256, track, asset, offset, sha, expected):
    feature = "circuit-" + track.lower()
    return "\n".join(_head(mod_id, version, name, disc_sha256, track, feature)
                     + _overlay(feature, asset, offset, sha, expected))


RAM8_PACKAGE = "mmr.ram8"
RAM8_FEATURE = "heap8"


def plugin_manifest(mod_id, version, name, disc_sha256, track, asset, size, sha, ram8=False):
    feature = "circuit-" + track.lower()
    lines = _head(mod_id, version, name, disc_sha256, track, feature, ram8) + [
        "[[plugin]]",
        "feature = %s" % _q(feature),
        "id = %s" % _q(plugin_id(track)),
        "",
        "[[resource]]",
        "feature = %s" % _q(feature),
        'id = "gt"',
        'label = "Circuit"',
        'format = "file"',
        "size = %d" % size,
        "sha256 = %s" % _q(sha),
        "default = %s" % _q(asset),
        "hidden = true",
        "required = true",
        "",
    ]
    if ram8:
        # heap and stack in 8 MB RAM (mods/plugins/mmr_ram8.c); mmr.ram8 requires the 8 MB map
        lines += [
            "[[requirement]]",
            "feature = %s" % _q(feature),
            "package = %s" % _q(RAM8_PACKAGE),
            "requires_feature = %s" % _q(RAM8_FEATURE),
            "",
        ]
    return "\n".join(lines)


def _entry_sizes(data, name):
    """(vram, sound, data) sizes per MUNG entry, from the header alone."""
    if data[:4] != b"MUNG" or len(data) < 8:
        raise PackError("%s: stock circuit is not a MUNG container" % name)
    n = struct.unpack_from("<H", data, 6)[0]
    if n == 0 or 8 + 12 * n > len(data):
        raise PackError("%s: stock circuit header is broken" % name)
    return [struct.unpack_from("<III", data, 8 + 12 * i) for i in range(n)]


def _stock_tiles(data, sizes):
    """Container-like {"blocks", "tiles"} of the stock circuit from its header (the stock bytes
    may carry padding behind the last block, which gt.read refuses)."""
    n = sum(v for v, _, _ in sizes) // vram.TILE
    if 8 + 12 * len(sizes) + 2 * n > len(data):
        raise PackError("stock circuit header is broken")
    tiles = list(struct.unpack_from("<%dH" % n, data, 8 + 12 * len(sizes)))
    return {"blocks": [(bytes(v), b"", b"") for v, _, _ in sizes], "tiles": tiles}


def _check_vram(name, new_container, old_container):
    """Every entry keeps the stock tiles first; extra tiles only at free positions."""
    old = vram._entry_tiles(old_container)
    free = set(images.free_tiles(old_container))
    for i, tiles in enumerate(vram._entry_tiles(new_container)):
        o = old[min(i, len(old) - 1)]
        if list(tiles[:len(o)]) != list(o):
            raise PackError(T("%s: die VRAM-Kacheln von Eintrag %d weichen vom Original ab") % (name, i))
        bad = [t for t in tiles[len(o):] if t not in free]
        if bad:
            raise PackError(T("%s: der VRAM-Teil von Eintrag %d hat Kacheln an Stellen, die keine Strecke "
                              "nutzt oder diese Strecke schon belegt (%s)")
                            % (name, i, ", ".join("%04x" % t for t in bad)))


def _check_blocks(name, new, old, growth, ram8=False):
    """new: gt.Track, old: _entry_sizes() of the stock circuit. Per entry: sound not larger, data
    block within the limit (the larger stock data block counts). The VRAM part is _check_vram's.
    Returns how far the largest data block grew over the stock one."""
    old_data = max(d for _, _, d in old)
    limit = old_data + growth
    for i, (v, s, d) in enumerate(new.container["blocks"]):
        _, os_, _ = old[min(i, len(old) - 1)]
        if len(s) > os_:
            raise PackError(T("%s: der Klang-Teil von Eintrag %d ist größer als das Original (%d > %d Bytes)")
                            % (name, i, len(s), os_))
        if len(d) > limit:
            raise PackError(T("%s: die Strecke ist zu groß: Datenblock %d Bytes, %d Bytes über der Grenze "
                              "(Original %d + erlaubt %d = %d Bytes%s, gemessen im ungünstigsten Modus)")
                            % (name, len(d), len(d) - limit, old_data, growth, limit,
                               T(" mit 8 MB RAM") if ram8 else ""))
    return max(len(d) for _, _, d in new.container["blocks"]) - old_data


def _ghost_overlay(track, ghost):
    """(asset, bytes, manifest text) of the .TT; ghost as in pack()."""
    f, stock, new = ghost
    name = os.path.basename(f.name).upper()
    if name != track + ".TT":
        raise PackError(T("%s gehört nicht zur Strecke %s") % (f.name, track))
    if len(stock) != f.size:
        raise PackError("%s: stock bytes are %d, the directory says %d" % (f.name, len(stock), f.size))
    if len(new) != f.size:
        raise PackError(T("%s: die neue Datei muss so groß sein wie das Original (%d statt %d Bytes)")
                        % (f.name, len(new), f.size))
    asset = "assets/" + name
    lines = _overlay("circuit-" + track.lower(), asset, f.lba * 2048, hashlib.sha256(new).hexdigest(),
                     hashlib.sha256(stock).hexdigest())
    return asset, new, "\n" + "\n".join(lines)


def _checked(gt_bytes, original, original_bytes, growth, growth8):
    """(name of the circuit, it needs 8 MB RAM), or a PackError; growth, growth8 as in pack()."""
    track = os.path.splitext(os.path.basename(original.name))[0].upper()
    if len(original_bytes) != original.size:
        raise PackError("%s: stock bytes are %d, the directory says %d" % (original.name, len(original_bytes), original.size))
    try:
        new = gt.read(gt_bytes, "new circuit")
    except gt.FormatError as e:
        raise PackError("not a circuit file: %s" % e)
    old = _entry_sizes(original_bytes, original.name)
    _check_vram(original.name, new.container, _stock_tiles(original_bytes, old))
    try:
        if growth is None:
            growth = limits.max_data_growth(track)
        if growth8 is None:
            growth8 = limits.max_data_growth_8mb(track)
    except KeyError:
        raise PackError(T("%s: keine gemessene Grenze für diese Strecke") % original.name)
    grown = _check_blocks(original.name, new, old, max(growth, growth8), ram8=growth8 > growth)
    return track, grown > growth


def _write(out_root, mod_id, version, text, assets):
    folder = os.path.join(out_root, mod_id, version)
    os.makedirs(os.path.join(folder, "assets"), exist_ok=True)
    for asset, asset_bytes in assets:
        with open(os.path.join(folder, asset), "wb") as fh:
            fh.write(asset_bytes)
    with open(os.path.join(folder, "manifest.toml"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    return folder


def pack(gt_bytes, original, original_bytes, disc_sha256, out_root, mod_id, version, name, growth=None,
         growth8=None, ghost=None, menu=None):
    """original: DiscFile of the replaced circuit; original_bytes: its stock bytes.
    growth: bytes the data block may grow with 2 MB RAM; None takes limits.max_data_growth(track).
    growth8: the same with 8 MB RAM; None takes limits.max_data_growth_8mb(track). Above growth the
    package requires mmr.ram8 (8 MB), above growth8 it is refused.
    ghost: (DiscFile, stock bytes, new bytes) of the circuit's .TT, or None to leave the stock one.
    menu: the menu.Entry with name, outline and picture for the track selection, or None to leave them.
    Returns the package folder out_root/<mod_id>/<version>/. Nothing is written on an error."""
    track, needs8 = _checked(gt_bytes, original, original_bytes, growth, growth8)
    asset = "assets/%s.GT" % track
    if len(gt_bytes) <= original.size and not needs8:
        asset_bytes = gt_bytes + b"\x00" * (original.size - len(gt_bytes))
        text = manifest(mod_id, version, name, disc_sha256, track, asset, original.lba * 2048,
                        hashlib.sha256(asset_bytes).hexdigest(), hashlib.sha256(original_bytes).hexdigest())
    else:
        asset_bytes = gt_bytes
        text = plugin_manifest(mod_id, version, name, disc_sha256, track, asset, len(asset_bytes),
                               hashlib.sha256(asset_bytes).hexdigest(), ram8=needs8)
    assets = [(asset, asset_bytes)]
    if ghost is not None:
        asset, asset_bytes, more = _ghost_overlay(track, ghost)
        assets.append((asset, asset_bytes))
        text += more
    if menu is not None:
        more, lines = _menu(track, menu)
        assets += more
        text += lines
    return _write(out_root, mod_id, version, text, assets)


# ---- beside the originals (mods/plugins/mmr_extra.c)

EXTRA_PACKAGE, EXTRA_FEATURE = "mmr.extra", "page"
EXTRA_CIRCUIT = "extra-circuit"
PLACES = 32
INFO = "<4s6I24s12s"
POINTS_MAX, PICTURE_MAX = 256, 0x4000


def extra_id(place):
    return "%s.%02d" % (EXTRA_PACKAGE, place)


def raw_sectors(data):
    """data as Mode-2 Form-1 sectors without the header: 2336 bytes each, the check bytes empty as with every file
    behind the end of the disc."""
    return b"".join(b"\0\0\x08\0" * 2 + data[i:i + 2048].ljust(2048, b"\0") + bytes(280)
                    for i in range(0, len(data), 2048))


def _info(extra, gt_size, tt_size):
    picture = extra.picture + b"\0" * (-len(extra.picture) % 4)
    points = len(extra.outline) // 8
    if len(extra.outline) % 8 or not 4 <= points <= POINTS_MAX or len(picture) > PICTURE_MAX or \
            len(extra.name) > 23 or len(extra.track) > 11:
        raise PackError("%s: outline, picture or name do not fit" % extra.name)
    return struct.pack(INFO, b"MMX1", extra.number, gt_size, tt_size, extra.record, points, len(picture),
                       extra.name.encode("ascii"), extra.track.encode("ascii")) + extra.outline + picture


def pack_extra(gt_bytes, original, original_bytes, disc_sha256, out_root, mod_id, version, name, place, extra,
               growth=None, growth8=None, ghost=None):
    """A circuit beside the originals. place: 1 to 32, the order on the second page, one package each.
    extra: menu.Extra; the others as in pack(). Returns the package folder. Nothing is written on an error."""
    if not 1 <= place <= PLACES:
        raise PackError(T("Es gibt %d Plätze für zusätzliche Strecken, nicht %d.") % (PLACES, place))
    track, needs8 = _checked(gt_bytes, original, original_bytes, growth, growth8)
    if track in limits.BONUS:
        raise PackError(T("Eine Bonusstrecke kann nur das Original ersetzen."))
    stock_tt = b""
    if ghost is not None:
        _ghost_overlay(track, ghost)                # the same checks
        stock_tt = ghost[2]
    parts = [("gt", "assets/%s.gt.bin" % track, "Circuit", raw_sectors(gt_bytes)),
             ("info", "assets/info.bin", "Name, outline and picture", _info(extra, len(gt_bytes), len(stock_tt)))]
    if stock_tt:
        parts.append(("tt", "assets/%s.tt.bin" % track, "Time trial ghost", raw_sectors(stock_tt)))
    feature = EXTRA_CIRCUIT
    need = " Requires 8 MB RAM (mmr.ram8, enabled automatically)." if needs8 else ""
    lines = _head(mod_id, version, name, disc_sha256, track, feature, needs8)
    said = "Circuit beside the originals, on the second page of the track selection (L1/R1). "
    lines[lines.index(next(x for x in lines if x.startswith("description = ")))] = "description = %s" % _q(
        said + "Built locally from your own disc; for personal use. Netplay: every player needs the identical "
        "package." + need)
    lines[max(i for i, x in enumerate(lines) if x.startswith("description = "))] = "description = %s" % _q(
        said.strip() + need)
    lines += ["[[plugin]]", "feature = %s" % _q(feature), "id = %s" % _q(extra_id(place)), ""]
    for i, asset, label, data in parts:
        lines += ["[[resource]]", "feature = %s" % _q(feature), "id = %s" % _q(i), "label = %s" % _q(label),
                  'format = "file"', "size = %d" % len(data), "sha256 = %s" % _q(hashlib.sha256(data).hexdigest()),
                  "default = %s" % _q(asset), "hidden = true", "required = true", ""]
    for package, wanted in [(EXTRA_PACKAGE, EXTRA_FEATURE)] + ([(RAM8_PACKAGE, RAM8_FEATURE)] if needs8 else []):
        lines += ["[[requirement]]", "feature = %s" % _q(feature), "package = %s" % _q(package),
                  "requires_feature = %s" % _q(wanted), ""]
    return _write(out_root, mod_id, version, "\n".join(lines), [(asset, data) for _, asset, _, data in parts])
