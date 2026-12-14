"""Synthetic test data. No game data: everything here is built from scratch."""
import os
import struct

RAW = 2352


def _dirrec(name, lba, size, is_dir):
    n = name.encode("ascii")
    ln = 33 + len(n) + (len(n) + 1) % 2
    r = bytearray(ln)
    r[0] = ln
    struct.pack_into("<I", r, 2, lba)
    struct.pack_into(">I", r, 6, lba)
    struct.pack_into("<I", r, 10, size)
    struct.pack_into(">I", r, 14, size)
    r[25] = 2 if is_dir else 0
    r[32] = len(n)
    r[33:33 + len(n)] = n
    return bytes(r)


def make_disc(folder, files):
    """files: {"DIR/SUB/NAME.EXT": bytes}. Writes a MODE2/2352 image + cue; returns the cue path.
    Every directory fits in one sector."""
    tree = {}
    for path, data in files.items():
        node = tree
        parts = path.split("/")
        for p in parts[:-1]:
            node = node.setdefault(p, {})
        node[parts[-1]] = data
    sectors = {}
    nxt = [18]

    def alloc(n):
        lba = nxt[0]
        nxt[0] += max(1, (n + 2047) // 2048)
        return lba

    def place(node):
        lba = alloc(2048)
        recs = [_dirrec("\x00", lba, 2048, True), _dirrec("\x01", lba, 2048, True)]
        for name in sorted(node):
            v = node[name]
            if isinstance(v, dict):
                recs.append(_dirrec(name, place(v), 2048, True))
            else:
                f = alloc(len(v))
                for i in range(0, max(len(v), 1), 2048):
                    sectors[f + i // 2048] = v[i:i + 2048]
                recs.append(_dirrec(name + ";1", f, len(v), False))
        sectors[lba] = b"".join(recs)
        return lba

    root = place(tree)
    pvd = bytearray(2048)
    pvd[0] = 1
    pvd[1:6] = b"CD001"
    pvd[156:156 + 34] = _dirrec("\x00", root, 2048, True)
    sectors[16] = bytes(pvd)
    img = bytearray(nxt[0] * RAW)
    for lba, data in sectors.items():
        img[lba * RAW + 24:lba * RAW + 24 + len(data)] = data
    bin_path = os.path.join(folder, "t.bin")
    with open(bin_path, "wb") as fh:
        fh.write(img)
    cue = os.path.join(folder, "t.cue")
    with open(cue, "w") as fh:
        fh.write('FILE "t.bin" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n')
    return cue
