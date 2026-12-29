/* The menu before the game starts.
 *
 * recomp-ui calls its user interface in one place, launcher_backend_run() in launcher_ng_capi.c. CMakeLists.txt
 * renames that one call to mmr_menu_run() below, and the picture swap of the old interface to mmr_old_present().
 * recomp-ui itself stays as it is, and its own menu still serves the pages this one does not have.
 */
#include "mm_start.h"

namespace {
LauncherModel *g_old;  /* the model of the old page that is open, else null */
bool g_back;           /* the player left it for the old start page */
}

/* The old interface has no way out of a page but its start page. Reaching that is "back" here. */
extern "C" void mmr_old_present(LauncherPlatform *p) {
    launcher_platform_present(p);
    if (g_old && g_old->view == LNG_VIEW_DASHBOARD && g_old->action == LNG_ACTION_NONE && !p->should_quit) {
        g_back = true;
        p->should_quit = true;
    }
}

LngAction mm_old_page(LauncherPlatform *p, LauncherModel *m, const LauncherTheme *th, LngView view) {
    launcher_model_set_view(m, view);
    g_old = m;
    g_back = false;
    LngAction act = launcher_backend_run(p, m, th);
    g_old = nullptr;
    if (!g_back || act != LNG_ACTION_QUIT) return act;
    p->should_quit = false;
    m->action = LNG_ACTION_NONE;
    return LNG_ACTION_NONE;
}

extern "C" LngAction mmr_menu_run(LauncherPlatform *p, LauncherModel *m, const LauncherTheme *th) {
    return launcher_backend_run(p, m, th);
}
