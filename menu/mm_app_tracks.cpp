#include "mm_app_tracks.h"

#include <algorithm>
#include <fstream>
#include <map>
#include <regex>
#include <set>
#include <sstream>

#include "mod_packages.h"

namespace mm {
namespace {

namespace fs = std::filesystem;
using PSXRecompV4::ModFeature;
using PSXRecompV4::ModPackage;
using PSXRecompV4::ModPackageManager;

const char *const kGame = "SLES-01921";

const ModFeature *track_of(const ModPackage *p) {
    if (p)
        for (const ModFeature &f : p->features)
            if (f.id == "extra-circuit" || f.id.rfind("circuit-", 0) == 0) return &f;      /* others are in the group, too */
    return nullptr;
}

bool open(ModPackageManager &m) { return m.scan() && m.load_state(); }

/* Two tracks for the same place on the second page, or instead of the same original one: only one can be on. */
bool same_place(const ModPackage &a, const ModFeature &fa, const ModPackage &b, const ModFeature &fb) {
    if (fa.id == fb.id && fa.id.rfind("circuit-", 0) == 0) return true;
    for (const auto &x : a.plugins)
        for (const auto &y : b.plugins)
            if (x.feature_id == fa.id && y.feature_id == fb.id && x.id == y.id) return true;
    return false;
}

bool switch_on(ModPackageManager &m, const std::string &id) {
    const ModPackage *p = m.selected_package(id);
    const ModFeature *f = track_of(p);
    if (!f) return false;
    for (const auto &other : m.packages()) {
        const ModPackage *q = other.first == id ? nullptr : m.selected_package(other.first);
        const ModFeature *g = track_of(q);
        if (g && m.feature_enabled(q->id, g->id) && same_place(*p, *f, *q, *g) && !m.set_feature_enabled(q->id, g->id, false))
            return false;
    }
    return m.set_feature_enabled(id, f->id, true);
}

const std::regex kPlace("\"mmr\\.extra\\.([0-9][0-9])\"");
const int kPlaces = 32;        /* mmr_extra.c */

std::string read(const fs::path &at) {
    std::ifstream in(at, std::ios::binary);
    std::ostringstream s;
    s << in.rdbuf();
    return s.str();
}

int place_of(const std::string &manifest) {
    std::smatch m;
    return std::regex_search(manifest, m, kPlace) ? std::atoi(m[1].str().c_str()) : 0;
}

/* The same as _on_free_place() of tools/mmtrack/job.py: the place it had, else its own, else the first free one. */
bool settle(const ModPackageManager &m, const std::string &id, const fs::path &manifest) {
    const std::string text = read(manifest);
    const int wish = place_of(text);
    if (!wish) return true;
    std::set<int> taken;
    int had = 0;
    for (const auto &e : m.packages())
        for (const auto &v : e.second) {
            const int n = place_of(read(v.second.root / "manifest.toml"));
            if (e.first == id) had = n;
            else taken.insert(n);
        }
    int to = had && !taken.count(had) ? had : !taken.count(wish) ? wish : 1;
    while (taken.count(to)) to++;
    if (to > kPlaces) return false;
    char name[24];
    std::snprintf(name, sizeof name, "\"mmr.extra.%02d\"", to);
    std::ofstream out(manifest, std::ios::binary | std::ios::trunc);
    out << std::regex_replace(text, kPlace, name);
    return (bool)out.flush();
}

bool fits(const ModPackage &p, const std::string &disc) {
    return p.targets.empty() || std::any_of(p.targets.begin(), p.targets.end(), [&](const auto &t) {
        return (t.game_id.empty() || t.game_id == kGame) && (disc.empty() || t.disc_sha256.empty() || t.disc_sha256 == disc);
    });
}

}

std::vector<std::string> AppTracks::own() const {
    std::vector<std::string> out;
    std::ifstream in(mods_ / "own.txt");
    for (std::string line; std::getline(in, line);)
        if (!line.empty()) out.push_back(line);
    return out;
}

bool AppTracks::write_own(const std::vector<std::string> &ids) const {
    {
        std::ofstream out(mods_ / "own.txt.new", std::ios::trunc);
        for (const std::string &id : ids) out << id << "\n";
        if (!out.flush()) return false;
    }
    std::error_code ec;
    fs::rename(mods_ / "own.txt.new", mods_ / "own.txt", ec);
    return !ec;
}

std::vector<AppTrack> AppTracks::list() const {
    std::vector<AppTrack> out;
    ModPackageManager m(mods_);
    if (!open(m)) return out;
    const auto mine = own();
    for (const auto &e : m.packages()) {
        const ModPackage *p = m.selected_package(e.first);
        const ModFeature *f = track_of(p);
        if (!f) continue;
        AppTrack t{p->id, p->name.empty() ? p->id : p->name, m.feature_enabled(p->id, f->id),
                   std::find(mine.begin(), mine.end(), p->id) != mine.end()};
        for (char &c : t.name)
            if ((unsigned char)c < ' ') c = ' ';
        out.push_back(t);
    }
    std::sort(out.begin(), out.end(), [](const AppTrack &a, const AppTrack &b) { return a.name < b.name; });
    return out;
}

Added AppTracks::add(const fs::path &file, const std::string &disc) {
    const fs::path aside = mods_ / ".new";      /* unpacked and looked at there, before anything here changes */
    std::error_code ec;
    fs::remove_all(aside, ec);
    struct Clean {
        const fs::path &at;
        ~Clean() { std::error_code no; fs::remove_all(at, no); }
    } clean{aside};

    ModPackageManager fresh(aside), m(mods_);
    std::string id, version;
    if (!fresh.install_archive(file, &id, &version)) return Added::Broken;
    const ModPackage &p = fresh.packages().at(id).at(version);
    const ModFeature *f = track_of(&p);
    if (!f) return Added::NoTrack;
    if (!fits(p, disc)) return Added::OtherDisc;
    if (!open(m)) return Added::Failed;
    const auto bundled = m.packages().find(id);
    if (bundled != m.packages().end())
        for (const auto &v : bundled->second)
            if (v.second.origin == PSXRecompV4::ModPackageOrigin::Bundled) return Added::Failed;

    if (!settle(m, id, p.root / "manifest.toml")) return Added::Full;

    auto mine = own();
    if (std::find(mine.begin(), mine.end(), id) == mine.end()) mine.push_back(id);
    const fs::path home = m.installed_root() / id;
    if (!write_own(mine)) return Added::Failed;
    fs::remove_all(home, ec);
    fs::create_directories(home, ec);
    fs::rename(p.root, home / version, ec);
    if (ec || !m.scan() || !m.select_version(id, version) || !switch_on(m, id) || !m.save_state()) return Added::Failed;
    pictures();
    return Added::Ok;
}

bool AppTracks::set(const std::string &id, bool on) {
    ModPackageManager m(mods_);
    if (!open(m)) return false;
    const ModFeature *f = track_of(m.selected_package(id));
    if (!f || !(on ? switch_on(m, id) : m.set_feature_enabled(id, f->id, false)) || !m.save_state()) return false;
    pictures();
    return true;
}

/* The game finds a picture by its name, in any folder below; a name that is there twice it does not show at all. */
void AppTracks::pictures() const {
    const fs::path all = mods_ / "texture-packs" / kGame / "replacements", ours = all / "strecken";
    std::error_code ec;
    ModPackageManager m(mods_);
    if (!open(m)) return;
    std::map<std::string, fs::path> want;
    for (const auto &e : m.packages()) {
        const ModPackage *p = m.selected_package(e.first);
        const ModFeature *f = track_of(p);
        if (!f || !m.feature_enabled(p->id, f->id)) continue;
        for (fs::directory_iterator it(p->root / "hd", ec), end; !ec && it != end; it.increment(ec)) {
            const std::string name = it->path().filename().string();
            if (name.rfind("texupload-", 0) == 0 && it->path().extension() == ".png") want.emplace(name, it->path());
        }
    }
    std::vector<fs::path> old;
    for (fs::recursive_directory_iterator it(all, ec), end; !ec && it != end; it.increment(ec)) {
        if (it->is_directory(ec)) continue;
        if (it->path().parent_path() == ours) old.push_back(it->path());
        else want.erase(it->path().filename().string());
    }
    for (const fs::path &at : old) {
        const auto w = want.find(at.filename().string());
        if (w != want.end() && read(w->second) == read(at)) want.erase(w);
        else fs::remove(at, ec);
    }
    if (want.empty()) return;
    fs::create_directories(ours, ec);
    for (const auto &w : want) {
        const fs::path half = ours / "new";
        if (fs::copy_file(w.second, half, fs::copy_options::overwrite_existing, ec)) fs::rename(half, ours / w.first, ec);
    }
}

bool AppTracks::remove(const std::string &id) {
    auto mine = own();
    const auto at = std::find(mine.begin(), mine.end(), id);
    if (at == mine.end() || !set(id, false)) return false;
    std::error_code ec;
    fs::remove_all(ModPackageManager(mods_).installed_root() / id, ec);
    if (ec) return false;
    mine.erase(at);
    return write_own(mine);      /* last: until then a new start finds it as the player's and leaves it alone */
}

bool AppTracks::merge() {
    const fs::path before = mods_ / "state.old";
    std::error_code ec;
    if (!fs::exists(before, ec)) {
        pictures();
        return true;
    }
    ModPackageManager old(before), m(mods_);
    if (old.load_state()) {
        if (!open(m)) return false;
        auto now = m.selections();
        std::vector<std::string> on;
        for (const std::string &id : own()) {
            const auto was = old.selections().find(id);
            if (was == old.selections().end()) continue;
            now[id] = was->second;
            for (const auto &f : was->second.features)
                if (f.second.enabled) on.push_back(id);
        }
        m.exchange_selections(now);
        for (const std::string &id : on) switch_on(m, id);
        if (!m.save_state()) return false;
    }
    fs::remove_all(before, ec);
    pictures();
    return !ec;
}

}
