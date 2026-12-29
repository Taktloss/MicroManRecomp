/* The part of mm_figure.h that needs the game around it: the disc and the graphics card. */
#include <SDL3/SDL.h>
#include <SDL3/SDL_opengl.h>

#include <cstring>
#include <mutex>
#include <random>

#include "iso_reader.h"
#include "mm_preview.h"

namespace mm {

namespace {

bool read(PS1::ISOReader &disc, uint32_t lba, uint32_t size, std::vector<uint8_t> &out) {
    if (size < 1 || size > 4u << 20) return false;
    out.assign(((size_t)size + 2047) / 2048 * 2048, 0);
    for (uint32_t i = 0; i < out.size() / 2048; i++)
        if (!disc.ReadSector(lba + i, &out[(size_t)i * 2048])) return false;
    return true;
}

uint32_t u32(const uint8_t *p) { return p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24; }

/* The reader's own search goes one folder deep, the file lies two deep: read the folders here (ISO 9660). */
bool entry(const std::vector<uint8_t> &folder, const std::string &want, uint32_t *lba, uint32_t *size) {
    for (size_t at = 0; at + 34 < folder.size();) {
        const size_t len = folder[at], name = folder[at + 32];
        if (!len) { at = (at / 2048 + 1) * 2048; continue; }
        if (at + len > folder.size() || 33 + name > len) return false;
        std::string is((const char *)&folder[at + 33], name);
        is = is.substr(0, is.find(';'));
        if (!SDL_strcasecmp(is.c_str(), want.c_str())) {
            *lba = u32(&folder[at + 2]);
            *size = u32(&folder[at + 10]);
            return true;
        }
        at += len;
    }
    return false;
}

/* as the disc has it, for the preview; stays while the game runs, where nobody knows the disc's path */
std::mutex g_lock;
Picture g_small;
unsigned g_loaded = 0;

void upload(const Picture &p, Figure &out) {
    GLuint t = 0;
    GLint before = 0;
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &before);
    glGenTextures(1, &t);
    glBindTexture(GL_TEXTURE_2D, t);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
    glPixelStorei(GL_UNPACK_ROW_LENGTH, 0);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, p.w, p.h, 0, GL_RGBA, GL_UNSIGNED_BYTE, p.rgba.data());
    glBindTexture(GL_TEXTURE_2D, (GLuint)before);
    out.texture = t;
    out.w = p.w;
    out.h = p.h;
}

}

bool load_figure(const std::string &disc_path, int index, Picture &out) {
    PS1::ISOReader disc;
    if (!disc.Open(disc_path)) return false;
    const auto root = disc.GetRootDirectory();
    uint32_t lba = root.lba, size = root.size;
    std::vector<uint8_t> data;
    for (const char *want : {"MANIACS", "DATA", "CHARSEL.MNG"})
        if (!read(disc, lba, size, data) || !entry(data, want, &lba, &size)) return false;
    return read(disc, lba, size, data) && figure_of(data, index, out);
}

void FigureLoader::want(const std::string &disc_path, bool hidden_too) {
    if (disc_path == disc_ || (work_.joinable() && !done_)) return;
    if (work_.joinable()) work_.join();
    drop();
    disc_ = disc_path;
    done_ = false;
    found_ = false;
    if (disc_.empty()) return;
    const int index = (int)(std::random_device{}() % (hidden_too ? FIGURES : OPEN_FIGURES));
    work_ = std::thread([this, path = disc_, index] {
        try {
            Picture small;
            found_ = load_figure(path, index, small);
            if (found_) {
                const char *base = SDL_GetBasePath();
                if (!sharp_figure(base ? base : ".", small.name, picture_)) picture_ = enlarged(small, 5);
                std::lock_guard<std::mutex> l(g_lock);
                g_small = std::move(small);
                g_loaded++;
            }
        } catch (...) {          /* a broken disc image must not keep anyone from the menu */
            found_ = false;
        }
        done_ = true;
    });
}

void FigureLoader::poll() {
    if (!done_ || !found_ || figure_.texture) return;
    if (work_.joinable()) work_.join();
    upload(picture_, figure_);
    figure_.name = picture_.name;
}

void FigureLoader::drop() {
    if (!figure_.texture) return;
    const GLuint t = (GLuint)figure_.texture;
    glDeleteTextures(1, &t);
    figure_.texture = 0;      /* poll() makes it again */
}

const Figure *PreviewLoader::get(int enlarge) {
    {
        std::lock_guard<std::mutex> l(g_lock);
        if (picture_.texture && enlarge == enlarge_ && seen_ == g_loaded) return &picture_;
        drop();
        upload(preview(g_small, enlarge), picture_);
        seen_ = g_loaded;
    }
    enlarge_ = enlarge;
    return &picture_;
}

void PreviewLoader::drop() {
    if (!picture_.texture) return;
    const GLuint t = (GLuint)picture_.texture;
    glDeleteTextures(1, &t);
    picture_.texture = 0;
}

}
