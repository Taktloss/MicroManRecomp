"""python3 -m tools.anzeigen.eigene <disc.cue> <game folder>: sharp portraits for the race, from the player's own disc.

The portraits of a race, 40 by 26 pixels, are shrunk from the drawings of the character selection, 160 by 104. This puts
the drawings themselves in their place. They belong to the game: the pictures stay on this computer and are never shipped."""
import argparse
import os
import struct
import sys

from tools.mmtrack import disc, png

from . import osd
import mung

FILE = "CHARSEL.MNG"
W, H, SCALE, COLOURS = 40, 26, 4, 9
FOLDER = os.path.join("mods", "texture-packs", "SLES-01921", "replacements", "anzeigen")
# The race's portrait (osd's x, y), the drawing (byte from halfword 512, row), whether the race shows it mirrored.
# The palettes of both follow this order, nine each: the figure's own colours and those of the eight players.
PORTRAITS = (
    ("V4", 440, 208, 320, 360, False), ("Vortex", 440, 182, 320, 256, True), ("Twister", 440, 156, 160, 360, True),
    ("Mesme", 440, 130, 160, 256, False), ("Waldo", 440, 104, 0, 361, False), ("Pyra", 440, 78, 0, 256, False),
    ("Beatbox", 440, 52, 672, 104, False), ("MawMaw", 440, 26, 672, 0, False), ("Dynamo", 440, 0, 512, 104, False),
    ("Roach", 336, 207, 352, 110, False), ("Toxin", 336, 181, 192, 110, False), ("Project-X", 336, 155, 32, 110, False),
)
LOWEST = 464                    # below it lie other pictures: Waldo's last row is missing there


class Drawings:
    def __init__(self, data):
        c = mung.parse(data)
        self.tiles = {t: c["blocks"][0][0][i * 2048:i * 2048 + 2048] for i, t in enumerate(c["tiles"])}

    def row(self, x, y, n):
        out = bytearray()
        while n:
            k = min(n, 64 - x % 64)
            at = y % 32 * 64 + x % 64
            out += self.tiles[y // 32 << 8 | 16 + x // 64][at:at + k]
            x, n = x + k, n - k
        return bytes(out)

    def palette(self, i):
        return struct.unpack("<256H", self.row(0, i, 512))

    def picture(self, number, colours):
        """Rows of RGBA bytes."""
        _, _, _, x, y, mirrored = PORTRAITS[number]
        rgba = [bytes(((v & 31) * 255 // 31, (v >> 5 & 31) * 255 // 31, (v >> 10 & 31) * 255 // 31, 255)) if v else bytes(4)
                for v in self.palette(number * COLOURS + colours)]
        rows = [self.row(x, min(y + j, LOWEST - 1), W * SCALE) for j in range(H * SCALE)]
        return [b"".join(rgba[v] for v in (reversed(r) if mirrored else r)) for r in rows]


def pictures(cue):
    """{file name: (w, h, rows of RGBA bytes)}"""
    o = osd.Osd.of(cue)
    d = Drawings(disc.read_file(cue, disc.find(cue, FILE)))
    out = {}
    for i, (_, x, y, *_) in enumerate(PORTRAITS):
        for c in range(COLOURS):
            rows = d.picture(i, c)
            for name, (a, b, w, h) in o.names(x, y, W, H, (osd.LEFT, 16 + i * COLOURS + c), False):
                out[name] = (w * SCALE, h * SCALE, [r[a * SCALE * 4:(a + w) * SCALE * 4]
                                                    for r in rows[b * SCALE:(b + h) * SCALE]])
    return out


def main(argv=None):
    p = argparse.ArgumentParser(prog="python3 -m tools.anzeigen.eigene", description=__doc__)
    p.add_argument("cue")
    p.add_argument("game")
    a = p.parse_args(argv)
    # "bundled" only exists beside a built game: the project folder has "mods" too, and these pictures must not end up in Git.
    if not os.path.isdir(os.path.join(a.game, "mods", "bundled")):
        sys.exit("Das ist kein Spielordner: %s" % a.game)
    folder = os.path.join(a.game, FOLDER)
    os.makedirs(folder, exist_ok=True)
    made = pictures(a.cue)
    for name, (w, h, rows) in made.items():
        png.write_raw(os.path.join(folder, name), w, h, rows, 9)
    print("%d Bilder in %s" % (len(made), folder))


if __name__ == "__main__":
    main()
