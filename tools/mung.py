#!/usr/bin/env python3
"""MUNG containers: the .MNG, .GC, .GT and .TT files of this game.

  info    entries and block sizes of one or more files
  unpack  split a file into its blocks (+ a VRAM preview PNG and the sounds as WAV)
  repack  rebuild the file from an unpacked folder (byte-identical when nothing changed)
  check   unpack + repack every file given and compare (proves the format is understood)

Layout (little-endian), every block padded to a 2048-byte CD sector:

  0x000  "MUNG"
  0x004  u8 0, u8 4                      (format, constant)
  0x006  u16 N                           entries
  0x008  N x { u32 vram, u32 sound, u32 data }   block sizes in bytes
  ....   u16 tile[sum(vram)/2048]        where each VRAM sector goes
  0x800  for each entry: vram block, sound block, data block

  vram   2048-byte tiles of 32x32 halfwords; tile t goes to VRAM
         x = (t & 0xFF) * 32, y = (t >> 8) * 32 (halfword units, 1024x512 VRAM).
  sound  raw SPU-ADPCM (16-byte frames), several sounds ended by end flags.
  data   a chain of chunks {i32 type, u32 count, u32 length}, ended by type -1
         (.MNG/.GC/.GT). Known: -3 = sound table {u32 offset, u32 rate},
         -2 = texture-animation rects, 2 = 3D model (see mm_model.py).
         .TT tables and BIN/*.MNG code overlays use other layouts.

Standard library only. Exit codes: 0 ok, 1 mismatch found, 2 bad input.
"""
import argparse
import json
import os
import struct
import sys
import zlib

SECTOR = 0x800
K0 = (0, 60, 115, 98, 122)
K1 = (0, 0, -52, -55, -60)


class InputError(Exception):
    pass


def pad(n):
    return (n + SECTOR - 1) & ~(SECTOR - 1)


def parse(data, name="file"):
    if data[:4] != b"MUNG":
        raise InputError("%s is not a MUNG container" % name)
    n = struct.unpack_from("<H", data, 6)[0]
    ents = [struct.unpack_from("<III", data, 8 + 12 * i) for i in range(n)]
    ntiles = sum(e[0] for e in ents) // SECTOR
    tiles = list(struct.unpack_from("<%dH" % ntiles, data, 8 + 12 * n))
    off = SECTOR
    blocks, slack = [], {}
    hend = 8 + 12 * n + 2 * ntiles
    if any(data[hend:SECTOR]):
        slack["header"] = data[hend:SECTOR]
    for i, (v, s, d) in enumerate(ents):
        b = []
        for kind, size in (("vram", v), ("sound", s), ("data", d)):
            b.append(data[off:off + size])
            tail = data[off + size:off + pad(size)]
            if any(tail):
                slack["%02d_%s" % (i, kind)] = tail
            off += pad(size)
        blocks.append(b)
    if off != len(data):
        raise InputError("%s: blocks end at 0x%x but the file is 0x%x bytes" % (name, off, len(data)))
    return {"version": list(data[4:6]), "entries": ents, "tiles": tiles, "blocks": blocks, "slack": slack}


def build(version, entries_blocks, tiles, slack=None):
    """slack: original non-zero padding (leftovers of the game's build tool), kept where it
    still fits so an unchanged file comes back byte-identical."""
    slack = slack or {}
    n = len(entries_blocks)
    head = b"MUNG" + bytes(version) + struct.pack("<H", n)
    for v, s, d in entries_blocks:
        head += struct.pack("<III", len(v), len(s), len(d))
    head += struct.pack("<%dH" % len(tiles), *tiles)
    if len(head) > SECTOR:
        raise InputError("header does not fit in one sector (%d tiles)" % len(tiles))
    def fill(key, need):
        t = slack.get(key, b"")
        return t if len(t) == need else b"\x00" * need

    out = [head + fill("header", SECTOR - len(head))]
    for i, blk in enumerate(entries_blocks):
        for kind, b in zip(("vram", "sound", "data"), blk):
            out.append(b + fill("%02d_%s" % (i, kind), pad(len(b)) - len(b)))
    return b"".join(out)


def png_gray(path, w, h, pixels):
    raw = b"".join(b"\x00" + pixels[y * w:(y + 1) * w] for y in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))
                 + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def vram_preview(path, vram_data, tiles):
    """Whole 1024x512 VRAM, each halfword shown as its two bytes (2048x512 grey)."""
    vram = bytearray(2048 * 512)
    for i, t in enumerate(tiles):
        x0, y0 = (t & 0xFF) * 32, (t >> 8) * 32
        tile = vram_data[i * SECTOR:(i + 1) * SECTOR]
        for r in range(32):
            if y0 + r < 512 and x0 + 32 <= 1024:
                vram[(y0 + r) * 2048 + x0 * 2:(y0 + r) * 2048 + (x0 + 32) * 2] = tile[r * 64:(r + 1) * 64]
    png_gray(path, 2048, 512, bytes(vram))


def adpcm_sounds(data):
    """Split raw SPU-ADPCM at end flags; decode each to 16-bit samples."""
    sounds, cur, s1, s2 = [], [], 0, 0
    for i in range(0, len(data) - 15, 16):
        fr = data[i:i + 16]
        shift, filt, flags = fr[0] & 15, min(fr[0] >> 4, 4), fr[1]
        if shift > 12:
            shift = 9
        for b in fr[2:]:
            for nib in (b & 15, b >> 4):
                v = nib - 16 if nib >= 8 else nib
                v = ((v << 12) >> shift) + ((K0[filt] * s1 + K1[filt] * s2 + 32) >> 6)
                v = -32768 if v < -32768 else 32767 if v > 32767 else v
                s2, s1 = s1, v
                cur.append(v)
        if flags & 1:
            if any(cur):
                sounds.append(cur)
            cur, s1, s2 = [], 0, 0
    if any(cur):
        sounds.append(cur)
    return sounds


def data_chunks(data):
    """The data block is a chain of chunks {i32 type, u32 count, u32 length incl. this header},
    ended by type -1. Returns [(type, count, offset, length)]."""
    out, off = [], 0
    while off + 4 <= len(data):
        t = struct.unpack_from("<i", data, off)[0]
        if t == -1 or off + 12 > len(data):
            break
        cnt, ln = struct.unpack_from("<II", data, off + 4)
        if ln < 12:
            break
        out.append((t, cnt, off, ln))
        off += ln
    return out


def sound_table(data):
    """Chunk -3: one {u32 offset in the sound block, u32 sample rate} per sound."""
    for t, cnt, off, ln in data_chunks(data):
        if t == -3:
            return [struct.unpack_from("<II", data, off + 12 + 8 * i) for i in range(cnt)]
    return []


def write_wav(path, samples, rate):
    pcm = struct.pack("<%dh" % len(samples), *samples)
    with open(path, "wb") as fh:
        fh.write(b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVE")
        fh.write(b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16))
        fh.write(b"data" + struct.pack("<I", len(pcm)) + pcm)


def read(path):
    with open(path, "rb") as fh:
        return fh.read()


def cmd_info(a):
    rows = []
    for f in a.files:
        m = parse(read(f), f)
        rows.append({"file": f, "size": os.path.getsize(f), "entries": [
            {"vram": v, "sound": s, "data": d} for v, s, d in m["entries"]], "tiles": len(m["tiles"])})
    if a.json:
        print(json.dumps(rows, indent=2))
        return 0
    for r in rows:
        print("%s: %d bytes, %d entr%s, %d VRAM tile(s)" % (r["file"], r["size"], len(r["entries"]),
              "y" if len(r["entries"]) == 1 else "ies", r["tiles"]))
        for i, e in enumerate(r["entries"]):
            print("  %2d  vram %7d  sound %7d  data %7d" % (i, e["vram"], e["sound"], e["data"]))
    return 0


def cmd_unpack(a):
    m = parse(read(a.file), a.file)
    out = a.out
    if os.path.exists(out) and os.listdir(out) and not a.force:
        raise InputError("%s is not empty; pass --force" % out)
    os.makedirs(out, exist_ok=True)
    meta = {"source": os.path.basename(a.file), "version": m["version"], "tiles": m["tiles"], "entries": []}
    vram_all = b""
    nwav = 0
    for i, (v, s, d) in enumerate(m["blocks"]):
        names = {}
        for kind, blk in (("vram", v), ("sound", s), ("data", d)):
            if blk:
                names[kind] = "%02d_%s.bin" % (i, kind)
                with open(os.path.join(out, names[kind]), "wb") as fh:
                    fh.write(blk)
        meta["entries"].append(names)
        vram_all += v
        if s and not a.no_wav:
            table = sound_table(d)
            if table:      # the game's own table: where each sound starts and its rate
                bounds = [o for o, _ in table[1:]] + [len(s)]
                pieces = [(adpcm_sounds(s[o:e]), r) for (o, r), e in zip(table, bounds)]
                pieces = [(sum(p, []), r) for p, r in pieces]
            else:
                pieces = [(p, a.rate) for p in adpcm_sounds(s)]
            for k, (smp, rate) in enumerate(pieces):
                if smp:
                    write_wav(os.path.join(out, "%02d_sound_%02d.wav" % (i, k)), smp, rate)
                    nwav += 1
    if vram_all:
        vram_preview(os.path.join(out, "vram.png"), vram_all, m["tiles"])
    meta["slack"] = {k: v.hex() for k, v in m["slack"].items()}
    with open(os.path.join(out, "mung.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print("%s -> %s: %d entr%s, %d tile(s), %d sound(s)" % (a.file, out, len(m["blocks"]),
          "y" if len(m["blocks"]) == 1 else "ies", len(m["tiles"]), nwav))
    return 0


def cmd_repack(a):
    with open(os.path.join(a.folder, "mung.json")) as fh:
        meta = json.load(fh)
    blocks = []
    for names in meta["entries"]:
        blk = []
        for kind in ("vram", "sound", "data"):
            blk.append(read(os.path.join(a.folder, names[kind])) if kind in names else b"")
        if len(blk[0]) % SECTOR:
            raise InputError("%s: VRAM block must be whole 2048-byte tiles" % names.get("vram"))
        blocks.append(blk)
    ntiles = sum(len(b[0]) for b in blocks) // SECTOR
    if ntiles != len(meta["tiles"]):
        raise InputError("VRAM blocks hold %d tiles but mung.json lists %d" % (ntiles, len(meta["tiles"])))
    slack = {k: bytes.fromhex(v) for k, v in meta.get("slack", {}).items()}
    data = build(meta["version"], blocks, meta["tiles"], slack)
    if os.path.exists(a.out) and not a.force:
        raise InputError("%s exists; pass --force" % a.out)
    with open(a.out, "wb") as fh:
        fh.write(data)
    print("%s -> %s (%d bytes)" % (a.folder, a.out, len(data)))
    return 0


def cmd_check(a):
    bad = 0
    for f in a.files:
        data = read(f)
        m = parse(data, f)
        same = build(m["version"], m["blocks"], m["tiles"], m["slack"]) == data
        bad += not same
        if not same or a.verbose:
            print("%s %s" % ("OK      " if same else "MISMATCH", f))
    print("%d file(s), %d mismatch(es)" % (len(a.files), bad))
    return 1 if bad else 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="mung.py", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd")
    s = sub.add_parser("info", help="entries and block sizes")
    s.add_argument("files", nargs="+")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_info)
    s = sub.add_parser("unpack", help="split into blocks, VRAM preview and WAVs")
    s.add_argument("file")
    s.add_argument("--out", required=True)
    s.add_argument("--rate", type=int, default=22050, help="WAV rate when the entry has no sound table (chunk -3)")
    s.add_argument("--no-wav", action="store_true")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_unpack)
    s = sub.add_parser("repack", help="rebuild a file from an unpacked folder")
    s.add_argument("folder")
    s.add_argument("--out", required=True)
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_repack)
    s = sub.add_parser("check", help="round-trip every file and compare bytes")
    s.add_argument("files", nargs="+")
    s.add_argument("-v", "--verbose", action="store_true")
    s.set_defaults(fn=cmd_check)
    a = p.parse_args(argv)
    if not getattr(a, "fn", None):
        p.print_help()
        return 2
    try:
        return a.fn(a)
    except (InputError, OSError, KeyError, ValueError, struct.error) as e:
        sys.stderr.write("error: %s\n" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
