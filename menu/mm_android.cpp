#include "mm_android.h"

#include <algorithm>
#include <cstdlib>
#include <ctime>
#include <map>

#include "mm_text.h"

namespace mm {

namespace {

/* ---- one flat object of JSON, as the tool writes it */

void put_utf8(std::string &out, unsigned c) {
    if (c < 0x80) out += (char)c;
    else if (c < 0x800) { out += (char)(0xc0 | c >> 6); out += (char)(0x80 | (c & 63)); }
    else if (c < 0x10000) { out += (char)(0xe0 | c >> 12); out += (char)(0x80 | (c >> 6 & 63)); out += (char)(0x80 | (c & 63)); }
    else { out += (char)(0xf0 | c >> 18); out += (char)(0x80 | (c >> 12 & 63)); out += (char)(0x80 | (c >> 6 & 63)); out += (char)(0x80 | (c & 63)); }
}

class Reader {
public:
    explicit Reader(const std::string &t) : t_(t) {}

    bool object(std::map<std::string, std::string> &out) {
        if (!take('{')) return false;
        if (take('}')) return true;
        do {
            std::string key, value;
            if (!string(key) || !take(':') || !(string(value) || number(value))) return false;
            out[key] = value;
        } while (take(','));
        return take('}');
    }

private:
    bool take(char c) {
        while (at_ < t_.size() && (t_[at_] == ' ' || t_[at_] == '\r')) at_++;
        if (at_ >= t_.size() || t_[at_] != c) return false;
        at_++;
        return true;
    }
    bool hex(unsigned &c) {
        if (at_ + 4 > t_.size()) return false;
        c = 0;
        for (int i = 0; i < 4; i++) {
            const char h = t_[at_++];
            const int d = h >= '0' && h <= '9' ? h - '0' : h >= 'a' && h <= 'f' ? h - 'a' + 10 : h >= 'A' && h <= 'F' ? h - 'A' + 10 : -1;
            if (d < 0) return false;
            c = c << 4 | (unsigned)d;
        }
        return true;
    }
    bool string(std::string &out) {
        if (!take('"')) return false;
        while (at_ < t_.size()) {
            const char c = t_[at_++];
            if (c == '"') return true;
            if (c != '\\') { out += c; continue; }
            if (at_ >= t_.size()) return false;
            const char e = t_[at_++];
            unsigned u = 0, low = 0;
            switch (e) {
            case 'n': out += '\n'; break;
            case 't': out += '\t'; break;
            case 'r': case 'b': case 'f': break;
            case 'u':
                if (!hex(u)) return false;
                if (u >= 0xd800 && u < 0xdc00) {
                    if (t_.compare(at_, 2, "\\u") != 0) return false;
                    at_ += 2;
                    if (!hex(low) || low < 0xdc00 || low > 0xdfff) return false;
                    u = 0x10000 + ((u - 0xd800) << 10) + (low - 0xdc00);
                }
                put_utf8(out, u);
                break;
            default: out += e;
            }
        }
        return false;
    }
    bool number(std::string &out) {
        while (at_ < t_.size() && (t_[at_] == '-' || t_[at_] == '.' || (t_[at_] >= '0' && t_[at_] <= '9'))) out += t_[at_++];
        return !out.empty();
    }
    const std::string &t_;
    size_t at_ = 0;
};

/* ---- words */

std::string megabytes(long long bytes) { return std::to_string((bytes + 999999) / 1000000) + " MB"; }

const AndroidView::Missing *lacks(const AndroidView &v, const char *id) {
    for (const auto &m : v.missing)
        if (m.id == id) return &m;
    return nullptr;
}

std::string error_text(const AndroidView &v) {
    static const std::map<std::string, Text> known = {
        {"no_space", Text::ErrSpace}, {"no_disc", Text::ErrDisc}, {"no_jdk", Text::ErrTools}, {"no_tools", Text::ErrTools},
        {"license", Text::ErrLicense}, {"hash", Text::ErrHash}, {"offline", Text::ErrOffline}, {"compile", Text::ErrCompile},
        {"cancelled", Text::ErrCancelled}, {"no_code", Text::ErrCode}, {"no_device", Text::ErrDevice}, {"blocked", Text::ErrBlocked},
        {"other_key", Text::ErrKey}, {"short_copy", Text::ErrCopy}, {"device_full", Text::ErrFull}, {"no_app", Text::ErrNoApp}};
    const auto k = known.find(v.error);
    std::string own = v.detail.empty() ? v.error : v.detail;
    std::replace(own.begin(), own.end(), '\n', ' ');
    if (own.size() > 90) {
        size_t end = 87;
        while (end && ((unsigned char)own[end] & 0xc0) == 0x80) end--;
        own = own.substr(0, end) + "...";
    }
    return fill(T(k == known.end() ? Text::NotAdded : k->second), own);
}

/* the row that says what went wrong: the one to press next */
const char *error_row(const AndroidView &v) {
    if (v.error.empty()) return "";
    if (v.failed == Task::Push || (v.failed == Task::Install && v.error == "blocked")) return "push";
    return v.failed == Task::Install ? "install" : "app";
}

float part(const AndroidView &v) {
    const float f = v.total > 0 ? std::min(1.f, (float)v.done / (float)v.total) : 0;
    if (v.task != Task::Build) return f;
    /* compiling takes nearly all of the time */
    return v.step == "compile" ? .9f * f : v.step == "java" ? .9f : v.step == "pack" ? .92f + .06f * f : v.step == "sign" ? .98f : 0;
}

std::string percent(const AndroidView &v) { return std::to_string((int)(100 * part(v))) + " %"; }

int ready_count(const AndroidView &v) {
    return (int)std::count_if(v.devices.begin(), v.devices.end(), [](const auto &d) { return d.state == "device"; });
}

std::string device_text(const AndroidView &v) {
    if (const auto *d = android_device(v)) return d->name;
    if (!v.devices_known) return T(Text::DevSearch);
    if (!v.device.empty() || v.devices.empty()) return T(Text::DevNone);
    const std::string &h = v.devices[0].hint;
    return T(h == "unauthorized" ? Text::DevConfirm : h == "no_permissions" ? Text::DevRights : Text::DevAgain);
}

/* ---- the licence, a page at a time: each row holds two lines */

constexpr int ROWS = 7;
constexpr size_t LETTERS = 112;

std::vector<std::string> license_lines(const std::string &text) {
    std::vector<std::string> out;
    for (size_t at = 0; at < text.size();) {
        const size_t end = std::min(text.find('\n', at), text.size());
        std::string line;
        for (size_t w = at; w < end;) {
            const size_t next = std::min(text.find(' ', w), end);
            std::string word = text.substr(w, next - w);
            w = next + 1;
            while (!word.empty()) {
                const std::string piece = word.substr(0, 60);        /* an address longer than a line */
                word = word.size() > 60 ? word.substr(60) : "";
                if (!line.empty() && line.size() + 1 + piece.size() > LETTERS) { out.push_back(line); line.clear(); }
                line += (line.empty() ? "" : " ") + piece;
            }
        }
        if (!line.empty()) out.push_back(line);
        at = end + 1;
    }
    return out;
}

int license_pages(const AndroidView &v) { return std::max(1, ((int)license_lines(v.license).size() + ROWS - 1) / ROWS); }

void finish(AndroidView &v, bool ok) {
    const Task t = v.task;
    v.task = Task::None;
    v.stop = false;
    v.step.clear();
    v.done = v.total = 0;
    if (t == Task::Devices) {
        v.devices.swap(v.found);
        v.found.clear();
        v.devices_known = true;
        if (const auto *d = android_device(v)) v.device = d->serial;    /* from now on this one, until the player changes it */
        return;
    }
    if (!ok) {
        if (v.error.empty()) v.error = "?";
        v.failed = t;
        if (t == Task::Check) { v.checked = true; v.lacking.clear(); }
        if (v.error == "blocked") v.stand = "push";
        if (v.error == "no_jdk" || v.error == "no_tools" || v.error == "license") v.wanted = Task::Check;
        return;
    }
    switch (t) {
    case Task::Check: v.checked = true; v.missing.swap(v.lacking); v.lacking.clear(); break;
    case Task::License: v.open = "license"; break;
    case Task::Accept: v.wanted = Task::Fetch; break;
    case Task::Fetch: v.wanted = Task::Check; break;
    default: v.finished = t;
    }
}

Row line(const char *id, const std::string &label, Kind kind, const std::string &help = "") {
    Row r;
    r.id = id;
    r.label = label;
    r.kind = kind;
    r.help = help;
    return r;
}

}

const AndroidView::Device *android_device(const AndroidView &v) {
    for (const auto &d : v.devices)
        if (d.state == "device" && (v.device.empty() || d.serial == v.device)) return &d;
    return nullptr;
}

void android_event(AndroidView &v, const std::string &text) {
    std::map<std::string, std::string> e;
    if (!Reader(text).object(e)) return;
    const std::string &what = e["event"];
    const auto number = [&](const char *key) { return std::atoll(e[key].c_str()); };
    if (what == "missing") {
        if (v.task == Task::Check) v.lacking.push_back({e["id"], e["name"], e["hint"], number("size")});
    } else if (what == "license") {
        v.license = e["text"];
        v.license_sha1 = e["sha1"];
        v.license_page = 0;
        v.license_seen = license_pages(v) == 1;
    } else if (what == "progress" || what == "step") {
        v.step = e["name"];
        v.done = number("done");
        v.total = number("total");
    } else if (what == "apk") {
        v.app_size = number("size");
        const std::time_t now = std::time(nullptr);
        char when[32] = "";
        if (const std::tm *t = std::localtime(&now)) std::strftime(when, sizeof when, "%d.%m. %H:%M", t);
        v.app_time = when;
    } else if (what == "device") {
        v.found.push_back({e["serial"], e["name"], e["state"], e["hint"]});
    } else if (what == "error") {
        if (v.task == Task::Devices) return;       /* none connected is an answer, too */
        v.error = e["code"];
        v.detail = e["message"];
    } else if (what == "result") {
        finish(v, number("code") == 0);
    }
}

std::string android_status(const AndroidView &v) {
    if (v.building()) return fill(T(v.task == Task::Build ? Text::AppBuilding : Text::AppLoading), percent(v));
    if (v.task == Task::Push || v.task == Task::Install) return T(v.task == Task::Push ? Text::AppCopying : Text::AppInstalling);
    if (v.finished == Task::Build) return T(Text::AppBuilt);
    if (v.finished == Task::Push) return T(Text::AppCopied);
    if (v.finished == Task::Install) return T(Text::AppInstalled);
    return "";
}

void android_rows(const AndroidView &v, Screen &s) {
    Row state = line("state", T(Text::AppReady), Kind::Info);
    if (v.building()) {
        state.kind = Kind::Progress;
        state.label = T(v.task == Task::Fetch ? Text::AppLoadShort : Text::AppBuildShort);
        state.progress = part(v);
        state.value = percent(v);
    } else {
        state.value = v.app_size ? v.app_time + ", " + megabytes(v.app_size) : T(Text::AppNone);
    }
    s.rows.push_back(state);

    long long size = 0;
    std::vector<std::string> from;
    for (const auto &m : v.missing)
        if (m.size > 0) {
            size += m.size;
            if (std::find(from.begin(), from.end(), m.hint) == from.end()) from.push_back(m.hint);
        }
    std::string hosts;
    for (const auto &h : from) hosts += (hosts.empty() ? "" : ", ") + h;
    const AndroidView::Missing *own = lacks(v, "jdk") ? lacks(v, "jdk") : lacks(v, "cmake");

    if (v.vr_possible) {
        Row kind = line("kind", T(Text::AppFor), Kind::Choice, T(Text::AppForHelp));
        kind.value = T(v.vr ? Text::AppForVr : Text::AppForFlat);
        kind.enabled = !v.working();
        s.rows.push_back(kind);
    }

    Row app = line("app", T(v.app_size ? Text::AppAgain : Text::AppBuild), Kind::Action, T(v.vr ? Text::AppBuildVrHelp : Text::AppBuildHelp));
    if (v.working()) {
        app.label = T(v.stop ? Text::AppStopping : Text::AppStop);
        app.help = T(Text::AppStopHelp);
        app.enabled = !v.stop || v.building();
        if (!v.stop) app.confirm = T(Text::AskStop);
    } else {
        if (lacks(v, "code")) app.help = T(Text::ErrCode);
        else if (own) {
            app.label = T(Text::AppLook);
            app.help = fill(T(Text::AppInstallFirst), own->hint.empty() ? own->name : own->hint);
        } else if (!v.missing.empty()) {
            app.label = fill(T(Text::AppTools), megabytes(size));
            app.help = fill(T(Text::AppToolsHelp), hosts);
        }
        if (!std::string("app").compare(error_row(v))) app.help = error_text(v);
    }
    s.rows.push_back(app);

    Row with = line("with-disc", T(Text::Disc), Kind::Choice, T(v.vr ? Text::AppDiscVrHelp : v.with_disc ? Text::AppDiscInHelp : Text::AppDiscOutHelp));
    with.value = T(v.with_disc || v.vr ? Text::AppDiscIn : Text::AppDiscOut);
    with.enabled = !v.working() && !v.vr;
    s.rows.push_back(with);

    const int ready = ready_count(v);
    const auto *chosen = android_device(v);
    Row device = line("device", T(Text::Device), ready > (chosen ? 1 : 0) ? Kind::Choice : Kind::Action, T(Text::DeviceHelp));
    device.value = device_text(v);
    s.rows.push_back(device);

    const auto to_device = [&](const char *id, Task t, Text label, Text help) {
        Row r = line(id, T(label), Kind::Action, T(help));
        r.enabled = chosen && v.app_size && (!v.working() || v.task == t);
        if (std::string(id) == error_row(v)) {
            r.help = error_text(v);
            r.enabled = r.enabled || !v.working();       /* to be read, even with the cable out */
        }
        s.rows.push_back(r);
    };
    to_device("push", Task::Push, Text::AppPush, Text::AppPushHelp);
    to_device("install", Task::Install, Text::AppInstall, Text::AppInstallHelp);
    s.rows.push_back(line("note", T(Text::AppNote), Kind::Info));
}

void android_license(const AndroidView &v, Screen &s) {
    s.title = T(Text::License);
    const auto all = license_lines(v.license);
    for (int i = 0; i < ROWS; i++) {
        const size_t n = (size_t)(v.license_page * ROWS + i);
        s.rows.push_back(line(("text:" + std::to_string(i)).c_str(), n < all.size() ? all[n] : "", Kind::Text));
    }
    Row page = line("page", T(Text::LicensePage), Kind::Choice, T(Text::LicenseHelp));
    page.value = std::to_string(v.license_page + 1) + " / " + std::to_string(license_pages(v));
    s.rows.push_back(page);
    Row accept = line("accept", T(Text::LicenseAccept), Kind::Action, T(Text::LicenseAcceptHelp));
    accept.enabled = v.license_seen;
    s.rows.push_back(accept);
}

void android_change(AndroidView &v, const std::string &row, int dir) {
    if (row == "page") {
        const int last = license_pages(v) - 1;
        v.license_page = std::clamp(v.license_page + dir, 0, last);
        v.license_seen = v.license_seen || v.license_page == last;
    } else if (row == "with-disc") {
        if (!v.working() && !v.vr) v.with_disc = !v.with_disc;
    } else if (row == "kind") {
        if (v.working()) return;
        v.vr = !v.vr;
        v.checked = false;              /* the tool looks anew: other parts are missing, another app is there */
        v.missing.clear();
        v.app_size = 0;
        v.error.clear();
        v.detail.clear();
        v.finished = Task::None;
    } else if (row == "device") {
        std::vector<std::string> ready;
        for (const auto &d : v.devices)
            if (d.state == "device") ready.push_back(d.serial);
        if (ready.empty()) return;
        const auto *now = android_device(v);
        const int n = (int)ready.size();
        const int at = now ? (int)(std::find(ready.begin(), ready.end(), now->serial) - ready.begin()) : dir > 0 ? -1 : 0;
        v.device = ready[(at + dir + n) % n];
    }
}

bool android_accept(AndroidView &v, const std::string &row) {
    if (v.working()) {
        if (row == "app") v.stop = true;
        return false;
    }
    if (row == "accept") {
        if (!v.license_seen) return false;
        v.wanted = Task::Accept;
        return true;
    }
    const bool to_device = row == "push" || row == "install";
    if (row == "device") v.wanted = Task::Devices;
    else if (to_device && android_device(v) && v.app_size) {
        v.target = android_device(v)->serial;
        v.wanted = row == "push" ? Task::Push : Task::Install;
    }
    else if (row == "app") {
        if (!v.checked || lacks(v, "code") || lacks(v, "jdk") || lacks(v, "cmake")) v.wanted = Task::Check;
        else if (lacks(v, "license")) v.wanted = Task::License;
        else v.wanted = v.missing.empty() ? Task::Build : Task::Fetch;
    } else return false;
    v.error.clear();
    v.detail.clear();
    v.finished = Task::None;
    return false;
}

}
