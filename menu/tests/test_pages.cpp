#include <cstdio>
#include <filesystem>
#include <fstream>

#include <unistd.h>

#include "check.h"
#include "fake_host.h"

using namespace mm;
namespace fs = std::filesystem;

static int row_of(const Menu &m, const std::string &id) {
    for (size_t i = 0; i < m.screen().rows.size(); i++)
        if (m.screen().rows[i].id == id) return (int)i;
    return -1;
}
static const Row &row(const Menu &m, const std::string &id) {
    const int i = row_of(m, id);
    if (i < 0) { std::printf("no row %s\n", id.c_str()); std::exit(1); }
    return m.screen().rows[i];
}
static void go_to(Menu &m, const std::string &id) {
    if (m.cursor().zone != Zone::Rows) m.key(Key::Right, Device::Keyboard);
    for (int n = 0; n < 60 && m.cursor().index != row_of(m, id); n++) m.key(Key::Down, Device::Keyboard);
    CHECK(m.cursor().index == row_of(m, id));
}

int main() {
    set_language(Lang::De);
    {   /* the start page does what it says */
        FakeHost h; Pages p(h); Menu m(p, "start");
        CHECK(m.screen().start && m.screen().rows.size() == 7 && m.screen().status == "Disc erkannt");
        m.key(Key::Accept, Device::Keyboard);
        CHECK(h.gone.size() == 1 && h.gone[0] == Host::Go::Play);
        m.key(Key::Back, Device::Keyboard);
        CHECK(h.gone.size() == 1);                                   /* back never quits before the game runs */
        go_to(m, "quit"); m.key(Key::Accept, Device::Keyboard);
        CHECK(h.gone.back() == Host::Go::Quit);
        {   /* left in the middle of something: going on there is the first choice, the plain start stays */
            FakeHost k; k.kept = true; Pages q(k); Menu n(q, "start");
            CHECK(n.screen().rows.size() == 8 && n.screen().rows[0].id == "continue" && n.screen().rows[0].label == "Weiterspielen");
            CHECK(n.screen().rows[1].id == "play" && n.screen().rows[n.cursor().index].id == "continue");
            n.key(Key::Accept, Device::Keyboard);
            CHECK(k.gone.size() == 1 && k.gone[0] == Host::Go::Continue);
            go_to(n, "play"); n.key(Key::Accept, Device::Keyboard);
            CHECK(k.gone.back() == Host::Go::Play);
            k.inside = true; n.refresh();
            CHECK(n.screen().rows[0].id == "resume" && n.screen().rows[5].confirm.find("Weiterspielen") != std::string::npos);
            k.kept = false; n.refresh();
            CHECK(n.screen().rows[5].confirm.find("verloren") != std::string::npos);
            k.kept = true; k.online = true; n.refresh();
            CHECK(n.screen().rows[5].confirm.find("verloren") != std::string::npos);     /* a network game is never kept */
            k.inside = k.online = false;
            k.disc_path = ""; n.refresh();
            CHECK(n.screen().rows[0].id == "play");                  /* without the disc there is nothing to go on with */
        }
        h.disc_path = ""; m.refresh();
        CHECK(m.screen().status == "Noch keine Disc gewählt");
        const size_t before = h.gone.size();
        go_to(m, "play"); m.key(Key::Accept, Device::Gamepad);
        CHECK(m.screen().id == "files" && h.gone.size() == before);  /* playing needs a disc: choose one */
    }
    {   /* the track editor is one press away, and only there where it is installed */
        FakeHost h; Pages p(h); Menu m(p, "start");
        go_to(m, "editor"); m.key(Key::Accept, Device::Gamepad);
        CHECK(h.opened == 1 && m.screen().id == "start" && m.screen().status == T(Text::EditorOpened));
        h.editor = false; m.refresh();
        for (const Row &r : m.screen().rows) CHECK(r.id != "editor");
        h.editor = h.inside = true; m.refresh();
        for (const Row &r : m.screen().rows) CHECK(r.id != "editor");
    }
    {   /* language: the menu's own, and the game's for a skipped intro, which stays off */
        FakeHost h; Pages p(h); Menu m(p, "start"); m.open("settings", "picture");
        go_to(m, "language"); m.key(Key::Right, Device::Keyboard);
        CHECK(language() == Lang::Es && m.screen().rows[m.cursor().index].id == "language");
        CHECK(h.calls.size() == 1 && h.calls[0] == "mmr.direct/skip-intro/language=spanish");
        CHECK(!h.find("mmr.direct", "skip-intro")->on);
        m.key(Key::Left, Device::Keyboard);
        CHECK(language() == Lang::De);
    }
    {   /* in a headset: its own page first, the tracks inside the game, no way to a start menu that is not there */
        FakeHost h; h.inside = h.headset = true; Pages p(h); Menu m(p, "start");
        CHECK(row_of(m, "tracks") == 1 && row_of(m, "restart") > 0 && row_of(m, "main") < 0);
        m.open("settings");
        CHECK(m.screen().tabs[0].id == "vr" && m.screen().title == T(Text::TabVr));
        h.headset = false; Menu n(p, "start");
        CHECK(row_of(n, "tracks") < 0);
        n.open("settings");
        CHECK(n.screen().tabs[0].id == "picture");
    }
    {   /* HD textures, on at the start: on and off inside the game at once; saved as well */
        FakeHost h; h.inside = true; Pages p(h); Menu m(p, "start"); m.open("settings", "picture");
        const std::string hd = "mod:psx.hd/hd-textures";
        CHECK(row(m, hd).restart);
        h.hd_live = true; m.refresh();
        CHECK(!row(m, hd).restart);
        const bool before = row(m, hd).on;
        go_to(m, hd); m.key(Key::Right, Device::Keyboard);
        CHECK(h.hd_shown == !before && h.calls.back() == std::string("psx.hd/hd-textures=") + (before ? "false" : "true"));
    }
    {   /* the old television is seen as soon as it is switched on; what the player chose stays */
        FakeHost h; Pages p(h); Menu m(p, "start"); m.open("settings", "picture");
        const std::string crt = "mod:psx.crt/crt-filter";
        go_to(m, crt); m.key(Key::Right, Device::Keyboard);
        CHECK(row(m, crt).on && row(m, crt + "/screen_model").value == "CRT" && row(m, crt + "/scanlines").value == T(Text::On));
        go_to(m, crt + "/scanlines"); m.key(Key::Right, Device::Keyboard);
        CHECK(row(m, crt + "/scanlines").value == T(Text::Off));
        go_to(m, crt); m.key(Key::Right, Device::Keyboard); m.key(Key::Right, Device::Keyboard);
        CHECK(row(m, crt).on && row(m, crt + "/scanlines").value == T(Text::Off));
    }
    {   /* two looks: the console's leaves the settings as they are, and says which of them wait */
        const std::string hd = "mod:psx.hd/hd-textures", crt = "mod:psx.crt/crt-filter";
        FakeHost h; Pages p(h); Menu m(p, "start"); m.open("settings", "picture");
        CHECK(row_of(m, "look") == 0 && row(m, "look").value == "Enhanced" && row(m, hd).enabled);
        go_to(m, "look"); m.key(Key::Right, Device::Keyboard);
        CHECK(h.plain && row(m, "look").value == "Original" && h.calls.empty());
        CHECK(!row(m, hd).enabled && !row(m, hd + "/enlarge").enabled && !row(m, "aspect").enabled && row(m, hd).on);
        CHECK(row(m, crt).enabled && row(m, "look").enabled && m.screen().status == T(Text::NotOriginal) && row_of(m, "best") < 0);
        m.key(Key::Left, Device::Keyboard);
        CHECK(!h.plain && row(m, hd).enabled && m.screen().status.empty());
        /* our settings: one press, then there is nothing left to press */
        go_to(m, "best"); m.key(Key::Accept, Device::Keyboard);
        CHECK(h.find("mmr.widescreen", "widescreen")->on && h.find("psx.audio", "enhanced-audio")->on && !h.find("psx.crt", "crt-filter")->on);
        CHECK(h.find("psx.pgxp", "pgxp")->options[0].value == std::string("true") && h.find("psx.pgxp", "pgxp")->options[1].value == std::string("false"));
        CHECK(h.find("mmr.occlusion", "occlusion")->on && h.find("psx.post", "post-processing")->options[0].value == std::string("fxaa") && row_of(m, "best") < 0);
        h.inside = true; h.find("psx.audio", "enhanced-audio")->on = false; m.refresh();
        CHECK(row_of(m, "best") < 0);                                 /* half of it would wait for the next start */
    }
    {   /* the very first start brings the improvements, but never over something that is set */
        FakeHost own; Pages a(own); a.first_look();                    /* HD textures are on already */
        CHECK(own.calls.empty());
        FakeHost fresh; fresh.find("psx.hd", "hd-textures")->on = false; Pages b(fresh); b.first_look();
        CHECK(fresh.find("psx.hd", "hd-textures")->on && fresh.find("mmr.widescreen", "widescreen")->on);
        FakeHost low; low.find("psx.hd", "hd-textures")->on = false; low.find("psx.internal", "internal-resolution")->options[0].value = "2x";
        Pages c(low); c.first_look();
        CHECK(low.calls.empty());
    }
    {   /* shape of the picture: off is 4:3 */
        FakeHost h; Pages p(h); Menu m(p, "start"); m.open("settings", "picture");
        CHECK(row(m, "aspect").value == "4:3");
        go_to(m, "aspect"); m.key(Key::Right, Device::Keyboard);
        CHECK(h.find("mmr.widescreen", "widescreen")->on && row(m, "aspect").value == "16:9");
        m.key(Key::Right, Device::Keyboard);
        CHECK(row(m, "aspect").value == "Ganzer Bildschirm");
        m.key(Key::Right, Device::Keyboard);
        CHECK(!h.find("mmr.widescreen", "widescreen")->on && row(m, "aspect").value == "4:3");
        m.key(Key::Left, Device::Keyboard);
        CHECK(row(m, "aspect").value == "Ganzer Bildschirm");
    }
    {   /* sharpness: choosing one switches a switched-off mod on; an option hides with its switch */
        FakeHost h; h.find("psx.internal", "internal-resolution")->on = false;
        Pages p(h); Menu m(p, "start"); m.open("settings", "picture");
        const std::string id = "mod:psx.internal/internal-resolution/resolution", hd = "mod:psx.hd/hd-textures";
        CHECK(row(m, id).value == "1x");
        go_to(m, id); m.key(Key::Right, Device::Keyboard);
        CHECK(h.find("psx.internal", "internal-resolution")->on);
        CHECK(row(m, id).value == "2x");
        CHECK(row_of(m, hd + "/enlarge") > 0 && row_of(m, hd + "/dump") < 0);
        CHECK(m.screen().hd.shown && m.screen().hd.on && m.screen().hd.enlarge == 4);
        go_to(m, hd); m.key(Key::Accept, Device::Keyboard);
        CHECK(row_of(m, hd + "/enlarge") < 0 && !row(m, hd).on);
        CHECK(m.screen().hd.shown && !m.screen().hd.on);
    }
    {   /* smoother motion: off at first, at once where the game already draws on a second thread, never in a network game */
        const std::string id = "set:" + std::to_string((int)Set::Smooth);
        FakeHost h; Pages p(h); Menu m(p, "start"); m.open("settings", "picture");
        CHECK(row(m, id).kind == Kind::Switch && !row(m, id).on && !row(m, id).restart && row(m, id).enabled);
        go_to(m, id); m.key(Key::Accept, Device::Keyboard);
        CHECK(row(m, id).on && h.sets[Set::Smooth] == 1);
        h.inside = true; h.next_start = true; m.refresh();
        CHECK(row(m, id).restart);
        h.next_start = false; m.refresh();
        CHECK(!row(m, id).restart);
        h.online = true; m.refresh();
        CHECK(!row(m, id).enabled);
    }
    {   /* volume stops at its ends, a device goes round */
        FakeHost h; h.sets[Set::Volume] = 19; Pages p(h); Menu m(p, "start"); m.open("settings", "sound");
        const std::string v = "set:" + std::to_string((int)Set::Volume);
        go_to(m, v);
        for (int i = 0; i < 4; i++) m.key(Key::Right, Device::Gamepad);
        CHECK(row(m, v).value == "100 %");
    }
    {   /* cheats and numbers */
        FakeHost h; Pages p(h); Menu m(p, "start"); m.open("mods", "cheats");
        const std::string n = "mod:mmr.cheats/infinite-lives/count";
        go_to(m, n); m.key(Key::Left, Device::Keyboard);
        CHECK(row(m, n).value == "8");
        h.find("mmr.cheats", "infinite-lives")->options[0].value = "1"; m.refresh(); m.key(Key::Left, Device::Keyboard);
        CHECK(row(m, n).value == "1");
    }
    {   /* every switch of every mod has exactly one place; hidden ones and tracks do not show among the mods */
        FakeHost h; Pages p(h); Menu m(p, "start"); std::map<std::string, int> seen;
        for (auto &f : h.features) f.on = !f.hidden;
        for (const char *t : {"settings/picture", "settings/sound", "settings/controls", "settings/game", "mods/cheats", "mods/others", "tracks/list"}) {
            const std::string s = t; const size_t c = s.find('/');
            m.reset(); m.open(s.substr(0, c), s.substr(c + 1));
            for (const Row &r : m.screen().rows) seen[r.id]++;
        }
        for (const auto &f : h.features) {
            const std::string id = std::string("mod:") + f.package + "/" + f.id;
            const bool folded = !std::strcmp(f.id, "widescreen") || !std::strcmp(f.id, "internal-resolution");  /* shown as one choice */
            CHECK(seen[id] == (f.hidden || folded ? 0 : 1));
        }
        CHECK(seen["aspect"] == 1);
    }
    {   /* own tracks: counted on the second page only when they are beside the originals */
        FakeHost h; Pages p(h); Menu m(p, "start"); m.open("tracks");
        CHECK(m.screen().rows.size() == 3 && m.screen().status == "1 von 32 eingeschaltet");
        CHECK(row(m, "mod:mmr.track.burg/circuit-ratmaze1").help == "Diese Strecke ersetzt eine aus dem Spiel.");
        go_to(m, "mod:mmr.track.torte/extra-circuit"); m.key(Key::Accept, Device::Gamepad);
        CHECK(m.screen().status == "2 von 32 eingeschaltet" && h.calls[0] == "mmr.track.torte/extra-circuit=true");
        h.features.clear(); m.refresh();
        CHECK(m.screen().rows.empty() && !m.screen().empty.empty());
    }
    {   /* choosing files with a gamepad */
        const fs::path d = fs::temp_directory_path() / ("mm_files_" + std::to_string(::getpid()));
        fs::create_directories(d / "Ordner");
        for (const char *f : {"spiel.cue", "spiel.bin", "spiel (Track 1).bin", "spiel (Track 2).bin", "ohne.bin", "x.CHD", "notiz.txt", ".geheim.cue", "a.psxmod", "bad.psxmod"}) std::ofstream(d / f) << "x";
        FakeHost h; h.disc_path = (d / "spiel.cue").string();
        Pages p(h); Menu m(p, "start"); m.open("settings", "game");
        go_to(m, "disc"); m.key(Key::Accept, Device::Gamepad);
        CHECK(m.screen().id == "files" && m.screen().rows.size() == 5);  /* up, three discs, one folder */
        CHECK(row_of(m, "file:" + (d / "spiel.bin").string()) < 0 && row_of(m, "file:" + (d / "ohne.bin").string()) > 0);
        go_to(m, "file:" + (d / "x.CHD").string()); m.key(Key::Accept, Device::Gamepad);
        CHECK(h.disc_path == (d / "x.CHD").string() && m.screen().id == "settings");
        go_to(m, "disc"); m.key(Key::Accept, Device::Gamepad);
        go_to(m, "dir:" + (d / "Ordner").string()); m.key(Key::Accept, Device::Gamepad);
        CHECK(m.screen().rows.size() == 2);                             /* up, and that there is nothing */
        fs::remove_all(d / "Ordner"); m.refresh();
        CHECK(row(m, "shut").kind == Kind::Info);

        setenv("HOME", d.c_str(), 1);
        m.reset(); m.open("tracks", "more"); go_to(m, "add"); m.key(Key::Accept, Device::Gamepad);
        go_to(m, "file:" + (d / "bad.psxmod").string()); m.key(Key::Accept, Device::Gamepad);
        CHECK(m.screen().id == "files" && m.screen().status == "Das ging nicht: not a package");
        go_to(m, "file:" + (d / "a.psxmod").string()); m.key(Key::Accept, Device::Gamepad);
        CHECK(h.added == (d / "a.psxmod").string() && m.screen().id == "tracks" && m.screen().status == "Hinzugefügt. Jetzt noch einschalten.");
        fs::remove_all(d);
    }
    {   /* inside the game */
        FakeHost h; h.inside = true; Pages p(h); Menu m(p, "start");
        CHECK(m.screen().rows[0].id == "resume" && m.screen().status == "Das Spiel hält an");
        go_to(m, "main"); m.key(Key::Accept, Device::Gamepad);
        CHECK(h.gone.empty() && m.asking());
        m.key(Key::Accept, Device::Gamepad);
        CHECK(h.gone.size() == 1 && h.gone[0] == Host::Go::MainMenu);
        m.key(Key::Back, Device::Gamepad);
        CHECK(h.gone.back() == Host::Go::Resume);
        /* the game does a change later: the page shows it at once, twice is back again */
        m.open("mods", "cheats");
        const std::string id = "mod:mmr.cheats/all-characters";
        go_to(m, id); m.key(Key::Accept, Device::Gamepad);
        CHECK(row(m, id).on && !h.find("mmr.cheats", "all-characters")->on);
        m.key(Key::Accept, Device::Gamepad);
        CHECK(!row(m, id).on && h.calls.back() == "mmr.cheats/all-characters=false");
    }
    {   /* the phone app: nothing to go back to, and a process that cannot start itself anew */
        FakeHost h; h.inside = true; h.main_menu = false; Pages p(h); Menu m(p, "start");
        std::string ids;
        for (const Row &r : m.screen().rows) ids += r.id + " ";
        SAME(ids, std::string("resume settings mods quit "));
        CHECK(row(m, "quit").confirm == T(Text::AskQuit));
    }
    {   /* in a network game only the picture settings of this player */
        FakeHost h; h.inside = h.online = true; Pages p(h); Menu m(p, "start");
        CHECK(!row(m, "restart").enabled && m.screen().status == "Online: Das Spiel läuft weiter");
        for (const char *t : {"cheats", "others"}) { m.reset(); m.open("mods", t); for (const Row &r : m.screen().rows) CHECK(!r.enabled); }
        m.reset(); m.open("settings", "picture");
        CHECK(row(m, "set:" + std::to_string((int)Set::Fullscreen)).enabled && !row(m, "aspect").enabled);
        go_to(m, "language"); m.key(Key::Right, Device::Keyboard);
        CHECK(h.calls.empty());
        set_language(Lang::De);
    }
    {   /* what a picture setting asks of the graphics card */
        FakeHost h; Pages p(h); Menu m(p, "start"); m.open("settings", "picture");
        const std::string sharp = "mod:psx.internal/internal-resolution/resolution";
        CHECK(row(m, sharp).load == 1 && row(m, "language").load == -1);
        h.find("psx.internal", "internal-resolution")->options[0].value = "1x"; m.refresh();
        CHECK(row(m, sharp).load == 0);
        h.find("psx.internal", "internal-resolution")->options[0].value = "16x"; m.refresh();
        CHECK(row(m, sharp).load == 3);
        CHECK(row(m, "aspect").load == 0);
        go_to(m, "aspect"); m.key(Key::Right, Device::Keyboard);
        CHECK(row(m, "aspect").load > 0);

        h.find("psx.post", "post-processing")->on = true; m.refresh();
        CHECK(row(m, "mod:psx.post/post-processing/antialiasing").load == 0);      /* "default" is off */
        CHECK(row(m, "set:" + std::to_string((int)Set::Smooth)).load == 3);
    }
    {   /* the very first start: the tools, the disc, the building */
        FakeHost h; SetupView v; h.first = &v; h.disc_path = ""; Pages p(h); Menu m(p, "start");
        const auto ids = [&] { std::string s; for (const Row &r : m.screen().rows) s += r.id + " "; return s; };
        CHECK(!m.screen().start);
        SAME(ids(), std::string("about setup-next setup-file language old-setup quit "));
        CHECK(m.cursor().index == 1);
        m.key(Key::Accept, Device::Gamepad);
        CHECK(h.nexts == 1);
        v.newer = true; m.refresh();
        go_to(m, "setup-skip"); m.key(Key::Accept, Device::Gamepad);
        CHECK(h.skips == 1);
        go_to(m, "setup-next");
        v.working = true; v.progress = .42f; v.detail = "line one\nline two"; m.refresh();
        SAME(ids(), std::string("about work language quit "));
        CHECK(row(m, "work").value == "42 %" && m.screen().status == "line one line two");
        CHECK(m.screen().rows[m.cursor().index].id != "quit");
        go_to(m, "quit"); m.key(Key::Accept, Device::Gamepad);
        CHECK(m.asking() && h.gone.empty());
        m.key(Key::Accept, Device::Gamepad);
        CHECK(h.gone.size() == 1 && h.gone[0] == Host::Go::Quit);
        v = SetupView(); v.step = SetupView::Step::Disc; m.refresh();
        CHECK(!row(m, "setup-next").enabled);
        h.disc_path = "/x/y.cue"; m.refresh();
        CHECK(!row(m, "setup-next").enabled && m.screen().status == T(Text::SetupWrongDisc));
        v.disc_fits = true; m.refresh();
        go_to(m, "setup-next"); m.key(Key::Accept, Device::Keyboard);
        CHECK(h.nexts == 2);
        v.error = "no space"; m.refresh();
        CHECK(row(m, "wrong").label.find("no space") != std::string::npos);
        m.key(Key::Back, Device::Keyboard);             /* nothing behind it */
        CHECK(m.depth() == 1);
        h.first = nullptr; m.refresh();
        CHECK(m.screen().start && row(m, "play").id == "play");
    }
    std::puts("pages ok");
}
