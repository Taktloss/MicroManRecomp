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
const char *const kReplaced = ".replaced";

/* The tracks of a package: one, or several that job.collect() of tools/mmtrack has put together. */
std::vector<const ModFeature *> tracks_of(const ModPackage *p) {
    std::vector<const ModFeature *> out;
    if (p)
        for (const ModFeature &f : p->features)
            if (f.id == "extra-circuit" || f.id.rfind("extra-circuit-", 0) == 0 || f.id.rfind("circuit-", 0) == 0) out.push_back(&f);      /* others are in the group, too */
    return out;
}

/* AppTrack::id -> the package and the feature, "" where it is the only one */
std::pair<std::string, std::string> split(const std::string &id) {
    const size_t at = id.find('/');
    return at == std::string::npos ? std::make_pair(id, std::string()) : std::make_pair(id.substr(0, at), id.substr(at + 1));
}

const ModFeature *track_of(const ModPackage *p, const std::string &feature) {
    const auto all = tracks_of(p);
    for (const ModFeature *f : all)
        if (f->id == feature || (feature.empty() && all.size() == 1)) return f;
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

bool switch_on(ModPackageManager &m, const std::string &id, const ModFeature *f) {
    const ModPackage *p = m.selected_package(id);
    if (!p || !f) return false;
    for (const auto &other : m.packages()) {
        const ModPackage *q = other.first == id ? nullptr : m.selected_package(other.first);
        for (const ModFeature *g : tracks_of(q))
            if (m.feature_enabled(q->id, g->id) && same_place(*p, *f, *q, *g) && !m.set_feature_enabled(q->id, g->id, false))
                return false;
    }
    return m.set_feature_enabled(id, f->id, true);
}

bool switch_all_on(ModPackageManager &m, const std::string &id) {
    const auto all = tracks_of(m.selected_package(id));
    return !all.empty() && std::all_of(all.begin(), all.end(), [&](const ModFeature *f) { return switch_on(m, id, f); });
}

const std::regex kPlace("\"mmr\\.extra\\.([0-9][0-9])\"");
const int kPlaces = 32;        /* mmr_extra.c */

std::string read(const fs::path &at) {
    std::ifstream in(at, std::ios::binary);
    std::ostringstream s;
    s << in.rdbuf();
    return s.str();
}

/* the feature -> its place on the second page */
std::map<std::string, int> places_of(const ModPackage &p) {
    std::map<std::string, int> out;
    std::smatch m;
    for (const auto &x : p.plugins) {
        const std::string id = "\"" + x.id + "\"";
        if (std::regex_match(id, m, kPlace)) out[x.feature_id] = std::atoi(m[1].str().c_str());
    }
    return out;
}

/* The same as _on_free_place() of tools/mmtrack/job.py: the place it had, else its own, else the first free one; for
 * each track of the package. fresh: the package that the manifest is of. */
bool settle(const ModPackageManager &m, const ModPackage &fresh) {
    const std::string id = fresh.id;
    const fs::path manifest = fresh.root / "manifest.toml";
    const auto wish = places_of(fresh);
    if (wish.empty()) return true;
    std::set<int> taken;
    std::map<std::string, int> had, to;
    for (const auto &e : m.packages())
        for (const auto &v : e.second)
            for (const auto &x : places_of(v.second)) {
                if (e.first == id) had[x.first] = x.second;
                else taken.insert(x.second);
            }
    for (const auto *first : {static_cast<const std::map<std::string, int> *>(&had), &wish})
        for (const auto &x : *first)
            if (wish.count(x.first) && !to.count(x.first) && taken.insert(x.second).second) to[x.first] = x.second;
    for (const auto &x : wish) {
        if (to.count(x.first)) continue;
        int n = 1;
        while (taken.count(n)) n++;
        taken.insert(to[x.first] = n);
    }
    if (std::any_of(to.begin(), to.end(), [](const auto &x) { return x.second > kPlaces; })) return false;
    if (to == wish) return true;

    /* in the order of the file, each once: a new place may be the old one of the next */
    std::string text = read(manifest), out;
    std::vector<int> next;
    for (const auto &x : fresh.plugins)
        if (wish.count(x.feature_id) && x.id.rfind("mmr.extra.", 0) == 0) next.push_back(to[x.feature_id]);
    size_t i = 0;
    for (std::smatch hit; std::regex_search(text, hit, kPlace); text = hit.suffix()) {
        if (i == next.size()) return false;
        char name[24];
        std::snprintf(name, sizeof name, "\"mmr.extra.%02d\"", next[i++]);
        out += hit.prefix().str() + name;
    }
    if (i != next.size()) return false;
    const fs::path half = fs::path(manifest) += ".new";
    {
        std::ofstream file(half, std::ios::binary | std::ios::trunc);
        file << out << text;
        if (!file.flush()) return false;
    }
    std::error_code ec;
    fs::rename(half, manifest, ec);
    return !ec;
}

/* As the game itself decides (target_matches() in mod_packages.cpp). A package that only names the program cannot be
 * judged here. */
bool fits(const ModPackage &p, const std::string &disc) {
    return std::any_of(p.targets.begin(), p.targets.end(), [&](const auto &t) {
        if (t.disc_sha256.empty() && !t.exe_sha256.empty()) return false;
        return (t.game_id == "*" || t.game_id == kGame) && (disc.empty() || t.disc_sha256.empty() || t.disc_sha256 == disc);
    });
}

/* What would keep the game from starting. Which disc and program a package is for is fits()'s part. */
std::set<std::string> troubles(const ModPackageManager &m, const std::string &disc) {
    std::set<std::string> out;
    for (const std::string &e : m.resolve(kGame, "", disc, true).errors)
        if (e.rfind("package does not target", 0) != 0) out.insert(e);
    return out;
}

/* The game does not start while the choice names a version that is not there. */
bool mend(ModPackageManager &m) {
    auto now = m.selections();
    bool changed = false;
    for (auto &s : now) {
        const auto there = m.packages().find(s.first);
        if (there == m.packages().end() || s.second.version.empty() || there->second.count(s.second.version)) continue;
        s.second.version.clear();          /* the newest one */
        changed = true;
    }
    if (changed) m.exchange_selections(now);
    return changed;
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
        const auto all = tracks_of(p);
        for (const ModFeature *f : all) {
            const std::string whole = p->name.empty() ? p->id : p->name;
            const bool alone = all.size() == 1;
            AppTrack t{alone ? p->id : p->id + "/" + f->id, alone || f->name.empty() ? whole : f->name, alone ? "" : whole,
                       m.feature_enabled(p->id, f->id), std::find(mine.begin(), mine.end(), p->id) != mine.end()};
            for (std::string *text : {&t.name, &t.package})
                for (char &c : *text)
                    if ((unsigned char)c < ' ') c = ' ';
            out.push_back(t);
        }
    }
    std::sort(out.begin(), out.end(), [](const AppTrack &a, const AppTrack &b) { return a.name < b.name; });
    return out;
}

/* Ended while a package was being replaced: the new one stays if it is there as a whole (it came by one rename). */
void AppTracks::recover() const {
    const fs::path away = mods_ / kReplaced, installed = ModPackageManager(mods_).installed_root();
    std::error_code ec;
    for (fs::directory_iterator it(away, ec), end; !ec && it != end; it.increment(ec)) {
        const fs::path home = installed / it->path().filename();
        std::error_code no;
        if (fs::exists(home, no) && !fs::is_empty(home, no)) continue;
        fs::remove_all(home, no);
        fs::rename(it->path(), home, no);
        if (no) return;                    /* the next start tries again */
    }
    fs::remove_all(away, ec);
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
    if (tracks_of(&p).empty()) return Added::NoTrack;
    if (!fits(p, disc)) return Added::OtherDisc;
    if (!open(m)) return Added::Failed;
    const auto bundled = m.packages().find(id);
    if (bundled != m.packages().end())
        for (const auto &v : bundled->second)
            if (v.second.origin == PSXRecompV4::ModPackageOrigin::Bundled) return Added::Failed;

    if (!settle(m, p)) return Added::Full;

    recover();
    if (!open(m)) return Added::Failed;
    const auto before = troubles(m, disc);
    const auto mine_before = own();
    auto mine = mine_before;
    if (std::find(mine.begin(), mine.end(), id) == mine.end()) mine.push_back(id);
    const fs::path home = m.installed_root() / id, away = mods_ / kReplaced / id;
    if (!write_own(mine)) return Added::Failed;
    /* the old one is only moved away: until it is deleted, recover() can bring it back */
    fs::create_directories(away.parent_path(), ec);
    const bool replaces = fs::exists(home, ec);
    if (replaces) fs::rename(home, away, ec);
    Added answer = Added::Failed;
    if (!ec && fs::create_directories(home, ec) && (fs::rename(p.root, home / version, ec), !ec) && m.scan() &&
        m.select_version(id, version) && switch_all_on(m, id)) {
        const auto after = troubles(m, disc);
        if (!std::includes(before.begin(), before.end(), after.begin(), after.end())) answer = Added::Broken;
        else if (m.save_state()) answer = Added::Ok;
    }
    if (answer != Added::Ok) {
        if (!replaces || fs::exists(away, ec)) fs::remove_all(home, ec);
        if (replaces && fs::exists(away, ec)) fs::rename(away, home, ec);
        write_own(mine_before);
        fs::remove_all(away.parent_path(), ec);
        return answer;
    }
    fs::remove_all(away.parent_path(), ec);
    pictures();
    return Added::Ok;
}

bool AppTracks::set(const std::string &id, bool on) {
    ModPackageManager m(mods_);
    if (!open(m)) return false;
    const auto [package, feature] = split(id);
    const ModFeature *f = track_of(m.selected_package(package), feature);
    if (!f || !(on ? switch_on(m, package, f) : m.set_feature_enabled(package, f->id, false)) || !m.save_state()) return false;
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
        const auto all = tracks_of(p);
        if (std::none_of(all.begin(), all.end(), [&](const ModFeature *f) { return m.feature_enabled(p->id, f->id); })) continue;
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

bool AppTracks::remove(const std::string &track) {
    const std::string id = split(track).first;
    auto mine = own();
    const auto at = std::find(mine.begin(), mine.end(), id);
    if (at == mine.end()) return false;
    ModPackageManager m(mods_);
    if (!open(m)) return false;
    const auto all = tracks_of(m.selected_package(id));
    if (all.empty()) return false;
    for (const ModFeature *f : all)
        if (!m.set_feature_enabled(id, f->id, false)) return false;
    if (!m.save_state()) return false;
    pictures();
    auto now = m.selections();         /* the app may bring one of the same name in another version */
    now.erase(id);
    m.exchange_selections(now);
    if (!m.save_state()) return false;
    /* away in one step: half a package would keep all others from being read */
    const fs::path gone = mods_ / ".deleted";
    std::error_code ec;
    fs::remove_all(gone, ec);
    fs::rename(m.installed_root() / id, gone, ec);
    if (ec) return false;
    fs::remove_all(gone, ec);
    mine.erase(at);
    return write_own(mine);      /* last: until then a new start finds it as the player's and leaves it alone */
}

bool AppTracks::merge() {
    const fs::path before = mods_ / "state.old";
    std::error_code ec;
    recover();
    fs::remove_all(mods_ / ".deleted", ec);
    ModPackageManager m(mods_);
    if (!open(m)) return false;
    const auto mine = own();
    /* a new app may bring a track for a place that one of the player's has: that one moves */
    for (const std::string &id : mine)
        if (const ModPackage *p = m.selected_package(id)) settle(m, *p);
    if (!m.scan()) return false;
    bool changed = mend(m);
    ModPackageManager old(before);
    if (fs::exists(before, ec) && old.load_state()) {
        auto now = m.selections();
        std::vector<std::pair<std::string, std::string>> on;
        for (const std::string &id : mine) {
            const auto was = old.selections().find(id);
            if (was != old.selections().end()) now[id] = was->second;
        }
        m.exchange_selections(now);
        mend(m);
        for (const std::string &id : mine) {
            const auto was = old.selections().find(id);
            if (was == old.selections().end()) continue;
            for (const ModFeature *f : tracks_of(m.selected_package(id))) {
                const auto had = was->second.features.find(f->id);
                if (had != was->second.features.end() && had->second.enabled) on.emplace_back(id, f->id);
            }
        }
        for (const auto &x : on) switch_on(m, x.first, track_of(m.selected_package(x.first), x.second));
        changed = true;
    }
    if (changed && !m.save_state()) return false;
    fs::remove_all(before, ec);
    pictures();
    return !ec;
}

}
