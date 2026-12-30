/* Every page in every language and at three sizes, drawn without a window or a graphics card. Fails when one of the
 * menu's own texts does not fit. bilder <folder> writes the pictures (PPM), without a folder it only checks. */
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <string>

#include "imgui.h"
#include "../mm_draw.h"
#include "../mm_preview.h"
#include "fake_host.h"

using namespace mm;

struct Paper {
    int w, h;
    std::vector<float> px;
    Paper(int w_, int h_) : w(w_), h(h_), px((size_t)w_ * h_ * 3, 0.f) {}
};

/* triangles with colours, texture and clipping, as a graphics card would */
static mm::Picture hd_picture;       /* the only texture beside the letters: number 7 */
static void raster(Paper &out, const ImDrawList &d, const unsigned char *tex, int tw, int th) {
    for (const ImDrawCmd &c : d.CmdBuffer) {
        const bool photo = (unsigned long long)c.GetTexID() == 7;
        const ImDrawIdx *ix = d.IdxBuffer.Data + c.IdxOffset;
        for (unsigned i = 0; i + 2 < c.ElemCount; i += 3) {
            const ImDrawVert *v[3];
            for (int k = 0; k < 3; k++) v[k] = &d.VtxBuffer[(int)(ix[i + k] + c.VtxOffset)];
            const ImVec2 a = v[0]->pos, b = v[1]->pos, e = v[2]->pos;
            const float area = (b.x - a.x) * (e.y - a.y) - (b.y - a.y) * (e.x - a.x);
            if (std::fabs(area) < 1e-6f) continue;
            const int x0 = std::max({(int)std::floor(std::min({a.x, b.x, e.x})), (int)c.ClipRect.x, 0}), x1 = std::min({(int)std::ceil(std::max({a.x, b.x, e.x})), (int)c.ClipRect.z, out.w});
            const int y0 = std::max({(int)std::floor(std::min({a.y, b.y, e.y})), (int)c.ClipRect.y, 0}), y1 = std::min({(int)std::ceil(std::max({a.y, b.y, e.y})), (int)c.ClipRect.w, out.h});
            const float s = area > 0 ? 1.f : -1.f;
            const auto edge = [&](ImVec2 p, ImVec2 q, float x, float y) { return s * ((q.x - p.x) * (y - p.y) - (q.y - p.y) * (x - p.x)); };
            const auto own = [&](ImVec2 p, ImVec2 q) { const float dx = s * (q.x - p.x), dy = s * (q.y - p.y); return dy < 0 || (dy == 0 && dx > 0); };
            const bool o0 = own(b, e), o1 = own(e, a), o2 = own(a, b);
            for (int y = y0; y < y1; y++)
                for (int x = x0; x < x1; x++) {
                    float w0 = edge(b, e, x + .5f, y + .5f), w1 = edge(e, a, x + .5f, y + .5f), w2 = edge(a, b, x + .5f, y + .5f);
                    if (w0 < 0 || w1 < 0 || w2 < 0 || (w0 == 0 && !o0) || (w1 == 0 && !o1) || (w2 == 0 && !o2)) continue;
                    w0 /= std::fabs(area); w1 /= std::fabs(area); w2 = 1 - w0 - w1;
                    const float u = (v[0]->uv.x * w0 + v[1]->uv.x * w1 + v[2]->uv.x * w2) * tw - .5f, t = (v[0]->uv.y * w0 + v[1]->uv.y * w1 + v[2]->uv.y * w2) * th - .5f;
                    const int iu = (int)std::floor(u), it = (int)std::floor(t);
                    const auto at = [&](int p, int q) { return (float)tex[std::clamp(q, 0, th - 1) * tw + std::clamp(p, 0, tw - 1)]; };
                    const float fu = u - iu, ft = t - it;
                    const auto part = [&](int sh) { return (v[0]->col >> sh & 255) * w0 + (v[1]->col >> sh & 255) * w1 + (v[2]->col >> sh & 255) * w2; };
                    if (photo) {
                        const int px = std::clamp((int)((v[0]->uv.x * w0 + v[1]->uv.x * w1 + v[2]->uv.x * w2) * hd_picture.w), 0, hd_picture.w - 1);
                        const int py = std::clamp((int)((v[0]->uv.y * w0 + v[1]->uv.y * w1 + v[2]->uv.y * w2) * hd_picture.h), 0, hd_picture.h - 1);
                        const int shift[3] = {IM_COL32_R_SHIFT, IM_COL32_G_SHIFT, IM_COL32_B_SHIFT};
                        for (int k = 0; k < 3; k++) out.px[((size_t)y * out.w + x) * 3 + k] = hd_picture.rgba[((size_t)py * hd_picture.w + px) * 4 + k] * part(shift[k]) / 255;
                        continue;
                    }
                    const float cover = ((at(iu, it) * (1 - fu) + at(iu + 1, it) * fu) * (1 - ft) + (at(iu, it + 1) * (1 - fu) + at(iu + 1, it + 1) * fu) * ft) / 255;
                    const float alpha = part(IM_COL32_A_SHIFT) / 255 * cover;
                    float *p = &out.px[((size_t)y * out.w + x) * 3];
                    p[0] += (part(IM_COL32_R_SHIFT) - p[0]) * alpha;
                    p[1] += (part(IM_COL32_G_SHIFT) - p[1]) * alpha;
                    p[2] += (part(IM_COL32_B_SHIFT) - p[2]) * alpha;
                }
        }
    }
}

static void save(const Paper &p, const std::string &file) {
    FILE *f = std::fopen(file.c_str(), "wb");
    if (!f) { std::perror(file.c_str()); std::exit(1); }
    std::fprintf(f, "P6 %d %d 255\n", p.w, p.h);
    std::vector<unsigned char> b(p.px.size());
    for (size_t i = 0; i < b.size(); i++) b[i] = (unsigned char)std::clamp(p.px[i] + .5f, 0.f, 255.f);
    std::fwrite(b.data(), 1, b.size(), f);
    std::fclose(f);
}

/* the app's page in the states it can be in */
static void dress(AndroidView &v, const std::string &name) {
    v.checked = true;
    if (name == "app_leer") v.devices_known = true;
    if (name == "app_werkzeuge" || name == "app_laedt") v.missing = {{"license", "", "", 0}, {"ndk", "ndk.zip", "dl.google.com", 1010000000}, {"SDL3", "SDL3", "github.com", 21000000}};
    if (name == "app_java") v.missing = {{"jdk", "Java 17+", "sudo dnf install java-latest-openjdk-devel", 0}};
    if (name == "app_lizenz") {
        std::string text;
        for (int i = 0; i < 40; i++) text += "3." + std::to_string(i) + " Subject to the terms of the License Agreement, Google grants you a limited, worldwide, royalty-free, non-assignable, non-exclusive, and non-sublicensable license to use the SDK solely to develop applications for compatible implementations of Android.\n\nTERMS AND CONDITIONS WHICH ARE WRITTEN IN CAPITALS ALL THE WAY MAY BE WIDER THAN THE OTHERS, AND NO WARRANTY OF MERCHANTABILITY IS GIVEN OR MADE.\n";
        v.license = text;
        v.license_page = 2;
    }
    if (name == "app_laedt") { v.task = Task::Fetch; v.done = 430000000; v.total = 1010000000; }
    if (name == "app_baut" || name == "app_start") { v.task = Task::Build; v.step = "compile"; v.done = 310; v.total = 640; }
    if (name == "app_fertig" || name == "app_gesperrt" || name == "app_brille") {
        v.app_size = 606310322; v.app_time = "29.12. 14:55"; v.devices_known = true;
        v.devices = {{"A", "Xiaomi Pad 6", "device", ""}, {"B", "Pixel 6", "device", ""}};
    }
    if (name == "app_fertig") v.finished = Task::Push;
    if (name == "app_fertig") v.with_disc = false;
    if (name == "app_brille") v.vr_possible = v.vr = true;
    if (name == "app_gesperrt") { v.error = "blocked"; v.failed = Task::Install; }
}

int main(int argc, char **argv) {
    const std::string folder = argc > 1 ? argv[1] : "";
    mm::Picture figure;
    if (argc > 2) {                 /* the dots test_figure wrote: a real one for the pictures */
        figure.w = 160; figure.h = 104; figure.rgba.resize(160 * 104 * 4);
        FILE *f = std::fopen(argv[2], "rb");
        if (!f || std::fread(figure.rgba.data(), 1, figure.rgba.size(), f) != figure.rgba.size()) return 1;
        std::fclose(f);
    }
    hd_picture = mm::preview(figure, 4);
    Figure hd{7, hd_picture.w, hd_picture.h, ""};
    const struct { int w, h; } sizes[] = {{854, 480}, {1280, 800}, {3440, 1440}};
    const struct { const char *name; bool inside; const char *screen, *tab; int down; } pages[] = {
        {"start", false, "", "", 0}, {"bild", false, "settings", "picture", 5}, {"bild_unten", false, "settings", "picture", 10}, {"ton", false, "settings", "sound", 0},
        {"steuerung", false, "settings", "controls", 0}, {"spiel", false, "settings", "game", 1}, {"cheats", false, "mods", "cheats", 0},
        {"mods", false, "mods", "others", 0}, {"strecken", false, "tracks", "list", 0}, {"dazu", false, "tracks", "more", 0},
        {"imspiel", true, "", "", 4}, {"imspiel_bild", true, "settings", "picture", 2}, {"laden", false, "", "", 0},
        {"app_leer", false, "settings", "android", 1}, {"app_werkzeuge", false, "settings", "android", 0}, {"app_java", false, "settings", "android", 0},
        {"app_lizenz", false, "license", "", 0}, {"app_laedt", false, "settings", "android", 0}, {"app_baut", false, "settings", "android", 0},
        {"app_fertig", false, "settings", "android", 0}, {"app_gesperrt", false, "settings", "android", 1}, {"app_start", false, "", "", 0}, {"app_brille", false, "settings", "android", 0},
        {"erst_werkzeug", false, "", "", 0}, {"erst_neuer", false, "", "", 0}, {"erst_holt", false, "", "", 0}, {"erst_disc", false, "", "", 0}, {"erst_baut", false, "", "", 0}, {"erst_fehler", false, "", "", 0}};
    int bad = 0;
    for (const auto &size : sizes) {
        ImGui::CreateContext();
        ImGui::GetIO().IniFilename = nullptr;
        ImGui::GetIO().DisplaySize = {(float)size.w, (float)size.h};
        ImGui::GetIO().BackendFlags |= ImGuiBackendFlags_RendererHasVtxOffset;
        const Fonts fonts = add_fonts(ImGui::GetIO().Fonts, scale_of((float)size.w, (float)size.h));
        unsigned char *tex; int tw, th;
        ImGui::GetIO().Fonts->GetTexDataAsAlpha8(&tex, &tw, &th);
        for (int l = 0; l < (int)Lang::Count; l++)
            for (const auto &p : pages) {
                set_language((Lang)l);
                FakeHost host;
                host.inside = p.inside;
                AndroidView droid;
                dress(droid, p.name);
                host.droid = &droid;
                SetupView first;
                const std::string page = p.name;
                if (page.rfind("erst_", 0) == 0) host.first = &first;
                first.newer = page == "erst_neuer";
                first.working = page == "erst_holt" || page == "erst_baut";
                first.progress = .37f;
                first.detail = "[211/808] Building CXX object CMakeFiles/psx-runtime.dir/psxrecomp/runtime/src/main.cpp.o";
                if (page == "erst_disc" || page == "erst_baut" || page == "erst_fehler") first.step = SetupView::Step::Disc;
                first.disc_fits = page == "erst_disc";
                if (page == "erst_fehler") first.error = "cmake configure failed (exit 1): the disc is full, 3.2 GB are missing on this drive, make some room and try again";
                Pages source(host);
                Menu menu(source, "start");
                if (*p.screen) {
                    menu.open(p.screen, p.tab);
                    menu.key(Key::Right, Device::Keyboard);
                }
                for (int i = 0; i < p.down; i++) menu.key(Key::Down, l % 2 ? Device::Gamepad : Device::Keyboard);
                if (std::string(p.name) == "imspiel") menu.key(Key::Accept, Device::Gamepad);   /* asks */
                /* the longest explanation counts too */
                const int rows = (int)menu.screen().rows.size();
                for (int r = 0; r < std::max(1, rows); r++) {
                    ImGui::NewFrame();
                    ImDrawList *d = ImGui::GetForegroundDrawList();
                    View v;
                    v.w = (float)size.w; v.h = (float)size.h; v.time = 1; v.in_game = p.inside;
                    v.backdrop = p.inside ? .78f : 1;
                    v.pad = (Pad)(l % 3);
                    v.preview = &hd;
                    v.busy = std::string(p.name) == "laden"; v.progress = .4f; v.can_cancel = true;
                    draw(d, fonts, menu, v);
                    ImGui::Render();
                    for (const std::string &t : take_cut()) {
                        std::printf("cut: %s %s %dx%d: %s\n", language_name((Lang)l), p.name, size.w, size.h, t.c_str());
                        bad++;
                    }
                    if (r == 0 && !folder.empty() && (l == (int)Lang::De || (size.w == 1280 && l == (int)Lang::Fr))) {
                        Paper out(size.w, size.h);
                        if (p.inside) for (size_t i = 0; i < out.px.size(); i++) out.px[i] = (i / 3 % size.w / 40 + i / 3 / size.w / 40) % 2 ? 200.f : 90.f;
                        raster(out, *d, tex, tw, th);
                        save(out, folder + "/" + p.name + "_" + language_option((Lang)l) + "_" + std::to_string(size.w) + ".ppm");
                    }
                    menu.key(Key::Down, Device::Gamepad);
                }
            }
        ImGui::DestroyContext();
    }
    std::printf(bad ? "%d texts do not fit\n" : "bilder ok\n", bad);
    return bad != 0;
}
