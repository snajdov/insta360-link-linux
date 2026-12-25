# SPDX-License-Identifier: GPL-3.0-or-later
"""Launch the Qt application or run the offline installation check."""
import os
import subprocess
import sys

from PyQt6.QtCore import QDir
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import QApplication

from .controller import Controller
from .paths import ICONS, RESOURCES, SDK_HELPER


def configure_application(app):
    # Match the launcher before Qt creates the first native window.
    app.setApplicationName("link-controller-linux")
    app.setDesktopFileName("link-controller-linux")
    app.setApplicationDisplayName("Link Controller for Linux")
    QDir.setSearchPaths("linkicons", [str(ICONS)])
    app.setWindowIcon(QIcon("linkicons:io.github.snajdov.LinkController.svg"))
    app.setStyle("Fusion")
    app.setStyleSheet((RESOURCES / "style.qss").read_text(encoding="utf-8"))


def main():
    check = sys.argv[1:] == ["--check"]
    if check:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        subprocess.run([SDK_HELPER, "--check"], check=True)
        devices = subprocess.check_output(
            ["ffmpeg", "-hide_banner", "-devices"], stderr=subprocess.STDOUT
        )
        if b"v4l2" not in devices:
            raise SystemExit("FFmpeg requires Video4Linux2 input support.")

    app = QApplication(sys.argv)
    configure_application(app)
    window = Controller(discover=not check)
    if check:
        for name in ("io.github.snajdov.LinkController.svg", "camera.svg", "down.svg"):
            if QPixmap(f"linkicons:{name}").isNull():
                raise SystemExit(f"Cannot load {name}. Check the Qt SVG plugin.")
        window.grab()
        window.close()
        print("Link Controller checks passed (Qt, SDK, FFmpeg/V4L2).")
        return 0

    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
