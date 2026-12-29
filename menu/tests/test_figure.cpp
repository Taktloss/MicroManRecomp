#include <cstring>
#include <fstream>
#include <iterator>
#include <string>

#include "../mm_figure.h"
#include "check.h"

using namespace mm;

/* A file like CHARSEL.MNG with every tile from halfword 512 on: dot (x, y) has the colour x + y. */
static std::vector<uint8_t> made() {
    std::vector<uint8_t> f(2048);
    std::memcpy(f.data(), "MUNG", 4);
    f[5] = 4; f[6] = 1;
    const int n = 16 * 16;
    const uint32_t vram = n * 2048;
    for (int i = 0; i < 4; i++) f[8 + i] = (uint8_t)(vram >> 8 * i);
    for (int t = 0; t < n; t++) {
        f[20 + 2 * t] = (uint8_t)(16 + t % 16);
        f[21 + 2 * t] = (uint8_t)(t / 16);
        for (int y = 0; y < 32; y++)
            for (int x = 0; x < 64; x++) f.push_back((uint8_t)(t % 16 * 64 + x + t / 16 * 32 + y));
    }
    return f;
}

int main(int argc, char **argv) {
    if (argc == 4) {          /* <CHARSEL.MNG> <index> <out>: the bytes, to compare them with tools/anzeigen */
        std::ifstream in(argv[1], std::ios::binary);
        const std::vector<uint8_t> f((std::istreambuf_iterator<char>(in)), {});
        Picture p;
        CHECK(figure_of(f, std::stoi(argv[2]), p));
        std::ofstream(argv[3], std::ios::binary).write((const char *)p.rgba.data(), (std::streamsize)p.rgba.size());
        return 0;
    }
    const auto good = made();
    Picture p;
    CHECK(figure_of(good, 0, p));
    SAME(p.w, 160); SAME(p.h, 104); SAME(p.name, std::string("V4"));
    {   /* first dot: byte 320, row 360 -> colour (320 + 360) % 256 = 168 -> palette bytes 336, 337 of row 0 */
        const int v = (336 & 255) | (337 & 255) << 8;
        SAME((int)p.rgba[0], (v & 31) * 255 / 31);
        SAME((int)p.rgba[2], (v >> 10 & 31) * 255 / 31);
        SAME((int)p.rgba[3], 255);
    }
    for (int i = 0; i < FIGURES; i++) CHECK(figure_of(good, i, p));

    p = {};
    CHECK(!figure_of(good, -1, p));
    CHECK(!figure_of(good, FIGURES, p));
    CHECK(!figure_of({}, 0, p));
    auto bad = good; bad[0] = 'X';
    CHECK(!figure_of(bad, 0, p));
    bad = good; bad.resize(bad.size() - 1);                /* cut off */
    CHECK(!figure_of(bad, 0, p));
    bad = good; bad.resize(100);
    CHECK(!figure_of(bad, 0, p));
    bad = good; bad[6] = bad[7] = 255;                     /* more entries than fit */
    CHECK(!figure_of(bad, 0, p));
    bad = good; bad[8] = bad[9] = bad[10] = bad[11] = 255;    /* more tiles than fit */
    CHECK(!figure_of(bad, 0, p));
    bad = good; bad[20] = 0;                               /* the tile with the palette lies elsewhere */
    CHECK(!figure_of(bad, 0, p));
    CHECK(p.rgba.empty());

    Picture dot;
    dot.w = 3; dot.h = 2; dot.name = "x"; dot.rgba.assign(24, 0);
    for (int c : {0, 3}) dot.rgba[4 + c] = 255;            /* one red dot, the rest empty */
    const Picture big = enlarged(dot, 4);
    SAME(big.w, 12); SAME(big.h, 12); SAME(big.rgba.size(), (size_t)12 * 12 * 4);
    for (size_t i = 0; i < big.rgba.size(); i += 4)
        if (big.rgba[i + 3] > 8) { CHECK(big.rgba[i] > 250); SAME((int)big.rgba[i + 1], 0); }     /* no dark edge */
    CHECK(enlarged({}, 4).rgba.empty());
    std::puts("figure ok");
}
