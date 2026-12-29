"""The race displays at the edges of a wide picture (mods/plugins/mmr_hud.h)."""
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGINS = os.path.join(HERE, "..", "..", "mods", "plugins")
CODE = r'''
#include "mmr_hud.h"
#include <assert.h>
#define XY(x, y) (((uint32_t)(uint16_t)(y) << 16) | (uint16_t)(x))
static uint32_t mem[64]; static uint32_t got[16]; static int side[16], n;
static uint32_t rd(uint32_t a) { return mem[a / 4]; }
static void put(uint32_t prim, int s) { got[n] = prim; side[n++] = s; }
int main(void) {
    static const uint32_t list[] = {
        /* 0: mode, nothing, picture 44 wide at the left */
        0x06000000, 0xE100000F, 0, 0x667F7F7F, XY(57, 22), 0, XY(44, 39),
        /* 28: only a mode, as before a line of text */
        0x02000000, 0xE100002F, 0,
        /* 40: a letter without mode, partly left of the picture */
        0x04000000, 0x66101010, XY(-8, 66), 0, XY(10, 7),
        /* 60: a face at the right, then its frame of four corners */
        0x06000000, 0xE100000F, 0, 0x667F7F7F, XY(439, 27), 0, XY(40, 26),
        0x09000000, 0x2C808080, XY(430, 20), 0, XY(480, 20), 0, XY(430, 60), 0, XY(480, 60), 0,
        /* 128: one flat colour */
        0x05000000, 0xE1000000, 0, 0x62404040, XY(380, 9), XY(40, 26),
        /* 152: the first and the last point of the bar between two players */
        0x06000000, 0xE100000F, 0, 0x64808080, XY(205, 220), 0, XY(11, 7),
        0x06000000, 0xE100000F, 0, 0x64808080, XY(296, 220), 0, XY(11, 7),
        /* 208: the name of the player on the right */
        0x06000000, 0xE100000F, 0, 0x64808080, XY(389, 219), 0, XY(80, 10),
    };
    memcpy(mem, list, sizeof list);
    assert(hud_edges(rd, put, 0, sizeof list, 512) == 6 && n == 6);
    assert(got[0] == 8 && side[0] == -1);      /* the word before the colour */
    assert(got[1] == 40 && side[1] == -1);
    assert(got[2] == 68 && side[2] == 1);
    assert(got[3] == 88 && side[3] == 1);
    assert(got[4] == 136 && side[4] == 1);
    assert(got[5] == 216 && side[5] == 1);     /* the bar stays whole in the middle */
    n = 0; assert(!hud_edges(rd, put, 8, 8, 512) && !n);           /* nothing drawn */
    n = 0; assert(!hud_edges(rd, put, 60, 20, 512) && !n);         /* the store began anew */
    n = 0; assert(!hud_edges(rd, put, 0, 20, 512) && !n);          /* ends within a packet */
    mem[0] = 0x40000000; assert(!hud_edges(rd, put, 0, 200, 512) && !n);   /* not a packet */
    mem[0] = 0; assert(!hud_edges(rd, put, 0, 200, 512) && !n);
    return 0;
}
'''


@unittest.skipUnless(shutil.which("cc"), "no C compiler")
class Hud(unittest.TestCase):
    def test_edges(self):
        with tempfile.TemporaryDirectory(dir=os.path.join(HERE, "..", "..", "build")) as d:
            with open(os.path.join(d, "t.c"), "w") as f:
                f.write(CODE)
            exe = os.path.join(d, "t")
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2", "-I", PLUGINS,
                            os.path.join(d, "t.c"), "-o", exe], check=True)
            subprocess.run([exe], check=True)


if __name__ == "__main__":
    unittest.main()
