#include <SDL3/SDL.h>

#include <cstdio>
#include <filesystem>
#include <fstream>

#include "../mm_figure.h"
#include "check.h"

using namespace mm;

static void save(const std::string &path, int w, int h) {
    SDL_Surface *s = SDL_CreateSurface(w, h, SDL_PIXELFORMAT_RGBA32);
    SDL_FillSurfaceRect(s, nullptr, SDL_MapSurfaceRGBA(s, 10, 200, 30, 255));
    SDL_SavePNG(s, path.c_str());
    SDL_DestroySurface(s);
}

int main() {
    const std::string dir = (std::filesystem::path(MM_TEST_DIR) / "figure-file").string();
    std::filesystem::create_directories(dir + "/figures");
    save(dir + "/figures/V4.png", 640, 416);
    save(dir + "/figures/Pyra.png", 640, 640);
    std::ofstream(dir + "/figures/Waldo.png") << "no picture";
    Picture p;
    CHECK(sharp_figure(dir, "V4", p));
    CHECK(p.w == 640 && p.h == 624 && p.name == "V4");       /* as the television showed it */
    const size_t mid = ((size_t)300 * 640 + 300) * 4;
    CHECK(p.rgba.size() == 640u * 624 * 4 && p.rgba[mid] == 10 && p.rgba[mid + 1] == 200 && p.rgba[mid + 2] == 30 && p.rgba[mid + 3] == 255);
    Picture other;
    CHECK(!sharp_figure(dir, "Pyra", other));                /* not the shape of a drawing */
    CHECK(!sharp_figure(dir, "Waldo", other));
    CHECK(!sharp_figure(dir, "Roach", other) && other.rgba.empty());
    std::puts("figure file ok");
}
