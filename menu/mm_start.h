/* The start menu's entry points into recomp-ui. */
#ifndef MM_START_H
#define MM_START_H

#include "launcher_backend.h"

/* Opens one page of recomp-ui's own menu. LNG_ACTION_NONE means the player went back. */
LngAction mm_old_page(LauncherPlatform *p, LauncherModel *m, const LauncherTheme *th, LngView view);

#endif
