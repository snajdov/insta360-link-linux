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
THEME = DATA/'icons/hicolor'
# Avoid KDE falling back to the generic 'link' icon at a hyphen.
ICON = THEME/'scalable/apps/io.github.snajdov.LinkController.svg'
ICON_RESOURCE = f'resources/icons/{ICON.name}'
MARKER = '.link-controller-install'
# Explicit manifest keeps user files and Python caches out of the install.
FILES = (
    'link-controller', 'LICENSE', 'scripts/install.py',
    'build/link-sdk', 'sdk/UVCCamera_Linux/bin/libUVCCamera.so',
    'resources/style.qss', ICON_RESOURCE,
    'resources/icons/down.svg', 'resources/icons/camera.svg',
    'src/link_controller/__init__.py', 'src/link_controller/__main__.py',
    'src/link_controller/models.py', 'src/link_controller/paths.py', 'src/link_controller/controller.py',
    'src/link_controller/transport.py', 'src/link_controller/widgets.py',
    'src/link_controller/virtual_camera.py',
)


def desktop_entry():
    executable = str(APP/'link-controller')
    # Escape the Exec field's quoted argument, then the desktop entry string.
    for char in ('\\', '"', '`', '$'):
        executable = executable.replace(char, '\\'+char)
    executable = executable.replace('\\', '\\\\').replace('%','%%')
    return f"""[Desktop Entry]
Type=Application
Name=Link Controller for Linux
Comment=Control an Insta360 Link webcam
Exec="{executable}"
Icon={ICON.stem}
Terminal=false
StartupNotify=false
StartupWMClass=link-controller-linux
Categories=AudioVideo;Video;
Keywords=Insta360;Webcam;Gimbal;
"""


def owned():
    return APP.is_dir() and not APP.is_symlink() and (APP/MARKER).is_file()


def refresh_icons():
    """Refresh user icons without requiring desktop utilities on headless systems."""
    def run(tool, *args):
        if shutil.which(tool):
            try:
                subprocess.run([tool, *args], check=True, timeout=15)
            except (OSError, subprocess.SubprocessError) as error:
                print(f'Could not refresh icons with {tool}: {error}', file=sys.stderr)

    if THEME.is_dir():
        # Theme loaders watch this directory even when only a symlink target changed.
        os.utime(THEME, None)
        run('gtk-update-icon-cache', '-f', '-t', str(THEME))

    version = os.environ.get('KDE_SESSION_VERSION')
    if version in ('5', '6') and os.environ.get('DBUS_SESSION_BUS_ADDRESS'):
        run(f'kbuildsycoca{version}', '--noincremental')
        # Plasma caches rendered icons separately for each KIconLoader group.
        for group in range(6):
            run('dbus-send', '--session', '--type=signal', '/KIconLoader',
                'org.kde.KIconLoader.iconChanged', f'int32:{group}')


def uninstall():
    if not owned():
        raise SystemExit('No managed installation found for this user.')
    if BIN.is_symlink() and BIN.readlink()==APP/'link-controller':
        BIN.unlink()
    if ICON.is_symlink() and ICON.readlink()==APP/ICON_RESOURCE:
        ICON.unlink()
    # Allow uninstalling the original absolute-path launcher before upgrading.
    legacy = str(APP/'resources/icons/link.svg').replace('\\','\\\\')
    entries = (desktop_entry(), desktop_entry().replace(f'Icon={ICON.stem}', f'Icon={legacy}'))
    if DESKTOP.is_file() and DESKTOP.read_text() in entries:
        DESKTOP.unlink()
    shutil.rmtree(APP)
    refresh_icons()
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
    if (ICON.is_symlink() or ICON.exists()) and not (
            ICON.is_symlink() and ICON.readlink()==APP/ICON_RESOURCE):
        raise SystemExit(f'Unrecognized application icon at {ICON}')
    for directory in (DATA, BIN.parent, DESKTOP.parent, ICON.parent):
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
    if not ICON.is_symlink():
        ICON.symlink_to(APP/ICON_RESOURCE)
    DESKTOP.write_text(desktop_entry())
    refresh_icons()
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
