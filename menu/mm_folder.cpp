#include "mm_folder.h"

#include <algorithm>
#include <cstdlib>
#include <cstring>
#include <filesystem>

#include "mm_text.h"

#ifdef __linux__
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <unistd.h>
#endif

namespace fs = std::filesystem;

namespace mm {
namespace {

const char *const NAME = "MicroManiacsRecomp";
const double NEEDED = 2;            /* GB */

Row row(const std::string &id, const std::string &label, Kind kind = Kind::Action, const std::string &help = "") {
    Row r;
    r.id = id;
    r.label = label;
    r.kind = kind;
    r.help = help;
    return r;
}

fs::path there(fs::path p) {        /* itself, or the nearest folder above it that exists */
    std::error_code ec;
    while (!fs::exists(p, ec) && p.has_parent_path() && p != p.root_path()) p = p.parent_path();
    return p;
}

double free_gb(const fs::path &p) {
    std::error_code ec;
    const fs::space_info s = fs::space(there(p), ec);
    return ec ? -1 : (double)s.available / 1e9;
}

std::string gb(double n) {
    const int tenth = (int)(n * 10);
    return n >= 10 ? std::to_string((int)n) : std::to_string(tenth / 10) + (tenth % 10 ? "." + std::to_string(tenth % 10) : "");
}

std::string tail(const std::string &s, size_t n) {       /* the end of a path says more than its beginning */
    if (s.size() <= n) return s;
    size_t at = s.size() - n;
    while (at < s.size() && ((unsigned char)s[at] & 0xc0) == 0x80) at++;
    return "..." + s.substr(at);
}

/* What is wrong with this place; empty: nothing. */
std::string wrong(const std::string &folder) {
    const fs::path p = fs::u8path(folder), base = there(p);
    std::error_code ec;
    if (fs::exists(p, ec) && !holds_game(folder) && (!fs::is_directory(p, ec) || !fs::is_empty(p, ec) || ec)) return T(Text::FolderTaken);
#ifdef __linux__
    if (access(base.c_str(), W_OK | X_OK)) return T(Text::FolderNoWrite);
    struct statvfs v;
    if (!statvfs(base.c_str(), &v) && (v.f_flag & ST_NOEXEC)) return T(Text::FolderNoRun);
#endif
    const double room = free_gb(p);
    if (!holds_game(folder) && room >= 0 && room < NEEDED) return fill(T(Text::FolderFull), gb(room), gb(NEEDED));
    return "";
}

std::vector<fs::path> drives() {
    std::vector<fs::path> out;
#ifdef __linux__
    const char *user = std::getenv("USER");
    for (const std::string &base : {std::string("/run/media/") + (user ? user : ""), std::string("/media/") + (user ? user : ""), std::string("/mnt")}) {
        std::error_code ec;
        struct stat above, own;
        if (stat(base.c_str(), &above)) continue;
        for (fs::directory_iterator it(base, ec); !ec && it != fs::directory_iterator(); it.increment(ec))
            if (!stat(it->path().c_str(), &own) && S_ISDIR(own.st_mode) && own.st_dev != above.st_dev && !access(it->path().c_str(), R_OK | X_OK)) out.push_back(it->path());
    }
#endif
    return out;
}

}

bool holds_game(const std::string &folder) {
    std::error_code ec;
    return fs::exists(fs::u8path(folder) / ".appimage-files", ec) || fs::exists(fs::u8path(folder) / ".appimage-kit", ec);
}

std::string game_folder(const std::string &chosen) {
    const fs::path p = fs::u8path(chosen);
    std::error_code ec;
    if (holds_game(chosen)) return chosen;
    if (p.filename() == NAME && (!fs::exists(p, ec) || fs::is_empty(p, ec))) return chosen;
    return (p / NAME).u8string();
}

FolderPages::FolderPages(const std::string &proposed, const std::string &missing) : folder_(game_folder(proposed)), missing_(missing) {
    const char *home = std::getenv("HOME");
    at_ = first_ = there(fs::u8path(home ? home : proposed)).u8string();
}

std::string FolderPages::back_label() { return T(Text::Back); }

Screen FolderPages::screen(const std::string &id, const std::string &) {
    Screen s;
    s.id = id;
    if (id == "folders") {
        s.title = T(Text::FolderChoose);
        s.main = "take";
        list(s);
        return s;
    }
    s.title = T(Text::FolderTitle);
    s.main = "go";
    const std::string bad = wrong(folder_);
    const bool have = holds_game(folder_);
    s.rows.push_back(row("about", !missing_.empty() ? fill(T(Text::FolderGone), tail(missing_, 60)) : T(have ? Text::FolderHave : Text::FolderAbout), Kind::Text));
    Row where = row("where", T(Text::Folder), Kind::Action, T(Text::FolderHelp));
    where.value = tail(folder_, 40);
    s.rows.push_back(where);
    Row go = row("go", T(have ? Text::FolderUse : Text::FolderGo), Kind::Action, T(Text::FolderGoHelp));
    go.enabled = bad.empty();
    s.rows.push_back(go);
    Row lang = row("language", T(Text::Language), Kind::Choice);
    lang.value = language_name(language());
    s.rows.push_back(lang);
    s.rows.push_back(row("quit", T(Text::Quit)));
    s.status = !bad.empty() ? bad : fill(T(Text::FolderFree), gb(free_gb(fs::u8path(folder_))));
    return s;
}

void FolderPages::list(Screen &s) {
    const fs::path at = fs::u8path(at_);
    const std::string to = game_folder(at_), bad = wrong(to);
    s.rows.push_back(row("take", T(Text::FolderTake), Kind::Action, fill(T(Text::FolderTakeHelp), to)));
    s.rows.back().enabled = bad.empty();
    s.status = bad.empty() ? at_ + "   " + fill(T(Text::FolderFree), gb(free_gb(at))) : bad;
    if (at.has_parent_path() && at != at.root_path()) s.rows.push_back(row("dir:" + at.parent_path().u8string(), T(Text::FolderUp)));
    if (at_ == first_)
        for (const fs::path &d : drives()) {
            const std::string name = d.filename().u8string();       /* a drive without one has a long number instead */
            s.rows.push_back(row("dir:" + d.u8string(), fill(T(Text::FolderDrive), name.size() == 36 && name[8] == '-' ? name.substr(0, 8) : tail(name, 24))));
            s.rows.back().value = fill(T(Text::FolderFree), gb(free_gb(d)));
        }
    std::vector<Row> found;
    std::error_code ec, no;
    for (fs::directory_iterator it(at, fs::directory_options::skip_permission_denied, ec); !ec && it != fs::directory_iterator(); it.increment(ec)) {
        const std::string name = it->path().filename().u8string();
        if (!name.empty() && name[0] != '.' && it->is_directory(no)) found.push_back(row("dir:" + it->path().u8string(), name + "/"));
    }
    std::sort(found.begin(), found.end(), [](const Row &a, const Row &b) { return strcasecmp(a.label.c_str(), b.label.c_str()) < 0; });
    s.rows.insert(s.rows.end(), found.begin(), found.end());
}

void FolderPages::change(Menu &, const std::string &, const std::string &id, int dir) {
    const int n = (int)Lang::Count;
    if (id == "language") set_language((Lang)(((int)language() + dir + n) % n));
}

void FolderPages::accept(Menu &menu, const std::string &, const std::string &id) {
    if (id == "where") menu.open("folders");
    else if (id == "go") done_ = wrong(folder_).empty();
    else if (id == "quit") quit_ = true;
    else if (id == "take") {
        folder_ = game_folder(at_);
        missing_.clear();
        menu.back();
        menu.stand("go");
    } else if (id.rfind("dir:", 0) == 0) {
        at_ = id.substr(4);
        menu.refresh();
        menu.stand("take");
    }
}

}
