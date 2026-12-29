#include <cstdio>
#include <cstring>

#include "../mm_preview.h"
#include "check.h"

using namespace mm;

static bool half_same(const Picture &a, const Picture &b, int half) {
    for (int y = 0; y < a.h; y++)
        if (std::memcmp(&a.rgba[((size_t)y * a.w + half * PREVIEW_W) * 4], &b.rgba[((size_t)y * b.w + half * PREVIEW_W) * 4], PREVIEW_W * 4)) return false;
    return true;
}

int main() {
    const Picture empty = preview({}, 4);
    SAME(empty.w, 2 * PREVIEW_W); SAME(empty.h, PREVIEW_H); SAME(empty.rgba.size(), (size_t)empty.w * empty.h * 4);
    for (size_t i = 3; i < empty.rgba.size(); i += 4) CHECK(empty.rgba[i] == 255);
    CHECK(half_same(empty, preview({}, 0), 1));          /* our own pictures are sharp whatever is enlarged */

    Picture ring;                                        /* a red disc with an empty edge */
    ring.w = 160; ring.h = 104; ring.rgba.assign(160 * 104 * 4, 0);
    for (int y = 0; y < 104; y++)
        for (int x = 0; x < 160; x++)
            if ((x - 80) * (x - 80) + (y - 52) * (y - 52) < 900) { ring.rgba[(y * 160 + x) * 4] = 255; ring.rgba[(y * 160 + x) * 4 + 3] = 255; }
    const Picture off = preview(ring, 0), two = preview(ring, 2), four = preview(ring, 4);
    CHECK(half_same(off, two, 0) && half_same(off, four, 0) && !half_same(off, empty, 0));     /* the original stays as it is */
    CHECK(!half_same(off, two, 1) && !half_same(two, four, 1));
    const auto at = [](const Picture &p, int half, int x, int y) { return &p.rgba[((size_t)y * p.w + half * PREVIEW_W + x) * 4]; };
    for (int half : {0, 1}) { const uint8_t *c = at(four, half, PREVIEW_W / 2, 200); CHECK(c[0] == 255 && c[1] == 0 && c[2] == 0); }

    ring.rgba.resize(5);                                 /* never trusted */
    CHECK(half_same(preview(ring, 4), empty, 0));
    std::puts("preview ok");
}
