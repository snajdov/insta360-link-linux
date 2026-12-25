#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
cd "$(dirname "$0")"
case ${1:-} in
    --uninstall) exec /usr/bin/python3 scripts/install.py --uninstall ;;
    --help|-h) echo 'Usage: ./install.sh [--no-deps | --yes | --uninstall]'; exit 0 ;;
    ''|--no-deps|--yes) ;;
    *) echo 'Unknown option. See ./install.sh --help.' >&2; exit 2 ;;
esac
if [[ $(uname -sm) != 'Linux x86_64' ]] || ! getconf GNU_LIBC_VERSION >/dev/null 2>&1; then
    echo "Insta360's Linux SDK requires an x86-64 system with glibc." >&2
    exit 1
fi
if [[ $EUID == 0 ]]; then
    echo 'Run ./install.sh as your desktop user. Only missing OS packages need elevated privileges.' >&2
    exit 1
fi

check_deps() {
    local tool
    for tool in make g++ git ffmpeg sha256sum /usr/bin/python3; do
        command -v "$tool" >/dev/null || { echo "Missing dependency: $tool"; return 1; }
    done
    QT_QPA_PLATFORM=offscreen /usr/bin/python3 - <<'PY'
try:
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtGui import QImageReader
except ImportError:
    raise SystemExit('Missing dependency: Python 3 bindings for Qt 6 (PyQt6).')
app = QApplication([])
formats = QImageReader.supportedImageFormats()
if not all(fmt in formats for fmt in (b'svg', b'jpeg')):
    raise SystemExit("Qt needs the SVG and JPEG image plugins.")
PY
}

if ! check_deps; then
    if [[ ${1:-} == --no-deps ]]; then exit 1; fi
    echo 'Installing missing system dependencies with your distribution package manager.'
    bash scripts/dependencies.sh "${1:-}"
    check_deps
fi
make install
