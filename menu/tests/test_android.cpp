#include <cstring>

#include "../mm_android.h"
#include "check.h"
#include "fake_host.h"

using namespace mm;

static const Row *find(const Screen &s, const std::string &id) {
    for (const Row &r : s.rows)
        if (r.id == id) return &r;
    return nullptr;
}
static std::string ids(const Screen &s) {
    std::string all;
    for (const Row &r : s.rows) all += r.id + " ";
    return all;
}
static void done(AndroidView &v, Task t, int code = 0) {
    v.task = t;
    android_event(v, "{\"event\": \"result\", \"code\": " + std::to_string(code) + "}");
}
static void failed(AndroidView &v, Task t, const std::string &code) {
    v.task = t;
    android_event(v, "{\"event\": \"error\", \"code\": \"" + code + "\", \"message\": \"tool says\"}");
    done(v, t, 1);
}

struct Desk {
    FakeHost host;
    AndroidView view;
    Pages pages{host};
    Menu menu{pages, "start"};
    Desk() { host.droid = &view; }
    void frame() { pages.tick(menu); menu.refresh(); }
    void page() { menu.open("settings", "android"); menu.key(Key::Right, Device::Gamepad); }
    void ready() { done(view, Task::Check); }
    std::string at() { return menu.cursor().zone == Zone::Rows && menu.cursor().index >= 0 ? menu.screen().rows[menu.cursor().index].id : ""; }
    void press(Key k) { menu.key(k, Device::Gamepad); frame(); }
};

static void only_where_it_can_be_built() {
    const auto has = [](FakeHost &h) {
        Pages p(h);
        for (const Tab &t : p.screen("settings", "").tabs)
            if (t.id == "android") return true;
        return false;
    };
    FakeHost h;
    AndroidView v;
    CHECK(!has(h));
    h.droid = &v;
    CHECK(has(h));
    h.inside = true;
    CHECK(!has(h));
}

static void lines_of_the_tool() {
    AndroidView v;
    v.task = Task::Devices;
    for (const char *bad : {"", "{", "nonsense", "{\"event\": \"device\", \"serial\": \"A", "{\"event\"}", "[1]", "{\"event\": 3}",
                            "{\"event\": \"device\", \"serial\": \"A\\", "{\"event\": \"device\", \"serial\": \"\\u12"})
        android_event(v, bad);
    CHECK(v.found.empty() && v.task == Task::Devices);
    android_event(v, R"({"event": "device", "serial": "A", "name": "J\u00fcrgens \"Pad\" \ud83d\ude00", "state": "device", "hint": ""})");
    done(v, Task::Devices);
    SAME(v.devices.size(), 1u);
    SAME(v.devices[0].name, "Jürgens \"Pad\" 😀");
    v.task = Task::Fetch;
    android_event(v, R"({"event": "progress", "id": "ndk", "done": 3000000000, "total": 4000000000})");
    SAME(v.total, 4000000000LL);
}

static void from_nothing_to_the_app() {
    Desk d;
    d.page();
    d.view.task = Task::Check;
    android_event(d.view, R"({"event": "missing", "id": "license", "name": "x", "size": 0, "hint": ""})");
    android_event(d.view, R"({"event": "missing", "id": "ndk", "name": "ndk.zip", "size": 700000000, "hint": "dl.google.com"})");
    android_event(d.view, R"({"event": "missing", "id": "SDL3", "name": "SDL3.tar.gz", "size": 100000000, "hint": "github.com"})");
    done(d.view, Task::Check);
    set_language(Lang::En);
    d.frame();
    const Row *r = find(d.menu.screen(), "app");
    CHECK(r->label.find("800 MB") != r->label.npos);
    CHECK(r->help.find("dl.google.com") != r->help.npos && r->help.find("github.com") != r->help.npos);
    SAME(d.at(), "app");
    d.press(Key::Accept);
    CHECK(d.view.wanted == Task::License);
    d.view.wanted = Task::None;

    std::string text;
    for (int i = 0; i < 400; i++) text += "word" + std::to_string(i) + (i % 40 == 39 ? "\\n\\n" : " ");
    d.view.task = Task::License;
    android_event(d.view, "{\"event\": \"license\", \"text\": \"" + text + "\", \"sha1\": \"abc\"}");
    done(d.view, Task::License);
    d.frame();
    SAME(d.menu.screen().id, "license");
    SAME(d.at(), "page");
    CHECK(!find(d.menu.screen(), "accept")->enabled);
    d.press(Key::Down);
    d.press(Key::Up);
    SAME(d.at(), "page");
    std::string shown;
    for (int i = 0; i < 100 && !find(d.menu.screen(), "accept")->enabled; i++) {
        for (const Row &t : d.menu.screen().rows)
            if (t.kind == Kind::Text) shown += t.label + " ";
        d.press(Key::Right);
    }
    for (const Row &t : d.menu.screen().rows)
        if (t.kind == Kind::Text) shown += t.label + " ";
    for (int i = 0; i < 400; i++) CHECK(shown.find("word" + std::to_string(i) + " ") != shown.npos);
    SAME(d.at(), "page");                               /* never chosen beforehand */
    d.press(Key::Right);
    SAME(d.at(), "page");
    CHECK(find(d.menu.screen(), "accept")->enabled);     /* it does not go round to the start */
    d.press(Key::Down);
    SAME(d.at(), "accept");
    d.press(Key::Accept);
    SAME(d.menu.screen().id, "settings");
    CHECK(d.view.wanted == Task::Accept);
    done(d.view, Task::Accept);
    CHECK(d.view.wanted == Task::Fetch);
    done(d.view, Task::Fetch);
    CHECK(d.view.wanted == Task::Check);
    d.view.wanted = Task::None;
    done(d.view, Task::Check);
    CHECK(d.view.missing.empty());
    d.frame();
    d.press(Key::Accept);
    CHECK(d.view.wanted == Task::Build);
}

static void going_back_accepts_nothing() {
    Desk d;
    d.page();
    d.view.task = Task::License;
    android_event(d.view, R"({"event": "license", "text": "short", "sha1": "abc"})");
    done(d.view, Task::License);
    d.frame();
    CHECK(find(d.menu.screen(), "accept")->enabled);     /* one page: its end is in sight */
    SAME(d.at(), "page");
    d.press(Key::Back);
    SAME(d.menu.screen().id, "settings");
    CHECK(d.view.wanted == Task::None);
}

static void the_player_has_to_install_java() {
    Desk d;
    d.page();
    d.view.task = Task::Check;
    android_event(d.view, R"({"event": "missing", "id": "jdk", "name": "Java 17+", "size": 0, "hint": "sudo dnf install java"})");
    done(d.view, Task::Check);
    d.frame();
    CHECK(find(d.menu.screen(), "app")->help.find("sudo dnf install java") != std::string::npos);
    d.press(Key::Accept);
    CHECK(d.view.wanted == Task::Check);                 /* looks again */
}

static void rows_stay_while_it_builds() {
    Desk d;
    d.page();
    d.ready();
    d.frame();
    const std::string before = ids(d.menu.screen());
    d.view.task = Task::Build;
    for (const char *line : {R"({"event": "step", "name": "prepare", "done": 0, "total": 0})", R"({"event": "step", "name": "compile", "done": 30, "total": 60})",
                             R"({"event": "step", "name": "pack", "done": 5, "total": 10})", R"({"event": "log", "text": "x"})"}) {
        android_event(d.view, line);
        d.frame();
        SAME(ids(d.menu.screen()), before);
        SAME(d.at(), "app");
        CHECK(!android_status(d.view).empty());
    }
    CHECK(find(d.menu.screen(), "state")->kind == Kind::Progress);
    d.press(Key::Accept);
    CHECK(!d.view.stop && d.menu.asking());
    d.press(Key::Accept);
    CHECK(d.view.stop);
    failed(d.view, Task::Build, "cancelled");
    d.frame();
    SAME(ids(d.menu.screen()), before);
    d.press(Key::Accept);
    CHECK(!d.menu.asking() && d.view.wanted == Task::Build);
}

/* The build ends between the question and the answer: the answer was to stop, not to build anew. */
static void a_late_yes_builds_nothing() {
    Desk d;
    d.page();
    d.ready();
    d.view.task = Task::Build;
    d.frame();
    d.press(Key::Accept);
    CHECK(d.menu.asking());
    d.view.task = Task::Build;
    android_event(d.view, R"({"event": "apk", "path": "/x", "size": 606000000})");
    done(d.view, Task::Build);
    d.frame();
    d.press(Key::Accept);
    CHECK(d.view.wanted != Task::Build);
}

static void leaving_asks_first() {
    Desk d;
    d.frame();
    for (const char *id : {"play", "netplay", "quit"}) CHECK(find(d.menu.screen(), id)->confirm.empty());
    d.view.task = Task::Build;
    d.frame();
    for (const char *id : {"play", "netplay", "quit"}) CHECK(!find(d.menu.screen(), id)->confirm.empty());
    CHECK(!d.menu.screen().status.empty());
    d.press(Key::Accept);
    CHECK(d.host.gone.empty());
    d.press(Key::Accept);
    CHECK(d.host.gone.size() == 1);
    d.menu.open("settings", "game");
    CHECK(!find(d.menu.screen(), "old-menu")->confirm.empty());
}

static void closing_the_window_asks_too() {
    Desk d;
    d.page();
    CHECK(d.menu.may_close("quit"));
    d.view.task = Task::Build;
    d.frame();
    CHECK(!d.menu.may_close("quit"));
    d.frame();
    SAME(d.at(), "quit");
    SAME(d.menu.help(), T(Text::AskStopApp));
    CHECK(d.menu.may_close("quit"));                     /* closed once more */
    d.press(Key::Back);                                  /* no: it goes on */
    CHECK(d.host.gone.empty() && d.view.working() && !d.menu.asking());
    CHECK(!d.menu.may_close("quit"));
    done(d.view, Task::Build);
    d.frame();
    CHECK(d.menu.may_close("quit"));
}

static void words_for_every_error() {
    for (int l = 0; l < (int)Lang::Count; l++) {
        set_language((Lang)l);
        for (const char *code : {"no_space", "no_disc", "no_jdk", "no_tools", "license", "hash", "offline", "compile", "cancelled", "no_code"}) {
            Desk d;
            d.page();
            d.ready();
            failed(d.view, Task::Build, code);
            d.frame();
            const std::string help = find(d.menu.screen(), "app")->help;
            CHECK(!help.empty());
            CHECK(help.find(code) == help.npos || !std::strcmp(code, "compile"));
            const bool own = help.find("tool says") != help.npos;
            CHECK(own == (!std::strcmp(code, "no_space") || !std::strcmp(code, "compile")));
        }
        for (const char *code : {"no_device", "blocked", "other_key", "short_copy", "device_full", "no_app"}) {
            Desk d;
            d.page();
            d.ready();
            d.view.app_size = 1;
            failed(d.view, Task::Push, code);
            d.frame();
            CHECK(find(d.menu.screen(), "push")->help.find("tool says") == std::string::npos);
        }
        AndroidView v;
        done(v, Task::Check);
        failed(v, Task::Build, "something_new");
        Screen s;
        android_rows(v, s);
        CHECK(find(s, "app")->help.find("tool says") != std::string::npos);
    }
    set_language(Lang::En);
}

static void devices() {
    Desk d;
    d.page();
    d.ready();
    d.view.app_size = 606000000;
    d.frame();
    CHECK(!find(d.menu.screen(), "push")->enabled);
    const auto look = [&](std::vector<std::pair<const char *, const char *>> all) {
        d.view.task = Task::Devices;
        for (auto &x : all) {
            const bool ok = !*x.second;
            android_event(d.view, std::string(R"({"event": "device", "serial": ")") + x.first + R"(", "name": "Pad )" + x.first + R"(", "state": ")" + (ok ? "device" : "bad") + R"(", "hint": ")" + x.second + "\"}");
        }
        done(d.view, Task::Devices);
        d.frame();
    };
    look({{"A", "unauthorized"}});
    CHECK(!find(d.menu.screen(), "push")->enabled && !android_device(d.view));
    CHECK(!find(d.menu.screen(), "device")->help.empty());
    look({{"A", "unauthorized"}, {"B", ""}, {"C", ""}});
    SAME(android_device(d.view)->serial, "B");
    CHECK(find(d.menu.screen(), "device")->kind == Kind::Choice);
    android_change(d.view, "device", 1);
    SAME(android_device(d.view)->serial, "C");
    look({{"C", ""}, {"B", ""}});
    SAME(android_device(d.view)->serial, "C");           /* still the same one, wherever it stands in the list */
    look({{"B", ""}});
    d.view.device = "C";
    CHECK(!android_device(d.view));                      /* the chosen one is gone: never quietly another */
    /* pressed while the tool looks again, and that finds only the other one */
    d.view.device.clear();
    look({{"B", ""}, {"C", ""}});
    d.view.task = Task::Devices;
    while (d.at() != "push") d.press(Key::Down);
    d.press(Key::Accept);
    CHECK(d.view.wanted == Task::Push);
    look({{"C", ""}});
    SAME(d.view.target, "B");
    CHECK(!android_device(d.view));                      /* what was shown does not change by itself */
    d.view.wanted = Task::None;
    /* nothing connected is an answer, not a failure */
    failed(d.view, Task::Devices, "no_device");
    CHECK(d.view.error.empty() && d.view.devices_known && d.view.devices.empty());
}

static void with_or_without_the_disc() {
    Desk d;
    d.page();
    d.ready();
    d.frame();
    CHECK(d.view.with_disc);
    d.press(Key::Down);
    SAME(d.at(), "with-disc");
    const std::string in = d.menu.screen().rows[d.menu.cursor().index].value;
    d.press(Key::Right);
    CHECK(!d.view.with_disc && d.menu.screen().rows[d.menu.cursor().index].value != in);
    d.press(Key::Left);
    CHECK(d.view.with_disc);
    d.view.task = Task::Build;
    d.frame();
    CHECK(!find(d.menu.screen(), "with-disc")->enabled);
}

static void for_a_headset() {
    Desk d;
    d.page();
    d.ready();
    d.frame();
    CHECK(!find(d.menu.screen(), "kind"));               /* not where its source is missing */
    d.view.vr_possible = true;
    d.view.with_disc = false;
    d.view.app_size = 5;
    d.frame();
    d.view.task = Task::Build;
    d.frame();
    CHECK(!find(d.menu.screen(), "kind")->enabled);
    android_change(d.view, "kind", 1);
    CHECK(!d.view.vr);
    done(d.view, Task::Build);
    d.frame();
    while (d.at() != "kind") d.press(Key::Up);
    d.press(Key::Right);
    CHECK(d.view.vr && !d.view.checked && !d.view.app_size);     /* what was known is about the other app */
    const Row *with = find(d.menu.screen(), "with-disc");
    CHECK(!with->enabled);
    SAME(with->value, T(Text::AppDiscIn));
    d.press(Key::Left);
    CHECK(!d.view.vr && !d.view.with_disc);              /* the choice for the tablet is kept */
}

static void a_blocked_device() {
    Desk d;
    d.page();
    d.ready();
    d.view.app_size = 606000000;
    d.view.devices = {{"B", "Pad", "device", ""}};
    d.view.devices_known = true;
    d.frame();
    while (d.at() != "install") d.press(Key::Down);
    d.press(Key::Accept);
    CHECK(d.view.wanted == Task::Install);
    d.view.wanted = Task::None;
    failed(d.view, Task::Install, "blocked");
    d.frame();
    SAME(d.at(), "push");
    d.press(Key::Accept);
    CHECK(d.view.wanted == Task::Push);
    d.view.wanted = Task::None;
    done(d.view, Task::Push);
    d.frame();
    CHECK(!d.menu.screen().status.empty());
    d.press(Key::Down);                                  /* and it does not pull the cursor back every time */
    CHECK(d.at() != "push");
}

int main() {
    set_language(Lang::En);
    only_where_it_can_be_built();
    lines_of_the_tool();
    from_nothing_to_the_app();
    going_back_accepts_nothing();
    the_player_has_to_install_java();
    rows_stay_while_it_builds();
    a_late_yes_builds_nothing();
    leaving_asks_first();
    closing_the_window_asks_too();
    words_for_every_error();
    devices();
    with_or_without_the_disc();
    for_a_headset();
    a_blocked_device();
    std::puts("android ok");
}
