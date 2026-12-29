/* A sharper drawing of a figure, when the player has made one from the own disc: figures/<name>.png in the game's folder. */
#include <SDL3/SDL.h>

#include <cstring>

#include "mm_figure.h"

namespace mm {

bool sharp_figure(const std::string &folder, const std::string &name, Picture &out) {
    const std::string path = folder + "/figures/" + name + ".png";
    if (name.empty() || !SDL_GetPathInfo(path.c_str(), nullptr)) return false;
    SDL_Surface *file = SDL_LoadPNG(path.c_str());
    SDL_Surface *s = file ? SDL_ConvertSurface(file, SDL_PIXELFORMAT_RGBA32) : nullptr;
    SDL_DestroySurface(file);
    const bool ok = s && s->w >= 160 && s->h >= 104 && s->w <= 2048 && s->h <= 2048 && s->w * 104 == s->h * 160;   /* the disc's shape */
    if (ok) {
        Picture p;
        p.w = s->w;
        p.h = s->h;
        p.name = name;
        p.rgba.resize((size_t)p.w * p.h * 4);
        for (int y = 0; y < p.h; y++) std::memcpy(&p.rgba[(size_t)y * p.w * 4], (const uint8_t *)s->pixels + (size_t)y * s->pitch, (size_t)p.w * 4);
        out = enlarged(p, 1);
    }
    SDL_DestroySurface(s);
    return ok;
}

}
