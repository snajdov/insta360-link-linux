# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from unittest.mock import patch

from scripts import install


@patch('scripts.install.os.utime')
@patch('scripts.install.subprocess.run')
@patch('scripts.install.shutil.which', return_value=True)
@patch('scripts.install.THEME')
class IconRefreshTests(unittest.TestCase):
    @patch.dict('os.environ', KDE_SESSION_VERSION='6', DBUS_SESSION_BUS_ADDRESS='test')
    def test_plasma_refresh(self, theme, which, run, touch):
        install.refresh_icons()
        touch.assert_called_once_with(theme, None)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertEqual(commands[0], ['gtk-update-icon-cache', '-f', '-t', str(theme)])
        self.assertEqual(commands[1], ['kbuildsycoca6', '--noincremental'])
        self.assertEqual([cmd[-1] for cmd in commands[2:]], [f'int32:{i}' for i in range(6)])

    @patch.dict('os.environ', DBUS_SESSION_BUS_ADDRESS='')
    def test_no_session(self, theme, which, run, touch):
        install.refresh_icons()
        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args.args[0][0], 'gtk-update-icon-cache')

    def test_missing_tools(self, theme, which, run, touch):
        which.return_value = None
        install.refresh_icons()
        touch.assert_called_once_with(theme, None)
        run.assert_not_called()
