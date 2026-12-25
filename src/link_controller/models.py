# SPDX-License-Identifier: GPL-3.0-or-later
"""Link USB product IDs from the pinned SDK's uvc_common.h."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Model:
    name: str
    gimbal: bool
    pro: bool
    experimental: bool = True


MODELS = {
    0x4c01: Model('Link', True, False),
    0x4c03: Model('Link 2C', False, False),
    0x4c04: Model('Link 2', True, False),
    0x4c05: Model('Link 2C Pro', False, True),
    0x4c06: Model('Link 2 Pro', True, True, experimental=False),
}


def usb_product(node):
    """Read only the parent USB IDs for a Linux video4linux sysfs node."""
    parent=node/'device'/'..'
    try:
        if int((parent/'idVendor').read_text(),16)==0x2e1a:
            product=int((parent/'idProduct').read_text(),16)
            if product in MODELS:
                return product
    except (OSError,ValueError):
        pass
    return None
