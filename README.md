<p align="center">
  <img src="assets/logo/banner.svg" alt="Micro Maniacs Recompiled" width="100%">
</p>

# Micro Maniacs  Recompiled

<!-- retcomm-readme-metrics -->
[![GitHub downloads (all assets, all releases)](https://img.shields.io/github/downloads/Taktloss/MicroManRecomp/total)](https://github.com/Taktloss/MicroManRecomp/releases)
[![GitHub downloads (latest release)](https://img.shields.io/github/downloads/Taktloss/MicroManRecomp/latest/total)](https://github.com/Taktloss/MicroManRecomp/releases/latest)
[![GitHub release](https://img.shields.io/github/v/release/Taktloss/MicroManRecomp)](https://github.com/Taktloss/MicroManRecomp/releases/latest)
<!-- /retcomm-readme-metrics -->

A native PC port of **Micro Maniacs** (PlayStation, 2000) with online
multiplayer, a track editor and an Android app, built by static recompilation
of your own disc.

| | |
|---|---|
| Game | Micro Maniacs, Codemasters, 2000 |
| Disc | Europe (PAL), SLES-01921 |
| Players | 1–8 (two multitaps, online netplay) |
| Release kits | Windows x64, Linux x64, macOS (Apple Silicon) |
| macOS | release kit, or build from source ([notes](#macos)) |
| Android | app for your own device, built on Linux from your own disc ([notes](#android-app)) |
| Menu languages | English, French, German, Spanish, Italian |
| Framework | [psxrecomp](https://github.com/RetroPortingToolKit/psxrecomp) ([Taktloss/psxrecomp](https://github.com/Taktloss/psxrecomp/tree/micro-maniacs), with this title's framework changes) and [recomp-ui](https://github.com/RetroPortingToolKit/recomp-ui) |

> You must own the original game. This repository contains no game code or
> data: the game is generated from your own disc on first start. See [Legal](#legal).

## Contents

- [Features](#features)
- [Benchmarks](#benchmarks)
- [Playing](#playing)
- [Retro Launcher](#retro-launcher)
- [Building from source](#building-from-source)
- [Releasing](#releasing)
- [Repository layout](#repository-layout)
- [Legal](#legal)

## Features

- **[Track editor](#your-own-tracks)** in the browser, with fourteen finished
  examples. Your tracks get a page of their own beside the 41 of the game.
![The track editor with one of its examples](docs/bilder/track-editor.png)

- **Native recompilation**: the game runs as native code, not under an emulator.
- **Up to 8 players**, on one PC with two multitaps or online (netplay).
- **Picture**, all optional; each player chooses for themselves:
  - higher internal resolution, texture filtering, FSR 1 upscaling;
  - PGXP, dithering off, CRT and post-processing effects;
  - soft shadows where things touch the ground and in corners (ambient occlusion);
  - in-between frames for [smoother motion](#smooth-motion-experimental) (experimental);
  - HD textures: the game enlarges its own textures while you play, nothing
    to download. F4 switches between HD and original (OpenGL; guide in German:
    [docs/hd-texturen.md](docs/hd-texturen.md)).
- **Original or Enhanced**: F3, or Select together with a press on the right
  stick, switches at any time between the picture of the console and the one
  with all your improvements.
- **Mods**, switched on in the menu:
  - widescreen, 16:9 or as wide as the window: lap, times and faces sit at
    the edges of the picture;
  - cheats: infinite lives, all characters, tracks and secret options;
  - skip the intro films and the language question.

  In netplay the host's choice of widescreen and cheats applies to everyone, and
  skipping the intro does nothing.
- **Own start menu** for mouse, keyboard and gamepad, also while playing (F10).
- **Resume**: the game saves by itself when you leave it and goes on there.
- **[Android app](#android-app)** for your own phone or tablet.

### Smooth motion (experimental)

Settings → Picture → Smoother motion draws in-between frames up to your
display's refresh rate (races run at 25 game frames per second on PAL) from the
game's own draw lists.

- Presentation only: game speed and logic are untouched.
- Off during netplay: the framework does not start the render thread in a
  netplay session.
- Adds up to one game frame of latency.
- Turns itself off for a few seconds when the PC falls behind.
- OpenGL only.

## Benchmarks

How long the graphics card works on one picture. The game shows 50 pictures a second (PAL), so there
are 20 ms for each.

| Picture settings | 1920×1080 | 3840×2160 | Video memory (1080p / 4K) |
| --- | --- | --- | --- |
| Original: 1x, 4:3 | 0.1 ms | 0.1 ms | 80 / 180 MB |
| 4x resolution, nothing else | 0.2 ms | 0.2 ms | 160 / 260 MB |
| Enhanced without soft shadows | 0.4 ms | 0.6 ms | 270 / 390 MB |
| **Enhanced ("Use best settings")** | **1.2 ms** | **1.7 ms** | 370 / 550 MB |
| Enhanced with 8x resolution and glow | 3.6 ms | 3.7 ms | 990 / 1180 MB |

- Enhanced here means 4x resolution, 16:9, HD textures, PGXP, FXAA and soft shadows (normal). The
  shadows cost the most; they can be switched off on their own.
- In all rows the game keeps less than one processor core busy (about 25 to 70 % of one).
- Measured with AMD Ryzen 7 7800X3D, Radeon RX 9070 XT, Linux, Mesa 26.3 and OpenGL, on 31 December 2026: a
  single race on "Mice N Easy", paused at the start, 6 seconds each, average of at least two runs. Other
  programs were running, so single runs differed by up to a quarter. The card was mostly idle and often clocked
  down; other cards, split screen and busier scenes give other numbers.

## Playing

### What you need

- Your own **Micro Maniacs PAL disc** (SLES-01921) as a CUE/BIN image with 2 tracks.
- **Windows x64** (Windows 10 version 1803 or later), **Linux x64** or **macOS**
  (Apple Silicon, macOS 13 or later). Under Wine/Proton, use the Linux kit.

### First start

1. Download the kit for your system (on Linux the `.AppImage` or the `.zip`) from the
   [latest release](https://github.com/Taktloss/MicroManRecomp/releases/latest).
2. Start it and point it at your disc.
3. The kit generates the game C locally from your disc and builds the playable
   binary under `build-release/`. The first build takes a few minutes.

Later starts go straight to the game. The release zip contains **no game code**:
only the runtime setup host, the framework tools and OpenBIOS.

On macOS, install Apple's command line tools first (`xcode-select --install`);
the setup page downloads cmake-clang-v1, which brings its own CMake, Ninja and
Python, and builds with Apple's clang (under two minutes on an M4).
`Micro_Maniacs__Recompiled` opens in a Terminal window; keep it open. The kit
is not signed: if macOS refuses to open it, Control-click it and choose Open.
A disc kept in Documents or Downloads makes macOS ask whether Terminal may read
that folder. Player 1 starts on the keyboard: pick your controller in the
start menu under Settings, Controls.

### Start menu and Resume

The start menu works with mouse, keyboard or gamepad, in the five languages of
the game. The same menu opens while playing: F10, Ctrl+L, or Select and the left
stick pressed together. `MMR_ALTES_MENUE=1` brings back the framework's launcher.

The game saves by itself when that menu opens, when the window is closed, and on
Android when another app comes to the front. "Resume" at the top of the start menu
goes on there. Your own save states stay untouched. After an update the last
automatic save may no longer fit; then the entry is missing and the game starts
as always.

### Linux: AppImage

Make `MicroManiacsRecomp-<version>-x86_64.AppImage` executable and start it. It holds the same kit as the
zip and no game code. On its first start it asks for a folder (any drive, about 2 GB; it proposes
`~/.local/share/MicroManiacsRecomp`), remembers it and builds the game there from your disc; afterwards it
starts the game directly. Start it with `--choose-folder` to be asked again; to move the game, move its folder and
choose the new place. `MICRO_MANIACS_RECOMP_DATA_DIR` sets a folder without asking. Saves, settings, mods and your own tracks stay in that folder. The AppImage of a
newer version builds the game once more and keeps them. To remove everything, delete the AppImage and that
folder.

### Build tools used by the kit

- **Linux**: CMake, Ninja, Python 3 and gcc/g++ or clang/clang++ from `PATH` when
  all are installed (Fedora/Nobara: `sudo dnf install cmake ninja-build python3 gcc-c++`).
  Without them only Python 3 is needed: the setup page offers to download the
  portable cmake-clang-v1 pack. Nothing is downloaded unless you confirm it there,
  or run `python3 psxrecomp/psxrecomp_cli.py ensure-toolchain`.
- **Windows**: downloads its build toolchain (cmake-clang-v1) on first start.

### Android app

On Linux, once the game is set up, the start menu has a page Settings, Android app. It builds an
app for your own phone or tablet (Android 10 or newer, 64-bit ARM) from your game, your disc, tracks and mods, and copies
or installs it over USB. It needs a gamepad.
The disc goes into the app, or stays out of it: then you copy its `.bin` files to the device yourself and choose them at
the first start. Missing tools are downloaded from Google and GitHub after you have read and
accepted Google's licence. The app contains your game either way: do not pass it on.
With the disc inside it takes about 390 MB, most of it the disc.
Track packages (`.psxmod`, or a `.zip` with several) can be added in the app itself, on the page My tracks: they need no
new app and stay when you install one.

### Your own tracks

"Track editor" in the main menu opens the editor in your browser, in the five languages of the game. It runs on your PC
and needs your own disc. Without the game: `python3 -m tools.mmtrack edit` (Python 3.11 or newer).

- **Draw** the road from above and drag its height. Where it leads over itself, one button makes a bridge.
- **Furnish** it: obstacles that the computer drivers go round, trees, houses, signs, arches, and whole rooms around the track.
- **Surfaces**: patterns, your own pictures or textures of the game for walls, floors and obstacles. With HD textures on, the
  game shows your own pictures sharp.
- **Look** at it in 3D while you draw and ride a lap with the camera of the game.
- **Drive**: one button builds the track and starts the game right on it.
- **Convert** a circuit of the game: put obstacles and decoration on it and exchange its textures.
- **Take it along**: one or several tracks in one file (`.psxmod`) for the Android app or another PC of yours.

![Another example, the Alpsee-Ring: a figure of eight with a bridge](docs/bilder/track-editor-alpine.png)

"Simple", "Normal" and "Expert" choose how many settings are shown. In the game, L1 or R1 in the track selection of time
trial and versus opens the page with your tracks.

Start here: [quick start](docs/track-editor-quick-start.md) ([deutsch](docs/strecken-editor-kurz.md)). The full guide is in
German: [docs/strecken-editor.md](docs/strecken-editor.md).

Do not pass on finished packages: they hold data from your disc.

<!-- retcomm-readme-launcher -->
## Retro Launcher

You can run this title **standalone** (download the release zip, point it at
your disc; the first start generates and builds the game locally), or manage installs, updates, and disc/BIOS wiring with
**[Retro Launcher](https://github.com/RetroPortingToolKit/Retro-Launcher)** —
the Retro Compilation Manager hub for self-compiling recomps.

[Downloads](https://github.com/RetroPortingToolKit/Retro-Launcher/releases) ·
[Full README & features](https://github.com/RetroPortingToolKit/Retro-Launcher#readme)

<p align="center">
  <img src="https://raw.githubusercontent.com/RetroPortingToolKit/Retro-Launcher/main/docs/screenshots/hub-and-game-launcher.png" alt="Retro hub with a background build, next to a title’s recomp-ui launcher" width="720">
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/RetroPortingToolKit/Retro-Launcher/main/docs/screenshots/queue-and-background-build.png" alt="Background cmake build with titles queued" width="720">
</p>

Retro checks for updates, installs the prebuilt release zips, and automates
BIOS/ROM/save plumbing so you are not stuck repeating each game’s first run by hand.
<!-- /retcomm-readme-launcher -->

## Building from source

The project uses the New Project Layout; see
`psxrecomp/docs/GAME_PROJECT_SETUP.md` for the full flow.

```bash
git submodule update --init --recursive
./psxrecomp/tools/ci/build_emitters.sh
python3 psxrecomp/psxrecomp_cli.py generate \
  --config game.toml --project-root . --disc disc/<your>.cue
python3 psxrecomp/psxrecomp_cli.py rebuild \
  --config game.toml --project-root . --build-dir build-release --no-pgo
```

- `generated/` stays local (gitignored): never commit it.
- `rebuild` configures, builds and stages `overlay_toolchain/` beside the runtime,
  so streamed overlays can be compiled to native shards. A bare `cmake` build
  skips that stage and leaves every overlay gap interpreted.

### macOS

Players can use the macOS self-compile kit ([First start](#first-start)). The
developer flow above also builds and runs natively on Apple Silicon. Tested on an
Apple M1, macOS 26.2, Apple clang 17, Homebrew CMake 4.3 and Ninja 1.13:
boot, menus, races, Vs, FMVs, sound, memory card save and load, and netplay
between two instances on one Mac. Races hold 25 fps; rendering is OpenGL 4.1
on Metal.

```bash
xcode-select --install          # Apple clang
brew install cmake ninja
```

Then run the commands above and start the game with
`./build-release/Micro_Maniacs__Recompiled --game game.toml --disc disc/<your>.cue`.

**Controllers.** A wired Xbox Series controller (USB) is not reported through
Apple's GameController framework, so SDL sees no joystick. Start the game with
SDL's IOKit backend instead:

```bash
SDL_JOYSTICK_MFI=0 ./build-release/Micro_Maniacs__Recompiled --game game.toml --disc disc/<your>.cue
```

Player 1 defaults to the keyboard; to use the pad, set it in
`build-release/settings.toml`:

```toml
[controller]
p1_device = "auto"
```

## Releasing

### Official optimized releases (Windows, Linux)

They use the maintained shared builder with the title disc available. Commit the
desired `VERSION`, source and framework pins, then run:

```bash
scripts/package_release.sh --channel public
# --channel playtest for a non-public package; --platform selects Windows/Linux.
```

On Windows PowerShell: `psxrecomp/tools/package_title_release.ps1 --channel public`.

- The generated `packaging/release.toml` and player instructions define the
  title payload.
- The shared builder owns regeneration, qualified build defaults, fresh private
  PGO boot training on supported native toolchains, staging and verification.
  Boot training is a build step, not gameplay qualification or a performance claim.
- See `psxrecomp/docs/RELEASING_A_TITLE.md`.

### Self-compile kits

Built locally, then uploaded to the release (`gh release upload`). On Linux,
`scripts/build_kit_local.sh windows-x64` cross-builds the Windows kit (MinGW-w64)
and `scripts/build_kit_local.sh linux-x64` builds the Linux kit in an Ubuntu
24.04 container (podman), both from a clean worktree of HEAD into `dist/`;
`scripts/build_appimage.sh` then wraps the Linux kit in an AppImage. On a
Mac: `scripts/package_setup_kit.sh macos-arm64` (bash 4+). The *Setup kit*
workflow (`.github/workflows/setup-kit.yml`) runs only when started by hand; with
a tag `vX.Y.Z` it builds all three kits and attaches them to that release.

### Prebuilt packages

`scripts/package_prebuilt_release.sh` (from the project scaffold) packages a build
made from committed `generated/` C, without PGO training. This repository does not
commit `generated/`, so there is no disc-less prebuilt or CI release path.

### Studio

Studio's current Export action still uses the old prebuilt argument contract.
Use the shared command above for optimized releases until Studio adopts the
recipe/channel interface. Its packager detection and `packaging/` warning also
need that adoption; the generated recipe is maintained configuration, not a
forked packager.

## Repository layout

| Path | Contents |
|---|---|
| `game.toml`, `seeds/`, `aot/`, `mods/` | Title configuration, seeds, AOT profile, mods |
| `symbols.toml` | Progressive symbol map |
| `psxrecomp/`, `recomp-ui/` | Framework submodules |
| `menu/` | Start menu, also inside the game and in the app |
| `android/` | Android app |
| `tools/` | Track editor (`tools/mmtrack/`), app builder and helper scripts ([list](tools/README.md)) |
| `docs/` | Guides |
| `scripts/` | Release and kit packaging |
| `assets/` | App icon, logo (`assets/logo/`) |

### Symbols

`symbols.toml` → `python3 tools/sync_symbols.py` → `psx_symbols.h` (`PSX_FN_*`).
See `psxrecomp/docs/SYMBOLS.md`.

### Framework pins

- Submodule gitlinks (`psxrecomp`, optional `recomp-ui`, nested `recomp-net`)
  are authoritative.
- `framework_pins.txt` is an optional scaffold snapshot; release CI logs SHAs
  with `record_pins.sh` but builds whatever the gitlinks resolve to.
- Bump submodules deliberately: do not float on `main`/`master` in release CI.

### Icon and box art

- Logo and app icon: original artwork made for this project (chip with a tiny
  racer on a track), not taken from the game. Sources in `assets/logo/`
  (`icon.svg`, `banner.svg`, `social.svg`; text converted to paths).
- The app icon `assets/psxrecomp.ico` / `.png` / `.svg` is rendered from
  `icon.svg`. Windows builds embed it via `APP_ICON`; Linux uses the PNG as
  window and desktop icon.
- `assets/logo/social-preview.png` is meant for GitHub's social preview
  (Settings → General).
- Optional box art under `launcher_assets/img/` may come from
  [libretro-thumbnails](https://github.com/libretro-thumbnails/libretro-thumbnails)
  (`Named_Boxarts`); see `BOXART_SOURCE.txt` when present.

## Legal

- You must own the original game.
- Disc images under `disc/` are gitignored and must never be committed.
- Retail BIOS dumps are not redistributed and no C derived from one may be
  committed; releases run on the bundled MIT OpenBIOS.
- `generated/` (the recompiled game C) is **not** committed: it is derived from
  the copyrighted disc. This repository holds only configuration (game.toml,
  seeds, AOT profile, mods) and the framework. On first start the setup wizard
  asks for your own disc, generates the game C locally and rebuilds; developers
  run `psxrecomp_cli.py generate` themselves.
- This is a fan project, not affiliated with or endorsed by Codemasters.
  Micro Maniacs is a trademark of its respective owner.

<!-- retcomm-readme-raid -->
---

<p align="center">
  <sub><b>R.A.I.D. — Retro AI Development</b> · a Discord for AI-assisted retro reverse-engineering, decomp &amp; recomp</sub>
</p>

<p align="center">
  <a href="https://discord.gg/Ad9BwSzctP"><img src=".github/raid-discord.png" alt="Join the Retro AI Development (R.A.I.D.) Discord" width="200"></a>
</p>
<!-- /retcomm-readme-raid -->
