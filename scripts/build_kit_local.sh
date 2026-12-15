#!/usr/bin/env bash
# Build a self-compile kit on this Linux machine, from a clean checkout of
# HEAD (a temporary git worktree; submodules cloned from the local ones), so
# nothing disc-derived or local (generated/, saves, captures) can be packaged.
#
# Usage (repo root):
#   scripts/build_kit_local.sh windows-x64
#     Cross-builds with psxrecomp/cmake/toolchain-mingw-w64.cmake (Fedora:
#     mingw64-gcc-c++, mingw64-winpthreads-static), statically linked, stripped.
#   scripts/build_kit_local.sh linux-x64
#     Builds inside an Ubuntu 24.04 container (podman), as the old CI job did,
#     so the kit runs on glibc 2.39 and newer rather than on this host's glibc.
#
# The zip lands in dist/. Upload it with:
#   gh release upload vX.Y.Z dist/MicroManiacsRecomp-X.Y.Z-<artifact>.zip
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ARTIFACT="${1:?usage: $0 windows-x64|linux-x64}"
cd "${ROOT}"
mkdir -p dist
WT="$(mktemp -d "${TMPDIR:-/tmp}/mmr-kit.XXXXXX")"
cleanup() { git -C "${ROOT}" worktree remove --force "${WT}" 2>/dev/null || rm -rf "${WT}"; }
trap cleanup EXIT

git worktree add -q --detach "${WT}" HEAD
local_submodules() {   # $1 = superproject dir, $2 = matching dir in ROOT
  local sup="$1" src="$2"
  git -C "${sup}" submodule init -q
  git -C "${sup}" config -f .gitmodules --get-regexp '^submodule\..*\.path$' |
  while read -r key path; do
    name="${key#submodule.}"; name="${name%.path}"
    git -C "${sup}" config "submodule.${name}.url" "${src}/${path}"
  done
  git -C "${sup}" -c protocol.file.allow=always submodule update -q
}
local_submodules "${WT}" "${ROOT}"
local_submodules "${WT}/psxrecomp" "${ROOT}/psxrecomp"
cd "${WT}"
SDL3_SRC="${WT}/.cache/sdl3-src"
bash psxrecomp/tools/ci/prefetch_sdl3.sh --out-dir "${SDL3_SRC}" >/dev/null

case "${ARTIFACT}" in
windows-x64)
  TC="${WT}/psxrecomp/cmake/toolchain-mingw-w64.cmake"
  STATIC="-static -static-libgcc -static-libstdc++"
  cmake -S psxrecomp/recompiler -B build-recompiler -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_TOOLCHAIN_FILE="${TC}" -DCMAKE_EXE_LINKER_FLAGS="${STATIC}"
  cmake --build build-recompiler --target psxrecomp-game psxrecomp-bios
  cmake -S . -B build-ci -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_TOOLCHAIN_FILE="${TC}" \
    -DPSX_SETUP_WIZARD=ON -DPSXRECOMP_FORCE_SETUP_HOST=ON -DPSX_SDL_BACKEND=SDL3 \
    -DGLSLC_EXE="$(command -v glslc)" -DFETCHCONTENT_SOURCE_DIR_SDL3="${SDL3_SRC}" \
    | tee build-ci-configure.log
  grep -q "setup host (no game C" build-ci-configure.log
  cmake --build build-ci
  x86_64-w64-mingw32-strip build-ci/Micro_Maniacs__Recompiled.exe \
    build-recompiler/psxrecomp-game.exe build-recompiler/psxrecomp-bios.exe
  SKIP_BUILD=1 bash scripts/package_setup_kit.sh windows-x64
  EXE='Micro_Maniacs__Recompiled.exe'
  ;;
linux-x64)
  podman run --rm -v "${WT}:/src:Z" -w /src docker.io/library/ubuntu:24.04 bash -euc '
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y -qq --no-install-recommends \
      build-essential cmake ninja-build pkg-config python3 rsync git ca-certificates \
      libgl1-mesa-dev libxtst-dev libx11-dev libxext-dev libxrandr-dev \
      libxcursor-dev libxfixes-dev libxi-dev libxss-dev libxkbcommon-dev \
      libwayland-dev wayland-protocols libdecor-0-dev \
      libasound2-dev libpulse-dev libudev-dev libvulkan-dev glslc zip unzip >/dev/null
    git config --global --add safe.directory "*"
    psxrecomp/tools/ci/build_emitters.sh --build-dir build-recompiler
    export VULKAN_SDK=/usr
    cmake -S . -B build-ci -G Ninja -DCMAKE_BUILD_TYPE=Release \
      -DPSX_SETUP_WIZARD=ON -DPSXRECOMP_FORCE_SETUP_HOST=ON -DPSX_SDL_BACKEND=SDL3 \
      -DGLSLC_EXE="$(command -v glslc)" -DFETCHCONTENT_SOURCE_DIR_SDL3=/src/.cache/sdl3-src \
      | tee build-ci-configure.log
    grep -q "setup host (no game C" build-ci-configure.log
    cmake --build build-ci
    SKIP_BUILD=1 bash scripts/package_setup_kit.sh linux-x64'
  EXE='Micro_Maniacs__Recompiled'
  ;;
*)
  echo "error: unknown artifact ${ARTIFACT} (windows-x64 or linux-x64; macOS needs a Mac)" >&2
  exit 2
  ;;
esac

# Audit as the CI did: no disc-derived or per-user files, the exe present.
Z="$(ls dist/*-"${ARTIFACT}".zip)"
python3 -c 'import sys, zipfile; print("\n".join(zipfile.ZipFile(sys.argv[1]).namelist()))' "${Z}" > kit-files.txt
if grep -E -i '^generated/|\.(cue|iso|chd)$|Track [0-9]+\)\.bin$|mods/state\.toml$|overlay_captures\.json$|^saves/' kit-files.txt; then
  echo "error: kit contains disc-derived or per-user files" >&2
  exit 1
fi
grep -qx "${EXE}" kit-files.txt
cp "${Z}" "${ROOT}/dist/"
echo "kit: ${ROOT}/dist/$(basename "${Z}")"
