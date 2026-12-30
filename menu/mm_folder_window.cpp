/* The window that asks for the folder of the game. It is open before the game has a folder, so nothing here may count
 * on files beside the program: inside an AppImage they cannot be written. */
#include "mm_folder.h"

#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>

#ifdef LNG_SDL3
#include <SDL3/SDL_opengl.h>
#endif

#include "launcher_debug.h"
#include "launcher_gl.h"
#include "launcher_platform.h"
#include "mm_common.h"

namespace fs = std::filesystem;
using namespace mm;

/* 0: chosen and written to the file result, 1: the player wants to leave, 3: no window can be opened here. */
extern "C" int mmr_choose_folder(const char *proposed, const char *missing, const char *result) {
    LauncherPlatform p{};
    if (!launcher_platform_open(&p, "Micro Maniacs", 1100, 880)) return 3;
    SDL_InitSubSystem(SDL_INIT_GAMEPAD);
    load_language(nullptr);
    const Lang began_in = language();
    launcher_debug_init();
    FolderPages pages(proposed, missing ? missing : "");
    Menu menu(pages, "folder");
    menu.stand(missing && *missing ? "where" : "go");
    Input input;
    Canvas canvas;
    const Uint64 began = SDL_GetTicks();
    int out = -1;
    while (out < 0) {
        int ww = 0, wh = 0;
        SDL_GetWindowSize(p.window, &ww, &wh);
        SDL_Event e;
        if (SDL_WaitEventTimeout(&e, 16)) do {
            if (e.type == SDL_EVENT_QUIT || e.type == SDL_EVENT_WINDOW_CLOSE_REQUESTED) out = 1;
            else if (e.type == SDL_EVENT_GAMEPAD_ADDED) SDL_OpenGamepad(e.gdevice.which);
            else input.event(e, menu, (float)ww, (float)wh);
        } while (SDL_PollEvent(&e));
        launcher_platform_refresh_metrics(&p);
        input.tick(menu, SDL_GetTicks());
        menu.refresh();
        View v;
        v.w = (float)p.pixel_w;
        v.h = (float)p.pixel_h;
        v.time = (SDL_GetTicks() - began) / 1000.0;
        v.pad = input.pad();
        glViewport(0, 0, p.pixel_w, p.pixel_h);
        glClearColor(0.04f, 0.14f, 0.47f, 1);
        glClear(GL_COLOR_BUFFER_BIT);
        if (!canvas.draw(menu, v)) out = 3;
        if (launcher_debug_step_pending(&p)) out = 1;
        launcher_platform_present(&p);
        if (pages.quit()) out = 1;
        if (pages.done()) {
            std::error_code ec;
            const fs::path to = fs::u8path(pages.folder());
            fs::create_directories(to, ec);
            if (!ec && began_in != language() && !fs::exists(to / "menu.ini", ec)) std::ofstream(to / "menu.ini") << "language = " << language_option(language()) << "\n";
            std::ofstream file(result, std::ios::trunc);
            file << pages.folder() << "\n";
            out = file.flush() ? 0 : 3;
        }
    }
    canvas.close();
    launcher_platform_close(&p);
    return out;
}
