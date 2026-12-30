#!/usr/bin/env bash
# Wrap the finished Linux kit (scripts/build_kit_local.sh linux-x64) in an AppImage: no game code
# inside, so it may be passed on like the zip. Downloads nothing. Usage (repo root):
#   APPIMAGE_RUNTIME=<runtime-x86_64> scripts/build_appimage.sh [kit.zip]
# The runtime comes from github.com/AppImage/type2-runtime; its checksum is tested.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "${ROOT}"
V="$(cat VERSION)"
ZIP="${1:-dist/MicroManiacsRecomp-${V}-linux-x64.zip}"
RUNTIME="${APPIMAGE_RUNTIME:?path of runtime-x86_64}"
OUT="dist/MicroManiacsRecomp-${V}-x86_64.AppImage"
echo "2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d  ${RUNTIME}" | sha256sum -c --quiet
mkdir -p build
W="$(mktemp -d "${ROOT}/build/appimage.XXXXXX")"
trap 'rm -rf "${W}"' EXIT
A="${W}/AppDir"
mkdir -p "${A}/kit"
unzip -q "${ZIP}" -d "${A}/kit"
[[ "$(cat "${A}/kit/VERSION")" == "${V}" ]] || { echo "error: ${ZIP} is not version ${V}" >&2; exit 1; }
if [[ -d "${A}/kit/generated" ]] || find "${A}/kit" -iname '*.cue' -o -iname '*.iso' -o -iname '*.chd' -o -name 'overlay_captures.json' | grep -q .; then
  echo "error: the kit holds data of the disc" >&2; exit 1
fi
(cd "${A}/kit" && find . \( -type f -o -type l \) | sed 's|^\./||' | LC_ALL=C sort) > "${A}/kit.files"
echo "${V} $(cd "${A}/kit" && tr '\n' '\0' < ../kit.files | xargs -0 sha256sum | sha256sum | cut -c1-16)" > "${A}/kit.id"
install -m 755 packaging/appimage/AppRun "${A}/AppRun"
install -m 644 packaging/appimage/micromaniacs.desktop packaging/appimage/LICENSE-runtime.txt "${A}/"
install -m 644 assets/psxrecomp.png "${A}/micromaniacs.png"
ln -s micromaniacs.png "${A}/.DirIcon"
mksquashfs "${A}" "${W}/fs" -root-owned -noappend -comp zstd -Xcompression-level 19 -processors "${JOBS:-4}" -quiet -no-progress
cat "${RUNTIME}" "${W}/fs" > "${W}/out"
chmod 755 "${W}/out"
mv "${W}/out" "${OUT}"
ls -la "${OUT}"
sha256sum "${OUT}"
