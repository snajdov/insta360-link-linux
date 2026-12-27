# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
from PyQt6.QtCore import QObject, QProcess, QTimer, pyqtSignal
from PyQt6.QtGui import QImage

from .paths import SDK_HELPER

MODE_ERRORS = {
    7: 'Camera is parked. Start preview before enabling AI Tracking.',
    8: 'AI Tracking was not confirmed. Start a video stream and try again.',
    9: 'Standard mode was not confirmed. Check the preview and try again.',
}

def records(data):
    for line in data.decode(errors='replace').splitlines():
        if line.startswith('@'):
            yield line[1:].split()

def settings(data):
    state = {'format': [], 'choice': []}
    for key,*values in records(data):
        if key=='firmware':
            state[key]=' '.join(values)
        elif key in ('format','choice'):
            item = tuple(map(int,values))
            if item not in state[key]: state[key].append(item)
        else:
            state[key]=list(map(int,values))
    return state

class Camera(QObject):
    position = pyqtSignal(dict)
    changed = pyqtSignal(dict)
    error = pyqtSignal(str)
    path = ''

    def __init__(self):
        super().__init__()
        self.pending = {}
        self.before_desk = None
        self.process = QProcess(self)
        self.process.finished.connect(self.finished)
        self.settled = QTimer(self)
        self.settled.setSingleShot(True)
        self.settled.timeout.connect(self.read_after_motion)
        self.heartbeat = QTimer(self)
        self.heartbeat.setInterval(90)
        self.heartbeat.timeout.connect(lambda: self.process.write(b'+'))
        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self.process.kill)
        self.process.errorOccurred.connect(self.failed)
        self.active = None

    def failed(self,why):
        if why == QProcess.ProcessError.FailedToStart:
            self.active = None
            self.heartbeat.stop()
            self.timeout.stop()
            self.error.emit('SDK helper unavailable. Reinstall the app or run make in the project folder.')

    def read_after_motion(self):
        if self.path and not self.active:
            self.request('position')

    def stop_motion(self):
        self.pending.pop('drive',None)
        if self.active=='drive' and self.heartbeat.isActive():
            self.heartbeat.stop()
            self.process.closeWriteChannel()
            self.timeout.start(2000)

    def request(self,key,*args):
        if key in ('mode','privacy','wake','pt','drive','scan'):
            self.settled.stop()
            self.stop_motion()
        self.pending[key]=args
        self.next()

    def mode_args(self,args):
        # Resolve at dispatch time so a quick return to Standard waits for
        # the previous command's hardware snapshot.
        if args==(0,) and self.before_desk:
            return (0,*self.before_desk)
        return args

    def next(self):
        if self.active or not self.pending: return
        self.active = next(iter(self.pending))
        args = self.pending.pop(self.active)
        if self.active=='mode':
            args=self.mode_args(args)
        cmd = [] if self.active=='scan' else [self.path]
        if args or self.active=='position': cmd.extend([self.active,*map(str,args)])
        if self.active=='drive':
            self.heartbeat.start()
        else:
            self.timeout.start(8000)
        self.process.start(str(SDK_HELPER),cmd)

    def finished(self,code,status):
        self.timeout.stop()
        self.heartbeat.stop()
        data = bytes(self.process.readAllStandardOutput())
        self.process.readAllStandardError()
        key,self.active = self.active,None
        if key=='mode' and status==QProcess.ExitStatus.NormalExit and code in MODE_ERRORS:
            # Keep newer requests (especially Privacy) queued during confirmation.
            if 'mode' not in self.pending and 'privacy' not in self.pending:
                self.error.emit(MODE_ERRORS[code])
            self.request('read')
        elif code or status==QProcess.ExitStatus.CrashExit:
            self.pending.clear()
            if key in ('scan','read') or code==3:
                self.path=''
                self.before_desk=None
                self.changed.emit({})
                self.error.emit('Cannot read camera. Check USB and video device permissions.')
            else:
                self.error.emit('Could not save your current framing. DeskView was not started.'
                                if key=='mode' and code==5 else
                                'Could not confirm the previous position and zoom. Check the camera view.'
                                if key=='mode' and code==6 else
                                'Camera is still parked. Close other camera apps and try waking it again.'
                                if key=='wake' else f'Camera rejected {key}. Refreshing settings…')
                self.request('read')
        elif key=='scan':
            previous_path=self.path
            nodes = [path for tag,path in records(data) if tag=='device']
            self.path=''
            for node in nodes:
                index = Path('/sys/class/video4linux')/Path(node).name/'index'
                try:
                    capture = not index.exists() or index.read_text().strip()=='0'
                except OSError:
                    continue
                if capture:
                    self.path=node
                    break
            if self.path!=previous_path: self.before_desk=None
            if self.path: self.request('read')
            else: self.changed.emit({})
        elif key=='drive':
            # The motor can coast for a few frames after Stop.
            if not self.pending: self.settled.start(220)
        elif key=='position':
            if not self.pending: self.position.emit(settings(data))
        elif key=='read':
            if self.pending:
                self.pending['read']=()
            else:
                state=settings(data)
                if 'mode' in state and state['mode']!=[6]:
                    self.before_desk=None
                self.changed.emit(state)
        elif key in ('wake','mode','privacy','audio','af','ae','awb','gestures','group','f2','f5'):
            if key=='mode':
                report=settings(data)
                if 'before' in report:
                    self.before_desk=tuple(report['before'])
            self.request('read')
        self.next()

class Video(QObject):
    image = pyqtSignal(QImage)
    jpeg = pyqtSignal(bytes)
    error = pyqtSignal(str)
    process = None

    def start(self,path,fmt):
        self.stop()
        w,h,fps = fmt
        self.buffer = bytearray()
        p = self.process = QProcess(self)
        p.readyReadStandardOutput.connect(self.consume)
        p.finished.connect(self.ended)
        p.errorOccurred.connect(self.failed)
        p.start('ffmpeg',['-nostdin','-loglevel','error','-f','v4l2','-input_format','mjpeg',
                          '-video_size',f'{w}x{h}','-framerate',str(fps),'-i',path,
                          '-c:v','copy','-f','mjpeg','pipe:1'])
        QTimer.singleShot(6000,lambda: self.check(p))

    def check(self,p):
        if p is self.process and not self.received:
            self.error.emit('No frames received. Try another format or close other camera apps.')

    received = False

    def failed(self,why):
        if why==QProcess.ProcessError.FailedToStart:
            self.error.emit('Install FFmpeg to use live preview.')

    def consume(self):
        self.buffer.extend(self.process.readAllStandardOutput().data())
        end = self.buffer.rfind(b'\xff\xd9')
        if end<0:
            if len(self.buffer)>32000000: self.buffer.clear()
            return
        start = self.buffer.rfind(b'\xff\xd8',0,end)
        if start>=0:
            jpeg=bytes(self.buffer[start:end+2])
            frame=QImage.fromData(jpeg,'JPEG')
            if not frame.isNull():
                self.received=True
                self.jpeg.emit(jpeg)
                self.image.emit(frame)
        del self.buffer[:end+2]

    def ended(self,*args):
        if self.process:
            self.error.emit('Preview unavailable. Close other camera apps or try a different format.')

    def stop(self):
        self.received=False
        p,self.process=self.process,None
        if p:
            p.readyReadStandardOutput.disconnect()
            p.kill()
            p.waitForFinished(1200)
            p.deleteLater()
