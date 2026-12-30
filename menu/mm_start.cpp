/* The menu before the game starts.
 *
 * recomp-ui calls its user interface in one place, launcher_backend_run() in launcher_ng_capi.c. CMakeLists.txt
 * renames that one call to mmr_menu_run() below, and the picture swap of the old interface to mmr_old_present().
 * recomp-ui itself stays as it is, and its own menu still serves the pages this one does not have.
 */
#include "savestate.h"
#include "mm_start.h"

#ifdef __linux__
#include <unistd.h>
#endif
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <memory>

#ifdef LNG_SDL3
#include <SDL3/SDL_opengl.h>
#endif

#include "launcher_binds.h"
#include "launcher_debug.h"
#include "launcher_disc_choice.h"
#include "launcher_gl.h"
#include "launcher_input.h"
#include "launcher_mod_preparation.h"
#include "launcher_system_types.h"
#include "mm_common.h"
#include "mm_figure.h"
#include "mod_plugins.h"

namespace fs = std::filesystem;

namespace {
LauncherModel *g_old;  /* the model of the old page that is open, else null */
bool g_back;           /* the player left it for the old start page */
}

/* The old interface has no way out of a page but its start page. Reaching that is "back" here. */
extern "C" void mmr_old_present(LauncherPlatform *p) {
    launcher_platform_present(p);
    if (g_old && g_old->view == LNG_VIEW_DASHBOARD && g_old->action == LNG_ACTION_NONE && !p->should_quit &&
        !g_old->setup_wizard_open && !g_old->setup_wizard_suspended_for_bios && !g_old->setup_preparing) {
        g_back = true;
        p->should_quit = true;
    }
}

/* The old pages have the volume, too, but nobody else writes it down. */
static LngAction old_menu(LauncherPlatform *p, LauncherModel *m, const LauncherTheme *th) {
    const int before = m->s.volume;
    const LngAction act = launcher_backend_run(p, m, th);
    if (m->s.volume != before) mm::save_volume(m->s.volume);
    return act;
}

LngAction mm_old_page(LauncherPlatform *p, LauncherModel *m, const LauncherTheme *th, LngView view) {
    launcher_model_set_view(m, view);
    g_old = m;
    g_back = false;
    LngAction act = old_menu(p, m, th);
    g_old = nullptr;
    if (!g_back || act != LNG_ACTION_QUIT) return act;
    p->should_quit = false;
    m->action = LNG_ACTION_NONE;
    return LNG_ACTION_NONE;
}

namespace {

using namespace mm;

class StartHost : public Host {
public:
    explicit StartHost(LauncherModel *m) : m_(m), droid_possible_(AndroidJob::possible(editor_root())), droid_job_(editor_root(), program_folder()) {
        if (droid_possible_) AndroidJob::look_at_app(droid_, program_folder());
        droid_.vr_possible = droid_possible_ && AndroidJob::vr_possible(editor_root());
        droid_.with_disc = disc_kept_ = saved_app_disc();
    }
    AndroidView *android() override { return droid_possible_ && m_->rom_present ? &droid_ : nullptr; }
    /* once a picture */
    void work_on_app(bool page_open) {
        if (!droid_possible_) return;
        if (droid_.wanted == Task::Build) save_mods();      /* the tool reads the files, not our memory */
        if (droid_.with_disc != disc_kept_) save_app_disc(disc_kept_ = droid_.with_disc);
        droid_job_.tick(droid_, m_->rom_full, page_open);
    }
    void stop_app() {
        droid_.stop = droid_.working();
        droid_.wanted = Task::None;
    }

    const RecompLauncherCModProvider *mods() const override { return m_->mods; }
    bool has_kept() const override { return kept_; }

    bool has(Set s) const override {
        if (s == Set::Vsync) return m_->has_vsync;
        if (s == Set::Smooth) return launcher_model_render_pipeline_offered(m_) && !m_->frame_generation_hidden;
        if (s == Set::AudioDevice) return m_->num_audio_devices > 0 && m_->audio_device_labels;
        if (s >= Set::Player1 && s <= Set::Player4) return player(s) < launcher_model_visible_player_count(m_);
        return true;
    }

    Choice get(Set s) const override {
        const std::string off = T(Text::Off), on = T(Text::On);
        switch (s) {
        case Set::Fullscreen: {     /* the third kind, chosen in the old menu, stays until it is changed */
            Choice c{{off, on}, m_->s.fullscreen};
            if (c.now == 2) c.names.push_back(T(Text::Exclusive));
            return c;
        }
        case Set::Vsync: {
            Choice c{{off, on, T(Text::Adaptive)}, 0};
            if (m_->has_vsync_vrr) c.names.push_back("VRR");
            for (int i = 0; i < 4; i++)
                if (kVsync[i] == m_->s.vsync) c.now = i;
            return c;
        }
        case Set::Smooth: return {{off, on}, m_->s.render_thread && m_->s.frame_generation ? 1 : 0};
        case Set::Volume: return volume_choice(m_->s.volume);
        case Set::AudioDevice: {
            Choice c{{T(Text::SystemDefault)}, 0};
            for (int i = 0; i < m_->num_audio_devices; i++) {
                c.names.push_back(m_->audio_device_labels[i] ? m_->audio_device_labels[i] : "?");
                if (m_->audio_device_labels[i] && !std::strcmp(m_->audio_device_labels[i], m_->s.audio_device)) c.now = i + 1;
            }
            if (m_->s.audio_device[0] && !c.now) {
                c.now = (int)c.names.size();
                c.names.push_back(fill(T(Text::NotConnected), m_->s.audio_device));
            }
            return c;
        }
        case Set::Card1: case Set::Card2: return {{off, on}, m_->s.memcard_enabled[s == Set::Card2] ? 1 : 0};
        default: break;
        }
        Choice c;
        for (const Source &x : sources(player(s), &c.now)) c.names.push_back(x.name);
        return c;
    }

    void set(Set s, int i) override {
        switch (s) {
        case Set::Fullscreen: launcher_model_set_fullscreen(m_, i); return;
        case Set::Vsync: launcher_model_set_vsync(m_, kVsync[i]); return;
        case Set::Smooth: m_->s.render_thread = m_->s.frame_generation = i; return;    /* it needs the second thread */
        case Set::Volume: 
            launcher_model_volume_delta(m_, i * 5 - m_->s.volume);
            save_volume(m_->s.volume);
            return;
        case Set::AudioDevice:
            if (i <= m_->num_audio_devices) launcher_model_set_audio_device(m_, i ? m_->audio_device_labels[i - 1] : nullptr);
            return;
        case Set::Card1: case Set::Card2: launcher_model_toggle_memcard(m_, s == Set::Card2); return;
        default: break;
        }
        int now;
        const auto all = sources(player(s), &now);
        if (i < 0 || i >= (int)all.size() || i == now) return;
        const Source &x = all[i];
        if (player(s) == 0) save_keyboard(x.kind == 1);
        if (x.kind == 2) launcher_model_set_source(m_, player(s), 2, x.id, x.name.c_str(), x.guid.c_str());
        else launcher_model_set_source(m_, player(s), x.kind, 0, nullptr, nullptr);
        launcher_binds_refresh(m_);
    }

    /* The menu listens to every gamepad, the game only to that of the player. So a gamepad that is used here is the one
     * of player 1, unless the keyboard was asked for or the gamepad of player 1 is there. Gives its name when it is new. */
    std::string claim(SDL_JoystickID id) {
        const auto &s = m_->s;
        const LauncherPad *pad = nullptr;
        for (int i = 0; i < count_; i++) {
            if (s.player_src[0] == 2 && !std::strcmp(s.player_gamepad_guid[0], pads_[i].guid)) return "";
            if ((SDL_JoystickID)pads_[i].id == id) pad = &pads_[i];
        }
        if (!pad || (s.player_src[0] == 1 && saved_keyboard())) return "";
        for (int q = 1; q < m_->player_count; q++)
            if (s.player_src[q] == 2 && !std::strcmp(s.player_gamepad_guid[q], pad->guid)) return "";
        launcher_model_set_source(m_, 0, 2, pad->id, pad->name, pad->guid);
        launcher_binds_refresh(m_);
        return pad->name;
    }

    bool mod_set(const std::string &p, const std::string &f, const char *o, const std::string &v) override {
        const RecompLauncherCModProvider *x = m_->mods;
        const bool ok = !x ? false
            : o ? x->feature_set_option && x->feature_set_option(x->ctx, p.c_str(), f.c_str(), o, v.c_str())
                : x->feature_enable && x->feature_enable(x->ctx, p.c_str(), f.c_str(), v == "true");
        mods_changed = mods_changed || ok;
        return ok;
    }
    std::string mod_error() const override {
        const char *e = m_->mods && m_->mods->last_error ? m_->mods->last_error(m_->mods->ctx) : nullptr;
        return e && *e ? e : "?";
    }
    bool mod_on(const char *p, const char *f) const {
        const RecompLauncherCModProvider *x = m_->mods;
        RecompLauncherCModFeature one;
        for (int i = 0; x && x->feature_get && i < x->feature_count(x->ctx); i++) {
            std::memset(&one, 0, sizeof one);
            if (x->feature_get(x->ctx, i, &one) && !std::strcmp(one.package_id, p) && !std::strcmp(one.id, f)) return one.enabled;
        }
        return false;
    }
    bool add_package(const std::string &path) override {
        const RecompLauncherCModProvider *x = m_->mods;
        const bool ok = x && x->install_archive && x->install_archive(x->ctx, path.c_str());
        mods_changed = mods_changed || ok;
        return ok;
    }
    /* The game keeps the choice in memory until it starts; leaving without a game must not lose it. */
    void save_mods() {
        if (mods_changed) psx_mod_save_selection();
        mods_changed = false;
    }

    bool original() const override { return original_; }
    void set_original(bool on) override { save_original(original_ = on); }
    void language_changed() override { save_language(); }
    std::string disc() const override { return m_->rom_present ? m_->rom_full : ""; }
    void choose_disc(const std::string &path) override { launcher_model_set_rom(m_, path.c_str()); }

    /* The first start. What this page does not have (a BIOS of the player's own that must be built in) the old one does. */
    bool setting_up() const { return m_->setup_wizard_open || m_->setup_preparing; }
    const SetupView *setup() override {
        if (!setting_up() || !m_->setup_wizard_supported || launcher_model_disc_count(m_) > 1) return nullptr;
        if (!m_->setup_preparing && m_->has_bios && (!m_->setup_bios_ok || launcher_model_setup_needs_bios_regen(m_))) return nullptr;
        first_.step = m_->setup_needs_toolchain && m_->setup_page == 0 ? SetupView::Step::Tools : SetupView::Step::Disc;
        first_.newer = m_->setup_tc_ready && m_->setup_tc_update_available && !m_->setup_tc_update_skipped;
        first_.working = m_->setup_preparing;
        first_.progress = m_->setup_prepare_fraction;
        first_.build = m_->prepare_required_before_continue;
        first_.disc_fits = m_->rom_present && std::strcmp(m_->rom_size, "--") != 0 &&
            !(m_->profile && m_->profile->verify.mode == 1 && (m_->verify.verdict == 0 || m_->verify.verdict == 3)) &&
            (first_.build || launcher_model_can_finish_setup(m_));
        if (!looked_) {
            std::error_code ec;
            first_.again = fs::exists(fs::u8path(program_folder()) / "build-release" / "settings.toml", ec);
            const char *at = std::getenv("MMR_FOLDER");         /* told by the AppImage */
            first_.folder = at ? at : "";
            if (size_t cut = first_.folder.size() > 40 ? first_.folder.size() - 40 : 0) {
                while (cut < first_.folder.size() && ((unsigned char)first_.folder[cut] & 0xc0) == 0x80) cut++;
                first_.folder = "..." + first_.folder.substr(cut);
            }
        }
        first_.detail = m_->setup_status;
        first_.error = m_->setup_error;
        return &first_;
    }
    void setup_next() override {
        const SetupView *v = setup();
        if (!v || v->working) return;
        if (v->step == SetupView::Step::Tools) {
            m_->setup_tc_auto = true;
            launcher_model_start_ensure_toolchain(m_);
        } else if (v->disc_fits) {
            if (v->build) launcher_model_start_prepare_disc(m_, std::string(m_->rom_full).c_str());
            else launcher_model_finish_setup(m_);
        }
    }
    void setup_skip() override { launcher_model_skip_toolchain_update(m_); }
    void setup_tools(const std::string &file) override {
        if (m_->setup_preparing || file.size() >= sizeof m_->setup_tc_zip) return;
        std::strcpy(m_->setup_tc_zip, file.c_str());
        m_->setup_tc_auto = false;
        launcher_model_start_ensure_toolchain(m_);
    }
    /* once a picture: the row to stand on when a step is done, else null */
    const char *work_on_setup() {
        launcher_model_poll_prepare_disc(m_);
        const bool before = setting_up();
        /* built, or started anew after the building with the disc still known: nothing left to ask */
        if (m_->setup_wizard_open && (m_->prepare_required_before_continue || !looked_) && m_->action == LNG_ACTION_NONE && launcher_model_can_finish_setup(m_))
            launcher_model_finish_setup(m_);
        looked_ = true;
        const SetupView *v = setup();
        const int now = !v ? 0 : 1 + (int)v->step + 2 * v->working + 4 * v->disc_fits;
        const bool fresh = now != stage_;
        stage_ = now;
        if (before && !setting_up()) return "play";
        if (!fresh || !v || v->working) return nullptr;
        return v->step == SetupView::Step::Disc && !v->disc_fits ? "disc" : "setup-next";
    }

    static std::string program_folder() { const char *base = SDL_GetBasePath(); return base ? base : ""; }

    /* The editor belongs to the source, not to the game: only there where it lies beside it. */
    static std::string editor_root() {
        const char *base = SDL_GetBasePath();
        std::error_code ec;
        for (fs::path at = fs::u8path(base ? base : ""); ; at = at.parent_path().parent_path()) {
            if (at.empty()) return "";
            if (fs::exists(at / "tools/mmtrack/__main__.py", ec)) return at.u8string();
            if (at != fs::u8path(base)) return "";
        }
    }
    bool has_editor() const override {
        static const bool there = !editor_root().empty();
        return there;
    }
    void open_editor() override {
        static Uint64 last;                 /* the browser takes a moment: an impatient second press is the same wish */
        if (last && SDL_GetTicks() - last < 5000) return;
        last = SDL_GetTicks();
        /* The one the setup put beside the game is there on every system and new enough; else that of the system. */
#ifdef _WIN32
        std::string python = "python";
        const char *own = "overlay_toolchain/python/python.exe";
#else
        std::string python = "python3";
        const char *own = "overlay_toolchain/python/bin/python3";
#endif
        std::error_code ec;
        const char *base = SDL_GetBasePath();
        if (const fs::path at = fs::u8path(base ? base : "") / own; fs::exists(at, ec)) python = at.u8string();
        const char *args[] = {python.c_str(), "-m", "tools.mmtrack", "edit", nullptr};
        const SDL_PropertiesID p = SDL_CreateProperties();
        SDL_SetPointerProperty(p, SDL_PROP_PROCESS_CREATE_ARGS_POINTER, (void *)args);
        SDL_SetStringProperty(p, SDL_PROP_PROCESS_CREATE_WORKING_DIRECTORY_STRING, editor_root().c_str());
        SDL_SetBooleanProperty(p, SDL_PROP_PROCESS_CREATE_BACKGROUND_BOOLEAN, true);
        /* What it asks for the first time is known here: the disc and the folder of the game. */
        SDL_Environment *env = SDL_CreateEnvironment(true);
        const std::string rom = disc();
        if (!rom.empty()) SDL_SetEnvironmentVariable(env, "MMTRACK_CUE", fs::absolute(fs::u8path(rom), ec).u8string().c_str(), true);
        if (base) SDL_SetEnvironmentVariable(env, "MMTRACK_GAME", base, true);
        SDL_SetPointerProperty(p, SDL_PROP_PROCESS_CREATE_ENVIRONMENT_POINTER, env);
        if (SDL_Process *run = SDL_CreateProcessWithProperties(p)) SDL_DestroyProcess(run);
        else std::fprintf(stderr, "menu: the editor does not start: %s\n", SDL_GetError());
        SDL_DestroyProperties(p);
        SDL_DestroyEnvironment(env);
    }

    void go(Go g) override { wanted = (int)g; }

    void poll_pads() {
        if (m_->has_gyro_controls) count_ = launcher_input_poll(pads_, LNG_MAX_PADS, 1);
        else count_ = launcher_input_poll(pads_, LNG_MAX_PADS, 0);
        launcher_binds_sync_psx_pad_sources(m_, pads_, count_);
    }
    /* no other player has a gamepad: then all of them are for player 1 */
    bool alone() const {
        for (int q = 1; q < m_->player_count; q++)
            if (m_->s.player_src[q] == 2) return false;
        return true;
    }
    void keep_pads() { launcher_binds_prepare_psx_launch(m_, pads_, count_); }

    int wanted = -1;
    bool mods_changed = false;

private:
    struct Source { int kind; uint32_t id; std::string name, guid; };
    static int player(Set s) { return (int)s - (int)Set::Player1; }

    std::vector<Source> sources(int p, int *now) const {
        std::vector<Source> out = {{0, 0, T(Text::Nothing), ""}, {1, 0, T(Text::Keyboard), ""}};
        const auto &s = m_->s;
        *now = s.player_src[p] == 1 ? 1 : 0;
        for (int i = 0; i < count_; i++) {
            const bool mine = s.player_src[p] == 2 && !std::strcmp(s.player_gamepad_guid[p], pads_[i].guid);
            bool other = false;          /* one gamepad, one player */
            for (int q = 0; q < m_->player_count; q++)
                other = other || (q != p && s.player_src[q] == 2 && !std::strcmp(s.player_gamepad_guid[q], pads_[i].guid));
            if (other && !mine) continue;
            if (mine) *now = (int)out.size();
            out.push_back({2, pads_[i].id, pads_[i].name, pads_[i].guid});
        }
        if (s.player_src[p] == 2 && *now == 0) {
            const char *name = m_->player_pad_name[p][0] ? m_->player_pad_name[p] : T(Text::Gamepad);
            *now = (int)out.size();
            out.push_back({2, 0, fill(T(Text::NotConnected), name), s.player_gamepad_guid[p]});
        }
        return out;
    }

    static constexpr int kVsync[4] = {RECOMP_LAUNCHER_VSYNC_OFF, RECOMP_LAUNCHER_VSYNC_ON, RECOMP_LAUNCHER_VSYNC_ADAPTIVE, RECOMP_LAUNCHER_VSYNC_VRR};
    LauncherModel *m_;
    LauncherPad pads_[LNG_MAX_PADS]{};
    int count_ = 0;
    bool original_ = saved_original() == 1;
    SetupView first_;
    int stage_ = 0;
    bool looked_ = false;
    AndroidView droid_;
    bool droid_possible_, disc_kept_ = true;
    const bool kept_ = savestate_auto_ready() != 0;       /* read once: this menu is asked for every picture */
    AndroidJob droid_job_;
};

bool g_volume_known;

/* Our menu. NONE: the drawing does not work here, the old menu has to do. */
LngAction run(LauncherPlatform *p, LauncherModel *m, const LauncherTheme *th) {
    if (const int v = saved_volume(); v >= 0 && !g_volume_known) launcher_model_volume_delta(m, v - m->s.volume);
    g_volume_known = true;            /* back from the game its own volume counts */
    StartHost host(m);
    if (g_changed.fullscreen >= 0) host.set(Set::Fullscreen, g_changed.fullscreen);
    if (g_changed.vsync >= 0) host.set(Set::Vsync, g_changed.vsync);
    if (g_changed.smooth >= 0 && host.has(Set::Smooth)) host.set(Set::Smooth, g_changed.smooth);
    g_changed = {};
    Pages pages(host);
#ifndef __ANDROID__                /* a tablet has its own settings, and less strength */
    if (saved_original() < 0) {
        pages.first_look();
        save_original(false);
    }
#endif
    load_language(m->mods);
    Menu menu(pages, "start");
    Input input;
    Canvas canvas;
    FigureLoader figure;
    PreviewLoader hd;
    LauncherModPreparation work;
    bool close = false;
    const Uint64 began = SDL_GetTicks();
    launcher_debug_init();

    const auto close_picture = [&] {
        figure.drop();
        hd.drop();
        canvas.close();
    };
    const auto old_page = [&](LngView view) {
        host.save_mods();
        close_picture();                       /* the old interface wants the only ImGui context */
        const LngAction act = mm_old_page(p, m, th, view);
        input.clear();
        menu.refresh();
        return act;
    };

    if (m->view != LNG_VIEW_DASHBOARD) {      /* back in the room of a network game */
        const LngAction act = old_page(m->view);
        if (act != LNG_ACTION_NONE) return act;
    }

    while (m->action == LNG_ACTION_NONE || work.job.pending()) {
        using Completion = LauncherModPreparation::Completion;
        switch (work.finish(close || p->should_quit)) {
        case Completion::None: break;
        case Completion::Closed: p->should_quit = true; break;
        case Completion::Prepared: break;
        case Completion::Launch: m->action = LNG_ACTION_LAUNCH; break;
        case Completion::Failed:
            if (!work.job.cancelled()) pages.say(fill(T(Text::StartFailed), work.error()));
            menu.refresh();
            break;
        }
        if (!work.job.pending() && (p->should_quit || m->action != LNG_ACTION_NONE)) break;

        const bool busy = work.job.pending();
        int ww = 0, wh = 0;
        SDL_GetWindowSize(p->window, &ww, &wh);
        SDL_Event e;
        bool asked = false;               /* SDL sends a quit after the close of the last window */
        if (SDL_WaitEventTimeout(&e, 16)) do {
            if (e.type == SDL_EVENT_QUIT || e.type == SDL_EVENT_WINDOW_CLOSE_REQUESTED) {
                if (busy) close = true;
                else if (e.type == SDL_EVENT_WINDOW_CLOSE_REQUESTED && !menu.may_close("quit")) asked = true;
                else if (!asked) p->should_quit = true;
            } else if (busy) {
                if ((e.type == SDL_EVENT_KEY_DOWN && e.key.key == SDLK_ESCAPE) || (e.type == SDL_EVENT_GAMEPAD_BUTTON_DOWN && e.gbutton.button == SDL_GAMEPAD_BUTTON_EAST))
                    work.job.request_cancel();
                if (e.type == SDL_EVENT_MOUSE_BUTTON_DOWN && e.button.button == SDL_BUTTON_LEFT) {
                    float x, y;
                    to_menu((float)ww, (float)wh, e.button.x, e.button.y, &x, &y);
                    if (menu.button_at(x, y)) work.job.request_cancel();
                }
            } else if (host.wanted < 0) {
                input.event(e, menu, (float)ww, (float)wh);
                if (e.type == SDL_EVENT_GAMEPAD_BUTTON_DOWN)
                    if (const std::string name = host.claim(e.gbutton.which); !name.empty()) pages.say(fill(T(Text::PadIsYours), name));
            }
        } while (SDL_PollEvent(&e));
        if (busy && close) work.job.request_cancel();

        launcher_platform_refresh_metrics(p);
        if (const char *at = host.work_on_setup()) {
            menu.refresh();
            menu.stand(at);
        }
        if (m->action != LNG_ACTION_NONE) break;            /* built: it starts anew */
        if (host.setting_up() && !host.setup()) {
            const LngAction act = old_page(LNG_VIEW_DASHBOARD);
            if (act != LNG_ACTION_NONE) return act;
        }
        host.work_on_app(!busy && menu.screen().id == "settings" && menu.tab() == "android");
        if (!busy) {
            host.poll_pads();
            input.tick(menu, SDL_GetTicks());
            pages.tick(menu);
            menu.refresh();
            figure.want(host.setting_up() ? "" : host.disc(), host.mod_on("mmr.cheats", "all-characters"));
        }

        View v;
        v.w = (float)p->pixel_w;
        v.h = (float)p->pixel_h;
        v.time = (SDL_GetTicks() - began) / 1000.0;
        v.pad = input.pad();
        v.busy = busy;
        figure.poll();
        v.figure = figure.figure();
        if (menu.screen().hd.shown) v.preview = hd.get(menu.screen().hd.enlarge);
        if (busy) {
            v.progress = work.job.status().fraction;
            v.can_cancel = work.job.can_cancel();
        }
        glViewport(0, 0, p->pixel_w, p->pixel_h);
        glClearColor(0.04f, 0.14f, 0.47f, 1);
        glClear(GL_COLOR_BUFFER_BIT);
        if (!canvas.draw(menu, v)) {
            std::fprintf(stderr, "menu: cannot draw here, the old menu opens\n");
            host.save_mods();
            close_picture();
            return LNG_ACTION_NONE;
        }
        if (busy) {
            if (launcher_debug_step_pending(p)) close = true;
        } else {
            launcher_debug_step(p, m);
        }
        launcher_platform_present(p);

        const int wanted = busy ? -1 : host.wanted;
        host.wanted = -1;
        LngAction act = LNG_ACTION_NONE;
        switch (wanted < 0 ? Host::Go::Resume : (Host::Go)wanted) {
        case Host::Go::Play:
        case Host::Go::Continue:
            go_on_where_left((Host::Go)wanted == Host::Go::Continue);
            host.stop_app();
            if (launcher_model_bios_blocks_play(m) || !launcher_model_can_launch(m) || !launcher_model_prepare_rom_patch(m)) {
                host.save_mods();             /* the old menu knows what is missing, and says it */
                close_picture();
                return old_menu(p, m, th);
            }
            switch (work.launch(m->mods, m->in_session, launcher_model_effective_rom_path(m))) {
            case LauncherModPreparation::Request::Ready: m->action = LNG_ACTION_LAUNCH; break;
            case LauncherModPreparation::Request::Failed: pages.say(fill(T(Text::StartFailed), work.error())); menu.refresh(); break;
            default: break;
            }
            break;
        case Host::Go::Netplay: go_on_where_left(false); act = old_page(LNG_VIEW_NETPLAY_MODE); break;
        case Host::Go::OldKeys: act = old_page(LNG_VIEW_CONTROLLER); break;
        case Host::Go::OldSettings: act = old_page(LNG_VIEW_SETTINGS); break;
        case Host::Go::OldSetup: act = old_page(LNG_VIEW_DASHBOARD); break;
#ifdef __linux__
        case Host::Go::Folder:                /* the start script of the AppImage asks, and goes on in the folder chosen */
            if (const char *script = std::getenv("MMR_APPRUN")) {
                host.save_mods();
                close_picture();
                SDL_Quit();
                execl(script, script, "--choose-folder", (char *)nullptr);
                std::perror("menu: cannot start the choice of the folder");
                std::_Exit(1);
            }
            break;
#endif
        case Host::Go::OldMenu:
            host.save_mods();
            close_picture();
            return old_menu(p, m, th);
        case Host::Go::Quit: m->action = LNG_ACTION_QUIT; break;
        default: break;
        }
        if (act != LNG_ACTION_NONE) return act;
        if (work.job.queued()) work.job.start();
    }

    host.save_mods();
    close_picture();
    if (m->action == LNG_ACTION_NONE) m->action = LNG_ACTION_QUIT;
    if (m->action == LNG_ACTION_LAUNCH || m->action == LNG_ACTION_RELAUNCH) host.keep_pads();
    if (m->action == LNG_ACTION_LAUNCH) all_devices(host.alone());
    launcher_input_shutdown();
    return m->action;
}

}

static LngAction menu_run(LauncherPlatform *p, LauncherModel *m, const LauncherTheme *th) {
    const char *old = SDL_getenv("MMR_ALTES_MENUE");
    if (!(old && *old == '1') && !m->in_session) {
        const LngAction act = run(p, m, th);
        if (act != LNG_ACTION_NONE) return act;
    }
    return old_menu(p, m, th);
}

extern "C" LngAction mmr_menu_run(LauncherPlatform *p, LauncherModel *m, const LauncherTheme *th) {
    const std::string before = m->rom_full;
    psx_launcher_disc_chosen("");
    all_devices(false);
    const LngAction act = menu_run(p, m, th);
    /* another disc, and the right one: kept without playing first */
    if (act == LNG_ACTION_QUIT && !m->profile_handoff && before != m->rom_full && launcher_model_can_launch(m))
        psx_launcher_disc_chosen(m->rom_full);
    return act;
}
