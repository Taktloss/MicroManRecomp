#include "mm_figure.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstring>

namespace mm {
namespace {

const int W = 160, H = 104, COLOURS = 9, SECTOR = 2048;
const int LOWEST = 464;       /* below it lie other pictures: one drawing has no last row */

/* Where the drawings lie: byte from halfword 512 of the video memory, and row. The palettes follow this order. */
const struct { const char *name; int x, y; } PLACES[FIGURES] = {
    {"V4", 320, 360}, {"Vortex", 320, 256}, {"Twister", 160, 360}, {"Mesme", 160, 256}, {"Waldo", 0, 361}, {"Pyra", 0, 256},
    {"Beatbox", 672, 104}, {"MawMaw", 672, 0}, {"Dynamo", 512, 104}, {"Roach", 352, 110}, {"Toxin", 192, 110}, {"Project-X", 32, 110}};

uint32_t u32(const uint8_t *p) { return p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24; }

}

const char *figure_name(int index) { return index >= 0 && index < FIGURES ? PLACES[index].name : ""; }

bool figure_of(const std::vector<uint8_t> &f, int index, Picture &out) {
    if (index < 0 || index >= FIGURES || f.size() < (size_t)SECTOR || std::memcmp(f.data(), "MUNG", 4)) return false;
    const int entries = f[6] | f[7] << 8;
    if (entries < 1 || 8 + 12 * entries > SECTOR) return false;
    /* the first block is the picture memory, in tiles of 32 x 32 halfwords; the header says where each one goes */
    const uint32_t tiles = u32(&f[8]) / SECTOR;
    const size_t table = 8 + 12 * (size_t)entries;
    if (table + 2 * (size_t)tiles > (size_t)SECTOR || f.size() < (size_t)SECTOR * (1 + (size_t)tiles)) return false;
    std::array<int, 65536> at;
    at.fill(-1);
    for (uint32_t i = 0; i < tiles; i++) at[f[table + 2 * i] | f[table + 2 * i + 1] << 8] = (int)i;
    bool whole = true;
    const auto byte = [&](int x, int y) -> int {
        const int t = at[(y / 32) << 8 | (16 + x / 64)];
        if (t < 0) { whole = false; return 0; }
        return f[SECTOR * (1 + (size_t)t) + (y % 32) * 64 + x % 64];
    };
    uint8_t colour[256][4];
    for (int i = 0; i < 256; i++) {
        const int v = byte(2 * i, index * COLOURS) | byte(2 * i + 1, index * COLOURS) << 8;
        for (int k = 0; k < 3; k++) colour[i][k] = (uint8_t)((v >> (5 * k) & 31) * 255 / 31);
        colour[i][3] = v ? 255 : 0;
    }
    Picture p;
    p.w = W;
    p.h = H;
    p.name = PLACES[index].name;
    p.rgba.resize(W * H * 4);
    for (int y = 0; y < H; y++)
        for (int x = 0; x < W; x++)
            std::memcpy(&p.rgba[(y * W + x) * 4], colour[byte(PLACES[index].x + x, std::min(PLACES[index].y + y, LOWEST - 1))], 4);
    if (!whole) return false;
    out = std::move(p);
    return true;
}

Picture enlarged(const Picture &in, int scale) {
    Picture out;
    if (in.w < 1 || in.h < 1 || scale < 1) return out;
    out.name = in.name;
    out.w = in.w * scale;
    out.h = in.h * scale * 3 / 2;
    /* cubic, one direction after the other, with the colours weighted by how solid the dot is: else the empty
     * dots around the figure would darken its edge */
    const auto spread = [](const std::vector<float> &src, int n, int lines, int m) {   /* n -> m, and turned by 90 degrees */
        std::vector<float> dst((size_t)m * lines * 4);
        for (int i = 0; i < m; i++) {
            const float at = (i + .5f) * n / m - .5f;
            const int base = (int)std::floor(at);
            float weight[4];
            for (int k = 0; k < 4; k++) {
                const float d = std::fabs(at - (base - 1 + k));
                weight[k] = d < 1 ? 1.5f * d * d * d - 2.5f * d * d + 1 : d < 2 ? -.5f * d * d * d + 2.5f * d * d - 4 * d + 2 : 0;
            }
            for (int l = 0; l < lines; l++)
                for (int c = 0; c < 4; c++) {
                    float sum = 0;
                    for (int k = 0; k < 4; k++) sum += weight[k] * src[((size_t)l * n + std::clamp(base - 1 + k, 0, n - 1)) * 4 + c];
                    dst[((size_t)i * lines + l) * 4 + c] = sum;
                }
        }
        return dst;
    };
    std::vector<float> a((size_t)in.w * in.h * 4);
    for (size_t i = 0; i < a.size(); i++) a[i] = i % 4 == 3 ? in.rgba[i] / 255.f : in.rgba[i] / 255.f * (in.rgba[i | 3] / 255.f);
    a = spread(spread(a, in.w, in.h, out.w), in.h, out.w, out.h);
    out.rgba.resize(a.size());
    for (size_t i = 0; i < a.size(); i += 4) {
        const float solid = std::clamp(a[i + 3], 0.f, 1.f);
        for (int c = 0; c < 3; c++) out.rgba[i + c] = solid > .004f ? (uint8_t)std::lround(std::clamp(a[i + c] / solid, 0.f, 1.f) * 255) : 0;
        out.rgba[i + 3] = (uint8_t)std::lround(solid * 255);
    }
    return out;
}

}
