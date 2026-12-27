# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from link_controller.virtual_camera import LABEL, output_device, setup_command


class VirtualCameraTests(TestCase):
    def test_only_use_named_virtual_device(self):
        with TemporaryDirectory() as root, patch('link_controller.virtual_camera.VIRTUAL_NODES',Path(root)):
            node=Path(root)/'video43'
            node.mkdir()
            (node/'name').write_text('OBS Virtual Camera')
            with patch.object(Path,'is_char_device',return_value=True):
                self.assertIsNone(output_device())
                (node/'name').write_text(LABEL+'\n')
                self.assertEqual(output_device(),Path('/dev/video43'))
            with patch.object(Path,'is_char_device',return_value=False):
                self.assertIsNone(output_device())

    def test_loaded_driver_is_never_unloaded(self):
        with patch.object(Path,'exists',return_value=True):
            self.assertEqual(setup_command(),['v4l2loopback-ctl','add','-x','1','-n',LABEL])
        with patch.object(Path,'exists',return_value=False):
            self.assertEqual(setup_command(),['modprobe','v4l2loopback','devices=1',
                                              'exclusive_caps=1',f'card_label={LABEL}'])
