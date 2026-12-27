# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from tempfile import TemporaryDirectory
from PyQt6.QtCore import QSettings
from unittest.mock import patch
from PyQt6.QtCore import QEventLoop, QTimer
from PyQt6.QtWidgets import QApplication
from link_controller.__main__ import configure_application
from link_controller.controller import Controller
from link_controller.transport import Camera, Video, settings

REPORT = b"""
@product 19462
vendor log
@pt 520000 0
@bounds -522000 522000 -324000 360000
@zoom 100 100 400 1 100
@audio 0
@noise 1
@af 1
@focus 95 0 100 1 50
@ae 1
@ev 0 -30 30 3 0
@choice 800
@shutter 800
@format 1920 1080 30
@format 1920 1080 30
@format 3840 2160 30
@mode 0
@group 0
@privacy 0 0
@ready 1
"""
app=QApplication([])
configure_application(app)

class Tests(unittest.TestCase):
    def setUp(self):
        mock=patch.object(Camera,'request')
        self.send=mock.start()
        self.addCleanup(mock.stop)
        directory=TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        prefs=QSettings(directory.name+'/test.ini',QSettings.Format.IniFormat)
        settings_patch=patch('link_controller.controller.QSettings',return_value=prefs)
        settings_patch.start()
        self.addCleanup(settings_patch.stop)
        self.win=Controller()
        self.addCleanup(self.win.close)
        self.win.sync(settings(REPORT))

    def test_desktop_identity(self):
        from scripts.install import DESKTOP, desktop_entry
        configure_application(app)
        self.assertEqual(app.desktopFileName(),DESKTOP.stem)
        self.assertEqual(app.applicationName(),DESKTOP.stem)
        self.assertIn(f'StartupWMClass={app.applicationName()}',desktop_entry().splitlines())
        self.assertIn('StartupNotify=false',desktop_entry().splitlines())

    def test_model_switching(self):
        w=self.win
        for pid,name,gimbal,cards in (
            (0x4c01,'Link',True,[]),
            (0x4c03,'Link 2C',False,['Near','Far','Live broadcast']),
            (0x4c04,'Link 2',True,['Near','Far','Live broadcast']),
            (0x4c05,'Link 2C Pro',False,['Standard','Wide','Focus','Original']),
            (0x4c06,'Link 2 Pro',True,['Standard','Wide','Focus','Original']),
        ):
            with self.subTest(name=name):
                state=settings(REPORT)
                state['product']=[pid]
                if not gimbal:
                    for key in ('pt','bounds','privacy'):
                        del state[key]
                if pid not in (0x4c04,0x4c06):
                    del state['group']
                if not cards:
                    del state['audio']
                w.sync(state)
                title='Insta360 '+name+('  ·  Experimental' if pid!=0x4c06 else '')
                self.assertEqual(w.model_label.text(),title)
                self.assertEqual(w.gimbal_panel.isHidden(),not gimbal)
                self.assertEqual(w.preset_panel.isHidden(),not gimbal)
                self.assertEqual(w.pad.isEnabled(),gimbal)
                self.assertEqual(w.privacy.isHidden(),not gimbal)
                self.assertEqual(w.rows['group'].isHidden(),'group' not in state)
                self.assertTrue(w.controls['zoom'].isEnabled())
                self.assertEqual([b.accessibleName() for b in w.pickups.buttons()
                                  if not b.isHidden()],cards)
                for i in range(len(cards)):
                    w.pickups.button(i).click()
                    self.send.assert_called_with('audio',i)
                self.assertEqual(w.modebuttons[1].text().strip(),
                                 'AI Tracking' if gimbal else 'Auto Framing')
                w.modebuttons[1].click()
                self.send.assert_called_with('mode',1 if gimbal else 7)
                w.modebuttons[6].click()
                self.send.assert_called_with('mode',6)
                w.modebuttons[0].click()
                self.assertEqual(w.restoring_view,gimbal)

    def test_presets_stay_with_model(self):
        w=self.win
        w.preset(0)
        self.assertTrue(w.prefs.contains('position0'))
        w.camera.before_desk=(900,1800,150)
        w.sync(dict(settings(REPORT),product=[0x4c04]))
        self.assertFalse(w.prefs.contains(w.preset_key(0)))
        self.assertIsNone(w.camera.before_desk)
        w.preset(0)
        self.assertTrue(w.prefs.contains('4c04/position0'))
        w.sync(settings(REPORT))
        self.assertEqual(w.preset_key(0),'position0')

    def test_firmware_missing_controls_and_gesture_master(self):
        w=self.win
        state=settings(REPORT)
        state.update(product=[0x4c04],g1=[1],f2=[1],ev=[0,-30,30,3,0])
        del state['group']
        state['mode']=[1]
        w.sync(state)
        self.assertTrue(w.rows['group'].isHidden())
        self.assertTrue(w.controls['g1'].isEnabled())
        self.assertFalse(w.controls['ev'].isEnabled())
        self.assertTrue(w.rows['f12'].isHidden())
        self.assertTrue(w.controls['temperature'].isHidden())

    def test_startup(self):
        self.send.assert_called_once_with('scan')
        self.assertIsNone(self.win.video.process)
        self.assertEqual(self.win.formats.count(),2)
        self.assertEqual(self.win.formats.currentData(),(1920,1080,30))
        self.assertFalse(self.win.controls['focus'].isEnabled())
        self.win.controls['af'].click()
        self.send.assert_called_with('af',0)
        self.assertTrue(self.win.controls['focus'].isEnabled())

    def test_pad(self):
        pad=self.win.pad
        for row,col,x,y in [(1,2,1,0),(1,0,-1,0),(0,1,0,1),(2,1,0,-1)]:
            b=pad.layout().itemAtPosition(row,col).widget()
            self.assertFalse(b.autoRepeat())
            with patch.object(self.win.camera.process,'closeWriteChannel') as stop:
                b.pressed.emit()
                self.send.assert_called_with('drive',x,y,2)
                self.win.camera.active='drive'
                self.win.camera.heartbeat.start()
                b.released.emit()
                stop.assert_called_once()
                self.assertFalse(self.win.camera.heartbeat.isActive())
                self.win.camera.active=None
                self.win.camera.timeout.stop()
        self.win.move(0,0)
        self.send.assert_called_with('pt',0,0)
        self.win.modebuttons[1].click()
        self.send.assert_called_with('mode',1)
        self.assertFalse(self.win.pad.isEnabled())

    def test_gimbal_speed(self):
        w=self.win
        self.assertEqual(w.gimbal_speed.value(),2)
        for speed in (1,6,10):
            self.send.reset_mock()
            w.gimbal_speed.setValue(speed)
            self.send.assert_not_called()
            w.move(0,1)
            self.send.assert_called_once_with('drive',0,1,speed)
        reopened=Controller()
        self.addCleanup(reopened.close)
        self.assertEqual(reopened.gimbal_speed.value(),10)
        reopened.sync(settings(REPORT))
        reopened.move(-1,0)
        self.send.assert_called_with('drive',-1,0,10)

    def test_motion_cancel(self):
        camera=self.win.camera
        camera.pending['drive']=(1,0,2)
        self.win.tabs.button(2).click()
        self.assertNotIn('drive',camera.pending)
        camera.active='drive'
        camera.heartbeat.start()
        self.win.tabs.button(1).click()
        self.assertFalse(camera.heartbeat.isActive())
        camera.active=None
        camera.timeout.stop()

    def test_pickup_cards(self):
        w=self.win
        self.assertEqual(w.pickups.checkedId(),0)
        for i in (1,2,3,0):
            w.pickups.button(i).click()
            self.send.assert_called_with('audio',i)
            self.assertEqual(w.pickups.checkedId(),i)
            self.assertEqual(w.controls['noise'].isEnabled(),i!=3)
        w.sync(settings(REPORT.replace(b'@audio 0',b'@audio 2')))
        self.assertEqual(w.pickups.checkedId(),2)
        w.sync({})
        self.assertEqual(w.pickups.checkedId(),-1)
        self.assertFalse(w.pickups.button(0).isEnabled())

    def test_transient_tracking_position_preserves_subject(self):
        w=self.win
        for mode in (1,7):
            w.sync(dict(settings(REPORT),mode=[mode]))
            self.send.reset_mock()
            w.position({'mode':[255]})
            self.send.assert_not_called()
            self.assertTrue(w.modebuttons[1].isChecked())
            w.position({'mode':[0]})
            self.send.assert_called_once_with('read')

    def finish_mode_error(self,code):
        from PyQt6.QtCore import QProcess
        camera=self.win.camera
        camera.active='mode'
        with (patch.object(camera.process,'readAllStandardOutput',return_value=b''),
              patch.object(camera.process,'readAllStandardError')):
            camera.finished(code,QProcess.ExitStatus.NormalExit)

    def test_tracking_unconfirmed_refreshes_and_explains(self):
        w=self.win
        for code,message in [(7,'parked'),(8,'not confirmed')]:
            w.modebuttons[1].click()
            self.finish_mode_error(code)
            self.assertIn(message,w.notice.text())
            self.send.assert_called_with('read')
            w.sync(settings(REPORT))
            self.assertFalse(w.modebuttons[1].isChecked())
            self.assertIsNone(w.video.process)

    def test_tracking_timeout_preserves_privacy_request(self):
        camera=self.win.camera
        camera.pending['privacy']=(1,)
        with patch.object(camera,'next'):
            self.finish_mode_error(8)
        self.assertEqual(camera.pending['privacy'],(1,))

    def test_choose_group_before_tracking(self):
        w=self.win
        w.controls['group'].activated.emit(1)
        self.send.assert_called_with('group',1)
        self.assertEqual(w.value('mode'),0)
        w.modebuttons[1].click()
        self.send.assert_called_with('mode',7)
        self.assertTrue(w.modebuttons[1].isChecked())
        self.assertFalse(w.pad.isEnabled())

    def test_switch_live_subject_both_ways(self):
        w=self.win
        w.modebuttons[1].click()
        self.send.reset_mock()
        w.controls['group'].activated.emit(1)
        w.controls['group'].activated.emit(0)
        self.assertEqual([c.args for c in self.send.call_args_list],
                         [('group',1),('mode',7),('group',0),('mode',1)])

    def test_tracking_readback_overrides_saved_default(self):
        w=self.win
        for mode,default,subject in [(7,0,1),(1,1,0),(0,1,1)]:
            state=settings(REPORT)
            state.update(mode=[mode],group=[default])
            w.sync(state)
            self.assertEqual(w.controls['group'].currentData(),subject)
            self.assertEqual(w.modebuttons[1].isChecked(),mode!=0)
        w.modebuttons[1].click()
        self.send.assert_called_with('mode',7)

    def test_wake_from_parked_camera(self):
        w=self.win
        w.sync(settings(REPORT.replace(b'@privacy 0',b'@privacy 1')))
        self.assertFalse(w.pad.isEnabled())
        self.assertTrue(w.action.isEnabled())
        with patch.object(Video,'start') as start:
            start.side_effect=lambda *_: setattr(w.video,'process',object())
            with patch.object(QTimer,'singleShot') as later:
                w.action.click()
                start.assert_called_once()
                self.assertTrue(w.waking)
                later.call_args.args[1]()
                self.send.assert_called_with('wake',0)
            w.video.process=None
        w.sync(settings(REPORT))
        self.assertFalse(w.waking)
        self.assertTrue(w.pad.isEnabled())

    def test_deskview_and_standard(self):
        w=self.win
        self.assertEqual(set(w.modebuttons),{0,1,4,6})
        w.modebuttons[6].click()
        self.send.assert_called_with('mode',6)
        self.assertTrue(w.modebuttons[6].isChecked())
        w.modebuttons[0].click()
        self.send.assert_called_with('mode',0)
        self.assertTrue(w.pad.isEnabled())

    def test_deskview_snapshot_lifetime(self):
        from PyQt6.QtCore import QProcess
        camera=self.win.camera
        def finish(key,data):
            camera.active=key
            with (patch.object(camera.process,'readAllStandardOutput',return_value=data),
                  patch.object(camera.process,'readAllStandardError')):
                camera.finished(0,QProcess.ExitStatus.NormalExit)
        finish('mode',b'@before 10800 7200 125\n')
        finish('read',REPORT.replace(b'@mode 0',b'@mode 6'))
        finish('mode',b'')  # Re-selecting DeskView must preserve the snapshot.
        self.assertEqual(camera.mode_args((0,)),(0,10800,7200,125))
        self.assertEqual(camera.mode_args((1,)),(1,))
        finish('read',REPORT)
        self.assertEqual(camera.mode_args((0,)),(0,))

    def test_deskview_flushes_zoom_before_capture(self):
        w=self.win
        self.send.reset_mock()
        w.controls['zoom'].setValue(25)
        w.modebuttons[6].click()
        self.assertFalse(w.timers['zoom'].isActive())
        self.assertEqual([call.args for call in self.send.call_args_list],
                         [('zoom',125),('mode',6)])
        w.modebuttons[0].click()
        w.apply_preview_zoom()
        self.send.assert_called_with('mode',0)

    def test_zoom_applied_once_and_reset_even_at_minimum(self):
        from PyQt6.QtGui import QImage
        w=self.win
        self.send.reset_mock()
        for _ in range(2):
            w.frame(QImage(2,2,QImage.Format.Format_RGB32))
        self.assertEqual([c.args for c in self.send.call_args_list],[('zoom',100),('position',)])
        w.reset_zoom.click()
        self.send.assert_called_with('zoom',100)
        w.position({'zoom':[120]})
        self.assertEqual(w.controls['zoom'].value(),20)
        w.reset_zoom.click()
        self.assertEqual(w.value('zoom'),100)

    def test_disconnect(self):
        self.win.controls['zoom'].setValue(50)
        self.assertEqual(self.win.value('zoom'),150)
        self.win.sync({})
        self.assertFalse(self.win.timers['zoom'].isActive())
        self.assertFalse(self.win.controls['zoom'].isEnabled())
        self.assertFalse(self.win.play.isEnabled())

    def test_virtual_missing_driver_does_not_start_video(self):
        w=self.win
        with patch('link_controller.controller.output_device',return_value=None), \
             patch('link_controller.controller.offer_setup') as setup:
            w.share.click()
            setup.assert_called_once_with(w)
        self.assertFalse(w.share.isChecked())
        self.assertIsNone(w.video.process)
        self.assertIsNone(w.output.process)

    def test_virtual_failure_keeps_independent_preview(self):
        w=self.win
        with patch.object(w.video,'stop'), patch.object(w.output,'stop'):
            w.video.process=object()
            w.share.setChecked(True)
            w.output.error.emit('Output failed')
            self.assertEqual(w.notice.text(),'Output failed')
            self.assertFalse(w.share.isChecked())
            self.assertTrue(w.formats.isEnabled())
            w.video.stop.assert_not_called()
            w.video.process=None

    def test_virtual_camera_stream(self):
        from pathlib import Path
        from PyQt6.QtCore import QProcess
        w=self.win
        loop=QEventLoop()
        errors=[]
        live=[]
        w.output.live.connect(lambda:live.append(True))
        w.output.error.connect(errors.append)
        w.video.error.connect(errors.append)
        start=QProcess.start
        with TemporaryDirectory() as work:
            target=Path(work)/'synthetic.yuv'
            target.touch()
            # FFmpeg can report progress before the first complete frame reaches disk.
            frame_bytes=320*180*3//2
            poll=QTimer()
            def check_output():
                if errors or (live and target.stat().st_size>=frame_bytes):
                    loop.quit()
            poll.timeout.connect(check_output)
            def synthetic(p,exe,args):
                if args[-1]=='pipe:1':
                    start(p,exe,['-nostdin','-loglevel','error','-re','-f','lavfi',
                                 '-i','testsrc2=size=320x180:rate=30','-c:v','mjpeg',
                                 '-threads','1','-f','mjpeg','pipe:1'])
                else:
                    self.assertEqual(args[-3:],['-f','v4l2',str(target)])
                    start(p,exe,args[:-3]+['-y','-flush_packets','1','-f','rawvideo',str(target)])
            with patch.object(QProcess,'start',synthetic), \
                 patch('link_controller.controller.output_device',return_value=target):
                w.share.click()
                poll.start(20)
                QTimer.singleShot(5000,loop.quit)
                loop.exec()
                poll.stop()
                self.assertEqual(errors,[])
                self.assertEqual(live,[True])
                self.assertTrue(w.output.ready)
                self.assertFalse(w.formats.isEnabled())
                self.assertIsNotNone(w.preview.frame)
                self.assertGreaterEqual(target.stat().st_size,frame_bytes)
                w.modebuttons[6].click()
                self.assertTrue(w.output.ready)
                w.share.click()
                self.assertIsNone(w.output.process)
                self.assertIsNone(w.video.process)
                self.assertTrue(w.notice.isHidden())
                self.assertTrue(w.formats.isEnabled())
                w.play.click()
                w.share.click()
                w.share.click()
                self.assertIsNotNone(w.video.process)
                w.share.click()
                w.privacy.click()
                self.assertIsNone(w.output.process)
                self.assertIsNone(w.video.process)
                self.assertFalse(w.share.isEnabled())

    def test_stream(self):
        video=Video()
        frames=[]
        loop=QEventLoop()
        video.image.connect(lambda im:(frames.append(im.size()),loop.quit()))
        from PyQt6.QtCore import QProcess
        start=QProcess.start
        def synthetic(p,exe,args):
            start(p,exe,['-nostdin','-loglevel','error','-re','-f','lavfi',
                         '-i','testsrc2=size=640x360:rate=10','-c:v','mjpeg',
                         '-threads','1','-f','mjpeg','pipe:1'])
        with patch.object(QProcess,'start',synthetic):
            video.start('synthetic',(640,360,10))
        QTimer.singleShot(4000,loop.quit)
        loop.exec()
        video.stop()
        self.assertTrue(frames)
        self.assertEqual(frames[0].width(),640)
