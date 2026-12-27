#!/bin/bash
# Starts the track editor (docs/strecken-editor.md) from anywhere.
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
{ out=$(python3 -m tools.mmtrack edit "$@" 2>&1 >&3); code=$?; } 3>&1
[ -n "$out" ] && printf '%s\n' "$out" >&2
if [ $code -ne 0 ] && [ ! -t 2 ] && command -v notify-send >/dev/null; then
    notify-send "Strecken-Editor" "Der Editor konnte nicht starten: ${out##*$'\n'}"
fi
exit $code
