"""The file with the record and the ghost of an own circuit (mods/plugins/mmr_best.h)."""
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGINS = os.path.join(HERE, "..", "..", "mods", "plugins")
CODE = r'''
#include "mmr_best.h"
#include <assert.h>
int main(int argc, char **argv) {
    static Best a, b; const char *p = argv[1]; (void)argc;
    assert(!best_load(p, &b) && !b.record && !b.size);              /* none yet */
    a.record = 31200; assert(best_save(p, &a));                     /* a record without a ghost */
    assert(best_load(p, &b) && b.record == 31200 && !b.size);
    a.lap = 10680; a.size = 8 + 10 * 267; a.ghost[2] = 267 & 255; a.ghost[3] = 267 >> 8;
    for (unsigned i = 8; i < a.size; i++) a.ghost[i] = (uint8_t)(i * 7);
    assert(best_save(p, &a) && best_load(p, &b) && !memcmp(&a, &b, sizeof a));     /* replaces the old one */
    FILE *f = fopen(p, "r+b"); fseek(f, 500, SEEK_SET); fputc(0x55, f); fclose(f);
    assert(!best_load(p, &b) && !b.record);                         /* one byte wrong */
    assert(best_save(p, &a));
    f = fopen(p, "ab"); fputc(0, f); fclose(f); assert(!best_load(p, &b));         /* too long */
    a.ghost[2]++; assert(best_save(p, &a) && !best_load(p, &b));    /* more samples than bytes */
    a.size = BEST_GHOST_MAX; a.ghost[2] = 2400 & 255; a.ghost[3] = 2400 >> 8;
    assert(best_save(p, &a) && best_load(p, &b) && b.size == BEST_GHOST_MAX);      /* the longest lap */
    assert(!best_save("/nowhere/at/all", &a));
    return 0;
}
'''


@unittest.skipUnless(shutil.which("cc"), "no C compiler")
class Best(unittest.TestCase):
    def test_file(self):
        with tempfile.TemporaryDirectory(dir=os.path.join(HERE, "..", "..", "build")) as d:
            open(os.path.join(d, "t.c"), "w").write(CODE)
            exe = os.path.join(d, "t")
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2",
                            "-I", PLUGINS, "-o", exe, os.path.join(d, "t.c")], check=True)
            subprocess.run([exe, os.path.join(d, "x.best")], check=True)
            self.assertEqual([n for n in os.listdir(d) if n.endswith(".new")], [])


if __name__ == "__main__":
    unittest.main()
