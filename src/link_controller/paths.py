# SPDX-License-Identifier: GPL-3.0-or-later
"""Paths shared by the checkout and per-user installation."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESOURCES = ROOT / "resources"
ICONS = RESOURCES / "icons"
SDK_HELPER = ROOT / "build" / "link-sdk"
