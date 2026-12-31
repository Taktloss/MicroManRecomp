#include "mm_draw.h"

#include <algorithm>
#include <cmath>

#define IMGUI_DEFINE_MATH_OPERATORS
#include "imgui.h"
#include "imgui_internal.h"
#include "mm_text.h"

namespace mm {
namespace {

const unsigned char kBoldItalic[] = {
#include "fonts/bold_italic.inc"
};
const unsigned char kText[] = {
#include "fonts/text.inc"
};

constexpr ImU32 rgb(unsigned c, int a = 255) { return IM_COL32(c >> 16 & 255, c >> 8 & 255, c & 255, a); }
constexpr ImU32 WHITE = rgb(0xffffff), PALE = rgb(0xeaf8ff), SKY = rgb(0xd5efff), DIM = rgb(0x8fb4e0), INK = rgb(0x0a1c5c),
                LIME = rgb(0xc3ee2f), ARROW = rgb(0x8fd3ff), TROUGH = rgb(0x24418f);

std::vector<std::string> cut;

ImU32 mix(unsigned a, unsigned b, float t, int alpha) {
    const auto part = [&](int s) { return (int)std::lround((a >> s & 255) + ((int)(b >> s & 255) - (int)(a >> s & 255)) * t); };
    return IM_COL32(part(16), part(8), part(0), alpha);
}

struct Painter {
    ImDrawList *d;
    Fonts f;
    float s, ox, oy;

    ImVec2 p(float x, float y) const { return {ox + x * s, oy + y * s}; }
    float width(ImFont *font, const std::string &t) const { return font->CalcTextSizeA(font->FontSize, FLT_MAX, 0, t.c_str()).x / s; }

    /* cut with three dots when it is wider than max */
    std::string fit(ImFont *font, const std::string &t, float max) const {
        if (width(font, t) <= max) return t;
        cut.push_back(t);
        size_t n = t.size();
        while (n > 0) {
            do n--; while (n > 0 && (t[n] & 0xC0) == 0x80);
            const std::string shorter = t.substr(0, n) + "\xE2\x80\xA6";
            if (width(font, shorter) <= max) return shorter;
        }
        return "";
    }
    /* y is the middle of the line */
    void text(ImFont *font, float x, float y, ImU32 c, const std::string &t, float max, float align = 0) const {
        const std::string u = fit(font, t, max);
        const ImVec2 at = p(x - width(font, u) * align, y);
        d->AddText(font, font->FontSize, {std::round(at.x), std::round(at.y - font->FontSize * .5f)}, c, u.c_str());
    }
    void wrapped(ImFont *font, float x, float y, ImU32 c, const std::string &t, float max, int lines, float pitch = 0) const {
        if (!pitch) pitch = font->FontSize * 1.28f / s;
        const char *at = t.c_str(), *end = at + t.size();
        for (int i = 0; i < lines && at < end; i++) {
            const char *next = i == lines - 1 ? end : font->CalcWordWrapPositionA(1, at, end, max * s);
            text(font, x, y + i * pitch, c, std::string(at, next), max + 1);
            for (at = next; at < end && *at == ' ';) at++;
        }
    }
    void outlined(ImFont *font, float x, float y, const std::string &t, float r, float stretch = 1) const {
        const ImVec2 at = p(x, y);
        const int first = d->VtxBuffer.Size;
        const int n = std::max(16, (int)(r * s * 4));
        for (float ring : {r * s, r * s * .5f})
            for (int i = 0; i < n; i++) {
                const float a = i * 2 * IM_PI / n;
                d->AddText(font, font->FontSize, {at.x + std::cos(a) * ring, at.y + std::sin(a) * ring}, INK, t.c_str());
            }
        d->AddText(font, font->FontSize, at, WHITE, t.c_str());
        for (int i = first; i < d->VtxBuffer.Size; i++) d->VtxBuffer[i].pos.x = at.x + (d->VtxBuffer[i].pos.x - at.x) * stretch;
    }

    /* ImGui's own rounded boxes have twelve corners a quarter, which shows on the capsule */
    void outline(float x, float y, float w, float h, float r) const {
        r = std::min(r, std::min(w, h) / 2);
        const int n = std::clamp((int)(r * s / 3), 8, 64);
        const ImVec2 mid[] = {{x + r, y + r}, {x + w - r, y + r}, {x + w - r, y + h - r}, {x + r, y + h - r}};
        const auto put = [&](ImVec2 v) {          /* two points in one place would leave a spike in the line */
            const auto far = [&](ImVec2 o) { return std::fabs(o.x - v.x) + std::fabs(o.y - v.y) > .05f; };
            if (d->_Path.empty() || (far(d->_Path.back()) && far(d->_Path.front()))) d->PathLineTo(v);
        };
        for (int k = 0; k < 4; k++)
            for (int i = 0; i <= n; i++) {
                const float a = IM_PI * (1 + .5f * k + .5f * i / n);
                put(p(mid[k].x + r * std::cos(a), mid[k].y + r * std::sin(a)));
            }
    }
    void box(float x, float y, float w, float h, float r, ImU32 c) const {
        outline(x, y, w, h, r);
        d->PathFillConvex(c);
    }
    void frame(float x, float y, float w, float h, float r, ImU32 c, float t) const {
        const float o = t / 2;
        outline(x + o, y + o, w - t, h - t, r - o);
        d->PathStroke(c, ImDrawFlags_Closed, t * s);
    }
    /* a rounded box, shaded between two colours in the part [from, to] of its height or width: strips of two pixels */
    void shade(float x, float y, float w, float h, float r, bool down, float from, float to, ImU32 a, ImU32 b) const {
        const float len = down ? h : w, across = down ? w : h;
        const int n = std::max(1, (int)(len * (to - from) * s / 2));
        const ImVec4 ca = ImGui::ColorConvertU32ToFloat4(a), cb = ImGui::ColorConvertU32ToFloat4(b);
        const ImVec2 white = ImGui::GetFontTexUvWhitePixel();
        d->PrimReserve(n * 6, (n + 1) * 2);
        const unsigned base = d->_VtxCurrentIdx;
        for (int i = 0; i <= n; i++) {
            const float t = (float)i / n, at = len * (from + (to - from) * t), e = std::max(0.f, r - std::min(at, len - at));
            const float in = r - std::sqrt(std::max(0.f, r * r - e * e));
            const auto part = [&](float u, float v) { return u + (v - u) * t; };
            const ImU32 c = ImGui::ColorConvertFloat4ToU32({part(ca.x, cb.x), part(ca.y, cb.y), part(ca.z, cb.z), part(ca.w, cb.w)});
            d->PrimWriteVtx(down ? p(x + in, y + at) : p(x + at, y + in), white, c);
            d->PrimWriteVtx(down ? p(x + across - in, y + at) : p(x + at, y + across - in), white, c);
        }
        for (int i = 0; i < n; i++)
            for (int k : {0, 1, 3, 0, 3, 2}) d->PrimWriteIdx((ImDrawIdx)(base + 2 * i + k));
    }
    void arrow(float x, float y, float size, int dir, ImU32 c) const {
        d->AddTriangleFilled(p(x - dir * size * .5f, y - size * .55f), p(x + dir * size * .5f, y), p(x - dir * size * .5f, y + size * .55f), c);
    }
};

void microbe(const Painter &q, int kind, float x, float y, float size, float turn, ImU32 c) {
    const float k = size / 60, co = std::cos(turn), si = std::sin(turn), t = 4 * k * q.s;
    const auto at = [&](float u, float v) { u = (u - 30) * k; v = (v - 30) * k; return q.p(x + u * co - v * si, y + u * si + v * co); };
    if (kind == 0) {
        q.d->AddCircle(at(30, 30), 13 * k * q.s, c, 0, t);
        for (int i = 0; i < 8; i++) {
            const float a = i * IM_PI / 4;
            q.d->AddLine(at(30 + 19 * std::cos(a), 30 + 19 * std::sin(a)), at(30 + 27 * std::cos(a), 30 + 27 * std::sin(a)), c, t);
        }
    } else if (kind == 1) {
        q.d->AddEllipse(at(30, 30), {22 * k * q.s, 9 * k * q.s}, c, turn, 0, t);
        const float legs[][4] = {{14, 38, 10, 46}, {26, 40, 24, 49}, {38, 40, 40, 49}, {48, 36, 53, 43}};
        for (const auto &l : legs) q.d->AddLine(at(l[0], l[1]), at(l[2], l[3]), c, t);
    } else {
        ImVec2 line[25];
        for (int i = 0; i < 25; i++) line[i] = at(6 + 2 * i, 30 + 8 * std::sin(i * IM_PI / 6));
        q.d->AddPolyline(line, 25, c, 0, t);
    }
}

/* The light of the microscope: bright beside the middle, dark blue at the edges. */
void background(const Painter &q, const View &v) {
    const int nx = 72, ny = 40, alpha = (int)(v.backdrop * 255);
    ImDrawList *d = q.d;
    d->PrimReserve(nx * ny * 6, (nx + 1) * (ny + 1));
    const unsigned base = d->_VtxCurrentIdx;
    for (int j = 0; j <= ny; j++)
        for (int i = 0; i <= nx; i++) {
            const float x = v.w * i / nx, y = v.h * j / ny;
            const float e = std::hypot((x - (q.ox + .64f * 1280 * q.s)) / (.62f * 1280 * q.s), (y - (q.oy + .46f * 720 * q.s)) / (.88f * 720 * q.s));
            const ImU32 c = e < .45f ? mix(0x1b9df5, 0x0b7be0, e / .45f, alpha) : e < .74f ? mix(0x0b7be0, 0x0a4fbe, (e - .45f) / .29f, alpha)
                          : mix(0x0a4fbe, 0x0a2378, std::min(1.f, (e - .74f) / .26f), alpha);
            d->PrimWriteVtx({x, y}, ImGui::GetFontTexUvWhitePixel(), c);
        }
    for (int j = 0; j < ny; j++)
        for (int i = 0; i < nx; i++) {
            const unsigned a = base + j * (nx + 1) + i;
            for (unsigned k : {a, a + 1, a + nx + 2, a, a + nx + 2, a + nx + 1}) d->PrimWriteIdx((ImDrawIdx)k);
        }
    const struct { int kind; float x, y, size, turn; } all[] = {
        {0, 586, 98, 52, .2f}, {2, 545, 454, 44, 0}, {1, 488, 278, 34, .9f}, {0, 626, 324, 34, 0}, {1, 635, 574, 52, .5f},
        {1, 1202, 160, 50, .9f}, {2, 1176, 350, 40, .3f}, {0, 1212, 548, 48, .1f}, {1, 590, 180, 36, -.4f}, {0, 24, 420, 40, .3f}};
    int n = 0;
    for (const auto &m : all) {
        const float t = (float)v.time * .35f + n++ * 1.7f;
        microbe(q, m.kind, m.x + 7 * std::sin(t), m.y + 6 * std::cos(t * .8f), m.size, m.turn + .18f * std::sin(t * .6f), rgb(0xc9efff, (int)(74 * v.backdrop)));
    }
}

void logo(const Painter &q, bool large) {
    ImFont *f = large ? q.f.logo : q.f.logo_small;
    const float x = 78, y = large ? 42.f : 36.f, line = large ? 62.f : 34.f, r = large ? 5.f : 3.5f;
    q.outlined(f, x, y - f->FontSize / q.s * .12f, "MICRO", r, 1.12f);
    q.outlined(f, x, y - f->FontSize / q.s * .12f + line, "MANIACS", r, 1.12f);
}

/* the drop of green under the cursor */
void drop(const Painter &q, const Rect &r) {
    const float R = r.h / 2;
    q.box(r.x - 4, r.y - 4, r.w + 8, r.h + 8, R + 4, rgb(0x061e64, 140));
    q.box(r.x, r.y, r.w, r.h, R, rgb(0xf4ffd0));
    const float x = r.x + 3, y = r.y + 3, w = r.w - 6, h = r.h - 6;
    q.shade(x, y, w, h, R - 3, true, 0, .5f, rgb(0xe9ff7a), rgb(0xc3ee2f));
    q.shade(x, y, w, h, R - 3, true, .5f, 1, rgb(0xa2d414), rgb(0xb9e62a));
    q.shade(x + 5, y + 2, w - 10, h * .4f, h * .2f, true, 0, 1, rgb(0xffffff, 170), rgb(0xffffff, 0));
    const float bx = r.x + r.w - 34, by = r.y + R;
    q.d->AddCircleFilled(q.p(bx, by), 6 * q.s, rgb(0xf6ffd8));
    q.d->AddCircleFilled(q.p(bx - 18, by + 6), 3 * q.s, rgb(0xf6ffd8));
    q.d->AddCircleFilled(q.p(bx - 9, by - 9), 2 * q.s, rgb(0xf6ffd8));
}

void capsule(const Painter &q, const View &v) {
    const float x = 700, y = 46, w = 452, h = 590, R = 226, level = y + h - 116;
    for (int i = 1; i <= 6; i++) q.box(x - i * 3, y - i * 3 + 12, w + i * 6, h + i * 6, R + i * 3, rgb(0x061e64, 16));
    q.shade(x, y, w, h, R, false, 0, .14f, rgb(0xdcecff, 107), rgb(0x9cc4f4, 34));
    q.shade(x, y, w, h, R, false, .14f, .5f, rgb(0x9cc4f4, 34), rgb(0x062882, 87));
    q.shade(x, y, w, h, R, false, .5f, .86f, rgb(0x062882, 87), rgb(0x9cc4f4, 30));
    q.shade(x, y, w, h, R, false, .86f, 1, rgb(0x9cc4f4, 30), rgb(0xdcecff, 90));
    if (v.figure && v.figure->texture && v.figure->w > 0) {
        /* the pictures of the disc are wider than the capsule: the figure leans out of it, but not below the surface */
        const float fw = 520, fh = fw * v.figure->h / v.figure->w, top = level + 34 - fh;
        const float deep = level + 34 - (y + h - R), inside = std::sqrt(std::max(0.f, (R - 4) * (R - 4) - deep * deep));
        const auto part = [&](float x0, float y0, float x1, float y1) {
            q.d->PushClipRect(q.p(x0, y0), q.p(x1, y1), true);
            q.d->AddImage((ImTextureID)v.figure->texture, q.p(926 - fw / 2, top), q.p(926 + fw / 2, top + fh));
            q.d->PopClipRect();
        };
        part(926 - fw / 2, top, 926 + fw / 2, level + 1);
        part(926 - inside, level + 1, 926 + inside, top + fh);
    }
    const float from = (level - y - 4) / (h - 8);
    q.shade(x + 4, y + 4, w - 8, h - 8, R - 4, true, from, 1, rgb(0xc9f04f, 236), rgb(0x86c30c, 250));
    const float half = std::sqrt(std::max(0.f, (R - 4) * (R - 4) - (level - (y + h - R)) * (level - (y + h - R))));
    q.d->AddLine(q.p(926 - half, level + 1), q.p(926 + half, level + 1), rgb(0xf4ffd0), 4 * q.s);
    const struct { float x, y, r; } bubbles[] = {{812, 560, 7}, {836, 590, 4}, {1030, 572, 6}, {1008, 604, 9}, {1052, 548, 3.5f}, {866, 548, 3}};
    for (int i = 0; i < 6; i++)
        q.d->AddCircle(q.p(bubbles[i].x, bubbles[i].y + 3 * std::sin((float)v.time * 1.3f + i)), bubbles[i].r * q.s, rgb(0xf6ffd8, 170), 0, 2 * q.s);
    q.box(x + 52, y + 62, 24, 300, 12, rgb(0xffffff, 70));
    q.frame(x, y, w, h, R, rgb(0xbfe6ff), 4);
    if (v.figure && !v.figure->name.empty())
        q.outlined(q.f.name, 926 - q.width(q.f.name, v.figure->name) / 2, level + 46 - q.f.name->FontSize / q.s / 2, v.figure->name, 3.5f);
}

/* ---- the line at the bottom */

enum class Sign { Accept, Back, Change, Pages };

float key_sign(const Painter &q, const View &v, Device dev, Sign sign, float right, float y, bool measure) {
    const bool pad = dev == Device::Gamepad;
    std::string t;
    float w = 28;
    if (sign == Sign::Change) w = 46;
    else if (sign == Sign::Pages) t = pad ? (v.pad == Pad::PlayStation ? "L1 R1" : v.pad == Pad::Nintendo ? "L R" : "LB RB") : "Q E";
    else if (!pad) t = sign == Sign::Accept ? "Enter" : "Esc";
    else if (v.pad == Pad::Xbox) t = sign == Sign::Accept ? "A" : "B";
    else if (v.pad == Pad::Nintendo) t = sign == Sign::Accept ? "B" : "A";
    if (!t.empty()) w = std::max(w, q.width(q.f.small, t) + 18);
    if (measure) return w;
    const ImU32 ink = rgb(0x0a2378);
    q.box(right - w, y - 13, w, 26, 13, PALE);
    const float cx = right - w / 2;
    if (sign == Sign::Change) {
        q.arrow(cx - 9, y, 11, -1, ink);
        q.arrow(cx + 9, y, 11, 1, ink);
    } else if (t.empty() && sign == Sign::Accept) {   /* cross */
        q.d->AddLine(q.p(cx - 5.5f, y - 5.5f), q.p(cx + 5.5f, y + 5.5f), ink, 2.8f * q.s);
        q.d->AddLine(q.p(cx + 5.5f, y - 5.5f), q.p(cx - 5.5f, y + 5.5f), ink, 2.8f * q.s);
    } else if (t.empty()) {
        q.d->AddCircle(q.p(cx, y), 6.5f * q.s, ink, 0, 2.6f * q.s);
    } else {
        q.text(q.f.small, cx, y - .5f, ink, t, w, .5f);
    }
    return w;
}

void foot(const Painter &q, const Menu &m, const View &v) {
    q.d->AddRectFilled({0, q.oy + 674 * q.s}, {v.w, v.h}, rgb(0x071a64, 150));
    const Screen &s = m.screen();
    const float y = 697;
    std::vector<std::pair<Sign, Text>> hints;   /* from the right */
    if (v.busy) {
        if (v.can_cancel) hints.push_back({Sign::Back, Text::Cancel});
    } else {
        const Cursor c = m.cursor();
        const Row *row = c.zone == Zone::Rows && c.index >= 0 && c.index < (int)s.rows.size() ? &s.rows[c.index] : nullptr;
        if (s.start ? v.in_game : m.depth() > 1) hints.push_back({Sign::Back, s.start ? Text::HintResume : Text::HintBack});
        if (row && (row->kind == Kind::Choice || row->kind == Kind::Switch)) hints.push_back({Sign::Change, Text::HintChange});
        else hints.push_back({Sign::Accept, Text::HintSelect});
        if (s.tabs.size() > 1) hints.push_back({Sign::Pages, Text::HintPages});
    }
    float x = 1208;
    std::vector<Button> buttons;
    const auto button = [&](bool back, const std::string &t) {
        const float w = q.width(q.f.small, t) + 32;
        const Rect r{x - w, 680, w, 34};
        q.box(r.x, r.y, r.w, r.h, 17, m.over(r) ? LIME : PALE);
        q.text(q.f.small, x - w / 2, y - .5f, rgb(0x0a2378), t, w, .5f);
        buttons.push_back({back, r});
        x -= w + 12;
    };
    if (m.device() == Device::Mouse) {   /* no keys but buttons, and only such as mean the same wherever the mouse came from */
        if (const Row *r = v.busy ? nullptr : m.main_row()) button(false, r->label);
        for (const auto &h : hints)
            if (h.first == Sign::Back) button(true, T(h.second == Text::HintBack ? Text::Back : h.second == Text::HintResume ? Text::Resume : h.second));
        hints.clear();
    }
    for (const auto &h : hints) {
        const float end = x;
        const std::string t = T(h.second);
        x -= q.width(q.f.small, t);
        q.text(q.f.small, x, y, SKY, t, 300);
        x -= 7;
        x -= key_sign(q, v, m.device(), h.first, x, y, false);
        if (h.first == Sign::Back) buttons.push_back({true, {x, 680, end - x, 34}});
        x -= 22;
    }
    m.place_buttons(buttons);
    const int here = m.cursor().zone == Zone::Rows ? m.cursor().index : -1;
    const bool later = here >= 0 && here < (int)s.rows.size() && s.rows[here].restart && s.status.empty();
    if (!v.busy) q.text(q.f.small, 72, y, SKY, later ? T(Text::NextStart) : s.status, x - 72);
}

/* ---- pages */

void row_value(const Painter &q, const Row &r, const Rect &b, bool here) {
    const float y = b.y + b.h / 2, right = b.x + b.w - 18;
    const ImU32 c = r.enabled ? WHITE : DIM;
    switch (r.kind) {
    case Kind::Switch: {
        const float x = right - 58, on = r.on ? 1.f : 0.f;
        q.box(x, y - 14, 58, 28, 14, r.on ? (r.enabled ? LIME : rgb(0x7d9a4a)) : TROUGH);
        q.d->AddCircleFilled(q.p(x + 14 + 30 * on, y), 10 * q.s, r.on ? INK : rgb(0xa9c6ee));
        break;
    }
    case Kind::Choice:
        q.arrow(right - 280, y, 17, -1, r.enabled ? ARROW : TROUGH);
        q.arrow(right - 8, y, 17, 1, r.enabled ? ARROW : TROUGH);
        q.text(q.f.row, right - 144, y, c, r.value, 244, .5f);
        break;
    case Kind::Progress:
        q.box(right - 274, y - 7, 210, 14, 7, TROUGH);
        if (r.progress > 0) q.box(right - 274, y - 7, std::max(14.f, 210 * std::min(1.f, r.progress)), 14, 7, LIME);
        q.text(q.f.row, right, y, c, r.value, 58, 1);
        break;
    default:
        if (!r.value.empty()) q.text(q.f.row, right, y, here ? WHITE : SKY, r.value, 400, 1);
    }
}

void page(const Painter &q, const Menu &m) {
    const Screen &s = m.screen();
    q.box(392, 44, 816, 560, 26, rgb(0x071c6c, 189));
    q.text(q.f.title, 426, 84, WHITE, s.title, 740);
    if (const int at = m.cursor().index; m.cursor().zone == Zone::Rows && at >= 0 && at < (int)s.rows.size() && s.rows[at].load >= 0) {
        const int load = s.rows[at].load;           /* three bars, and the word for them */
        const std::string word = T((Text)((int)Text::Load0 + load)), what = T(Text::Load);
        float x = 1174 - q.width(q.f.small, word);
        q.text(q.f.small, x, 84, WHITE, word, 200);
        for (int i = 2; i >= 0; i--) {
            x -= i == 2 ? 20 : 12;
            const float h = 8 + 5.f * i;
            q.box(x, 93 - h, 8, h, 2, i < load ? (load == 3 ? rgb(0xffb238) : LIME) : TROUGH);
        }
        q.text(q.f.small, x - 12, 84, SKY, what, 300, 1);
    }
    for (const Hit &h : m.hits()) {
        if (h.zone != Zone::Rows) continue;
        const Row &r = s.rows[h.index];
        const bool here = m.cursor().zone == Zone::Rows && m.cursor().index == h.index;
        const Rect b = h.r;
        if (here) {
            q.box(b.x, b.y, b.w, b.h, b.h / 2, rgb(0x78cdff, 61));
            q.frame(b.x, b.y, b.w, b.h, b.h / 2, LIME, 3);
        }
        if (r.kind == Kind::Text) {
            q.wrapped(q.f.small, b.x, b.y + 12, PALE, r.label, b.w, 2, 25.5f);
            continue;
        }
        const float room = r.kind == Kind::Choice || r.kind == Kind::Progress ? 405 : r.kind == Kind::Switch ? 630 : r.value.empty() ? 708 : 300;
        q.text(q.f.row, b.x + 18, b.y + b.h / 2, r.enabled && r.kind != Kind::Info ? PALE : DIM, r.label, room);
        row_value(q, r, b, here);
    }
    if (s.rows.empty()) q.wrapped(q.f.row, 444, 150, SKY, s.empty, 712, 3);
    const int all = (int)s.rows.size(), seen = m.visible_rows();
    if (all > seen) {
        const float top = 126, len = 51.f * seen - 8, part = len * seen / all;
        q.box(1187, top, 6, len, 3, TROUGH);
        q.box(1187, top + (len - part) * m.first_row() / (all - seen), 6, part, 3, ARROW);
    }
    q.wrapped(q.f.small, 426, 627, m.asking() ? rgb(0xf4ffd0) : rgb(0xe4f5ff), m.help(), 748, 2);
}

void entries(const Painter &q, const Menu &m) {
    const Screen &s = m.screen();
    for (const Hit &h : m.hits()) {
        const bool tab = h.zone == Zone::Tabs;
        if (!tab && !s.start) continue;
        ImFont *f = tab ? q.f.tab : q.f.entry;
        const bool at = m.cursor().zone == h.zone && m.cursor().index == h.index;
        const bool open = tab && h.index == m.open_tab();
        if (at) drop(q, h.r);
        else if (open) q.frame(h.r.x, h.r.y, h.r.w, h.r.h, h.r.h / 2, LIME, 3);
        const std::string label = tab ? h.index == 0 ? T(Text::Back) : s.tabs[h.index - 1].label : s.rows[h.index].label;
        const bool can = tab || s.rows[h.index].enabled;
        q.text(f, h.r.x + 28, h.r.y + h.r.h / 2 - 1, at ? INK : can ? SKY : DIM, label, h.r.w - (at || !tab ? 88 : 44));
    }
}

/* In the free place below the tabs. What the player has chosen is bright and framed. */
void preview(const Painter &q, const Screen &s, const View &v) {
    if (!s.hd.shown || !v.preview || !v.preview->texture) return;
    const float x = 72, y = 494, w = 135, h = 150;
    const std::string names[2] = {T(Text::Original), "HD"};
    for (int i = 0; i < 2; i++) {
        const float at = x + i * w;
        const bool chosen = s.hd.on == (i == 1);
        q.d->AddImage((ImTextureID)v.preview->texture, q.p(at, y), q.p(at + w, y + h), {i * .5f, 0}, {.5f + i * .5f, 1}, chosen ? WHITE : rgb(0xd4d9e6));
        q.box(at + 8, y + h - 32, w - 16, 25, 12, chosen ? LIME : rgb(0x071c6c, 200));
        q.text(q.f.small, at + w / 2, y + h - 20, chosen ? INK : PALE, names[i], w - 28, .5f);
    }
    q.frame(x + (s.hd.on ? w : 0), y, w, h, 3, LIME, 3);
}

void busy(const Painter &q, const View &v) {
    q.box(392, 262, 496, 196, 26, rgb(0x071c6c, 230));
    q.text(q.f.title, 640, 312, WHITE, T(Text::Preparing), 440, .5f);
    q.box(432, 356, 416, 18, 9, TROUGH);
    if (v.progress >= 0) {
        q.box(432, 356, std::max(18.f, 416 * std::min(1.f, v.progress)), 18, 9, LIME);
    } else {                                                 /* no number known: a drop that swims to and fro */
        const float t = .5f + .5f * std::sin((float)v.time * 2);
        q.box(432 + t * 316, 356, 100, 18, 9, LIME);
    }
    if (!v.busy_text.empty()) q.text(q.f.small, 640, 412, SKY, v.busy_text, 440, .5f);
}

}

float scale_of(float w, float h) { return std::max(.1f, std::min(w / 1280, h / 720)); }

void to_menu(float w, float h, float px, float py, float *x, float *y) {
    const float s = scale_of(w, h);
    *x = (px - (w - 1280 * s) / 2) / s;
    *y = (py - (h - 720 * s) / 2) / s;
}

Fonts add_fonts(ImFontAtlas *atlas, float scale) {
    static const ImWchar letters[] = {0x20, 0x17F, 0x2013, 0x2026, 0x202F, 0x202F, 0x20AC, 0x20AC, 0};
    static const ImWchar capitals[] = {'A', 'Z', 0}, plain[] = {' ', 'z', 0};
    const auto add = [&](const unsigned char *data, int size, float px, const ImWchar *range) {
        ImFontConfig c;
        c.FontDataOwnedByAtlas = false;
        c.OversampleH = 2;
        c.PixelSnapH = false;
        return atlas->AddFontFromMemoryTTF((void *)data, size, std::max(8.f, std::round(px * 1.362f * scale)), &c, range);
    };
    /* 1.362: ImGui counts from the top of the highest letter to the lowest, a style sheet the square behind it */
    const int b = (int)sizeof kBoldItalic, t = (int)sizeof kText;
    Fonts f{};
    f.logo = add(kBoldItalic, b, 74, capitals);
    f.logo_small = add(kBoldItalic, b, 40, capitals);
    f.name = add(kBoldItalic, b, 34, plain);
    f.title = add(kBoldItalic, b, 28, letters);
    f.entry = add(kBoldItalic, b, 25, letters);
    f.tab = add(kBoldItalic, b, 21, letters);
    f.row = add(kText, t, 20, letters);
    f.small = add(kText, t, 18, letters);
    return f;
}

void draw(ImDrawList *d, const Fonts &fonts, const Menu &m, const View &v) {
    const float s = scale_of(v.w, v.h);
    const Painter q{d, fonts, s, (v.w - 1280 * s) / 2, (v.h - 720 * s) / 2};
    background(q, v);
    const Screen &page_now = m.screen();
    logo(q, page_now.start);
    entries(q, m);
    if (page_now.start) {
        if (!v.in_game) capsule(q, v);
        const std::string help = m.help();
        if (!help.empty()) q.wrapped(q.f.small, 100, 612, m.asking() ? rgb(0xf4ffd0) : PALE, help, 560, 2);
    } else {
        page(q, m);
        preview(q, page_now, v);
    }
    if (v.busy) {
        d->AddRectFilled({0, 0}, {v.w, v.h}, rgb(0x061048, 150));
        busy(q, v);
    }
    foot(q, m, v);
}

std::vector<std::string> take_cut() {
    std::vector<std::string> out;
    out.swap(cut);
    return out;
}

}
