/* Title config for psxrecomp/host/psxrecomp_codegen_host.
 * Wired only when the build opts into -DPSX_SETUP_WIZARD=ON. */

#include "codegen_setup.h"

#include "psxrecomp_codegen_host.h"

#include <stdlib.h>

#if !defined(__ANDROID__) && defined(RECOMP_LAUNCHER)
int mmr_choose_folder(const char* proposed, const char* missing, const char* result); /* menu/mm_folder_window.cpp */
#endif

static const PsxrecompCodegenHostConfig kCodegenConfig = {
    .display_name = "Micro Maniacs",
    .project_root_env = "MICRO_MANIACS_RECOMP_PROJECT_ROOT",
    .build_dir_env = "MICRO_MANIACS_RECOMP_BUILD_DIR",
    .force_setup_env = "MICRO_MANIACS_RECOMP_FORCE_SETUP",
    .psxrecomp_cli_relpath = "psxrecomp/psxrecomp_cli.py",
    .seed_cfg_relpath = "game.toml",
    .game_toml_relpath = "game.toml",
    .gen_marker_relpath = "generated/SLES_019.21_dispatch.c",
    .build_dir_name = "build-release",
    .cmake_target = "psx-runtime",
    .exe_basename = "Micro_Maniacs__Recompiled",
    .prepare_note =
        "Uses your legal disc with the local psxrecomp SDK to generate "
        "BIOS + game C, then cmake --build. The product lives under "
        "build-release/; reopening this setup exe forwards there.",
    .prepare_note_windows =
        "Uses your legal disc with the local psxrecomp SDK to generate "
        "BIOS + game C, then quits and rebuilds via a helper. Afterward, "
        "this setup exe forwards to build-release/ (bios, mods, settings).",
    .prepare_note_no_cmake =
        "Uses your legal disc with the local psxrecomp SDK to generate "
        "BIOS + game C. Rebuild into build-release/, then relaunch this "
        "setup exe (it forwards to the product build).",
};

void psx_game_codegen_setup_apply(RecompLauncherCGameInfo* gi) {
    psxrecomp_codegen_host_apply(gi, &kCodegenConfig);
#if !defined(PSX_HAS_GAME_DISPATCH)
    /* This program holds no game. It only stays (instead of handing over to the
     * built one) while there is nothing built: also after a build that was
     * stopped half way, when generated/ is complete already and the framework
     * would let the player on to a Play that cannot work. */
    if (gi && gi->rebuild_with_progress) {
        gi->needs_setup = 1;
        gi->prepare_required_before_continue = 1;
    }
#endif
}

void psx_game_codegen_relaunch_or_exit(const char* disc_path) {
    psxrecomp_codegen_host_relaunch_or_exit(disc_path);
}

void psx_game_codegen_forward_if_built(int argc, char** argv) {
#if !defined(__ANDROID__) && defined(RECOMP_LAUNCHER)
    /* packaging/appimage/AppRun asks for the folder before there is one */
    const char* proposed = getenv("MMR_CHOOSE_FOLDER");
    const char* result = getenv("MMR_CHOOSE_RESULT");
    if (proposed && proposed[0] && result && result[0])
        exit(mmr_choose_folder(proposed, getenv("MMR_CHOOSE_MISSING"), result));
#endif
    psxrecomp_codegen_host_forward_if_built(&kCodegenConfig, argc, argv);
}

