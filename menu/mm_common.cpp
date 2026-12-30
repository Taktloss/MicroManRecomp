#include "mm_common.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>

#include "imgui.h"
#include "imgui_impl_opengl3.h"

namespace mm {
namespace {

std::string ini_path() {
    const char *base = SDL_GetBasePath();
    return std::string(base ? base : "") + "menu.ini";
}

struct Ini { std::string language; int volume = -1, original = -1; bool app_disc = true, keyboard = false; };

Ini read_ini() {
    Ini out;
    std::ifstream in(ini_path());
    for (std::string line; std::getline(in, line);) {
        const size_t eq = line.find('=');
        if (eq == line.npos) continue;
        const auto bare = [](std::string s) {
            const size_t from = s.find_first_not_of(" \t\r"), to = s.find_last_not_of(" \t\r");
            return from == s.npos ? std::string() : s.substr(from, to - from + 1);
        };
        const std::string name = bare(line.substr(0, eq)), value = bare(line.substr(eq + 1));
        if (name == "language") out.language = value;
        if (name == "look") out.original = value == "original";
        if (name == "player1") out.keyboard = value == "keyboard";
        if (name == "android_disc") out.app_disc = value != "separate";
        if (name == "volume" && !value.empty() && value.size() <= 3 && value.find_first_not_of("0123456789") == value.npos)
            out.volume = std::min(100, std::atoi(value.c_str()));
    }
    return out;
}

void write_ini(const Ini &i) {
    std::ofstream out(ini_path(), std::ios::trunc);
    if (!i.language.empty()) out << "language = " << i.language << "\n";
    if (i.volume >= 0) out << "volume = " << i.volume << "\n";
    if (i.original >= 0) out << "look = " << (i.original ? "original" : "enhanced") << "\n";
    if (i.keyboard) out << "player1 = keyboard\n";
    if (!i.app_disc) out << "android_disc = separate\n";
    if (!out.flush()) std::fprintf(stderr, "menu: cannot write %s\n", ini_path().c_str());
}

const Sint16 PUSHED = 18000, RESTING = 9000;

}

void load_language(const RecompLauncherCModProvider *m) {
    const std::string saved = read_ini().language;
    std::string game, locale;
    RecompLauncherCModOption o;
    for (int i = 0; m && m->feature_option_get && i < 8; i++) {
        std::memset(&o, 0, sizeof o);
        if (!m->feature_option_get(m->ctx, "mmr.direct", "skip-intro", i, &o)) break;
        if (!std::strcmp(o.id, "language")) game = o.value;
    }
    int n = 0;
    if (SDL_Locale **all = SDL_GetPreferredLocales(&n)) {
        if (n > 0 && all[0]->language) locale = all[0]->language;
        SDL_free(all);
    }
    set_language(pick_language(saved.c_str(), game.c_str(), locale.c_str()));
}

void save_language() {
    Ini i = read_ini();
    i.language = language_option(language());
    write_ini(i);
}

bool saved_app_disc() { return read_ini().app_disc; }

void save_app_disc(bool inside) {
    Ini i = read_ini();
    i.app_disc = inside;
    write_ini(i);
}

int saved_volume() { return read_ini().volume; }

int saved_original() { return read_ini().original; }

bool saved_keyboard() { return read_ini().keyboard; }

void save_keyboard(bool wanted) {
    Ini i = read_ini();
    if (i.keyboard == wanted) return;
    i.keyboard = wanted;
    write_ini(i);
}

void save_original(bool original) {
    Ini i = read_ini();
    i.original = original;
    write_ini(i);
}

void put_environment(const char *name, const char *value) {
#ifdef _WIN32
    _putenv_s(name, value ? value : "");
#else
    if (value) setenv(name, value, 1);
    else unsetenv(name);
#endif
}

void all_devices(bool on) { put_environment("PSX_DEV_INPUT", on ? "1" : nullptr); }

bool all_devices() {
    const char *now = std::getenv("PSX_DEV_INPUT");
    return now && *now == '1';
}

void go_on_where_left(bool yes) {
    const char *now = std::getenv("PSX_LOAD_SLOT");
    if (yes || (now && !std::strcmp(now, "auto"))) put_environment("PSX_LOAD_SLOT", yes ? "auto" : "");
}

void save_volume(int percent) {
    Ini i = read_ini();
    i.volume = percent;
    write_ini(i);
}

Changed g_changed;

/* ---- input */

void Input::clear() {
    held_ = -1;
    sticks_.clear();
    /* a stick at rest says nothing by itself, so look */
    int n = 0;
    SDL_JoystickID *all = SDL_GetGamepads(&n);
    for (int i = 0; all && i < n; i++)
        if (SDL_Gamepad *g = SDL_GetGamepadFromID(all[i]))
            sticks_.push_back({all[i], {std::abs((int)SDL_GetGamepadAxis(g, SDL_GAMEPAD_AXIS_LEFTX)) < RESTING,
                                        std::abs((int)SDL_GetGamepadAxis(g, SDL_GAMEPAD_AXIS_LEFTY)) < RESTING}, {0, 0}});
    SDL_free(all);
}

bool Held::event(const SDL_Event &e) {
    const auto pad = [&] { return std::pair<int, int>((int)e.gbutton.which + 1, e.gbutton.button); };
    switch (e.type) {
    case SDL_EVENT_KEY_DOWN: down_.insert({0, e.key.scancode}); return wait_.count({0, e.key.scancode}) != 0;
    case SDL_EVENT_KEY_UP: down_.erase({0, e.key.scancode}); wait_.erase({0, e.key.scancode}); return false;
    case SDL_EVENT_GAMEPAD_BUTTON_DOWN: down_.insert(pad()); return false;
    case SDL_EVENT_GAMEPAD_BUTTON_UP: down_.erase(pad()); wait_.erase(pad()); return false;
    case SDL_EVENT_GAMEPAD_REMOVED:
        for (auto *s : {&down_, &wait_})
            for (auto i = s->begin(); i != s->end();) i = i->first == (int)e.gdevice.which + 1 ? s->erase(i) : std::next(i);
        return false;
    default: return false;
    }
}

void Input::press(Menu &m, Key k, Uint64 now) {
    m.key(k, Device::Gamepad);
    if (k == Key::Up || k == Key::Down || k == Key::Left || k == Key::Right) {
        held_ = (int)k;
        next_ = now + 420;
    }
}

void Input::tick(Menu &m, Uint64 now) {
    if (held_ < 0 || now < next_) return;
    m.key((Key)held_, Device::Gamepad);
#ifdef MMR_VR
    next_ = now + 200;
#else
    next_ = now + 95;
#endif
}

bool Input::event(const SDL_Event &e, Menu &m, float ww, float wh) {
    const Uint64 now = SDL_GetTicks();
    switch (e.type) {
    case SDL_EVENT_KEY_DOWN: {
        const struct { SDL_Keycode code; Key key; bool repeats; } keys[] = {
            {SDLK_UP, Key::Up, true}, {SDLK_DOWN, Key::Down, true}, {SDLK_LEFT, Key::Left, true}, {SDLK_RIGHT, Key::Right, true},
            {SDLK_RETURN, Key::Accept, false}, {SDLK_KP_ENTER, Key::Accept, false}, {SDLK_SPACE, Key::Accept, false},
            {SDLK_ESCAPE, Key::Back, false}, {SDLK_AC_BACK, Key::Back, false}, {SDLK_BACKSPACE, Key::Back, false}, {SDLK_Q, Key::TabPrev, false},
            {SDLK_E, Key::TabNext, false}, {SDLK_PAGEUP, Key::TabPrev, false}, {SDLK_PAGEDOWN, Key::TabNext, false}};
        if (e.key.mod & (SDL_KMOD_CTRL | SDL_KMOD_ALT | SDL_KMOD_GUI)) return false;
        for (const auto &k : keys)
            if (k.code == e.key.key) {
                if (!e.key.repeat || k.repeats) m.key(k.key, Device::Keyboard);
                return true;
            }
        return false;
    }
    case SDL_EVENT_GAMEPAD_BUTTON_DOWN: {
        const SDL_GamepadType t = SDL_GetGamepadTypeForID(e.gbutton.which);
        pad_ = t == SDL_GAMEPAD_TYPE_PS3 || t == SDL_GAMEPAD_TYPE_PS4 || t == SDL_GAMEPAD_TYPE_PS5 ? Pad::PlayStation
             : t >= SDL_GAMEPAD_TYPE_NINTENDO_SWITCH_PRO && t <= SDL_GAMEPAD_TYPE_NINTENDO_SWITCH_JOYCON_PAIR ? Pad::Nintendo : Pad::Xbox;
        const struct { int button; Key key; } buttons[] = {
            {SDL_GAMEPAD_BUTTON_DPAD_UP, Key::Up}, {SDL_GAMEPAD_BUTTON_DPAD_DOWN, Key::Down}, {SDL_GAMEPAD_BUTTON_DPAD_LEFT, Key::Left},
            {SDL_GAMEPAD_BUTTON_DPAD_RIGHT, Key::Right}, {SDL_GAMEPAD_BUTTON_SOUTH, Key::Accept}, {SDL_GAMEPAD_BUTTON_START, Key::Accept},
            {SDL_GAMEPAD_BUTTON_EAST, Key::Back}, {SDL_GAMEPAD_BUTTON_LEFT_SHOULDER, Key::TabPrev}, {SDL_GAMEPAD_BUTTON_RIGHT_SHOULDER, Key::TabNext}};
        for (const auto &b : buttons)
            if (b.button == e.gbutton.button) {
                held_by_ = e.gbutton.which;
                press(m, b.key, now);
                return true;
            }
        return false;
    }
    case SDL_EVENT_GAMEPAD_BUTTON_UP:
        if (e.gbutton.which == held_by_ && e.gbutton.button >= SDL_GAMEPAD_BUTTON_DPAD_UP && e.gbutton.button <= SDL_GAMEPAD_BUTTON_DPAD_RIGHT) held_ = -1;
        return true;
    case SDL_EVENT_GAMEPAD_REMOVED:
        if (e.gdevice.which == held_by_) held_ = -1;
        return false;
    case SDL_EVENT_GAMEPAD_AXIS_MOTION: {
        const int a = e.gaxis.axis == SDL_GAMEPAD_AXIS_LEFTX ? 0 : e.gaxis.axis == SDL_GAMEPAD_AXIS_LEFTY ? 1 : -1;
        if (a < 0) return false;
        Stick *s = nullptr;
        for (Stick &x : sticks_) if (x.id == e.gaxis.which) s = &x;
        if (!s) {
            sticks_.push_back({e.gaxis.which, {false, false}, {0, 0}});
            s = &sticks_.back();
        }
        /* A stick that hangs at its end from the start never moves the cursor: it has to have rested once. */
        const Sint16 v = e.gaxis.value;
        if (std::abs((int)v) < RESTING) {
            s->rested[a] = true;
            if (held_ >= 0 && held_by_ == e.gaxis.which && s->at[a] != 0) held_ = -1;
            s->at[a] = 0;
        } else if (std::abs((int)v) > PUSHED && s->rested[a] && s->at[a] == 0) {
            s->at[a] = v > 0 ? 1.f : -1.f;
            held_by_ = e.gaxis.which;
            press(m, a == 0 ? (v > 0 ? Key::Right : Key::Left) : (v > 0 ? Key::Down : Key::Up), now);
        }
        return true;
    }
    case SDL_EVENT_MOUSE_MOTION:
    case SDL_EVENT_MOUSE_BUTTON_DOWN: {
        const bool move = e.type == SDL_EVENT_MOUSE_MOTION;
        float x, y;
        to_menu(ww, wh, move ? e.motion.x : e.button.x, move ? e.motion.y : e.button.y, &x, &y);
        if (move) m.mouse_move(x, y);
        else if (e.button.button == SDL_BUTTON_LEFT) m.click(x, y);
        else if (e.button.button == SDL_BUTTON_RIGHT || e.button.button == SDL_BUTTON_X1) m.key(Key::Back, Device::Mouse);
        return true;
    }
    case SDL_EVENT_MOUSE_WHEEL:
        if (e.wheel.y != 0) m.wheel(e.wheel.y > 0 ? 1 : -1);
        return true;
    default:
        return false;
    }
}

/* ---- picture */

bool Canvas::open() {
    ImGuiContext *before = ImGui::GetCurrentContext();
    context_ = ImGui::CreateContext();
    ImGui::SetCurrentContext(context_);
    ImGui::GetIO().IniFilename = nullptr;
#ifdef __ANDROID__
    const bool ok = ImGui_ImplOpenGL3_Init("#version 300 es");
#else
    const bool ok = ImGui_ImplOpenGL3_Init("#version 330");
#endif
    if (!ok) {
        ImGui::DestroyContext(context_);
        context_ = nullptr;
    }
    ImGui::SetCurrentContext(before);
    scale_ = 0;
    return ok;
}

void Canvas::close() {
    if (!context_) return;
    ImGuiContext *before = ImGui::GetCurrentContext();
    ImGui::SetCurrentContext(context_);
    ImGui_ImplOpenGL3_Shutdown();
    ImGui::DestroyContext(context_);
    ImGui::SetCurrentContext(before == context_ ? nullptr : before);
    context_ = nullptr;
}

bool Canvas::draw(const Menu &m, const View &v) {
    if (v.w < 1 || v.h < 1) return true;
    if (!context_ && !open()) return false;
    ImGuiContext *before = ImGui::GetCurrentContext();
    ImGui::SetCurrentContext(context_);
    ImGuiIO &io = ImGui::GetIO();
    io.DisplaySize = {v.w, v.h};
    io.DeltaTime = 1 / 60.f;
    const float scale = scale_of(v.w, v.h);
    if (scale != scale_) {                      /* letters are drawn for exactly this size */
        ImGui_ImplOpenGL3_DestroyFontsTexture();
        io.Fonts->Clear();
        fonts_ = add_fonts(io.Fonts, scale);
        scale_ = scale;
        ImGui_ImplOpenGL3_CreateFontsTexture();
    }
    ImGui_ImplOpenGL3_NewFrame();
    ImGui::NewFrame();
    mm::draw(ImGui::GetForegroundDrawList(), fonts_, m, v);
    take_cut();
    ImGui::Render();
    ImGui_ImplOpenGL3_RenderDrawData(ImGui::GetDrawData());
    ImGui::SetCurrentContext(before);
    return true;
}

}
