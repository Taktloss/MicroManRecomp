/* Keys, sticks and the mouse, as SDL reports them, against the pages. Needs SDL3, but no window. */
#include <algorithm>

#include "../mm_common.h"
#include "check.h"
#include "fake_host.h"

using namespace mm;

static SDL_Event axis(SDL_JoystickID who, int a, int v) {
    SDL_Event e{};
    e.type = SDL_EVENT_GAMEPAD_AXIS_MOTION;
    e.gaxis.which = who; e.gaxis.axis = (Uint8)a; e.gaxis.value = (Sint16)v;
    return e;
}
static SDL_Event button(SDL_JoystickID who, int b, bool down) {
    SDL_Event e{};
    e.type = down ? SDL_EVENT_GAMEPAD_BUTTON_DOWN : SDL_EVENT_GAMEPAD_BUTTON_UP;
    e.gbutton.which = who; e.gbutton.button = (Uint8)b; e.gbutton.down = down;
    return e;
}
static SDL_Event key(SDL_Keycode k, bool repeat = false) {
    SDL_Event e{};
    e.type = SDL_EVENT_KEY_DOWN;
    e.key.key = k; e.key.repeat = repeat;
    return e;
}

int main() {
    set_language(Lang::De);
    FakeHost host;
    host.editor = false;                                      /* the third row takes the player away from the menu */
    Pages pages(host);
    Menu m(pages, "start");
    Input in;
    const auto send = [&](const SDL_Event &e) { return in.event(e, m, 1280, 720); };
    const auto at = [&] { return m.cursor().index; };
    const int LY = SDL_GAMEPAD_AXIS_LEFTY;

    SAME(at(), 0);
    send(axis(1, LY, 32767)); send(axis(1, LY, 32000));       /* hangs at its end since it was plugged in */
    in.tick(m, SDL_GetTicks() + 5000);
    SAME(at(), 0);
    send(axis(1, LY, 0)); send(axis(1, LY, 30000));
    SAME(at(), 1);
    send(axis(1, LY, 32767));                                 /* still the same push */
    SAME(at(), 1);
    in.tick(m, SDL_GetTicks());
    SAME(at(), 1);
    in.tick(m, SDL_GetTicks() + 500);                         /* held: goes on */
    SAME(at(), 2);
    send(axis(1, LY, 100));
    in.tick(m, SDL_GetTicks() + 5000);
    SAME(at(), 2);

    m.open("settings", "picture");
    CHECK(send(key(SDLK_AC_BACK)) && m.screen().id == "start");       /* the back key of a phone */
    send(button(2, SDL_GAMEPAD_BUTTON_DPAD_UP, true)); SAME(at(), 1);
    send(axis(1, LY, 50));                                    /* another gamepad's rest does not let go of it */
    in.tick(m, SDL_GetTicks() + 500); SAME(at(), 0);
    send(button(2, SDL_GAMEPAD_BUTTON_DPAD_UP, false));
    const int stays = at();
    in.tick(m, SDL_GetTicks() + 5000); SAME(at(), stays);

    CHECK(send(key(SDLK_DOWN))); SAME(at(), 1);
    CHECK(send(key(SDLK_DOWN, true))); SAME(at(), 2);
    const size_t gone = host.gone.size();
    CHECK(send(key(SDLK_RETURN, true)));                      /* a held Enter takes nothing */
    SAME(host.gone.size(), gone);
    SDL_Event ctrl = key(SDLK_RETURN); ctrl.key.mod = SDL_KMOD_LCTRL;
    CHECK(!send(ctrl)); SAME(host.gone.size(), gone);
    CHECK(send(key(SDLK_RETURN))); SAME(host.gone.size(), gone + 1);
    CHECK(!send(key(SDLK_F5)));

    /* a mouse on a window that is wider than the menu */
    const auto hits = m.hits();
    const auto last = std::find_if(hits.begin(), hits.end(), [](const Hit &h) { return h.zone == Zone::Rows && h.index == 4; });
    CHECK(last != hits.end());
    SDL_Event mouse{};
    mouse.type = SDL_EVENT_MOUSE_MOTION;
    mouse.motion.x = 320 + last->r.x + 5; mouse.motion.y = last->r.y + 5;
    in.event(mouse, m, 1920, 720);                            /* where it lies when the menu opens says nothing yet */
    SAME(at(), 2);
    mouse.motion.x += 9;
    in.event(mouse, m, 1920, 720);
    SAME(at(), 4);
    SDL_Event wheel{};
    wheel.type = SDL_EVENT_MOUSE_WHEEL;
    wheel.wheel.y = -1;                                       /* towards the player: down the list */
    FakeHost many;
    for (int i = 0; i < 30; i++) many.features.push_back({"mmr.track.x", "extra-circuit", "Strecke", "Circuits", false, false, {}});
    Pages long_pages(many);
    Menu list(long_pages, "start");
    list.open("tracks", "list");
    in.event(wheel, list, 1280, 720);
    SAME(list.first_row(), 1);

    {   /* the menu closes with Esc still down: its repeats stay here, another key does not */
        Held h;
        SDL_Event esc = key(SDLK_ESCAPE), other = key(SDLK_X);
        esc.key.scancode = SDL_SCANCODE_ESCAPE; other.key.scancode = SDL_SCANCODE_X;
        CHECK(!h.event(esc));
        h.wait();
        CHECK(h.waiting());
        esc.key.repeat = true;
        CHECK(h.event(esc) && !h.event(other));
        esc.type = SDL_EVENT_KEY_UP;
        CHECK(!h.event(esc) && !h.waiting());
        esc.type = SDL_EVENT_KEY_DOWN; esc.key.repeat = false;
        CHECK(!h.event(esc));
        h.event(button(3, 0, true)); h.event(button(4, 0, true));
        esc.type = other.type = SDL_EVENT_KEY_UP; h.event(esc); h.event(other);
        h.wait();
        SDL_Event gone{};
        gone.type = SDL_EVENT_GAMEPAD_REMOVED; gone.gdevice.which = 3;
        h.event(gone); CHECK(h.waiting());
        h.event(button(4, 0, false)); CHECK(!h.waiting());
    }
    std::puts("input ok");
}
