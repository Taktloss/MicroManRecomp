/* How the menu looks: everything drawn here, in a picture of 1280 x 720 that is scaled to the window and, on wider
 * screens, stands in the middle. Needs Dear ImGui's draw list and nothing else of it. */
#ifndef MM_DRAW_H
#define MM_DRAW_H

#include <string>
#include <vector>

#include "mm_core.h"

struct ImDrawList;
struct ImFont;
struct ImFontAtlas;

namespace mm {

enum class Pad { Xbox, PlayStation, Nintendo };

struct Figure {
    unsigned long long texture = 0;   /* 0: none, the capsule stays empty */
    int w = 0, h = 0;
    std::string name;
};

struct View {
    float w = 1280, h = 720;          /* the window in pixels */
    double time = 0;                  /* seconds, for the microbes */
    float backdrop = 1;               /* below 1 the game shows through */
    bool in_game = false;
    Pad pad = Pad::Xbox;
    const Figure *figure = nullptr;
    const Figure *preview = nullptr;  /* mm_preview.h: the original in the left half, HD in the right one */
    /* the work before the start: a card with a bar instead of the page. Below 0: no number known */
    bool busy = false;
    float progress = -1;
    std::string busy_text;
    bool can_cancel = false;
};

struct Fonts { ImFont *logo, *logo_small, *name, *title, *entry, *tab, *row, *small; };

float scale_of(float w, float h);
void to_menu(float w, float h, float px, float py, float *x, float *y);   /* window -> 1280 x 720 */
Fonts add_fonts(ImFontAtlas *, float scale);
void draw(ImDrawList *, const Fonts &, const Menu &, const View &);

/* Texts that had to be cut short since the last call: the menu's own must never be. */
std::vector<std::string> take_cut();

}
#endif
