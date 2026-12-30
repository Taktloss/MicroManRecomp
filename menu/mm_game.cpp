/* The same menu inside the game: F10, Ctrl+L, or Select together with a press on the left stick; on a phone the back key.
 *
 * The runtime asks one provider for an in-game menu (psx_menu_host.h). Everything but draw() and detach() runs on the
 * main thread; draw() may run on the one that draws. The lock below keeps the two apart, the pages are only ever
 * asked on the main thread, because they read the mods there.
 */
#include <SDL3/SDL.h>

#include <cstdlib>
#include <cstring>
#include <memory>
#include <mutex>
#include <thread>

#include "gpu_hd_textures.h"
#include "host_osd.h"
#include "mm_common.h"
#include "mm_figure.h"
#include "mm_look.h"
#include "mod_plugins.h"
#include "psx_menu_host.h"
#include "savestate.h"

#ifdef MMR_VR
/* The headset's own part (vr/): the screen in front of the player, and starting the app again. */
extern "C" {
#include "stereo_depth.h"
#include "gpu_gl_renderer.h"
#include "psx_openxr.h"
void psx_xr_cinema(float depth, float width, float distance);
void psx_android_relaunch(void);
}
#include <atomic>
#include <cstdio>
#endif

namespace {

using namespace mm;

Look g_look;
bool g_original;              /* what the player wants to see; the picture follows with is_open() */

void switch_look(bool original) {
    if (original != g_original) save_original(g_original = original);
}
#ifdef MMR_VR
constexpr float kDepth[] = {0.f, .020f, .032f, .045f}, kWidth[] = {1.6f, 2.f, 2.4f, 2.8f, 3.2f}, kDistance[] = {1.5f, 2.f, 2.5f, 3.f, 4.f, 5.f, 6.f};
struct Cinema {
    int depth = 2, width = 2, distance = 4;
    static int within(int v, int n) { return v < 0 ? 0 : v >= n ? n - 1 : v; }
    void apply() const { psx_xr_cinema(kDepth[depth], kWidth[width], kDistance[distance]); }
    void load() {
        if (FILE *f = std::fopen("vr.txt", "r")) {
            int a, b, c;
            if (std::fscanf(f, "%d %d %d", &a, &b, &c) == 3) { depth = within(a, 4); width = within(b, 5); distance = within(c, 7); }
            std::fclose(f);
        }
        apply();
    }
    void save() const {
        if (FILE *f = std::fopen("vr.txt", "w")) { std::fprintf(f, "%d %d %d\n", depth, width, distance); std::fclose(f); }
        apply();
    }
} g_cinema;
#endif

class GameHost : public Host {
public:
    explicit GameHost(const PsxMenuHost *h) : h_(h) {
        if (h->launcher_game_info) h->launcher_game_info(&info_);
        h->video_get(&video_);
    }

    bool in_game() const override { return true; }
    bool netplay() const override { return h_->netplay_active() != 0; }
#ifdef MMR_VR
    bool vr() const override { return true; }
#endif
    const RecompLauncherCModProvider *mods() const override { return info_.mods; }

    /* HD textures were on at the start, so there are pictures to show. */
    static bool hd_ready() {
        GpuHdTextureDiag d{};
        gpu_hd_textures_get_diag(&d);
        return d.replacements || d.enlarge;
    }

    /* What the runtime takes over at once. The rest is set before the start. */
#ifdef __ANDROID__
#ifdef MMR_VR
    bool has(Set s) const override { return s == Set::Volume || (s == Set::HdShown && hd_ready()) || s >= Set::Depth3d; }
#else
    bool has(Set s) const override { return s == Set::Volume || (s == Set::HdShown && hd_ready()) || (s == Set::Smooth && video_.renderer == 1); }
#endif
    bool has_main_menu() const override { return false; }
#else
    bool has(Set s) const override {
        return s == Set::Fullscreen || s == Set::Vsync || s == Set::Volume || (s == Set::HdShown && hd_ready()) || (s == Set::Smooth && video_.renderer == 1);
    }
#endif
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
        if (s == Set::HdShown) return {{off, on}, gpu_hd_textures_shown() ? 1 : 0};
        if (s == Set::Smooth) return {{off, on}, video_.frame_generation ? 1 : 0};
#ifdef MMR_VR
        if (s == Set::Depth3d) return {{off, T(Text::Weak), T(Text::Standard), T(Text::Strong)}, g_cinema.depth};
        if (s == Set::ScreenSize) return {{"1", "2", "3", "4", "5"}, g_cinema.width};
        if (s == Set::ScreenDistance) return {{"1.5 m", "2 m", "2.5 m", "3 m", "4 m", "5 m", "6 m"}, g_cinema.distance};
#endif
        return volume_choice(host_volume_get());
    }
    bool later(Set s) const override { return s == Set::Smooth && !video_.render_thread; }      /* that one starts with the game */
    void set(Set s, int i) override {
        if (s == Set::HdShown) {
            gpu_hd_textures_set_shown(i);
            return;
        }
        if (s == Set::Volume) {
            host_volume_set(i * 5);
            save_volume(i * 5);
            return;
        }
#ifdef MMR_VR
        if (s >= Set::Depth3d) {
            (s == Set::Depth3d ? g_cinema.depth : s == Set::ScreenSize ? g_cinema.width : g_cinema.distance) = i;
            g_cinema.save();
            return;
        }
#endif
        if (s == Set::Fullscreen) g_changed.fullscreen = video_.fullscreen = i;
        else if (s == Set::Smooth) g_changed.smooth = video_.frame_generation = i;
        else {
            video_.vsync = kVsync[i];
            g_changed.vsync = i;
        }
        PsxHostVideoSettings now{};         /* the sharpness may have changed since the menu opened */
        h_->video_get(&now);
        now.fullscreen = video_.fullscreen;
        now.vsync = video_.vsync;
        now.frame_generation = video_.frame_generation;
        if (now.frame_generation) now.render_thread = 1;        /* saved for the next start, if it does not run yet */
        h_->video_apply(&now);
    }

    bool mod_set(const std::string &p, const std::string &f, const char *o, const std::string &v) override {
        h_->mod_set(p.c_str(), f.c_str(), o, v.c_str());
        return true;                    /* done a moment later; the answer only says whether it needs a restart */
    }
    bool mod_live(const std::string &p, const std::string &f) const override { return psx_mod_option_live_capable(p.c_str(), f.c_str()); }
    bool mod_online(const std::string &p, const std::string &f) const override { return psx_mod_option_live_host_only(p.c_str(), f.c_str()); }
    bool original() const override { return g_original; }
    void set_original(bool on) override { switch_look(on); }
    void language_changed() override { save_language(); }
    bool has_kept() const override { return savestate_auto_ready() != 0; }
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
PreviewLoader g_hd;           /* like the canvas, only on the drawing thread */
Canvas &g_canvas = *new Canvas;   /* only on the drawing thread; never destroyed, OpenGL is gone when the program ends */
Uint64 g_began;
bool g_kept;                  /* what the open menu says about it; the save is only done a moment after it opened */

/* Until all of it is let go, the runtime goes on believing the menu is open, only without the pause and a picture. */
Held g_held;
#ifdef MMR_VR
std::atomic<bool> g_asked{false};     /* the headset's buttons for the menu */
bool g_first = true;           /* it opens by itself once, when the headset shows the game */
int g_shown;
#endif

bool g_going_on;               /* started with "Resume": the state is about to be loaded */
uint32_t g_done_before;       /* states saved and loaded until then */
int g_pictures;               /* since then: the first ones are still empty */

void open_menu(bool save = true) {
    g_kept = savestate_auto_ready() != 0;
    g_menu = std::make_unique<Shown>(g_host);
    load_language(g_menu->host.mods());
    g_menu->menu.refresh();
    g_input.clear();
    g_held.forget();
    g_began = SDL_GetTicks();
    if (save) g_host->auto_save();                /* first: a game that stands still cannot be saved */
    g_host->set_paused(1);              /* a network game goes on */
#ifdef MMR_VR
    gl_renderer_render_thread_sync("menu");      /* the depth map belongs to the thread that draws */
    stereo_depth_set_flat(1);
#endif
}

void close_menu() {
    if (!g_menu) return;
    g_menu.reset();
    g_input.clear();
    g_held.wait();
    g_host->set_paused(0);
#ifdef MMR_VR
    gl_renderer_render_thread_sync("menu");
    stereo_depth_set_flat(0);
#endif
}

void act() {
    if (!g_menu || g_menu->host.wanted < 0) return;
    const Host::Go go = (Host::Go)g_menu->host.wanted;
    g_menu->host.wanted = -1;
    if (go != Host::Go::Resume && go != Host::Go::Restart && go != Host::Go::MainMenu && go != Host::Go::Quit) return;
    close_menu();
    if (go == Host::Go::Restart) {
        go_on_where_left(false);
#ifdef MMR_VR
        psx_android_relaunch();         /* Android starts the app anew; this process ends */
        g_host->request_exit(PSX_MENU_EXIT_QUIT);
        return;
#endif
        put_environment("PSX_NO_LAUNCHER", "1");      /* the new process inherits it: into the game, not into the start menu */
        g_host->request_exit(PSX_MENU_EXIT_RELAUNCH);
    }
    if (go == Host::Go::MainMenu) {
        /* In this run player 1 has all gamepads; the next game may have a second player with one: begin anew. */
        const bool anew = all_devices() && !g_host->netplay_active();
        if (anew) {
            go_on_where_left(false);
            put_environment("PSX_NO_LAUNCHER", nullptr);
        }
        g_host->request_exit(anew ? PSX_MENU_EXIT_RELAUNCH : PSX_MENU_EXIT_TO_FRONTEND);
    }
    if (go == Host::Go::Quit) g_host->request_exit(PSX_MENU_EXIT_QUIT);
}

/* The race is there again, but the player's fingers are not yet on the buttons: it waits in the menu. */
void wait_after_going_on() {
    PSXSavestateStatus s{};
    savestate_get_status(&s);
    if (s.generation == g_done_before || !s.last_load || s.last_slot != SAVESTATE_AUTO_SLOT) return;
    if (++g_pictures < 8) return;
    g_going_on = false;
    const uint32_t MODULE = 0x80068A5C, RACE = 2;
    if (s.last_ok && psx_mod_read_word(MODULE) == RACE) open_menu(false);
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
    g_original = saved_original() == 1;
#ifdef MMR_VR
    g_cinema.load();
#endif
    const char *load = std::getenv("PSX_LOAD_SLOT");      /* not SDL_getenv: it remembers what was set at the start */
    g_going_on = load && !std::strcmp(load, "auto");
    PSXSavestateStatus s{};
    savestate_get_status(&s);
    g_done_before = s.generation;
    g_pictures = 0;
    return 1;
}

int event(void *, const void *p) {
    if (!p) return 0;
    const SDL_Event &e = *(const SDL_Event *)p;
    std::lock_guard<std::mutex> l(g_lock);
    const bool repeat = g_held.event(e);
    if (!g_host) return 0;
    if (repeat && !g_menu) return 1;
    bool toggle = false;
    if (e.type == SDL_EVENT_KEY_DOWN)
        toggle = !e.key.repeat && (e.key.key == SDLK_F10 || (e.key.key == SDLK_AC_BACK && !g_menu) || (e.key.key == SDLK_L && (e.key.mod & SDL_KMOD_CTRL)));
    if (e.type == SDL_EVENT_GAMEPAD_BUTTON_DOWN)
        toggle = (e.gbutton.button == SDL_GAMEPAD_BUTTON_BACK || e.gbutton.button == SDL_GAMEPAD_BUTTON_LEFT_STICK) &&
                 g_held.button(e.gbutton.which, SDL_GAMEPAD_BUTTON_BACK) && g_held.button(e.gbutton.which, SDL_GAMEPAD_BUTTON_LEFT_STICK);
    /* the other look: the key next to that of the HD textures, on a gamepad the other stick */
    bool look = e.type == SDL_EVENT_KEY_DOWN && !e.key.repeat && e.key.key == SDLK_F3;
    if (e.type == SDL_EVENT_GAMEPAD_BUTTON_DOWN)
        look = (e.gbutton.button == SDL_GAMEPAD_BUTTON_BACK || e.gbutton.button == SDL_GAMEPAD_BUTTON_RIGHT_STICK) &&
               g_held.button(e.gbutton.which, SDL_GAMEPAD_BUTTON_BACK) && g_held.button(e.gbutton.which, SDL_GAMEPAD_BUTTON_RIGHT_STICK);
    if (look) {
        switch_look(!g_original);
        host_osd_push(T(g_original ? Text::Original : Text::Enhanced), 1500);
        if (g_menu) g_menu->menu.refresh();
        return 1;
    }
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
    if (g_host) g_look.tick(g_original, g_host->netplay_active() != 0);
    if (!g_menu && g_host && g_going_on) wait_after_going_on();
#ifdef MMR_VR
    if (g_host && !g_menu) {
        bool open = g_asked.exchange(false);
        if (g_first && ++g_shown >= 150) {
            PSXOpenXRStats xr;          /* the menu holds the game: only once the headset shows pictures */
            psx_openxr_stats(&xr);
            if (xr.submitted >= 30) { g_first = false; open = true; }
        }
        if (open) open_menu(false);
    }
#endif
    if (!g_menu) return g_host && g_held.waiting();
    if (!g_kept && savestate_auto_ready()) {
        g_kept = true;
        g_menu->menu.refresh();
    }
    g_input.tick(g_menu->menu, SDL_GetTicks());
    act();
    return g_menu || g_held.waiting();
}

void set_open(void *, int open) {
    std::lock_guard<std::mutex> l(g_lock);
    if (!g_host) return;
    if (open && !g_menu) open_menu();
    if (!open) {
        close_menu();
        g_held.forget();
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
    if (g_menu->menu.screen().hd.shown) v.preview = g_hd.get(g_menu->menu.screen().hd.enlarge);
    g_canvas.draw(g_menu->menu, v);
}

void detach(void *) {
    std::lock_guard<std::mutex> l(g_lock);
    g_look.restore();
    g_menu.reset();
    g_held.forget();
    g_hd.drop();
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

#ifdef MMR_VR
extern "C" int psx_android_menu_is_open(void) {
    std::lock_guard<std::mutex> l(g_lock);
    return g_menu != nullptr;
}
extern "C" void psx_android_menu_open(void) { g_asked = true; }
#endif
