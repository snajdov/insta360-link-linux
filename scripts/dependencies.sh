#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
source /etc/os-release
case " $ID ${ID_LIKE:-} " in
  *" debian "*|*" ubuntu "*) family=apt ;;
  *" fedora "*) family=dnf ;;
  *" arch "*) family=pacman ;;
  *) echo "No package recipe for $ID. Install the dependencies in README.md, then rerun ./install.sh." >&2; exit 1 ;;
esac

run() {
    printf '  %s\n' "$*"
    if [[ $EUID == 0 ]]; then "$@"; else sudo "$@"; fi
}
if [[ ${1:-} == --yes ]]; then
    yes=(-y)
else
    yes=()
fi
case "$family" in
  apt)
    run apt-get update
    svg=libqt6svg6
    if apt-cache show qt6-svg-plugins 2>/dev/null | grep -q '^Package:'; then svg=qt6-svg-plugins; fi
    run apt-get install "${yes[@]}" --no-install-recommends ca-certificates git make g++ python3 python3-pyqt6 "$svg" qt6-qpa-plugins qt6-wayland ffmpeg
    ;;
  dnf)
    media=()
    if ! command -v ffmpeg >/dev/null; then media=(ffmpeg-free); fi
    run dnf install "${yes[@]}" ca-certificates git-core make gcc-c++ python3 python3-pyqt6 qt6-qtsvg qt6-qtwayland "${media[@]}"
    ;;
  pacman)
    options=()
    if [[ ${1:-} == --yes ]]; then options=(--noconfirm); fi
    run pacman -S --needed "${options[@]}" ca-certificates git make gcc python python-pyqt6 qt6-svg qt6-wayland ffmpeg
    ;;
esac
