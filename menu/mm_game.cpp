/* The same menu inside the game: F10, Ctrl+L, or Select together with a press on the left stick.
 *
 * The runtime asks one provider for an in-game menu (psx_menu_host.h). Everything but draw() and detach() runs on the
 * main thread; draw() may run on the one that draws. The lock below keeps the two apart, the pages are only ever
 * asked on the main thread, because they read the mods there.
 */
#include <SDL3/SDL.h>

#include <algorithm>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <mutex>
#include <set>
#include <thread>

#include "host_osd.h"
#include "mm_common.h"
#include "mod_plugins.h"
#include "psx_menu_host.h"

namespace {

using namespace mm;

class GameHost : public Host {
public:
    explicit GameHost(const PsxMenuHost *h) : h_(h) {
        if (h->launcher_game_info) h->launcher_game_info(&info_);
        h->video_get(&video_);
    }

    bool in_game() const override { return true; }
    bool netplay() const override { return h_->netplay_active() != 0; }
    const RecompLauncherCModProvider *mods() const override { return info_.mods; }

    /* What the runtime takes over at once. The rest is set before the start. */
    bool has(Set s) const override { return s == Set::Fullscreen || s == Set::Vsync || s == Set::Volume; }
    Choice get(Set s) const override {
        const std::string off = T(Text::Off), on = T(Text::On);
        if (s == Set::Fullscreen) {
            Choice c{{off, on}, video_.fullscreen};
            if (c.now == 2) c.names.push_back(T(Text::Exclusive));
            return c;
        }
        if (s == Set::Vsync) {
            Choice c{{off, on, T(Text::Adaptive)}, 0};
            if (info_.has_vsync_vrr) c.names.push_back("VRR");
            for (int i = 0; i < 4; i++)
                if (kVsync[i] == video_.vsync) c.now = i;
            return c;
        }
        return volume_choice(host_volume_get());
    }
    void set(Set s, int i) override {
        if (s == Set::Volume) {
            host_volume_set(i * 5);
            save_volume(i * 5);
            return;
        }
        if (s == Set::Fullscreen) video_.fullscreen = i;
        else video_.vsync = kVsync[i];
        h_->video_apply(&video_);
    }

    bool mod_set(const std::string &p, const std::string &f, const char *o, const std::string &v) override {
        h_->mod_set(p.c_str(), f.c_str(), o, v.c_str());
        return true;                    /* done a moment later; the answer only says whether it needs a restart */
    }
    bool mod_live(const std::string &p, const std::string &f) const override { return psx_mod_option_live_capable(p.c_str(), f.c_str()); }
    bool mod_online(const std::string &p, const std::string &f) const override { return psx_mod_option_live_host_only(p.c_str(), f.c_str()); }
    void language_changed() override { save_language(); }
    void go(Go g) override { wanted = (int)g; }

    int wanted = -1;

private:
    static constexpr int kVsync[4] = {0, 1, -1, 2};
    const PsxMenuHost *h_;
    RecompLauncherCGameInfo info_{};
    PsxHostVideoSettings video_{};
};

struct Shown {
    explicit Shown(const PsxMenuHost *h) : host(h), pages(host), menu(pages, "start") {}
    GameHost host;
    Pages pages;
    Menu menu;
};

std::mutex g_lock;
const PsxMenuHost *g_host;
SDL_Window *g_window;
std::thread::id g_main;
std::unique_ptr<Shown> g_menu;
Input g_input;
Canvas g_canvas;             /* only on the drawing thread */
Uint64 g_began;

/* What is still held when the menu closes must not reach the game: until all of it is let go, the runtime
 * goes on believing the menu is open, only without the pause and without a picture. */
std::set<int> g_held;        /* gamepad buttons, id * 256 + button */
std::set<int> g_wait_pad;
std::vector<int> g_wait_keys;

void open_menu() {
    g_menu = std::make_unique<Shown>(g_host);
    load_language(g_menu->host.mods());
    g_menu->menu.refresh();
    g_input.clear();
    g_wait_pad.clear();
    g_wait_keys.clear();
    g_began = SDL_GetTicks();
    g_host->set_paused(1);              /* a network game goes on */
}

void close_menu() {
    if (!g_menu) return;
    g_menu.reset();
    g_input.clear();
    g_wait_pad = g_held;
    int n = 0;
    const bool *down = SDL_GetKeyboardState(&n);
    g_wait_keys.clear();
    for (int i = 0; i < n; i++)
        if (down[i]) g_wait_keys.push_back(i);
    g_host->set_paused(0);
}

bool letting_go() {
    const bool *down = SDL_GetKeyboardState(nullptr);
    g_wait_keys.erase(std::remove_if(g_wait_keys.begin(), g_wait_keys.end(), [&](int k) { return !down[k]; }), g_wait_keys.end());
    return !g_wait_keys.empty() || !g_wait_pad.empty();
}

void put_environment(const char *name, const char *value) {
#ifdef _WIN32
    _putenv_s(name, value);
#else
    setenv(name, value, 1);
#endif
}

void act() {
    if (!g_menu || g_menu->host.wanted < 0) return;
    const Host::Go go = (Host::Go)g_menu->host.wanted;
    g_menu->host.wanted = -1;
    if (go != Host::Go::Resume && go != Host::Go::Restart && go != Host::Go::MainMenu && go != Host::Go::Quit) return;
    close_menu();
    if (go == Host::Go::Restart) {
        put_environment("PSX_NO_LAUNCHER", "1");      /* the new process inherits it: into the game, not into the start menu */
        g_host->request_exit(PSX_MENU_EXIT_RELAUNCH);
    }
    if (go == Host::Go::MainMenu) g_host->request_exit(PSX_MENU_EXIT_TO_FRONTEND);
    if (go == Host::Go::Quit) g_host->request_exit(PSX_MENU_EXIT_QUIT);
}

int attach(void *, void *window, void *, const PsxMenuHost *host) {
    if (!host || host->abi_version != PSX_MENU_ABI_VERSION) return 0;
    std::lock_guard<std::mutex> l(g_lock);
    g_host = host;
    g_window = (SDL_Window *)window;
    g_main = std::this_thread::get_id();
    static bool first = true;           /* started without the start menu, or anew: the volume is not set yet */
    if (const int v = saved_volume(); first && v >= 0) host_volume_set(v);
    first = false;
    g_held.clear();
    return 1;
}

int event(void *, const void *p) {
    if (!p) return 0;
    const SDL_Event &e = *(const SDL_Event *)p;
    std::lock_guard<std::mutex> l(g_lock);
    if (!g_host) return 0;
    bool toggle = false;
    if (e.type == SDL_EVENT_KEY_DOWN)
        toggle = !e.key.repeat && (e.key.key == SDLK_F10 || (e.key.key == SDLK_L && (e.key.mod & SDL_KMOD_CTRL)));
    if (e.type == SDL_EVENT_GAMEPAD_BUTTON_DOWN) {
        const int pad = (int)e.gbutton.which * 256, b = e.gbutton.button;
        g_held.insert(pad + b);
        toggle = (b == SDL_GAMEPAD_BUTTON_BACK || b == SDL_GAMEPAD_BUTTON_LEFT_STICK) && g_held.count(pad + SDL_GAMEPAD_BUTTON_BACK) &&
                 g_held.count(pad + SDL_GAMEPAD_BUTTON_LEFT_STICK);
    }
    if (e.type == SDL_EVENT_GAMEPAD_BUTTON_UP) {
        g_held.erase((int)e.gbutton.which * 256 + e.gbutton.button);
        g_wait_pad.erase((int)e.gbutton.which * 256 + e.gbutton.button);
    }
    if (e.type == SDL_EVENT_GAMEPAD_REMOVED)
        for (std::set<int> *s : {&g_held, &g_wait_pad})
            for (auto i = s->begin(); i != s->end();) i = *i / 256 == (int)e.gdevice.which ? s->erase(i) : std::next(i);
    if (toggle) {
        if (g_menu) close_menu();
        else open_menu();
        return 1;
    }
    if (!g_menu) return 0;
    int w = 0, h = 0;
    SDL_GetWindowSize(g_window, &w, &h);
    g_input.event(e, g_menu->menu, (float)w, (float)h);
    act();
    switch (e.type) {        /* everything the player does stays here; the window's own events go on */
    case SDL_EVENT_KEY_DOWN: case SDL_EVENT_KEY_UP: case SDL_EVENT_TEXT_INPUT: case SDL_EVENT_GAMEPAD_BUTTON_DOWN:
    case SDL_EVENT_GAMEPAD_BUTTON_UP: case SDL_EVENT_GAMEPAD_AXIS_MOTION: case SDL_EVENT_MOUSE_MOTION:
    case SDL_EVENT_MOUSE_BUTTON_DOWN: case SDL_EVENT_MOUSE_BUTTON_UP: case SDL_EVENT_MOUSE_WHEEL:
        return 1;
    default:
        return 0;
    }
}

/* The runtime asks this once per picture on the main thread: the place for a held direction, too. */
int is_open(void *) {
    std::lock_guard<std::mutex> l(g_lock);
    if (std::this_thread::get_id() != g_main) return g_menu != nullptr;
    if (!g_menu) return g_host && letting_go();
    g_input.tick(g_menu->menu, SDL_GetTicks());
    act();
    return g_menu || letting_go();
}

void set_open(void *, int open) {
    std::lock_guard<std::mutex> l(g_lock);
    if (!g_host) return;
    if (open && !g_menu) open_menu();
    if (!open) {
        close_menu();
        g_wait_keys.clear();
        g_wait_pad.clear();
    }
}

void draw(void *, int w, int h) {
    std::lock_guard<std::mutex> l(g_lock);
    if (!g_menu) return;
    View v;
    v.w = (float)w;
    v.h = (float)h;
    v.time = (SDL_GetTicks() - g_began) / 1000.0;
    v.in_game = true;
    v.backdrop = .78f;
    v.pad = g_input.pad();
    g_canvas.draw(g_menu->menu, v);
}

void detach(void *) {
    std::lock_guard<std::mutex> l(g_lock);
    g_menu.reset();
    g_wait_keys.clear();
    g_wait_pad.clear();
    g_canvas.close();
    g_host = nullptr;
}

const PsxMenuProvider kProvider = {PSX_MENU_ABI_VERSION, "micro-maniacs", nullptr, attach, event, is_open, set_open, draw, detach};

const struct Registered {
    Registered() {
        const char *old = SDL_getenv("MMR_ALTES_MENUE");
        if (!(old && *old == '1')) psx_menu_set_provider(&kProvider);
    }
} registered;

}
