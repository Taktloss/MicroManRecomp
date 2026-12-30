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
#     KIT_IMAGE=<local image> takes an image that is already here instead and
#     needs no network (give LIBWEBP_SOURCE too): it has to bring g++, cmake, ninja, python3 and the
#     X11/Wayland/audio headers; Vulkan headers and glslc come from this host.
#   SDL3_TARBALL=<SDL3-x.y.z.tar.gz> saves the download of SDL3 (checksum tested),
#   LIBWEBP_SOURCE=<folder> that of libwebp (unpacked, the pinned commit).
#
# The zip lands in dist/. Upload it with:
#   gh release upload vX.Y.Z dist/MicroManiacsRecomp-X.Y.Z-<artifact>.zip
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ARTIFACT="${1:?usage: $0 windows-x64|linux-x64}"
cd "${ROOT}"
mkdir -p dist
mkdir -p build                    # on the disk, not in /tmp, which is memory
WT="$(mktemp -d "${ROOT}/build/mmr-kit.XXXXXX")"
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
if [[ -n "${SDL3_TARBALL:-}" ]]; then
  grep -q "$(sha256sum "${SDL3_TARBALL}" | cut -d' ' -f1)" psxrecomp/tools/ci/prefetch_sdl3.sh ||
    { echo "error: ${SDL3_TARBALL} is not the pinned SDL3" >&2; exit 1; }
  mkdir -p "${SDL3_SRC}"
  tar -xzf "${SDL3_TARBALL}" -C "${SDL3_SRC}" --strip-components=1
fi
bash psxrecomp/tools/ci/prefetch_sdl3.sh --out-dir "${SDL3_SRC}" >/dev/null
WEBP=()
if [[ -n "${LIBWEBP_SOURCE:-}" ]]; then
  cp -r "${LIBWEBP_SOURCE}" "${WT}/.cache/libwebp"
  WEBP=(-DFETCHCONTENT_SOURCE_DIR_PSX_LIBWEBP="${WT}/.cache/libwebp")
fi

case "${ARTIFACT}" in
windows-x64)
  TC="${WT}/psxrecomp/cmake/toolchain-mingw-w64.cmake"
  STATIC="-static -static-libgcc -static-libstdc++"
  # Libraries write the names of their sources into the exe: without the folders of this machine.
  export CFLAGS="-ffile-prefix-map=${WT}=." CXXFLAGS="-ffile-prefix-map=${WT}=."
  cmake -S psxrecomp/recompiler -B build-recompiler -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_TOOLCHAIN_FILE="${TC}" -DCMAKE_EXE_LINKER_FLAGS="${STATIC}"
  cmake --build build-recompiler --target psxrecomp-game psxrecomp-bios
  cmake -S . -B build-ci -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_TOOLCHAIN_FILE="${TC}" \
    -DPSX_SETUP_WIZARD=ON -DPSXRECOMP_FORCE_SETUP_HOST=ON -DPSX_SDL_BACKEND=SDL3 \
    -DGLSLC_EXE="$(command -v glslc)" -DFETCHCONTENT_SOURCE_DIR_SDL3="${SDL3_SRC}" \
    ${WEBP[@]+"${WEBP[@]}"} \
    | tee build-ci-configure.log
  grep -q "setup host (no game C" build-ci-configure.log
  cmake --build build-ci
  x86_64-w64-mingw32-strip build-ci/Micro_Maniacs__Recompiled.exe \
    build-recompiler/psxrecomp-game.exe build-recompiler/psxrecomp-bios.exe
  SKIP_BUILD=1 bash scripts/package_setup_kit.sh windows-x64
  EXE='Micro_Maniacs__Recompiled.exe'
  ;;
linux-x64)
  EXE='Micro_Maniacs__Recompiled'
  if [[ -n "${KIT_IMAGE:-}" ]]; then
    VK="${WT}/.cache/vulkan"
    mkdir -p "${VK}/include" "${VK}/bin" "${VK}/lib"
    cp -r /usr/include/vulkan /usr/include/vk_video "${VK}/include/"
    # glslc of this host with its own libraries: a build tool, nothing of it ships
    cp "$(readlink -f "$(command -v glslc)")" "${VK}/lib/glslc.bin"
    ldd "${VK}/lib/glslc.bin" | grep -oE '/[^ ]+' | sort -u | xargs -I{} cp -L {} "${VK}/lib/"
    printf '#!/bin/sh\nd=/src/.cache/vulkan/lib\nexec $d/ld-linux-x86-64.so.2 --library-path $d $d/glslc.bin "$@"\n' > "${VK}/bin/glslc"
    chmod +x "${VK}/bin/glslc"
    podman run --rm --network=none --entrypoint bash -v "${WT}:/src:Z" -w /src "${KIT_IMAGE}" -euc '
      git config --global --add safe.directory "*" 2>/dev/null || true
      export CMAKE_BUILD_PARALLEL_LEVEL='"${KIT_JOBS:-6}"'
      psxrecomp/tools/ci/build_emitters.sh --build-dir build-recompiler
      export VULKAN_SDK=/src/.cache/vulkan
      cmake -S . -B build-ci -G Ninja -DCMAKE_BUILD_TYPE=Release \
        -DPSX_SETUP_WIZARD=ON -DPSXRECOMP_FORCE_SETUP_HOST=ON -DPSX_SDL_BACKEND=SDL3 \
        -DGLSLC_EXE=/src/.cache/vulkan/bin/glslc -DFETCHCONTENT_SOURCE_DIR_SDL3=/src/.cache/sdl3-src \
        -DFETCHCONTENT_SOURCE_DIR_PSX_LIBWEBP=/src/.cache/libwebp \
        | tee build-ci-configure.log
      grep -q "setup host (no game C" build-ci-configure.log
      grep -q "Vulkan backend: headers" build-ci-configure.log
      cmake --build build-ci'
    SKIP_BUILD=1 bash scripts/package_setup_kit.sh linux-x64
  else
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
  fi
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
for f in menu/mm_start.cpp tools/mmtrack/__main__.py tools/mmtrack/editor/index.html tools/android_app.py; do
  grep -qx "${f}" kit-files.txt || { echo "error: ${f} is missing in the kit" >&2; exit 1; }
done
mkdir kit-audit && python3 -c 'import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "${Z}" kit-audit
if grep -rlaF -e "${ROOT}" -e "${HOME}/" kit-audit; then
  echo "error: these files of the kit name folders of this machine" >&2
  exit 1
fi
cp "${Z}" "${ROOT}/dist/"
echo "kit: ${ROOT}/dist/$(basename "${Z}")"
