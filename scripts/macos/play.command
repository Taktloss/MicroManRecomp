#!/bin/sh
# Micro Maniacs on macOS (double-click in Finder). Build first: see README, "macOS".
# SDL_JOYSTICK_MFI=0: Apple's GameController layer does not report a wired Xbox pad
# to SDL; SDL's IOKit driver does. Set p1_device = "auto" in build-release/settings.toml
# to play with a controller. Put your disc image in disc/ (or pass DISC=...).
cd "$(dirname "$0")/../.." || exit 1
DISC="${DISC:-$(ls disc/*.cue 2>/dev/null | head -1)}"
[ -n "$DISC" ] || { echo "No .cue in disc/"; exit 1; }
SDL_JOYSTICK_MFI=0 exec ./build-release/Micro_Maniacs__Recompiled --no-launcher \
  --game game.toml --disc "$DISC"
