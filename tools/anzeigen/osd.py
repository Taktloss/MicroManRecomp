"""Where the displays of a race lie on the disc (OSD.MNG) and which names the game looks for when it draws them."""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))
import mung                                                                 # noqa: E402
from tools.mmtrack import disc, xxh3                                        # noqa: E402

LEFT = 896                      # halfword of the video memory where x = 0 of the fields is; four pixels to a halfword
FILE = "OSD.MNG"


class Osd:
    """The tiles of the file: 32 halfwords by 32 rows, by their place in the video memory."""

    def __init__(self, data):
        c = mung.parse(data)
        self.tiles = {t: c["blocks"][0][0][i * 2048:i * 2048 + 2048] for i, t in enumerate(c["tiles"])}

    @classmethod
    def of(cls, cue):
        return cls(disc.read_file(cue, disc.find(cue, FILE)))

    def halfword(self, x, y):
        return struct.unpack_from("<H", self.tiles[y // 32 << 8 | x // 32], (y % 32 * 32 + x % 32) * 2)[0]

    def palette(self, clut):
        """16 halfwords: red in the lowest five bits, then green and blue; 0 is transparent."""
        return [self.halfword(clut[0] + i, clut[1]) for i in range(16)]

    def index(self, x, y):
        return self.halfword(LEFT + x // 4, y) >> x % 4 * 4 & 15

    def names(self, x, y, w, h, clut, light):
        """[(file name, (x, y, w, h) within the field)], one for each tile it reaches. light: drawn half transparent."""
        palette = xxh3.hash64(struct.pack("<16H", *self.palette(clut)))
        out = []
        for ty in range(y // 32, (y + h - 1) // 32 + 1):
            for tx in range(x // 128, (x + w - 1) // 128 + 1):
                a, b = max(x, tx * 128), max(y, ty * 32)
                c, d = min(x + w, tx * 128 + 128), min(y + h, ty * 32 + 32)
                tile = xxh3.hash64(self.tiles[ty << 8 | LEFT // 32 + tx])
                out.append(("texupload-%s4-%016X-%016X-32x32-%d-%d-%dx%d-P0-15.png" % (
                    "STP" if light else "P", tile, palette, a - tx * 128, b - ty * 32, c - a, d - b),
                    (a - x, b - y, c - a, d - b)))
        return out
