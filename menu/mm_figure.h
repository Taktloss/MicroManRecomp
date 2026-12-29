/* The figure in the capsule: a drawing of the character selection, read from the player's own disc. */
#ifndef MM_FIGURE_H
#define MM_FIGURE_H

#include <atomic>
#include <cstdint>
#include <string>
#include <thread>
#include <vector>

#include "mm_draw.h"

namespace mm {

const int FIGURES = 12, OPEN_FIGURES = 8;    /* the last four are the hidden ones */

struct Picture {
    int w = 0, h = 0;
    std::vector<uint8_t> rgba;
    std::string name;
};

const char *figure_name(int index);
/* From the bytes of CHARSEL.MNG, as the disc has it (160 x 104). false: not what we know, nothing is drawn. */
bool figure_of(const std::vector<uint8_t> &file, int index, Picture &out);
/* As the television showed it (its dots are half as high again as wide), 'scale' times as wide, and smooth. */
Picture enlarged(const Picture &, int scale);
/* <folder>/figures/<name>.png, a sharper drawing the player has made; false: none, or not in the shape of the disc's. */
bool sharp_figure(const std::string &folder, const std::string &name, Picture &out);
/* All of it, from the disc. */
bool load_figure(const std::string &disc_path, int index, Picture &out);

/* The picture for View::preview. get() needs the GL context; it draws anew only when something has changed. */
class PreviewLoader {
public:
    const Figure *get(int enlarge);
    void drop();

private:
    Figure picture_;
    int enlarge_ = -1;
    unsigned seen_ = 0;
};

/* Loads beside the menu; the picture appears when it is there. poll() and drop() need the GL context. */
class FigureLoader {
public:
    ~FigureLoader() { if (work_.joinable()) work_.join(); }
    void want(const std::string &disc_path, bool hidden_too);   /* does nothing when it is the same disc */
    void poll();
    void drop();
    const Figure *figure() const { return figure_.texture ? &figure_ : nullptr; }

private:
    std::string disc_;
    std::thread work_;
    std::atomic<bool> done_{false};
    bool found_ = false;
    Picture picture_;
    Figure figure_;
};

}
#endif
