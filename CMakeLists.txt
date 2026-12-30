cmake_minimum_required(VERSION 3.20)
set(PSXRECOMP_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/psxrecomp" CACHE PATH
    "Path to psxrecomp")
if(NOT EXISTS "${PSXRECOMP_ROOT}/runtime/runtime.cmake")
    message(FATAL_ERROR
        "PSXRecomp runtime is missing: ${PSXRECOMP_ROOT}/runtime/runtime.cmake\n"
        "This project expects the psxrecomp framework checkout at ${PSXRECOMP_ROOT}.\n"
        "Run: git submodule update --init --recursive\n"
        "If psxrecomp/ is not a submodule, set -DPSXRECOMP_ROOT=<path-to-psxrecomp>.")
endif()

project(Micro_Maniacs_Recomp LANGUAGES C CXX)

# --- Opt-in product surfaces (OFF by default in the framework) -------------
# Scaffold prompts / flags fill these. Without recomp-ui, PSX_RECOMP_UI is OFF.
# The wizard (WIZARD_CMAKE_BLOCK / ENABLE_SETUP_WIZARD) is the first-run disc
# picker. MicroManRecomp commits no game C (it is derived from the copyrighted
# disc): without generated/ this builds the setup host, which asks for the
# player's own disc, generates the game C locally and rebuilds.
# recomp-ui submodule present (PSX_RECOMP_UI defaults ON).
# The Android app (tools/android_app.py) is this same project for another
# system: no network game, no first setup (it brings the disc along), no Vulkan.
if(ANDROID)
    set(PSX_NETPLAY OFF CACHE BOOL "" FORCE)
    set(PSX_ENABLE_VULKAN OFF CACHE BOOL "" FORCE)
    set(_mmr_surfaces "")
else()
    set(_mmr_surfaces ENABLE_NETPLAY_IF_PRESENT
        NETPLAY_LOBBY_URL "ws://netplay.retcomm.net:8765"
        ENABLE_SETUP_WIZARD)
endif()
if(NOT ANDROID AND EXISTS "${PSXRECOMP_ROOT}/lib/recomp-net/CMakeLists.txt")
    set(PSX_NETPLAY ON CACHE BOOL
        "Link recomp-net delay-sync (opt-in; needs recomp-net)" FORCE)
endif()
set(_mmr_wizard ON)
if(ANDROID)
    set(_mmr_wizard OFF)
endif()
set(PSX_SETUP_WIZARD ${_mmr_wizard} CACHE BOOL
    "Advertise first-run setup wizard + Generate & rebuild in recomp-ui" FORCE)
include("${PSXRECOMP_ROOT}/runtime/runtime.cmake")

# This project's own mod catalog. The FRAMEWORK stages it -- together with its
# builtin psx.* packages -- into <exe-dir>/mods/bundled, and refuses to
# configure if a catalog exists here but is not declared. Shared Internal
# Resolution is included even with a builtin allowlist, enabled at 4x on fresh
# profiles, with 1x..32x choices; do not supply a title-local copy of that id.
# Never copy the catalog by hand: five titles did, and framework 4cc04be3's rename of the staged
# directory broke all five silently (bead beads-eio.3.101).
set(PSX_PRELOADED_MODS "${CMAKE_CURRENT_SOURCE_DIR}/mods/preloaded")
if(NOT IS_DIRECTORY "${PSX_PRELOADED_MODS}")
    set(PSX_PRELOADED_MODS "NONE")
endif()

psxrecomp_add_game_runtime(psx-runtime
    PRELOADED_MODS_DIR "${PSX_PRELOADED_MODS}"
    ${_mmr_surfaces}
    WINDOW_TITLE "Micro Maniacs  Recompiled"
    DEFAULT_GAME_CONFIG_PATH "game.toml"
    MAX_PLAYERS 8
    # LAUNCHER_BOXART "${CMAKE_CURRENT_SOURCE_DIR}/launcher_assets/img/boxart.tga"
    APP_ICON "${CMAKE_CURRENT_SOURCE_DIR}/assets/psxrecomp.ico"
    # Game C from the player's own disc (psxrecomp_cli.py generate / setup
    # wizard); gitignored. Never configure with -DPSXRECOMP_REQUIRE_GAME_C=ON
    # for a fresh checkout: without game C it must build the setup host.
    # AOT overlay shard from aot/overlays.json (static_output); psxrecomp_cli.py
    # generate writes it from the original disc. See docs/AOT_SHARDING.md.
    # Must stay before CODEGEN_SETUP_SOURCES (multi-value; would swallow it).
    GAME_OVERLAY_STATIC_C "${CMAKE_CURRENT_SOURCE_DIR}/generated/overlays_static.c"
    GEN_MARKER "generated/SLES_019.21_dispatch.c"
    GEN_FULL_GLOB "generated/SLES_019.21_full_*.c"
    CODEGEN_SETUP_SOURCES "${CMAKE_CURRENT_SOURCE_DIR}/codegen_setup.c"
)

# Title-owned trusted plugins (statically linked; activated only through the
# packages in mods/preloaded, or by mmtrack packages). Game logic cheats:
# mmr.cheats; own-view widescreen: mmr.widescreen;
# soft shadows: mmr.occlusion; circuits larger than the
# original file: mmr.track.<name> (tools/mmtrack pack);
# circuits beside the original ones: mmr.extra.
target_sources(psx-runtime PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/mods/plugins/mmr_cheats.c"
    "${CMAKE_CURRENT_SOURCE_DIR}/mods/plugins/mmr_direct.c"
    "${CMAKE_CURRENT_SOURCE_DIR}/mods/plugins/mmr_tracks.c"
    "${CMAKE_CURRENT_SOURCE_DIR}/mods/plugins/mmr_extra.c"
    "${CMAKE_CURRENT_SOURCE_DIR}/mods/plugins/mmr_ram8.c"
    "${CMAKE_CURRENT_SOURCE_DIR}/mods/plugins/mmr_widescreen.c"
    "${CMAKE_CURRENT_SOURCE_DIR}/mods/plugins/mmr_occlusion.c")

# Our own menu, before the start and inside the game (menu/). recomp-ui stays as it is: the one call to its user
# interface is renamed for that one file, and so is the picture swap inside the old interface, which tells
# menu/mm_start.cpp when the player leaves an old page.
if(PSX_RECOMP_UI)
    set(_mm_rui "${CMAKE_CURRENT_SOURCE_DIR}/recomp-ui/src/common")
    if(RECOMP_UI_ROOT)
        set(_mm_rui "${RECOMP_UI_ROOT}/src/common")
    endif()
    foreach(_mm_part core text pages android android_job draw figure preview figure_disc figure_file common start look game)
        target_sources(psx-runtime PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/menu/mm_${_mm_part}.cpp")
    endforeach()
    if(NOT ANDROID)   # where the AppImage puts the game
        target_sources(psx-runtime PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/menu/mm_folder.cpp" "${CMAKE_CURRENT_SOURCE_DIR}/menu/mm_folder_window.cpp")
    endif()
    if(ANDROID)   # the app's start page
        target_sources(psx-runtime PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/menu/mm_app_tracks.cpp" "${CMAKE_CURRENT_SOURCE_DIR}/menu/mm_app_jni.cpp")
    endif()
    set_property(SOURCE "${_mm_rui}/launcher_ng_capi.c"
        APPEND PROPERTY COMPILE_DEFINITIONS "launcher_backend_run=mmr_menu_run")
    set_property(SOURCE "${_mm_rui}/backends/imgui/launcher_imgui.cpp"
        APPEND PROPERTY COMPILE_DEFINITIONS "launcher_platform_present=mmr_old_present")
    if(ANDROID)   # its Android branch still uses SDL2's names
        set_property(SOURCE "${_mm_rui}/backends/imgui/launcher_imgui.cpp"
            APPEND PROPERTY COMPILE_DEFINITIONS SDL_ENABLE_OLD_NAMES)
    endif()
endif()

# The headset version of the app: the same game and menu on a screen in the room (OpenXR), with the headset's controllers.
if(ANDROID AND PSX_OPENXR)
    target_sources(psx-runtime PRIVATE "${PSXRECOMP_ROOT}/runtime/src/stereo_depth.c" "${CMAKE_CURRENT_SOURCE_DIR}/vr/vr_input.c")
    target_compile_definitions(psx-runtime PRIVATE MMR_VR=1)
    target_link_libraries(psx-runtime PRIVATE GLESv3 EGL)
endif()

# Stage runtime configs next to the exe for direct build/ launches. Only copy
# files that exist — never fail POST_BUILD when game_options.toml is absent.
foreach(_PSX_RUNTIME_CONFIG game.toml game_options.toml)
    if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/${_PSX_RUNTIME_CONFIG}")
        add_custom_command(TARGET psx-runtime POST_BUILD
            COMMAND ${CMAKE_COMMAND} -E copy_if_different
                "${CMAKE_CURRENT_SOURCE_DIR}/${_PSX_RUNTIME_CONFIG}"
                "$<TARGET_FILE_DIR:psx-runtime>/${_PSX_RUNTIME_CONFIG}"
            COMMENT "Staging ${_PSX_RUNTIME_CONFIG}"
            VERBATIM)
    endif()
endforeach()
