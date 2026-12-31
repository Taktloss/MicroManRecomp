#include "../mm_core.h"
#include "check.h"
using namespace mm;

struct Fake : Source {
    int changes = 0, accepted = 0, left = 0, value = 0;
    bool german = false, gone = false;
    std::string last, main;
    int many = 0;
    static Row row(const char *id, Kind k, bool enabled = true) {
        Row r; r.id = id; r.label = id; r.kind = k; r.enabled = enabled; return r;
    }
    Screen screen(const std::string &id, const std::string &tab) override {
        Screen s; s.id = id; if (id == "settings") s.main = main;
        if (id == "start") {
            s.start = true;
            s.rows = {row("play", Kind::Action), row("off", Kind::Action, false), row("settings", Kind::Action), row("quit", Kind::Action)};
            s.rows[3].confirm = "sure?";
        } else if (id == "settings") {
            s.tabs = {{"picture", "Picture"}, {"sound", "Sound"}, {"none", "None"}};
            if (tab == "picture" || tab.empty()) {
                s.rows = {row("info", Kind::Info), row("lang", Kind::Choice), row("full", Kind::Switch)};
                if (german) s.rows.insert(s.rows.begin(), row("new", Kind::Switch));
                if (gone) s.rows.pop_back();
            } else if (tab == "sound") s.rows = {row("volume", Kind::Choice)};
        } else if (id == "long") for (int i = 0; i < many; i++) s.rows.push_back(row(("r" + std::to_string(i)).c_str(), Kind::Switch));
        return s;
    }
    void change(Menu &, const std::string &, const std::string &r, int d) override { changes++; value += d; last = r; if (r == "lang") german = !german; }
    void accept(Menu &m, const std::string &, const std::string &r) override { accepted++; last = r; if (r == "settings") m.open("settings"); }
    void leave(Menu &) override { left++; }
    std::string back_label() override { return "Back"; }
};

static std::string on(const Menu &m) {
    if (m.cursor().zone == Zone::Tabs) return "tab" + std::to_string(m.cursor().index);
    return m.cursor().index < 0 ? "-" : m.screen().rows[m.cursor().index].id;
}
static void at(const Menu &m, Zone z, int i, float &x, float &y) {
    for (const Hit &h : m.hits()) if (h.zone == z && h.index == i) { x = h.r.x + h.r.w - 20; y = h.r.y + 20; return; }
    CHECK(!"no such place");
}

static void keys(Device d) {
    Fake f; Menu m(f, "start");
    SAME(on(m), std::string("play"));
    m.key(Key::Down, d); SAME(on(m), std::string("settings"));          /* over the locked one */
    m.key(Key::Down, d); m.key(Key::Down, d); SAME(on(m), std::string("play")); /* round */
    m.key(Key::Up, d); SAME(on(m), std::string("quit"));
    m.key(Key::Accept, d); SAME(f.accepted, 0); CHECK(m.asking()); SAME(m.help(), std::string("sure?"));
    m.key(Key::Up, d); CHECK(!m.asking());
    m.key(Key::Down, d); m.key(Key::Accept, d); m.key(Key::Back, d); CHECK(!m.asking()); SAME(f.left, 0);
    m.key(Key::Accept, d); m.key(Key::Accept, d); SAME(f.last, std::string("quit"));
    m.key(Key::Up, d); m.key(Key::Accept, d);
    SAME(on(m), std::string("tab1")); SAME(m.depth(), (size_t)2); CHECK(m.device() == d);
    m.key(Key::Left, d); SAME(on(m), std::string("tab1"));
    m.key(Key::Right, d); SAME(on(m), std::string("lang"));             /* over the plain text */
    const int before = f.changes;
    for (Key k : {Key::Up, Key::Down, Key::Down, Key::TabNext, Key::TabPrev, Key::Down, Key::Up}) m.key(k, d);
    SAME(f.changes, before);                                             /* leafing changes nothing */
    SAME(on(m), std::string("tab1"));
    m.key(Key::Accept, d); m.key(Key::Right, d); SAME(f.value, 1); SAME(on(m), std::string("lang")); /* the page moved under it */
    m.key(Key::Left, d); SAME(f.value, 0);
    m.key(Key::Down, d); SAME(on(m), std::string("full"));
    f.gone = true; m.refresh(); SAME(on(m), std::string("lang"));       /* its row is gone: a neighbour */
    m.key(Key::Back, d); SAME(on(m), std::string("tab1"));
    m.key(Key::Up, d); SAME(on(m), std::string("tab0")); m.key(Key::Accept, d);
    SAME(on(m), std::string("settings")); SAME(m.depth(), (size_t)1);
    m.key(Key::Back, d); SAME(f.left, 1);
}

int main() {
    keys(Device::Keyboard); keys(Device::Gamepad);
    { /* mouse */
        Fake f; Menu m(f, "start"); float x, y;
        at(m, Zone::Rows, 2, x, y);
        m.mouse_move(x, y); SAME(on(m), std::string("play"));            /* where it lay when the menu opened */
        m.mouse_move(x + 3, y); SAME(on(m), std::string("settings"));
        m.key(Key::Up, Device::Keyboard); m.mouse_move(x + 3, y); SAME(on(m), std::string("play"));
        CHECK(m.device() == Device::Keyboard);
        at(m, Zone::Rows, 1, x, y); m.click(x, y); SAME(f.accepted, 0);  /* locked */
        at(m, Zone::Rows, 2, x, y); m.click(x, y); SAME(m.depth(), (size_t)2);
        at(m, Zone::Rows, 1, x, y); m.click(x, y); SAME(f.value, 1);
        m.click(x - 260, y + 51); SAME(f.value, 0);                      /* the row went one down with "new" */
        at(m, Zone::Tabs, 2, x, y); m.mouse_move(x, y); SAME(m.open_tab(), 1);
        CHECK(m.cursor().zone == Zone::Tabs && m.cursor().index == 2);   /* the mark follows, the page waits for the click */
        m.refresh(); CHECK(m.cursor().index == 2 && m.open_tab() == 1);
        m.click(x, y); SAME(m.open_tab(), 2);
        at(m, Zone::Tabs, 1, x, y); m.mouse_move(x, y); SAME(m.open_tab(), 2);
        m.key(Key::Accept, Device::Keyboard); SAME(m.open_tab(), 1);     /* the marked page, not the one before */
        at(m, Zone::Tabs, 0, x, y); m.click(x, y); SAME(m.depth(), (size_t)1);
        m.click(1, 1); m.click(-5, 9999);
    }
    { /* the buttons at the bottom */
        Fake f; Menu m(f, "start"); m.open("settings");
        const std::vector<Button> b = {{false, {900, 680, 100, 34}}, {true, {1100, 680, 100, 34}}};
        m.place_buttons(b); m.click(950, 690); SAME(m.depth(), (size_t)2); SAME(f.value, 0);   /* this page names no main row */
        f.main = "full"; m.refresh();
        float x, y; at(m, Zone::Rows, 1, x, y); m.mouse_move(x, y); m.mouse_move(x, y + 2);
        m.place_buttons(b); m.click(950, 690); SAME(f.last, std::string("full"));              /* not the row on the way there */
        m.place_buttons(b); m.click(1150, 690); SAME(m.depth(), (size_t)1);
        m.click(1150, 690); SAME(f.left, 0);                                                   /* gone with its page */
    }
    { /* an empty page */
        Fake f; Menu m(f, "start"); m.open("settings", "none"); SAME(on(m), std::string("tab3"));
        for (int k = 0; k < 8; k++) if (Key(k) != Key::Back) m.key(Key(k), Device::Gamepad);
        m.open("long"); SAME(on(m), std::string("-"));
        for (Key k : {Key::Up, Key::Down, Key::Left, Key::Right, Key::Accept, Key::TabNext}) m.key(k, Device::Gamepad);
        m.key(Key::Back, Device::Gamepad); SAME(m.depth(), (size_t)2);
    }
    { /* a long page scrolls with the cursor, and the wheel does not move it */
        Fake f; f.many = 40; Menu m(f, "start"); m.open("long");
        for (int i = 0; i < 39; i++) m.key(Key::Down, Device::Gamepad);
        SAME(on(m), std::string("r39")); SAME(m.first_row(), 31);
        m.wheel(100); SAME(m.first_row(), 0); SAME(on(m), std::string("r39"));
        m.wheel(-2); m.refresh(); SAME(m.first_row(), 2); SAME(on(m), std::string("r39"));   /* asked again every picture */
        m.key(Key::Down, Device::Gamepad); SAME(on(m), std::string("r0")); SAME(m.first_row(), 0);
        m.reset(); SAME(m.depth(), (size_t)1);
    }
    std::puts("core ok");
}
