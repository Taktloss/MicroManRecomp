/* What the menu before the start and the one inside the game share. */
#ifndef MM_COMMON_H
#define MM_COMMON_H

#include <SDL3/SDL.h>

#include <functional>
#include <set>
#include <string>
#include <utility>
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
bool saved_app_disc();                  /* the Android app is built with the disc inside */
void save_app_disc(bool inside);
int saved_volume();
/* What the game that starts next loads: the automatic save, or nothing. */
void go_on_where_left(bool yes);
void put_environment(const char *name, const char *value);     /* null: take it away */
/* Player 1 plays with the keyboard and every gamepad, whichever is used at the moment. Read once per run of the program. */
void all_devices(bool on);
bool all_devices();
void save_volume(int percent);
/* The look, see mm_look.h. -1: never chosen, 0 with the improvements, 1 as on the console. */
int saved_original();
void save_original(bool original);
/* the player wants the keyboard for player 1, also when a gamepad is used in the menu */
bool saved_keyboard();
void save_keyboard(bool wanted);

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

/* What is still held when the menu closes must not reach the game: neither as a button that is down, nor as the
 * repeats of a key. A held Esc would leave a network game. */
class Held {
public:
    bool event(const SDL_Event &);        /* every event; true: a repeat of something that has to be let go first */
    void wait() { wait_ = down_; }        /* the menu closes */
    void forget() { wait_.clear(); }
    bool waiting() const { return !wait_.empty(); }
    bool button(SDL_JoystickID pad, int b) const { return down_.count({(int)pad + 1, b}) != 0; }

private:
    std::set<std::pair<int, int>> down_, wait_;   /* {0, scancode} or {gamepad + 1, button} */
};

/* Changed inside the game: the start menu that follows gets the old values from the runtime. -1: nothing changed. */
struct Changed { int fullscreen = -1, vsync = -1, smooth = -1; };
extern Changed g_changed;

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
