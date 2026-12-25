# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from link_controller.models import MODELS, usb_product


class DetectionTests(unittest.TestCase):
    def test_usb_allowlist(self):
        with TemporaryDirectory() as work:
            node=Path(work)
            (node/'device').mkdir()
            self.assertIsNone(usb_product(node))
            (node/'idVendor').write_text('2e1a\n')
            for pid in (0x4c01,0x4c03,0x4c04,0x4c05,0x4c06):
                (node/'idProduct').write_text(f'{pid:04x}\n')
                self.assertEqual(usb_product(node),pid)
                self.assertEqual(MODELS[pid].experimental,pid!=0x4c06)
            for unknown in ('4c02','ffff','invalid'):
                (node/'idProduct').write_text(unknown)
                self.assertIsNone(usb_product(node))
            (node/'idProduct').write_text('4c06')
            (node/'idVendor').write_text('1234')
            self.assertIsNone(usb_product(node))
