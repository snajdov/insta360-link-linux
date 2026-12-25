#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Install one self-contained application directory, launcher and desktop entry."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share')
APP = DATA/'link-controller-linux'
BIN = Path.home()/'.local/bin/link-controller'
DESKTOP = DATA/'applications/link-controller-linux.desktop'
MARKER = '.link-controller-install'
# Explicit manifest keeps user files and Python caches out of the install.
FILES = (
    'link-controller', 'LICENSE', 'scripts/install.py',
    'build/link-sdk', 'sdk/UVCCamera_Linux/bin/libUVCCamera.so',
    'resources/style.qss', 'resources/icons/link.svg',
    'resources/icons/down.svg', 'resources/icons/camera.svg',
    'src/link_controller/__init__.py', 'src/link_controller/__main__.py',
    'src/link_controller/paths.py', 'src/link_controller/controller.py',
    'src/link_controller/transport.py', 'src/link_controller/widgets.py',
)


def desktop_entry():
    executable = str(APP/'link-controller')
    # Escape the Exec field's quoted argument, then the desktop entry string.
    for char in ('\\', '"', '`', '$'):
        executable = executable.replace(char, '\\'+char)
    executable = executable.replace('\\', '\\\\').replace('%','%%')
    icon = str(APP/'resources/icons/link.svg').replace('\\','\\\\')
    return f"""[Desktop Entry]
Type=Application
Name=Link Controller for Linux
Comment=Control an Insta360 Link 2 Pro
Exec="{executable}"
Icon={icon}
Terminal=false
StartupNotify=false
StartupWMClass=link-controller-linux
Categories=AudioVideo;Video;
Keywords=Insta360;Webcam;Gimbal;
"""


def owned():
    return APP.is_dir() and not APP.is_symlink() and (APP/MARKER).is_file()


def uninstall():
    if not owned():
        raise SystemExit('No managed installation found for this user.')
    if BIN.is_symlink() and BIN.readlink()==APP/'link-controller':
        BIN.unlink()
    if DESKTOP.is_file() and DESKTOP.read_text()==desktop_entry():
        DESKTOP.unlink()
    shutil.rmtree(APP)
    print('Removed Link Controller. Your preferences and camera presets were kept.')


def install():
    if APP.is_symlink() or (APP.exists() and not owned()):
        raise SystemExit(f'Refusing to replace an unmanaged directory: {APP}')
    if (BIN.is_symlink() or BIN.exists()) and not (
            BIN.is_symlink() and BIN.readlink()==APP/'link-controller'):
        raise SystemExit(f'Another command exists at {BIN}. Move it aside before installation.')
    if DESKTOP.is_symlink() or (DESKTOP.exists() and
            'Name=Link Controller for Linux\n' not in DESKTOP.read_text()):
        raise SystemExit(f'Unrecognized launcher at {DESKTOP}')
    for directory in (DATA, BIN.parent, DESKTOP.parent):
        directory.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=DATA) as work:
        staged = Path(work)/'app'
        for item in FILES:
            dest = staged/item
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT/item,dest)
        (staged/'link-controller').chmod(0o755)
        (staged/MARKER).touch()
        subprocess.run([staged/'link-controller','--check'],check=True)
        old = Path(work)/'previous'
        if owned():
            APP.rename(old)
        try:
            staged.rename(APP)
        except OSError:
            if old.exists():
                old.rename(APP)
            raise
    if not BIN.is_symlink():
        BIN.symlink_to(APP/'link-controller')
    DESKTOP.write_text(desktop_entry())
    print(f'Installed. Open Link Controller for Linux from your application menu or run\n  "{BIN}"')


if __name__=='__main__':
    if os.geteuid()==0 or not DATA.is_absolute() or '\n' in str(DATA):
        raise SystemExit('Use a regular desktop account with an absolute data directory.')
    if sys.argv[1:]==['--uninstall']:
        uninstall()
    elif len(sys.argv)==1:
        install()
    else:
        raise SystemExit('Usage: install.py [--uninstall]')
