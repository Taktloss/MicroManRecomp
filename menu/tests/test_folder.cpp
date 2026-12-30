/* Where the AppImage puts the game: never between other files, never over them. */
#include <filesystem>
#include <fstream>

#include "../mm_folder.h"
#include "check.h"

using namespace mm;
namespace fs = std::filesystem;

int main() {
    const fs::path base = fs::current_path() / "folder-test";
    fs::remove_all(base);
    fs::create_directories(base / "Games" / "Other");
    fs::create_directories(base / "Full" / "MicroManiacsRecomp");
    std::ofstream(base / "Full" / "MicroManiacsRecomp" / "mine.txt") << "x";
    fs::create_directories(base / "Moved");
    std::ofstream(base / "Moved" / ".appimage-files") << "x";
    const auto s = [&](const char *p) { return (base / p).string(); };
    SAME(game_folder(s("Games")), s("Games/MicroManiacsRecomp"));
    SAME(game_folder(s("New/MicroManiacsRecomp")), s("New/MicroManiacsRecomp"));
    SAME(game_folder(s("Moved")), s("Moved"));

    setenv("HOME", base.c_str(), 1);
    FolderPages pages(s("New/MicroManiacsRecomp"), "");
    Menu menu(pages, "folder");
    const auto press = [&](const char *row) { menu.stand(row); menu.key(Key::Accept, Device::Gamepad); menu.refresh(); };
    const auto on = [&](const char *row) { for (const Row &r : menu.screen().rows) if (r.id == row) return r.enabled; return false; };
    press("where");
    SAME(menu.screen().rows[0].id, std::string("take"));
    press(("dir:" + s("Full")).c_str());
    CHECK(!on("take"));                       /* somebody else's files */
    press(("dir:" + base.string()).c_str());
    press(("dir:" + s("Games")).c_str());
    press("take");
    SAME(menu.screen().id, std::string("folder"));
    SAME(pages.folder(), s("Games/MicroManiacsRecomp"));
    menu.key(Key::Accept, Device::Gamepad);   /* the cursor stands on it already */
    CHECK(pages.done());
    CHECK(!fs::exists(pages.folder()));       /* the window makes it, not the pages */
#ifdef __linux__
    FolderPages no("/proc/x", "/gone");
    Menu m(no, "folder");
    m.stand("go");
    m.key(Key::Accept, Device::Keyboard);
    CHECK(!no.done());
#endif
    fs::remove_all(base);
}
