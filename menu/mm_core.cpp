#include "mm_core.h"

#include <algorithm>
#include <cmath>

namespace mm {

Menu::Menu(Source &source, const std::string &first) : source_(source) {
    at_.screen = first;
    at_.cursor.index = 0;
    show();
}

int Menu::visible_rows() const { return now_.start ? 7 : 9; }

int Menu::tab_index() const {
    for (size_t i = 0; i < now_.tabs.size(); i++)
        if (now_.tabs[i].id == at_.tab) return (int)i + 1;
    return now_.tabs.empty() ? -1 : 1;
}

bool Menu::can_stand(int row) const {
    return row >= 0 && row < (int)now_.rows.size() && now_.rows[row].enabled && now_.rows[row].kind < Kind::Progress;
}

int Menu::near_row(int from, int dir) const {
    for (int i = from; i >= 0 && i < (int)now_.rows.size(); i += dir)
        if (can_stand(i)) return i;
    return -1;
}

void Menu::set_row(int row) {
    at_.cursor = {Zone::Rows, row};
    at_.row = row >= 0 ? now_.rows[row].id : "";
    const int n = visible_rows(), count = (int)now_.rows.size();
    if (row >= 0) at_.scroll = std::clamp(at_.scroll, row - n + 1, row);
    at_.scroll = std::clamp(at_.scroll, 0, std::max(0, count - n));
}

void Menu::keep_scroll() { at_.scroll = std::clamp(at_.scroll, 0, std::max(0, (int)now_.rows.size() - visible_rows())); }

/* Reads the screen and puts the cursor back on the row it stood on, by its name: the rows may have moved, and
 * their words may be in another language now. */
void Menu::show() {
    now_ = source_.screen(at_.screen, at_.tab);
    if (!now_.tabs.empty()) at_.tab = now_.tabs[tab_index() - 1].id;
    if (at_.cursor.zone == Zone::Tabs) {
        if (tab_count()) {
            at_.cursor.index = std::clamp(at_.cursor.index, 0, tab_count() - 1);
            keep_scroll();
            return;
        }
        at_.cursor.zone = Zone::Rows;
    }
    int row = -1;
    for (int i = 0; i < (int)now_.rows.size(); i++)
        if (now_.rows[i].id == at_.row && can_stand(i)) row = i;
    if (row >= 0 && row == at_.cursor.index) {      /* nothing moved: the wheel may have turned the list away from it */
        keep_scroll();
        return;
    }
    if (row < 0) {
        const int near = std::clamp(at_.cursor.index, 0, std::max(0, (int)now_.rows.size() - 1));
        row = near_row(near, 1);
        if (row < 0) row = near_row(near, -1);
    }
    if (row < 0 && tab_count()) at_.cursor = {Zone::Tabs, tab_index()};
    else set_row(row);
}

void Menu::refresh() { show(); }

void Menu::stand(const std::string &row) {
    if (at_.cursor.zone != Zone::Rows) return;
    for (int i = 0; i < (int)now_.rows.size(); i++)
        if (now_.rows[i].id == row && can_stand(i)) set_row(i);
}

void Menu::open(const std::string &screen, const std::string &tab) {
    stack_.push_back(at_);
    at_ = Place{};
    at_.screen = screen;
    at_.tab = tab;
    at_.cursor.index = 0;
    asked_.clear();
    now_ = source_.screen(screen, tab);
    if (!now_.tabs.empty()) at_.cursor = {Zone::Tabs, tab_index()};
    show();
}

void Menu::back() {
    asked_.clear();
    if (stack_.empty()) {
        source_.leave(*this);
        return;
    }
    at_ = stack_.back();
    stack_.pop_back();
    show();
}

bool Menu::may_close(const std::string &row) {
    if (stack_.empty() && asked_ == row) return true;
    const Screen first = source_.screen(stack_.empty() ? at_.screen : stack_.front().screen, "");
    for (int i = 0; i < (int)first.rows.size(); i++) {
        if (first.rows[i].id != row || first.rows[i].confirm.empty()) continue;
        reset();
        stand(row);
        asked_ = row;
        return false;
    }
    return true;
}

void Menu::reset() {
    asked_.clear();
    if (!stack_.empty()) at_ = stack_.front();
    stack_.clear();
    show();
}

/* Standing on a tab shows its page. The way back at 0 leaves the page that was open. */
void Menu::set_tab(int index) {
    at_.cursor = {Zone::Tabs, index};
    if (index > 0 && now_.tabs[index - 1].id != at_.tab) {
        at_.tab = now_.tabs[index - 1].id;
        at_.row.clear();
        at_.scroll = 0;
        show();
    }
}

void Menu::step(int dir) {
    if (at_.cursor.zone == Zone::Tabs) {
        const int n = tab_count();
        set_tab((at_.cursor.index + dir + n) % n);
        return;
    }
    if (at_.cursor.index < 0) return;
    int row = near_row(at_.cursor.index + dir, dir);
    if (row < 0) row = near_row(dir > 0 ? 0 : (int)now_.rows.size() - 1, dir);
    if (row >= 0) set_row(row);
}

void Menu::turn(int dir) {
    if (!can_stand(at_.cursor.index)) return;
    const Row &r = now_.rows[at_.cursor.index];
    if (r.kind != Kind::Switch && r.kind != Kind::Choice) return;
    const std::string id = r.id;
    source_.change(*this, now_.id, id, dir);
    show();
}

void Menu::act() {
    if (at_.cursor.zone == Zone::Tabs) {
        if (at_.cursor.index == 0) {
            back();
            return;
        }
        set_tab(at_.cursor.index);              /* the mouse may have marked it without opening it */
        if (const int row = near_row(0, 1); row >= 0) set_row(row);
        return;
    }
    if (!can_stand(at_.cursor.index)) return;
    const Row r = now_.rows[at_.cursor.index];
    if (r.kind == Kind::Switch || r.kind == Kind::Choice) {
        turn(1);
        return;
    }
    if (r.confirm.empty() && asked_ == r.id) {      /* the question is no longer one: its yes means nothing else */
        asked_.clear();
        return;
    }
    if (!r.confirm.empty() && asked_ != r.id) {
        asked_ = r.id;
        return;
    }
    asked_.clear();
    source_.accept(*this, now_.id, r.id);
    show();
}

void Menu::key(Key k, Device d) {
    device_ = d;
    if (k != Key::Accept && asking()) {
        asked_.clear();
        if (k == Key::Back) return;
    }
    switch (k) {
    case Key::Up: step(-1); break;
    case Key::Down: step(1); break;
    case Key::Left:
        if (at_.cursor.zone == Zone::Rows) turn(-1);
        break;
    case Key::Right:
        if (at_.cursor.zone == Zone::Rows) turn(1);
        else if (at_.cursor.index > 0) act();
        break;
    case Key::Accept: act(); break;
    case Key::Back:
        if (at_.cursor.zone == Zone::Rows && tab_count()) at_.cursor = {Zone::Tabs, tab_index()};
        else back();
        break;
    case Key::TabPrev:
    case Key::TabNext:
        if (const int n = (int)now_.tabs.size()) set_tab((tab_index() - 1 + (k == Key::TabNext ? 1 : n - 1)) % n + 1);
        break;
    }
}

std::vector<Hit> Menu::hits() const {
    std::vector<Hit> out;
    for (int i = 0; i < tab_count(); i++) out.push_back({Zone::Tabs, i, {72, 150.f + 54 * i, 270, 46}});
    const int last = std::min((int)now_.rows.size(), at_.scroll + visible_rows());
    for (int i = at_.scroll; i < last; i++) {
        const float n = (float)(i - at_.scroll);
        out.push_back({Zone::Rows, i, now_.start ? Rect{72, 222 + 62 * n, 360, 54} : Rect{426, 122 + 51 * n, 748, 50}});
    }
    return out;
}

/* A mouse that lies still does not take the cursor back from the keys. */
void Menu::mouse_move(float x, float y) {
    if (std::fabs(x - mx_) < 1 && std::fabs(y - my_) < 1) return;
    const bool first = mx_ < 0;
    mx_ = x;
    my_ = y;
    if (first) return;
    device_ = Device::Mouse;
    for (const Hit &h : hits()) {
        if (!h.r.has(x, y)) continue;
        if (at_.cursor.zone == h.zone && at_.cursor.index == h.index) return;
        if (h.zone == Zone::Rows && !can_stand(h.index)) return;
        asked_.clear();
        /* a tab is only marked, its page opens with a click: the way to the rows may lead over the others */
        if (h.zone == Zone::Tabs) at_.cursor = {Zone::Tabs, h.index};
        else set_row(h.index);
        return;
    }
}

const Button *Menu::button_at(float x, float y) const {
    for (const Button &b : buttons_) if (b.r.has(x, y)) return &b;
    return nullptr;
}

const Row *Menu::main_row() const {
    for (const Row &r : now_.rows) if (!now_.main.empty() && r.id == now_.main && r.enabled) return &r;
    return nullptr;
}

void Menu::click(float x, float y) {
    device_ = Device::Mouse;
    mx_ = x;
    my_ = y;
    if (const Button *b = button_at(x, y)) {
        const bool leave = b->back;
        buttons_.clear();                  /* they belong to this page */
        asked_.clear();
        if (leave) back();
        else if (const Row *r = main_row()) {
            at_.cursor.zone = Zone::Rows;
            stand(std::string(r->id));
            act();
        }
        return;
    }
    for (const Hit &h : hits()) {
        if (!h.r.has(x, y)) continue;
        if (h.zone == Zone::Tabs) {
            asked_.clear();
            set_tab(h.index);
            if (h.index == 0) back();
            return;
        }
        if (!can_stand(h.index)) return;
        if (at_.cursor.zone != Zone::Rows || at_.cursor.index != h.index) asked_.clear();
        set_row(h.index);
        if (now_.rows[h.index].kind == Kind::Choice) turn(x < h.r.x + h.r.w - 165 ? -1 : 1);
        else act();
        return;
    }
    asked_.clear();
}

void Menu::wheel(int dir) {
    device_ = Device::Mouse;
    at_.scroll = std::clamp(at_.scroll - dir, 0, std::max(0, (int)now_.rows.size() - visible_rows()));
}

std::string Menu::help() const {
    if (at_.cursor.zone != Zone::Rows || !can_stand(at_.cursor.index)) return "";
    const Row &r = now_.rows[at_.cursor.index];
    return asked_ == r.id ? r.confirm : r.help;
}

}
