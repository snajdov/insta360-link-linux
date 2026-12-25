#!/bin/sh
# Verify the installed copy works from outside the source tree.
set -eu
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export HOME="$work/Test User"
export XDG_DATA_HOME="$HOME/Local Data"
export XDG_CONFIG_HOME="$HOME/Preferences"
unset DBUS_SESSION_BUS_ADDRESS
mkdir -p "$HOME"
bash install.sh --no-deps
bin="$HOME/.local/bin/link-controller"
desktop="${XDG_DATA_HOME:-$HOME/.local/share}/applications/link-controller-linux.desktop"
test -f "$desktop"
grep -Fxq 'Icon=io.github.snajdov.LinkController' "$desktop"
icon="$XDG_DATA_HOME/icons/hicolor/scalable/apps/io.github.snajdov.LinkController.svg"
expected=$(sha256sum < resources/icons/io.github.snajdov.LinkController.svg)
actual=$(sha256sum < "$icon")
test "$actual" = "$expected"
test -x "$XDG_DATA_HOME/link-controller-linux/build/link-sdk"
if command -v desktop-file-validate >/dev/null; then desktop-file-validate "$desktop"; fi
(cd / && "$bin" --check)
bash install.sh --no-deps
"$bin" --uninstall
test ! -e "$desktop"
test ! -L "$bin"
test ! -L "$icon"
test ! -e "$icon"
