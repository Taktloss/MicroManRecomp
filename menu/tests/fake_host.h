/* A computer and mods as the menu could find them, for the tests. */
#ifndef MM_FAKE_HOST_H
#define MM_FAKE_HOST_H

#include <cstring>
#include <map>

#include "../mm_pages.h"
#include "../mm_text.h"

struct FakeOption { const char *id, *label, *value; int type; long long lo, hi; std::vector<std::pair<const char *, const char *>> choices; };
struct FakeFeature { const char *package, *id, *name, *group; bool on, hidden; std::vector<FakeOption> options; std::string package_name = "Some mod", description = "What it does."; };

class FakeHost : public mm::Host {
public:
    FakeHost() {
        provider.ctx = this;
        provider.hide_hidden_features = 1;
        provider.feature_count = [](void *c) { return (int)((FakeHost *)c)->features.size(); };
        provider.feature_get = [](void *c, int i, RecompLauncherCModFeature *o) {
            const FakeFeature &f = ((FakeHost *)c)->features[i];
            std::strncpy(o->id, f.id, sizeof o->id - 1);
            std::strncpy(o->package_id, f.package, sizeof o->package_id - 1);
            std::strncpy(o->name, f.name, sizeof o->name - 1);
            std::strncpy(o->group, f.group, sizeof o->group - 1);
            std::strncpy(o->package_name, f.package_name.c_str(), sizeof o->package_name - 1);
            std::strncpy(o->description, f.description.c_str(), sizeof o->description - 1);
            o->enabled = f.on;
            o->hidden = f.hidden;
            o->option_count = (int)f.options.size();
            return 1;
        };
        provider.feature_option_get = [](void *c, const char *p, const char *f, int i, RecompLauncherCModOption *o) {
            const FakeFeature *x = ((FakeHost *)c)->find(p, f);
            if (!x || i >= (int)x->options.size()) return 0;
            const FakeOption &a = x->options[i];
            std::strncpy(o->id, a.id, sizeof o->id - 1);
            std::strncpy(o->label, a.label, sizeof o->label - 1);
            std::strncpy(o->value, a.value, sizeof o->value - 1);
            o->type = a.type;
            o->min_value = a.lo;
            o->max_value = a.hi;
            o->choice_count = (int)a.choices.size();
            return 1;
        };
        provider.feature_choice_get = [](void *c, const char *p, const char *f, const char *opt, int i, RecompLauncherCModChoice *o) {
            for (const FakeOption &a : ((FakeHost *)c)->find(p, f)->options)
                if (!std::strcmp(a.id, opt)) {
                    std::strncpy(o->value, a.choices[i].first, sizeof o->value - 1);
                    std::strncpy(o->label, a.choices[i].second, sizeof o->label - 1);
                    return 1;
                }
            return 0;
        };
        const int CH = RECOMP_MOD_OPTION_CHOICE, IN = RECOMP_MOD_OPTION_INTEGER;
        features = {
            {"mmr.cheats", "infinite-lives", "Infinite Lives", "Cheats", true, false, {{"count", "Lives", "9", IN, 1, 99, {}}}},
            {"mmr.cheats", "all-characters", "x", "Cheats", false, false, {}},
            {"mmr.cheats", "all-tracks", "x", "Cheats", true, false, {}},
            {"mmr.cheats", "secret-options", "x", "Cheats", false, false, {}},
            {"mmr.direct", "skip-intro", "x", "Q", false, false, {{"language", "Language", "ask", CH, 0, 0, {{"ask", "Ask"}, {"german", "Deutsch"}, {"english", "English"}}}}},
            {"mmr.direct", "direct", "Direct start", "Circuits", false, true, {}},
            {"mmr.widescreen", "widescreen", "x", "Visual", false, false, {{"aspect", "Aspect", "16:9", CH, 0, 0, {{"16:9", "16:9"}, {"fit", "Fit"}}}}},
            {"psx.internal", "internal-resolution", "x", "Visual", true, false, {{"resolution", "R", "4x", CH, 0, 0, {{"1x", "1x"}, {"2x", "2x"}, {"4x", "4x"}}}}},
            {"psx.hd", "hd-textures", "x", "Visual", true, false, {{"enlarge", "E", "4x", CH, 0, 0, {{"off", "Off"}, {"2x", "2x"}, {"4x", "4x"}}}, {"dump", "Dump", "false", 0, 0, 0, {}}}},
            {"psx.crt", "crt-filter", "x", "Visual", false, false, {{"screen_model", "M", "default", CH, 0, 0, {{"default", "D"}, {"crt", "CRT"}}}, {"scanlines", "S", "default", CH, 0, 0, {{"default", "D"}, {"on", "On"}, {"off", "Off"}}}}},
            {"psx.pgxp", "pgxp", "x", "Visual", false, false, {{"geometry", "G", "true", 0, 0, 0, {}}, {"perspective", "P", "true", 0, 0, 0, {}}}},
            {"mmr.occlusion", "occlusion", "x", "Visual", false, false, {{"strength", "S", "normal", CH, 0, 0, {{"off", "Off"}, {"light", "L"}, {"normal", "N"}, {"strong", "S"}}}}},
            {"psx.post", "post-processing", "x", "Visual", false, false, {{"antialiasing", "A", "default", CH, 0, 0, {{"default", "D"}, {"off", "Off"}, {"fxaa", "FXAA"}}}}},
            {"psx.audio", "enhanced-audio", "x", "Audio", false, false, {}},
            {"psx.rewind", "rewind", "x", "Q", true, false, {{"buffer", "Buffer", "50", CH, 0, 0, {{"50", "50 MB"}, {"100", "100 MB"}}}}},
            {"mmr.track.alpsee", "extra-circuit", "Alpsee-Ring", "Circuits", true, false, {}},
            {"mmr.track.torte", "extra-circuit", "Tortenschlacht", "Circuits", false, false, {}},
            {"mmr.track.burg", "circuit-ratmaze1", "Burggraben", "Circuits", true, false, {}},
        };
    }
    FakeFeature *find(const std::string &p, const std::string &f) {
        for (auto &x : features)
            if (p == x.package && f == x.id) return &x;
        return nullptr;
    }

    bool original() const override { return plain; }
    void set_original(bool on) override { plain = on; }
    bool plain = false;
    bool in_game() const override { return inside; }
    bool vr() const override { return headset; }
    bool headset = false;
    bool netplay() const override { return online; }
    bool has_main_menu() const override { return main_menu; }
    const RecompLauncherCModProvider *mods() const override { return &provider; }
    bool has(mm::Set s) const override { return s == mm::Set::HdShown ? hd_live : !inside || (s != mm::Set::Card1 && s != mm::Set::Card2 && !(s >= mm::Set::Player1 && s <= mm::Set::Player4)); }
    mm::Choice get(mm::Set s) const override {
        using namespace mm;
        const std::string on = T(Text::On), off = T(Text::Off);
        const int at = sets.count(s) ? sets.at(s) : 0;
        switch (s) {
        case Set::Fullscreen: return {{off, on, T(Text::Exclusive)}, at};
        case Set::Vsync: return {{off, on, T(Text::Adaptive), "VRR"}, at};
        case Set::Smooth: return {{off, on}, at};
        case Set::Volume: { Choice c; for (int i = 0; i <= 20; i++) c.names.push_back(std::to_string(i * 5) + " %"); c.now = at; return c; }
        case Set::AudioDevice: return {{T(Text::SystemDefault), "Starship/Matisse HD Audio Controller"}, 0};
        case Set::Card1: case Set::Card2: return {{off, on}, 1};
        default: return {{T(Text::Nothing), T(Text::Keyboard), "Xbox Series Controller"}, at};
        }
    }
    void set(mm::Set s, int v) override { if (s == mm::Set::HdShown) { hd_shown = v; return; } sets[s] = v; }
    bool later(mm::Set s) const override { return s == mm::Set::Smooth && next_start; }
    bool next_start = false;
    bool mod_set(const std::string &p, const std::string &f, const char *o, const std::string &v) override {
        calls.push_back(p + "/" + f + (o ? std::string("/") + o : "") + "=" + v);
        if (inside) return true;                 /* done later, as in the game */
        FakeFeature *x = find(p, f);
        if (!x) return false;
        if (!o) x->on = v == "true";
        for (FakeOption &a : x->options)
            if (o && !std::strcmp(a.id, o)) { keep.push_back(std::make_unique<std::string>(v)); a.value = keep.back()->c_str(); }
        return true;
    }
    bool add_package(const std::string &p) override { added = p; return p.find("bad") == p.npos; }
    std::string mod_error() const override { return "not a package"; }
    std::string disc() const override { return disc_path; }
    bool has_kept() const override { return kept; }
    void choose_disc(const std::string &p) override { disc_path = p; }
    bool has_editor() const override { return editor; }
    void open_editor() override { opened++; }
    bool editor = true;
    int opened = 0;
    const mm::SetupView *setup() override { return first; }
    void setup_next() override { nexts++; }
    void setup_skip() override { skips++; }
    void setup_tools(const std::string &f) override { tools = f; }
    const mm::SetupView *first = nullptr;
    int nexts = 0, skips = 0;
    std::string tools;
    mm::AndroidView *android() override { return droid; }
    mm::AndroidView *droid = nullptr;
    void go(Go g) override { gone.push_back(g); }

    RecompLauncherCModProvider provider{};
    std::vector<FakeFeature> features;
    std::map<mm::Set, int> sets{{mm::Set::Volume, 16}, {mm::Set::Player1, 1}};
    std::vector<std::string> calls;
    std::vector<std::unique_ptr<std::string>> keep;
    std::vector<Go> gone;
    bool kept = false;
    std::string disc_path = "/games/Micro Maniacs (Europe) (En,Fr,De,Es,It).cue", added;
    bool hd_live = false, hd_shown = true;
    bool inside = false, online = false, main_menu = true;
};

#endif
