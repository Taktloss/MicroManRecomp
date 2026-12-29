/* What the menu before the start and the one inside the game share. */
#ifndef MM_COMMON_H
#define MM_COMMON_H

#include <SDL3/SDL.h>

#include <functional>
#include <string>
#include <vector>

#include "mm_draw.h"
#include "mm_pages.h"
#include "mm_text.h"

struct ImGuiContext;

namespace mm {

/* The language of the menu lives in menu.ini beside the program. */
void load_language(const RecompLauncherCModProvider *);
void save_language();
/* So does the volume, which the game itself forgets. -1: none saved. */
int saved_volume();
void save_volume(int percent);

/* Keys, gamepads and the mouse -> the menu. Everything on the main thread. */
class Input {
public:
    /* true: the menu used it. Size of the window in its own units, for the mouse. */
    bool event(const SDL_Event &, Menu &, float window_w, float window_h);
    void tick(Menu &, Uint64 now_ms);     /* a held direction goes on by itself */
    void clear();
    Pad pad() const { return pad_; }

private:
    void press(Menu &, Key, Uint64 now);
    int held_ = -1;                       /* the direction that is held on a gamepad */
    SDL_JoystickID held_by_ = 0;
    Uint64 next_ = 0;
    struct Stick { SDL_JoystickID id; bool rested[2]; float at[2]; };
    std::vector<Stick> sticks_;
    Pad pad_ = Pad::Xbox;
};

/* An ImGui context of our own, for the time one menu is open. Never leaves another one switched. */
class Canvas {
public:
    ~Canvas() { close(); }
    bool draw(const Menu &, const View &);  /* into the bound framebuffer; the caller sets the viewport */
    void close();
    bool is_open() const { return context_ != nullptr; }

private:
    bool open();
    ImGuiContext *context_ = nullptr;
    Fonts fonts_{};
    float scale_ = 0;
};

}
#endif
