#include "mm_preview.h"

#include <algorithm>
#include <cmath>
#include <cstring>

#include "hd_texture_enlarge.h"

#include "mm_preview_floor.inc"

namespace mm {
namespace {

struct Dot { float r, g, b, a; };

/* nearest: every dot of the picture is a sharp block, as the console draws it */
template <class At> Dot sample(int w, int h, float x, float y, bool nearest, At at) {
    if (nearest) return at(std::clamp((int)std::floor(x), 0, w - 1), std::clamp((int)std::floor(y), 0, h - 1));
    x -= .5f;
    y -= .5f;
    const int ix = (int)std::floor(x), iy = (int)std::floor(y);
    Dot sum{};
    for (int k = 0; k < 4; k++) {
        const float part = (k & 1 ? x - ix : 1 - x + ix) * (k & 2 ? y - iy : 1 - y + iy);
        const Dot d = at(std::clamp(ix + (k & 1), 0, w - 1), std::clamp(iy + k / 2, 0, h - 1));
        sum.r += d.r * d.a * part;
        sum.g += d.g * d.a * part;
        sum.b += d.b * d.a * part;
        sum.a += d.a * part;
    }
    if (sum.a > 0) { sum.r /= sum.a; sum.g /= sum.a; sum.b /= sum.a; }
    return sum;
}

/* with the empty border the game's own enlarger wants */
bool enlarge_figure(const Picture &in, int factor, Picture &out) {
    const int b = (int)kHdEnlargeBorder, w = in.w + 2 * b;
    std::vector<uint8_t> source((size_t)w * (in.h + 2 * b) * 4);
    for (int y = 0; y < in.h; y++)
        std::memcpy(&source[((size_t)(y + b) * w + b) * 4], &in.rgba[(size_t)y * in.w * 4], (size_t)in.w * 4);
    out.w = in.w * factor;
    out.h = in.h * factor;
    return hd_texture_enlarge(source.data(), (uint32_t)in.w, (uint32_t)in.h, (unsigned)factor, out.rgba);
}

}

Picture preview(const Picture &figure, int enlarge) {
    Picture out, large;
    out.w = 2 * PREVIEW_W;
    out.h = PREVIEW_H;
    out.rgba.assign((size_t)out.w * out.h * 4, 255);
    const bool there = figure.w > 0 && figure.h > 0 && figure.rgba.size() == (size_t)figure.w * figure.h * 4;
    const bool smooth = there && (enlarge == 2 || enlarge == 4) && enlarge_figure(figure, enlarge, large);

    /* the figure from its highest dot down, in the middle; its dots are half as high again as wide, as on the television */
    const float dot = 4.5f;
    int left = figure.w, right = 0, top = figure.h;
    if (there)
        for (int y = 0; y < figure.h; y++)
            for (int x = 0; x < figure.w; x++)
                if (figure.rgba[((size_t)y * figure.w + x) * 4 + 3]) {
                    left = std::min(left, x);
                    right = std::max(right, x + 1);
                    top = std::min(top, y);
                }
    const float from_x = (left + right) / 2.f - PREVIEW_W / 2.f / dot, from_y = top - 3.f;

    for (int half = 0; half < 2; half++)
        for (int y = 0; y < PREVIEW_H; y++)
            for (int x = 0; x < PREVIEW_W; x++) {
                const auto floor_dot = [&](const unsigned char *dots, const unsigned char *colours, int w) {
                    return [=](int i, int k) {
                        const unsigned char *c = colours + dots[k * w + i] * 3;
                        return Dot{(float)c[0], (float)c[1], (float)c[2], 1};
                    };
                };
                const float u = (x + .5f) / PREVIEW_W, v = (y + .5f) / PREVIEW_H;
                Dot d = half ? sample(kSharpW, kSharpH, u * kSharpW, v * kSharpH, false, floor_dot(kSharpDots, kSharpColours, kSharpW))
                             : sample(kOriginalW, kOriginalH, u * kOriginalW, v * kOriginalH, true, floor_dot(kOriginalDots, kOriginalColours, kOriginalW));
                const float fx = from_x + (x + .5f) / dot, fy = from_y + (y + .5f) / (dot * 1.5f);
                if (there && fx >= 0 && fy >= 0 && fx < figure.w && fy < figure.h) {
                    const bool hd = half && smooth;
                    const Picture &p = hd ? large : figure;
                    const int n = hd ? enlarge : 1;
                    const Dot f = sample(p.w, p.h, fx * n, fy * n, !hd, [&](int i, int k) {
                        const uint8_t *c = &p.rgba[((size_t)k * p.w + i) * 4];
                        return Dot{(float)c[0], (float)c[1], (float)c[2], c[3] / 255.f};
                    });
                    d.r += (f.r - d.r) * f.a;
                    d.g += (f.g - d.g) * f.a;
                    d.b += (f.b - d.b) * f.a;
                }
                uint8_t *to = &out.rgba[((size_t)y * out.w + half * PREVIEW_W + x) * 4];
                to[0] = (uint8_t)std::lround(d.r);
                to[1] = (uint8_t)std::lround(d.g);
                to[2] = (uint8_t)std::lround(d.b);
            }
    return out;
}

}
