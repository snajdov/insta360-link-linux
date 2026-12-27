# SPDX-License-Identifier: GPL-3.0-or-later
"""Optional local V4L2 output fed by the same JPEGs as the preview."""
from pathlib import Path
from shlex import join
from shutil import which

from PyQt6.QtCore import QObject, QProcess, QTimer, pyqtSignal
from PyQt6.QtWidgets import QMessageBox

LABEL = 'Link Virtual Camera'
VIRTUAL_NODES = Path('/sys/devices/virtual/video4linux')


def output_device():
    # Never guess a /dev/video number or take over another app's loopback.
    for node in VIRTUAL_NODES.glob('video[0-9]*'):
        try:
            if (node/'name').read_text().strip() == LABEL:
                device = Path('/dev')/node.name
                if device.is_char_device():
                    return device
        except OSError:
            continue
    return None


def setup_command():
    if Path('/sys/module/v4l2loopback').exists():
        # Avoid unloading a module that OBS or another app may be using.
        return ['v4l2loopback-ctl', 'add', '-x', '1', '-n', LABEL]
    return ['modprobe', 'v4l2loopback', 'devices=1', 'exclusive_caps=1', f'card_label={LABEL}']


def offer_setup(parent):
    """Load only a system-provided driver, only after explicit approval."""
    args = setup_command()
    executable = which(args[0], path='/usr/sbin:/usr/bin:/sbin:/bin')
    pkexec = which('pkexec', path='/usr/bin:/bin')
    dialog = QMessageBox(parent)
    dialog.setWindowTitle(LABEL)
    dialog.setText('Set up Link Virtual Camera')
    dialog.setInformativeText(
        'This creates a local video device for this boot. Starting the virtual camera '
        'makes your video available to local camera apps. Audio stays separate.\n\n'
        'Setup requires administrator authorization and the v4l2loopback driver. '
        'You can also run this command in a terminal and try again.\n\nsudo ' + join(args))
    dialog.setStandardButtons(QMessageBox.StandardButton.Cancel)
    if not (pkexec and executable):
        dialog.exec()
        return
    setup = dialog.addButton('Set up device', QMessageBox.ButtonRole.AcceptRole)
    dialog.exec()
    if dialog.clickedButton() != setup:
        return
    process = QProcess(parent)
    def done(code, status):
        if code or status != QProcess.ExitStatus.NormalExit:
            parent.notify('Setup failed or cancelled. Check v4l2loopback installation in the README.')
        else:
            parent.notify('Setup complete. Click Virtual camera to start sharing.')
        process.deleteLater()
    process.finished.connect(done)
    process.start(pkexec, [executable, *args[1:]])


class VirtualCamera(QObject):
    live = pyqtSignal()
    error = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.process = None
        self.frames = 0
        self.ready = False
        self.watchdog = QTimer(self)
        self.watchdog.setSingleShot(True)
        self.watchdog.timeout.connect(lambda: self.fail('Virtual camera stalled. Try 1080p at 30 fps.'))

    def start(self, device, fps):
        self.stop()
        p = self.process = QProcess(self)
        p.readyReadStandardOutput.connect(self.progress)
        p.setStandardErrorFile(QProcess.nullDevice())
        p.finished.connect(self.ended)
        p.errorOccurred.connect(self.failed)
        self.watchdog.start(8000)
        p.start('ffmpeg', [
            '-nostdin', '-loglevel', 'error', '-progress', 'pipe:1', '-stats_period', '0.5',
            '-f', 'mjpeg', '-framerate', str(fps), '-probesize', '32', '-threads', '2',
            '-i', 'pipe:0', '-an', '-c:v', 'rawvideo', '-pix_fmt', 'yuv420p',
            '-threads', '2', '-f', 'v4l2', str(device),
        ])

    def send(self, jpeg):
        p = self.process
        # Drop frames instead of queuing a delayed feed if the encoder falls behind.
        if p and p.state()==QProcess.ProcessState.Running and p.bytesToWrite()==0:
            p.write(jpeg)

    def progress(self):
        p = self.sender()
        while p is self.process and p.canReadLine():
            line = bytes(p.readLine()).strip()
            if line.startswith(b'frame=') and int(line[6:]) > self.frames:
                self.frames = int(line[6:])
                self.watchdog.start(5000)
                if not self.ready:
                    self.ready = True
                    self.live.emit()

    def ended(self, *args):
        if self.sender() is self.process:
            self.fail('Virtual camera unavailable. Close other writers and check device permissions.')

    def failed(self, reason):
        if self.sender() is self.process and reason==QProcess.ProcessError.FailedToStart:
            self.fail('Install FFmpeg to use the virtual camera.')

    def fail(self, message):
        self.stop()
        self.error.emit(message)

    def stop(self):
        self.watchdog.stop()
        self.frames = 0
        self.ready = False
        p,self.process = self.process,None
        if p:
            p.kill()
            p.waitForFinished(1200)
            p.deleteLater()
