/* Where the game is to live: asked once, by the AppImage, before anything is laid out. The pages and their rules are
 * without a window (mm_folder.cpp), the window is in mm_folder_window.cpp. */
#ifndef MM_FOLDER_H
#define MM_FOLDER_H

#include "mm_core.h"

namespace mm {

/* A folder with other things in it is never used itself: the game gets one of its own inside. */
std::string game_folder(const std::string &chosen);
bool holds_game(const std::string &folder);

class FolderPages : public Source {
public:
    /* missing: where it was, and is not now */
    FolderPages(const std::string &proposed, const std::string &missing);
    Screen screen(const std::string &id, const std::string &tab) override;
    void change(Menu &, const std::string &screen, const std::string &row, int dir) override;
    void accept(Menu &, const std::string &screen, const std::string &row) override;
    void leave(Menu &) override {}
    std::string back_label() override;

    const std::string &folder() const { return folder_; }
    bool done() const { return done_; }
    bool quit() const { return quit_; }

private:
    void list(Screen &);
    std::string folder_, missing_, at_, first_;
    bool done_ = false, quit_ = false;
};

}
#endif
