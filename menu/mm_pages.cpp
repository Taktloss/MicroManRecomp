#include "mm_pages.h"

#include <algorithm>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <strings.h>

#include "mm_text.h"

namespace fs = std::filesystem;

namespace mm {
namespace {

const char *const ASPECT = "widescreen";
const char *const kCheats[] = {"all-characters", "all-tracks", "secret-options", "infinite-lives"};
/* what has a place of its own on the settings pages */
const char *const kPlaced[] = {"widescreen", "internal-resolution", "hd-textures", "crt-filter", "enhanced-audio", "skip-intro", "post-processing", "occlusion"};

/* What "Enhanced" is made of, as it comes out of the box. An option "" is the switch itself. */
const struct { const char *feature, *option, *value; } kBest[] = {
    {"widescreen", "", "true"}, {"widescreen", "aspect", "16:9"},
    {"internal-resolution", "", "true"}, {"internal-resolution", "resolution", "4x"},
    {"hd-textures", "", "true"},
    {"pgxp", "", "true"}, {"pgxp", "geometry", "true"}, {"pgxp", "perspective", "false"},     /* that one leaves holes in the ground */
    {"image-filtering", "", "true"}, {"image-filtering", "dithering", "fine"},
    {"post-processing", "", "true"}, {"post-processing", "antialiasing", "fxaa"},
    {"occlusion", "", "true"}, {"occlusion", "strength", "normal"},
    {"enhanced-audio", "", "true"},
};

/* What the picture settings ask of the graphics card, measured one by one (NOTES.md, "Was kostet welche Einstellung").
 * An option "" is the switch itself, a value "" all that are not named. */
const struct { const char *feature, *option, *value; int load; } kLoad[] = {
    {"internal-resolution", "resolution", "1x", 0}, {"internal-resolution", "resolution", "2x", 1}, {"internal-resolution", "resolution", "3x", 1},
    {"internal-resolution", "resolution", "4x", 1}, {"internal-resolution", "resolution", "6x", 2}, {"internal-resolution", "resolution", "8x", 2},
    {"internal-resolution", "resolution", "", 3},
    {"widescreen", "aspect", "", 1},
    {"hd-textures", "", "", 1}, {"hd-textures", "enlarge", "", 1},
    {"pgxp", "", "", 0}, {"pgxp", "geometry", "", 0},
    {"image-filtering", "texture_filtering", "xbr", 2}, {"image-filtering", "texture_filtering", "", 1},
    {"crt-filter", "", "", 1}, {"crt-filter", "screen_model", "", 1}, {"crt-filter", "scanlines", "", 1},
    {"post-processing", "antialiasing", "", 1}, {"post-processing", "bloom", "", 1},
    {"occlusion", "", "", 3}, {"occlusion", "strength", "", 3},
    {"smooth", "", "", 3},
};

int load_of(const std::string &feature, const std::string &option, const std::string &value) {
    int any = -1;
    for (const auto &l : kLoad) {
        if (feature != l.feature || option != l.option) continue;
        if (value == l.value) return l.load;
        if (!*l.value) any = l.load;
    }
    return any >= 0 && (value == "off" || value == "default" || value == "false") ? 0 : any;
}

template <size_t N> bool one_of(const char *const (&list)[N], const std::string &s) {
    return std::any_of(list, list + N, [&](const char *x) { return s == x; });
}

/* at most n letters, cut between letters */
std::string shorten(std::string s, size_t n) {
    std::replace(s.begin(), s.end(), '\n', ' ');
    size_t at = 0, seen = 0;
    while (at < s.size() && seen < n) {
        do at++; while (at < s.size() && ((unsigned char)s[at] & 0xc0) == 0x80);
        seen++;
    }
    return at < s.size() ? s.substr(0, at) + "..." : s;
}

Row row(const std::string &id, const std::string &label, Kind kind = Kind::Action, const std::string &help = "") {
    Row r;
    r.id = id;
    r.label = label;
    r.kind = kind;
    r.help = help;
    return r;
}

std::string key(const RecompLauncherCModFeature &f, const std::string &option = "") {
    return std::string("mod:") + f.package_id + "/" + f.id + (option.empty() ? "" : "/" + option);
}

bool is_track(const RecompLauncherCModFeature &f) { return !std::strcmp(f.group, "Circuits"); }

bool ends(const std::string &name, const char *end) {
    const size_t n = std::strlen(end);
    return name.size() > n && !strcasecmp(name.c_str() + name.size() - n, end);
}

}

/* ---- mods */

void Pages::read_mods() {
    features_.clear();
    const RecompLauncherCModProvider *m = host_.mods();
    if (!m || !m->feature_count || !m->feature_get) return;
    for (int i = 0, n = m->feature_count(m->ctx); i < n; i++) {
        auto f = std::make_unique<Feature>();
        std::memset(&f->f, 0, sizeof f->f);
        if (!m->feature_get(m->ctx, i, &f->f)) continue;
        if (f->f.hidden && (m->hide_hidden_features || !f->f.enabled)) continue;
        for (int k = 0; m->feature_option_get && k < f->f.option_count; k++) {
            RecompLauncherCModOption o;
            std::memset(&o, 0, sizeof o);
            if (m->feature_option_get(m->ctx, f->f.package_id, f->f.id, k, &o)) f->options.push_back(o);
        }
        features_.push_back(std::move(f));
    }
}

const Pages::Feature *Pages::find(const std::string &feature) const {
    for (const auto &f : features_)
        if (feature == f->f.id && !is_track(f->f)) return f.get();
    return nullptr;
}

bool Pages::enabled(const Feature &f) const {
    const auto it = posted_.find(key(f.f));
    return it != posted_.end() ? it->second == "true" : f.f.enabled != 0;
}

std::string Pages::value(const Feature &f, const RecompLauncherCModOption &o) const {
    const auto it = posted_.find(key(f.f, o.id));
    return it != posted_.end() ? it->second : o.value;
}

void Pages::set_mod(const Feature &f, const char *option, const std::string &v) {
    const std::string k = key(f.f, option ? option : "");
    if (!host_.mod_set(f.f.package_id, f.f.id, option, v)) {
        message_ = fill(T(Text::NotAdded), host_.mod_error());
        return;
    }
    if (host_.in_game()) posted_[k] = v;
}

std::vector<std::string> Pages::choices(const Feature &f, const RecompLauncherCModOption &o, std::vector<std::string> *names) const {
    std::vector<std::string> out;
    const RecompLauncherCModProvider *m = host_.mods();
    for (int i = 0; m && m->feature_choice_get && i < o.choice_count; i++) {
        RecompLauncherCModChoice c;
        std::memset(&c, 0, sizeof c);
        if (!m->feature_choice_get(m->ctx, f.f.package_id, f.f.id, o.id, i, &c)) continue;
        const std::string v = c.value;
        if (v == "default" && !std::strcmp(o.id, "resolution")) continue;      /* the same as 1x here */
        out.push_back(v);
        if (names) names->push_back(v == "off" ? T(Text::Off) : v == "on" ? T(Text::On) : v == "default" ? T(Text::Standard) : c.label[0] ? c.label : v);
    }
    return out;
}

/* The pictures are there and only have to be shown or not. */
bool Pages::hd_live(const Feature &f) const { return host_.in_game() && !std::strcmp(f.f.id, "hd-textures") && host_.has(Set::HdShown); }

Row Pages::feature_row(const Feature &f) const {
    const ModText own = mod_text(f.f.id);
    Row r = row(key(f.f), own.name.empty() ? f.f.name : own.name, Kind::Switch, own.name.empty() ? f.f.description : own.help);
    r.on = enabled(f);
    r.load = load_of(f.f.id, "", "true");         /* also while it is off: what it would cost */
    r.restart = host_.in_game() && !hd_live(f);
    r.enabled = !host_.netplay();
    if (f.f.has_error && f.f.status[0]) r.help = f.f.status;
    return r;
}

Row Pages::option_row(const Feature &f, const RecompLauncherCModOption &o) const {
    const ModText own = mod_text(f.f.id, o.id);
    const std::string v = value(f, o);
    Row r = row(key(f.f, o.id), own.name.empty() ? o.label : own.name, Kind::Choice, own.name.empty() ? o.description : own.help);
    r.value = v;
    r.load = load_of(f.f.id, o.id, v);
    r.enabled = !o.disabled && (!host_.netplay() || host_.mod_online(f.f.package_id, f.f.id));
    r.restart = host_.in_game() && !host_.mod_live(f.f.package_id, f.f.id);
    if (o.type == RECOMP_MOD_OPTION_BOOLEAN) {
        r.kind = Kind::Switch;
        r.on = v == "true";
    } else if (o.type == RECOMP_MOD_OPTION_CHOICE) {
        std::vector<std::string> names;
        const auto values = choices(f, o, &names);
        for (size_t i = 0; i < values.size(); i++)
            if (values[i] == v) r.value = names[i];
    } else if (o.type != RECOMP_MOD_OPTION_INTEGER) {
        r.kind = Kind::Info;                          /* free text: the old menu has the keyboard for it */
    }
    return r;
}

void Pages::add_feature(Screen &s, const char *feature, std::vector<const char *> options) {
    const Feature *f = find(feature);
    if (!f) return;
    s.rows.push_back(feature_row(*f));
    if (!enabled(*f)) return;
    for (const char *id : options)
        for (const auto &o : f->options)
            if (!std::strcmp(o.id, id)) s.rows.push_back(option_row(*f, o));
}

/* row: mod:package/feature or mod:package/feature/option */
void Pages::turn_mod(const std::string &id, int dir) {
    for (const auto &f : features_) {
        if (id == key(f->f)) {
            const bool on = !enabled(*f);
            set_mod(*f, nullptr, on ? "true" : "false");
            if (hd_live(*f)) host_.set(Set::HdShown, on);
            /* with everything at "default" the old television would not be seen */
            if (on && !std::strcmp(f->f.id, "crt-filter") &&
                std::all_of(f->options.begin(), f->options.end(), [&](const auto &o) { return o.type != RECOMP_MOD_OPTION_CHOICE || value(*f, o) == "default"; }))
                for (const auto &o : f->options)
                    if (o.type == RECOMP_MOD_OPTION_CHOICE) set_mod(*f, o.id, !std::strcmp(o.id, "scanlines") ? "on" : "crt");
            return;
        }
        for (const auto &o : f->options) {
            if (id != key(f->f, o.id)) continue;
            const std::string v = value(*f, o);
            if (o.type == RECOMP_MOD_OPTION_BOOLEAN) {
                set_mod(*f, o.id, v == "true" ? "false" : "true");
            } else if (o.type == RECOMP_MOD_OPTION_CHOICE) {
                const auto all = choices(*f, o, nullptr);
                if (all.empty()) return;
                const int n = (int)all.size(), at = (int)(std::find(all.begin(), all.end(), v) - all.begin());
                set_mod(*f, o.id, all[at == n ? 0 : (at + dir + n) % n]);
            } else if (o.type == RECOMP_MOD_OPTION_INTEGER) {
                const long long step = o.step > 0 ? o.step : 1;
                const long long next = std::clamp<long long>(std::atoll(v.c_str()) + dir * step, o.min_value, o.max_value);
                if (std::to_string(next) != v) set_mod(*f, o.id, std::to_string(next));
            }
            return;
        }
    }
}

/* ---- pages */

void Pages::add_set(Screen &s, Set set, const std::string &label, const std::string &help) {
    if (!host_.has(set)) return;
    const Choice c = host_.get(set);
    Row r = row("set:" + std::to_string((int)set), label, Kind::Choice, help);
    if (c.names.size() == 2 && c.names[0] == T(Text::Off) && c.names[1] == T(Text::On)) {
        r.kind = Kind::Switch;
        r.on = c.now == 1;
    } else if (c.now >= 0 && c.now < (int)c.names.size()) {
        r.value = c.names[c.now];
    }
    r.restart = host_.later(set);
    r.enabled = set != Set::Smooth || !host_.netplay();     /* the runtime draws no pictures in between there */
    s.rows.push_back(r);
}

bool Pages::best() const {
#ifdef __ANDROID__
    return true;           /* four times as sharp is not the best there */
#endif
    for (const auto &b : kBest) {
        const Feature *f = find(b.feature);
        if (!f) continue;
        if (!*b.option && !enabled(*f)) return false;
        for (const auto &o : f->options)
            if (!std::strcmp(o.id, b.option) && value(*f, o) != b.value) return false;
    }
    return true;
}

void Pages::set_best() {
    for (const auto &b : kBest) {
        const Feature *f = find(b.feature);
        if (!f) continue;
        if (!*b.option && !enabled(*f)) set_mod(*f, nullptr, b.value);
        for (const auto &o : f->options)
            if (!std::strcmp(o.id, b.option) && value(*f, o) != b.value) set_mod(*f, o.id, b.value);
    }
    read_mods();
}

void Pages::first_look() {
    read_mods();
    for (const auto &b : kBest) {
        const Feature *f = find(b.feature);
        if (!f) continue;
        const bool sharp = !std::strcmp(b.feature, "internal-resolution");      /* on from the start, at 4x */
        if (!*b.option && enabled(*f) != sharp) return;
        for (const auto &o : f->options)
            if (sharp && !std::strcmp(o.id, b.option) && value(*f, o) != b.value) return;
    }
    set_best();
}

void Pages::picture(Screen &s) {
    Row look = row("look", T(Text::Look), Kind::Choice, T(Text::LookHelp));
    look.value = T(host_.original() ? Text::Original : Text::Enhanced);
    s.rows.push_back(look);
    if (!host_.original() && !host_.in_game() && !best()) s.rows.push_back(row("best", T(Text::Best), Kind::Action, T(Text::BestHelp)));
    Row lang = row("language", T(Text::Language), Kind::Choice, T(Text::LanguageHelp));
    lang.value = language_name(language());
    s.rows.push_back(lang);
    add_set(s, Set::Fullscreen, T(Text::Fullscreen), T(Text::FullscreenHelp));
    if (const Feature *f = find(ASPECT)) {
        Row r = row("aspect", T(Text::Aspect), Kind::Choice, T(Text::AspectHelp));
        r.value = "4:3";
        for (const auto &o : f->options)
            if (enabled(*f) && !std::strcmp(o.id, "aspect")) r.value = value(*f, o) == "fit" ? T(Text::AspectFit) : value(*f, o);
        r.load = load_of(ASPECT, "aspect", r.value == "4:3" ? "off" : "on");
        r.enabled = !host_.netplay();
        r.restart = host_.in_game();
        s.rows.push_back(r);
    }
    if (const Feature *f = find("internal-resolution"))
        for (const auto &o : f->options)
            if (!std::strcmp(o.id, "resolution")) {
                Row r = option_row(*f, o);
                if (!enabled(*f)) r.value = "1x", r.load = 0;
                s.rows.push_back(r);
            }
    add_feature(s, "hd-textures", {"enlarge"});
    if (const Feature *f = find("hd-textures")) {
        s.hd.shown = true;
        s.hd.on = enabled(*f);
        for (const auto &o : f->options)
            if (!std::strcmp(o.id, "enlarge")) s.hd.enlarge = std::atoi(value(*f, o).c_str());      /* "off" is 0 */
    }
    add_feature(s, "crt-filter", {"screen_model", "scanlines", "scanline_strength"});
    if (host_.vr()) add_feature(s, "image-filtering", {"smoothing", "texture_filtering"});      /* all that changes at once, on one page */
    add_feature(s, "post-processing", {"antialiasing", "bloom", "bloom_strength", "shader"});
    add_feature(s, "occlusion", {"strength"});
    add_set(s, Set::Smooth, T(Text::Smooth), T(Text::SmoothHelp));
    if (host_.has(Set::Smooth)) s.rows.back().load = load_of("smooth", "", "true");
    add_set(s, Set::Vsync, T(Text::Vsync), T(Text::VsyncHelp));
}

void Pages::sound(Screen &s) {
    add_set(s, Set::Volume, T(Text::Volume), T(Text::VolumeHelp));
    add_set(s, Set::AudioDevice, T(Text::AudioDevice), T(Text::AudioDeviceHelp));
    add_feature(s, "enhanced-audio");
}

void Pages::controls(Screen &s) {
    for (int i = 0; i < 4; i++)
        add_set(s, (Set)((int)Set::Player1 + i), fill(T(Text::Player), std::to_string(i + 1)), T(Text::PlayerHelp));
    if (!host_.in_game()) s.rows.push_back(row("keys", T(Text::Keys), Kind::Action, T(Text::KeysHelp)));
}

void Pages::game(Screen &s) {
    add_feature(s, "skip-intro");
    if (host_.in_game()) return;
    Row disc = row("disc", T(Text::Disc), Kind::Action, T(Text::DiscHelp));
    disc.value = fs::u8path(host_.disc()).stem().u8string();
    if (disc.value.empty()) disc.value = T(Text::DiscMissing);
    s.rows.insert(s.rows.begin(), disc);
    for (int i = 0; i < 2; i++)
        add_set(s, (Set)((int)Set::Card1 + i), fill(T(Text::Card), std::to_string(i + 1)), T(Text::CardHelp));
    s.rows.push_back(row("old-settings", T(Text::OldSettings), Kind::Action, T(Text::OldSettingsHelp)));
    s.rows.push_back(row("old-menu", T(Text::OldMenu), Kind::Action, T(Text::OldMenuHelp)));
    if (const AndroidView *v = host_.android(); v && v->working()) s.rows.back().confirm = T(Text::AskStopApp);
}

void Pages::headset(Screen &s) {
    add_set(s, Set::Depth3d, T(Text::Depth3d), T(Text::Depth3dHelp));
    add_set(s, Set::ScreenSize, T(Text::ScreenSize), T(Text::ScreenSizeHelp));
    add_set(s, Set::ScreenDistance, T(Text::ScreenDistance), T(Text::ScreenDistanceHelp));
}

void Pages::cheats(Screen &s) {
    for (const char *c : kCheats) add_feature(s, c, {"count"});
}

void Pages::others(Screen &s) {
    for (const auto &f : features_) {
        if (is_track(f->f) || one_of(kCheats, f->f.id) || one_of(kPlaced, f->f.id)) continue;
        s.rows.push_back(feature_row(*f));
        if (enabled(*f))
            for (const auto &o : f->options) s.rows.push_back(option_row(*f, o));
    }
}

void Pages::tracks(Screen &s) {
    int beside = 0;
    for (const auto &f : features_) {
        if (!is_track(f->f)) continue;
        Row r = feature_row(*f);
        const bool replaces = !std::strncmp(f->f.id, "circuit-", 8);
        if (!f->f.has_error) r.help = T(replaces ? Text::ReplacesHelp : Text::TracksHelp);
        if (!std::strncmp(r.label.c_str(), "Circuit ", 8) || r.label.empty()) r.label = f->f.package_name;
        beside += r.on && !replaces;
        s.rows.push_back(r);
    }
    std::stable_sort(s.rows.begin(), s.rows.end(), [](const Row &a, const Row &b) { return strcasecmp(a.label.c_str(), b.label.c_str()) < 0; });
    s.status = fill(T(Text::TracksOn), std::to_string(beside));
    s.empty = T(Text::NoTracks);
}

void Pages::setup(const SetupView &v, Screen &s) {
    using Step = SetupView::Step;
    const bool tools = v.step == Step::Tools;
    s.title = T(!v.build ? Text::ChooseDisc : tools ? Text::SetupTools : Text::SetupBuild);
    Row lang = row("language", T(Text::Language), Kind::Choice, T(Text::LanguageHelp));
    lang.value = language_name(language());
    if (v.working) {
        s.rows.push_back(row("about", T(tools ? Text::SetupToolsWait : Text::SetupBuildWait), Kind::Text));
        Row r = row("work", T(tools ? Text::SetupLoading : Text::SetupBuilding), Kind::Progress);
        r.progress = v.progress;
        if (v.progress >= 0) r.value = std::to_string((int)(std::min(1.f, v.progress) * 100)) + " %";
        s.rows.push_back(r);
        s.rows.push_back(lang);              /* the cursor comes to stand here: an impatient press does no harm */
        s.rows.push_back(row("quit", T(Text::Quit)));
        s.rows.back().confirm = T(Text::AskSetupQuit);
        s.status = shorten(v.detail, 70);
        return;
    }
    if (!v.error.empty()) s.rows.push_back(row("wrong", fill(T(Text::SetupFailed), shorten(v.error, 110)), Kind::Text));
    else s.rows.push_back(row("about", T(!v.build ? Text::SetupDiscOnly : !tools ? v.again ? Text::SetupAgainAbout : Text::SetupBuildAbout : v.newer ? Text::SetupNewerAbout : Text::SetupToolsAbout), Kind::Text));
    if (tools) {
        s.rows.push_back(row("setup-next", T(v.newer ? Text::SetupRenew : Text::SetupLoad), Kind::Action, T(Text::SetupLoadHelp)));
        if (v.newer) s.rows.push_back(row("setup-skip", T(Text::SetupSkip), Kind::Action, T(Text::SetupSkipHelp)));
        s.rows.push_back(row("setup-file", T(Text::SetupFile), Kind::Action, T(Text::SetupFileHelp)));
    } else {
        Row disc = row("disc", T(Text::Disc), Kind::Action, T(Text::DiscHelp));
        disc.value = host_.disc().empty() ? T(Text::DiscMissing) : shorten(fs::u8path(host_.disc()).stem().u8string(), 34);
        s.rows.push_back(disc);
        s.main = "setup-next";
        Row go = row("setup-next", T(v.build ? Text::SetupGo : Text::SetupDone), Kind::Action, T(v.build ? Text::SetupGoHelp : Text::SetupDoneHelp));
        go.enabled = v.disc_fits;
        s.rows.push_back(go);
        s.status = T(host_.disc().empty() ? Text::DiscMissing : v.disc_fits ? Text::DiscFound : Text::SetupWrongDisc);
    }
    if (!v.folder.empty() && v.build) {
        Row where = row("folder", T(Text::Folder), Kind::Action, T(Text::FolderHelp));
        where.value = v.folder;
        s.rows.push_back(where);
    }
    s.rows.push_back(lang);
    s.rows.push_back(row("old-setup", T(Text::SetupMore), Kind::Action, T(Text::SetupMoreHelp)));
    s.rows.push_back(row("quit", T(Text::Quit)));
}

/* A list of folders and fitting files: usable with a gamepad, unlike the window of the system. */
void Pages::files(Screen &s, const std::string &folder) {
    const fs::path at = fs::u8path(folder);
    s.status = folder;
    s.empty = T(Text::FolderEmpty);
    if (at.has_parent_path() && at != at.root_path()) s.rows.push_back(row("dir:" + at.parent_path().u8string(), T(Text::FolderUp)));
#ifdef _WIN32
    if (at == at.root_path())
        for (char c = 'A'; c <= 'Z'; c++) {
            const std::string drive = std::string(1, c) + ":\\";
            std::error_code no;
            if (fs::u8path(drive) != at && fs::exists(fs::u8path(drive), no)) s.rows.push_back(row("dir:" + drive, drive));
        }
#endif
    std::vector<Row> folders, found;
    std::error_code ec;
    fs::directory_iterator it(at, fs::directory_options::skip_permission_denied, ec);
    if (ec) {
        s.rows.push_back(row("shut", T(Text::FolderShut), Kind::Info));
        return;
    }
    for (; it != fs::directory_iterator(); it.increment(ec)) {
        if (ec) break;
        const std::string name = it->path().filename().u8string(), full = it->path().u8string();
        if (name.empty() || name[0] == '.') continue;
        std::error_code no;
        if (it->is_directory(no)) {
            folders.push_back(row("dir:" + full, name + "/"));
        } else if (for_ == For::Tools ? ends(name, ".zip") : for_ == For::Disc ? ends(name, ".cue") || ends(name, ".chd") || ends(name, ".bin") || ends(name, ".iso") || ends(name, ".img") || ends(name, ".car") : ends(name, ".psxmod")) {
            found.push_back(row("file:" + full, name));
        }
    }
    /* a .bin beside its .cue is a part of it: "Game.bin", "Game (Track 1).bin" */
    std::vector<std::string> cues;
    for (const Row &r : found)
        if (ends(r.label, ".cue")) cues.push_back(r.label.substr(0, r.label.size() - 4));
    found.erase(std::remove_if(found.begin(), found.end(), [&](const Row &r) {
        return ends(r.label, ".bin") && std::any_of(cues.begin(), cues.end(), [&](const std::string &c) { return r.label.rfind(c + ".", 0) == 0 || r.label.rfind(c + " (Track", 0) == 0; });
    }), found.end());
    const auto by_name = [](const Row &a, const Row &b) { return strcasecmp(a.label.c_str(), b.label.c_str()) < 0; };
    std::sort(folders.begin(), folders.end(), by_name);
    std::sort(found.begin(), found.end(), by_name);
    if (found.empty() && folders.empty()) found.push_back(row("none", T(Text::FolderEmpty), Kind::Info));
    s.rows.insert(s.rows.end(), found.begin(), found.end());
    s.rows.insert(s.rows.end(), folders.begin(), folders.end());
}

Choice volume_choice(int percent) {
    Choice c;
    for (int i = 0; i <= 20; i++) c.names.push_back(std::to_string(i * 5) + " %");
    c.now = std::min(20, std::max(0, (percent + 2) / 5));
    c.names[c.now] = std::to_string(percent) + " %";
    return c;
}

Screen Pages::screen(const std::string &id, const std::string &tab) {
    Screen s;
    s.id = id;
    read_mods();
    const bool inside = host_.in_game();
    AndroidView *droid = inside ? nullptr : host_.android();
    const SetupView *first = inside ? nullptr : host_.setup();
    if (id == "start" && first) {
        setup(*first, s);
    } else if (id == "start") {
        s.start = true;
        if (inside) {
            s.rows = {row("resume", T(Text::Resume)), row("settings", T(Text::Settings)), row("mods", T(Text::Mods)),
                      row("restart", T(Text::Restart)), row("main", T(Text::MainMenu)), row("quit", T(Text::Quit))};
            if (!host_.netplay()) s.rows[3].confirm = T(Text::AskRestart);
            else s.rows[3].enabled = false;
            const bool kept = host_.has_kept() && !host_.netplay();
            s.rows[4].confirm = T(kept ? Text::AskMainMenuKept : Text::AskMainMenu);
            s.rows[5].confirm = T(kept ? Text::AskQuitKept : Text::AskQuit);
            if (host_.vr()) {
                s.rows.erase(s.rows.begin() + 4);
                s.rows.insert(s.rows.begin() + 1, row("tracks", T(Text::Tracks)));
            } else if (!host_.has_main_menu()) {
                s.rows.erase(s.rows.begin() + 3, s.rows.begin() + 5);
            }
            s.status = T(host_.netplay() ? Text::Online : Text::Paused);
        } else {
            s.rows = {row("play", T(Text::Play)), row("tracks", T(Text::Tracks)), row("netplay", T(Text::Netplay)),
                      row("mods", T(Text::Mods)), row("settings", T(Text::Settings)), row("quit", T(Text::Quit))};
            s.status = T(host_.disc().empty() ? Text::DiscMissing : Text::DiscFound);
            if (droid && droid->working())
                for (int i : {0, 2, 5}) s.rows[i].confirm = T(Text::AskStopApp);
            if (host_.has_editor()) s.rows.insert(s.rows.begin() + 2, row("editor", T(Text::Editor)));
            if (host_.has_kept() && !host_.disc().empty()) {
                s.rows.insert(s.rows.begin(), row("continue", T(Text::Resume)));
                s.rows[0].confirm = s.rows[1].confirm;
            }
        }
    } else if (id == "settings") {
        s.tabs = {{"picture", T(Text::TabPicture)}, {"sound", T(Text::TabSound)}, {"controls", T(Text::TabControls)}, {"game", T(Text::TabGame)}};
        if (inside) s.tabs.erase(s.tabs.begin() + 2);
        if (host_.vr()) s.tabs.insert(s.tabs.begin(), {"vr", T(Text::TabVr)});
        if (droid) s.tabs.push_back({"android", T(Text::TabAndroid)});
        const std::string at = tab.empty() ? s.tabs[0].id : tab;
        if (at == "vr") headset(s);
        else if (at == "picture") picture(s);
        else if (at == "sound") sound(s);
        else if (at == "controls") controls(s);
        else if (at == "android" && droid) android_rows(*droid, s);
        else game(s);
    } else if (id == "mods") {
        s.tabs = {{"cheats", T(Text::TabCheats)}, {"others", T(Text::TabMods)}};
        if (tab == "others") others(s);
        else cheats(s);
    } else if (id == "tracks") {
        s.tabs = {{"list", T(Text::TabTracks)}};
        if (!inside) s.tabs.push_back({"more", T(Text::Add)});
        if (tab == "more") {
            s.rows.push_back(row("add", T(Text::ChooseFile), Kind::Action, T(Text::AddHelp)));
            if (host_.has_editor()) s.rows.push_back(row("editor", T(Text::Editor), Kind::Action, T(Text::EditorHelp)));
        } else {
            tracks(s);
        }
    } else if (id == "license" && droid) {
        android_license(*droid, s);
    } else if (id == "files") {
        s.title = T(for_ == For::Disc ? Text::ChooseDisc : Text::ChooseFile);
        files(s, folder_);
    }
    if (host_.original())         /* they stay as they are set, and wait */
        for (Row &r : s.rows)
            for (const auto &b : kBest)
                if (const Feature *f = find(b.feature); f && (r.id == key(f->f) || r.id.rfind(key(f->f) + "/", 0) == 0 || (r.id == "aspect" && f->f.id == std::string(ASPECT)))) {
                    r.enabled = r.restart = false;
                    if (s.status.empty()) s.status = T(Text::NotOriginal);
                }
    if (s.empty.empty()) s.empty = T(Text::NoMods);
    if (s.title.empty())
        for (const Tab &t : s.tabs)
            if (t.id == tab || (tab.empty() && &t == &s.tabs[0])) s.title = t.label;
    if (!s.start && id != "files" && s.status.empty() && host_.netplay()) s.status = T(Text::NotOnline);
    if (droid && !android_status(*droid).empty()) s.status = android_status(*droid);
    if (!message_.empty()) s.status = message_;
    return s;
}

void Pages::tick(Menu &menu) {
    AndroidView *v = host_.in_game() ? nullptr : host_.android();
    if (!v || (v->open.empty() && v->stand.empty())) return;
    const Screen &s = menu.screen();
    const bool here = s.id == "settings" && std::any_of(s.rows.begin(), s.rows.end(), [](const Row &r) { return r.id == "app"; });
    if (here && !v->open.empty()) menu.open(v->open);
    if (here && !v->stand.empty()) {
        menu.refresh();
        menu.stand(v->stand);
    }
    v->open.clear();
    v->stand.clear();
}

void Pages::change(Menu &, const std::string &screen, const std::string &id, int dir) {
    message_.clear();
    if (AndroidView *v = host_.android(); v && (id == "device" || id == "with-disc" || id == "kind" || screen == "license")) {
        android_change(*v, id, dir);
        return;
    }
    if (id == "look") {
        host_.set_original(!host_.original());
    } else if (id == "language") {
        const int n = (int)Lang::Count;
        set_language((Lang)(((int)language() + dir + n) % n));
        host_.language_changed();
        if (const Feature *f = find("skip-intro"); f && !host_.netplay()) set_mod(*f, "language", language_option(language()));
    } else if (id == "aspect") {
        const Feature *f = find(ASPECT);
        if (!f) return;
        const std::vector<std::string> all = {"4:3", "16:9", "fit"};
        std::string v = "4:3";
        for (const auto &o : f->options)
            if (enabled(*f) && !std::strcmp(o.id, "aspect")) v = value(*f, o);
        const int at = (int)(std::find(all.begin(), all.end(), v) - all.begin());
        const std::string next = all[(at + dir + 3) % 3];
        if ((next != "4:3") != enabled(*f)) set_mod(*f, nullptr, next != "4:3" ? "true" : "false");
        if (next != "4:3") set_mod(*f, "aspect", next);
    } else if (id.rfind("set:", 0) == 0) {
        const Set set = (Set)std::atoi(id.c_str() + 4);
        const Choice c = host_.get(set);
        const int n = (int)c.names.size();
        if (!n) return;
        /* a volume ends at its ends, a list goes round */
        const int next = set == Set::Volume || set >= Set::Depth3d ? std::clamp(c.now + dir, 0, n - 1) : (c.now + dir + n) % n;
        if (next != c.now) host_.set(set, next);
    } else {
        const Feature *f = find("internal-resolution");
        if (f && !enabled(*f) && id == key(f->f, "resolution")) {       /* off is 1x: go on from there */
            set_mod(*f, "resolution", "1x");
            set_mod(*f, nullptr, "true");
            read_mods();
        }
        turn_mod(id, dir);
    }
}

void Pages::accept(Menu &menu, const std::string &screen, const std::string &id) {
    using Go = Host::Go;
    message_.clear();
    if (AndroidView *v = host_.android(); v && (screen == "license" || id == "app" || id == "device" || id == "push" || id == "install")) {
        if (android_accept(*v, id)) menu.back();
        return;
    }
    const auto choose = [&](For what) {
        for_ = what;
        const bool disc = what == For::Disc;
        const fs::path now = fs::u8path(host_.disc());
        const char *home = std::getenv("HOME");
        if (!home) home = std::getenv("USERPROFILE");
        std::error_code ec;
        folder_ = disc && fs::is_directory(now.parent_path(), ec) ? now.parent_path().u8string()
                : home ? std::string(home) : fs::current_path(ec).u8string();
        menu.open("files");
    };
    if (id == "settings" || id == "mods" || id == "tracks") menu.open(id);
    else if (id == "play") host_.disc().empty() ? choose(For::Disc) : host_.go(Go::Play);
    else if (id == "continue") host_.go(Go::Continue);
    else if (id == "netplay") host_.go(Go::Netplay);
    else if (id == "resume") host_.go(Go::Resume);
    else if (id == "restart") host_.go(Go::Restart);
    else if (id == "main") host_.go(Go::MainMenu);
    else if (id == "quit") host_.go(Go::Quit);
    else if (id == "keys") host_.go(Go::OldKeys);
    else if (id == "old-settings") host_.go(Go::OldSettings);
    else if (id == "old-menu") host_.go(Go::OldMenu);
    else if (id == "disc") choose(For::Disc);
    else if (id == "best") set_best();
    else if (id == "setup-next") host_.setup_next();
    else if (id == "setup-skip") host_.setup_skip();
    else if (id == "setup-file") choose(For::Tools);
    else if (id == "old-setup") host_.go(Go::OldSetup);
    else if (id == "folder") host_.go(Go::Folder);
    else if (id == "add") choose(For::Mod);
    else if (id == "editor") {
        host_.open_editor();
        message_ = T(Text::EditorOpened);
    } else if (id.rfind("dir:", 0) == 0) {
        folder_ = id.substr(4);
    } else if (id.rfind("file:", 0) == 0) {
        const std::string file = id.substr(5);
        if (for_ == For::Tools) {
            host_.setup_tools(file);
            menu.back();
        } else if (for_ == For::Disc) {
            host_.choose_disc(file);
            menu.back();
        } else if (host_.add_package(file)) {
            menu.reset();
            menu.open("tracks");
            message_ = T(Text::Added);
        } else {
            message_ = fill(T(Text::NotAdded), host_.mod_error());
        }
    }
}

void Pages::leave(Menu &) {
    if (host_.in_game()) host_.go(Host::Go::Resume);
}

std::string Pages::back_label() { return T(Text::Back); }

}
