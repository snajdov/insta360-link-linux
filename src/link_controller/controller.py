# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
import os
from PyQt6.QtCore import Qt, QSettings, QTimer, QEvent
from PyQt6.QtGui import QIcon, QPixmap, QShortcut, QKeySequence
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QComboBox, QSizePolicy,
    QSlider, QScrollArea, QStackedWidget, QButtonGroup, QMenu, QGridLayout)
from .models import MODELS, usb_product
from .transport import Camera, Video
from .virtual_camera import VirtualCamera, output_device, offer_setup
from .widgets import PickupCard, PICKUP_MODES, CAPTURE_MODES, icon, Pad, Preview, Switch, CENTER, box, button, label, divider

# Link SDK VideoMode values. The same AI Tracking button owns both modes.
SINGLE_TRACKING = 1
GROUP_FRAMING = 7
TRACKING_MODES = (SINGLE_TRACKING, GROUP_FRAMING)
MODES = [(0,'Standard','normal'),(SINGLE_TRACKING,'AI Tracking','track'),(4,'Whiteboard','board'),
         (6,'DeskView','desk')]
LIVE_NOTICE = 'Live · Select Link Virtual Camera in your meeting app. Choose your microphone separately.'
ISO = [100,125,160,200,250,320,400,500,640,800,1000,1250,1600,2000,2500,3200]

class Controller(QWidget):
    def __init__(self, *, discover=True):
        super().__init__()
        self.setWindowTitle('Link Controller for Linux')
        self.setWindowIcon(QIcon('linkicons:io.github.snajdov.LinkController.svg'))
        self.setObjectName('root')
        self.resize(1240,790)
        self.setMinimumSize(980,640)
        self.camera,self.video=Camera(),Video()
        self.prefs=QSettings('LinkLinux','Controller')
        self.camera.changed.connect(self.sync)
        self.camera.position.connect(self.position)
        self.camera.error.connect(self.notify)
        self.video.error.connect(self.preview_error)
        self.video.image.connect(self.frame)
        self.output=VirtualCamera(self)
        self.output_started_preview=False
        self.video.jpeg.connect(self.output.send)
        self.output.live.connect(self.output_live)
        self.output.error.connect(self.output_error)
        self.model=None
        self.controls={}
        self.rows={}
        self.timers={}
        self.state={}
        self.full=False
        self.restoring_view=False
        self.waking=False
        root=QVBoxLayout(self)
        root.setContentsMargins(0,0,0,0)
        root.setSpacing(0)
        self.bar,row=box(name='bar',gap=14)
        row.setContentsMargins(24,15,24,15)
        logo=label('')
        logo.setPixmap(QPixmap('linkicons:io.github.snajdov.LinkController.svg').scaledToWidth(34,Qt.TransformationMode.SmoothTransformation))
        row.addWidget(logo)
        row.addWidget(label('Link Controller','brand'))
        row.addSpacing(14)
        self.model_label=label('','muted')
        row.addWidget(self.model_label)
        row.addStretch()
        self.status=label('','muted')
        row.addWidget(self.status)
        self.refresh=button('',self.scan,'flat','refresh','Refresh camera settings')
        row.addWidget(self.refresh)
        self.privacy=button('  Privacy',self.toggle_privacy,'','privacy','Toggle camera privacy mode')
        self.privacy.setCheckable(True)
        row.addWidget(self.privacy)
        root.addWidget(self.bar)
        self.notice=label('')
        self.notice.setStyleSheet('background:#44371b;color:#ffe091;padding:8px 24px;')
        self.notice.hide()
        root.addWidget(self.notice)
        self.message_timer=QTimer(self)
        self.message_timer.setSingleShot(True)
        self.message_timer.timeout.connect(self.notice.hide)
        body,layout=box(margin=20,gap=20)
        root.addWidget(body,1)
        left,col=box(True,gap=14)
        layout.addWidget(left,1)
        self.preview=Preview()
        col.addWidget(self.preview,1)
        stack=QVBoxLayout(self.preview)
        self.empty,center=box(True,gap=10)
        stack.addWidget(self.empty,0,CENTER)
        illustration=label('')
        illustration.setPixmap(QPixmap('linkicons:camera.svg').scaledToWidth(190,Qt.TransformationMode.SmoothTransformation))
        center.addWidget(illustration,0,CENTER)
        self.heading=label('','title')
        self.detail=label('','muted')
        center.addWidget(self.heading,0,CENTER)
        center.addWidget(self.detail,0,CENTER)
        center.addSpacing(8)
        self.action=button('',self.main_action,'primary')
        center.addWidget(self.action,0,CENTER)
        self.toolbar,tools=box(gap=8)
        col.addWidget(self.toolbar)
        self.play=button(' Preview',self.toggle_video,'','camera')
        tools.addWidget(self.play)
        self.formats=QComboBox()
        self.formats.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.formats.setMinimumWidth(112)
        self.formats.setSizePolicy(QSizePolicy.Policy.Preferred,QSizePolicy.Policy.Fixed)
        self.formats.setToolTip('Preview resolution and frame rate')
        self.formats.activated.connect(self.change_format)
        tools.addWidget(self.formats)
        self.share=button('Virtual camera',self.toggle_output)
        self.share.setCheckable(True)
        self.share.setToolTip('Share the camera feed with local apps such as Google Meet. Video only.')
        tools.addWidget(self.share)
        tools.addStretch()
        grid=button('',self.toggle_grid,'','grid','Rule of thirds')
        grid.setCheckable(True)
        tools.addWidget(grid)
        self.expand=button('',self.expand_preview,'','expand','Full screen preview (Esc to return)')
        tools.addWidget(self.expand)
        controls=(self.play,self.formats,self.share,grid,self.expand)
        height=max(control.sizeHint().height() for control in controls)
        for control in controls:
            control.setMinimumHeight(height)
        QShortcut(QKeySequence('Esc'),self,activated=self.escape)
        self.modes,modecol=box(True,'panel',18,14)
        col.addWidget(self.modes)
        modecol.addWidget(label('Camera mode','section'))
        strip,row=box(gap=8)
        modecol.addWidget(strip)
        self.modebuttons={}
        for value,text,symbol in MODES:
            item=button(' '+text,lambda _,v=value:self.set_value('mode',v),'mode',symbol)
            item.setCheckable(True)
            self.modebuttons[value]=item
            row.addWidget(item,1)
        self.modebuttons[6].setToolTip('Tilt the camera down to show your desk.')
        self.panel,side=box(True,'panel',0,0)
        layout.addWidget(self.panel)
        self.panel.setFixedWidth(352)
        tabs,row=box(gap=0)
        row.setContentsMargins(1,1,1,0)
        side.addWidget(tabs)
        self.pages=QStackedWidget()
        self.pages.currentChanged.connect(lambda _:self.camera.stop_motion())
        side.addWidget(self.pages)
        self.tabs=QButtonGroup(self)
        for i,(name,build) in enumerate([('View',self.view),('Image',self.image),
                                         ('Audio',self.audio),('Device',self.device)]):
            tab=button(name,lambda _,n=i:self.pages.setCurrentIndex(n),'tab')
            tab.setCheckable(True)
            self.tabs.addButton(tab,i)
            row.addWidget(tab,1)
            if not i: tab.setChecked(True)
            scroll=QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            page,self.col=box(True,margin=20,gap=16)
            build()
            self.col.addStretch()
            scroll.setWidget(page)
            self.pages.addWidget(scroll)
        self.tabs.button(0).setProperty('edge','left')
        self.tabs.button(self.pages.count()-1).setProperty('edge','right')
        self.sync({})
        if discover: self.scan()
        self.watcher=QTimer(self)
        self.watcher.timeout.connect(self.watch)
        if discover: self.watcher.start(2500)

    def resizeEvent(self,event):
        self.mode_labels()
        super().resizeEvent(event)

    def mode_labels(self):
        compact = self.width()<1100
        for value,title,symbol in MODES:
            if value==SINGLE_TRACKING and self.model and not self.model.gimbal:
                title='Auto Framing'
            item=self.modebuttons[value]
            item.setIcon(QIcon() if compact else icon(symbol))
            item.setText(title if compact else ' '+title)

    def view(self):
        page=self.col
        self.gimbal_panel,self.col=box(True,gap=16)
        page.addWidget(self.gimbal_panel)
        self.col.addWidget(label('Gimbal control','section'))
        self.pad=Pad(self.move,self.camera.stop_motion)
        self.col.addWidget(self.pad,0,CENTER)
        self.coords=label('','muted')
        self.col.addWidget(self.coords,0,CENTER)
        self.gimbal_speed=QSlider(Qt.Orientation.Horizontal)
        self.gimbal_speed.setAccessibleName('Gimbal speed')
        self.gimbal_speed.setToolTip('Manual pan and tilt speed, from 1 (slow) to 10 (fast)')
        self.gimbal_speed.setRange(1,10)
        self.gimbal_speed.setPageStep(1)
        self.gimbal_speed.setFixedHeight(19)
        self.gimbal_speed.setValue(self.prefs.value('gimbalSpeed',2,type=int))
        speed_label=label(f'{self.gimbal_speed.value()} / 10','value')
        self.line('Gimbal speed',speed_label)
        self.col.addWidget(self.gimbal_speed)
        self.gimbal_speed.valueChanged.connect(lambda v:speed_label.setText(f'{v} / 10'))
        self.gimbal_speed.valueChanged.connect(lambda v:self.prefs.setValue('gimbalSpeed',v))
        self.col=page
        self.slider('zoom','Zoom')
        self.reset_zoom=button('Reset zoom to 1×',self.reset_magnification,'flat')
        self.col.addWidget(self.reset_zoom)
        self.col.addWidget(divider())
        self.preset_panel,self.col=box(True,gap=16)
        page.addWidget(self.preset_panel)
        self.col.addWidget(label('Position presets','section'))
        group,row=box()
        self.presets=[]
        for i in range(3):
            b=button('',lambda _,n=i:self.preset(n))
            b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            b.customContextMenuRequested.connect(lambda pt,n=i:self.preset_menu(n,pt))
            row.addWidget(b,1)
            self.presets.append(b)
        self.col.addWidget(group)
        self.col.addWidget(divider())
        self.col=page
        self.tracking_title=label('AI tracking','section')
        self.col.addWidget(self.tracking_title)
        self.combo('group','Subject',['One person','Group'])
        self.controls['group'].setToolTip('Group automatically frames everyone the camera detects.')
        self.tracking_hint=label('','muted')
        self.tracking_hint.setWordWrap(True)
        self.col.addWidget(self.tracking_hint)
        self.combo('composition','Framing',['Off','Head','Upper body','Full body'])
        self.combo('speed','Tracking speed',['Fast','Normal','Slow'])
        self.switch('f0','AI zoom')

    def image(self):
        self.col.addWidget(label('Focus & exposure','section'))
        self.switch('af','Autofocus')
        self.slider('focus','Focus')
        self.switch('ae','Auto exposure')
        self.slider('ev','Exposure compensation')
        self.combo('shutter','Shutter speed',[])
        self.combo('iso','ISO',ISO,ISO)
        self.switch('f2','HDR')
        self.col.addWidget(divider())
        self.col.addWidget(label('Color & detail','section'))
        self.switch('awb','Auto white balance')
        for key in ['temperature','brightness','contrast','saturation','sharpness']:
            self.slider(key,key.capitalize())
        self.combo('frequency','Anti-flicker',['Off','50 Hz','60 Hz','Auto'])

    def audio(self):
        self.audio_title=label('Microphone pickup','section')
        self.col.addWidget(self.audio_title)
        self.pickups=QButtonGroup(self)
        grid=QGridLayout()
        grid.setSpacing(10)
        for i in range(len(PICKUP_MODES)):
            card=PickupCard(i)
            self.pickups.addButton(card,i)
            grid.addWidget(card,i//2,i%2)
        self.pickups.idClicked.connect(lambda i:self.set_value('audio',i))
        self.col.addLayout(grid)
        self.pickup_note=label('','muted')
        self.pickup_note.setWordWrap(True)
        self.pickup_note.setMinimumHeight(48)
        self.col.addWidget(self.pickup_note)
        self.col.addWidget(divider())
        self.switch('noise','Noise reduction')
        self.col.addWidget(divider())
        note=label('Select the camera microphone as the input in your calling or recording app.','muted')
        note.setWordWrap(True)
        self.col.addWidget(note)

    def device(self):
        self.col.addWidget(label('Gesture control','section'))
        self.switch('f4','Enable gestures')
        self.switch('g1','Palm gesture')
        self.switch('g2','L gesture')
        self.switch('g3','V gesture')
        self.col.addWidget(divider())
        self.col.addWidget(label('Video output','section'))
        self.switch('f3','Mirror horizontally')
        self.switch('f12','Mirror vertically')
        self.switch('f5','Portrait orientation')
        self.switch('level','Horizontal correction')
        self.col.addWidget(divider())
        self.col.addWidget(label('Camera information','section'))
        self.info=label('','muted')
        self.col.addWidget(self.info)

    def line(self,title,w):
        group,row=box()
        row.addWidget(label(title))
        row.addStretch()
        row.addWidget(w)
        self.col.addWidget(group)
        w.setAccessibleName(title)
        return group

    def switch(self,key,title):
        w=Switch()
        w.clicked.connect(lambda on:self.set_value(key,int(on)))
        self.controls[key]=w
        self.rows[key]=self.line(title,w)

    def combo(self,key,title,names,values=None):
        w=QComboBox()
        for i,name in enumerate(names):
            w.addItem(str(name),i if values is None else values[i])
        w.activated.connect(lambda i:self.set_value(key,w.itemData(i)))
        self.controls[key]=w
        self.rows[key]=self.line(title,w)

    def slider(self,key,title):
        value=label('—','value')
        self.rows[key]=self.line(title,value)
        w=QSlider(Qt.Orientation.Horizontal)
        w.setAccessibleName(title)
        w.setFixedHeight(19)
        w.readout=value
        w.valueChanged.connect(lambda v:self.slide(key,v))
        timer=self.timers[key]=QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(lambda:self.camera.request(key,self.value(key)))
        self.controls[key]=w
        self.col.addWidget(w)

    def slide(self,key,n):
        w=self.controls[key]
        v=w.base+n*w.step
        self.state[key][0]=v
        self.show_number(key,v)
        self.timers[key].start(100)

    def show_number(self,key,v):
        text={'zoom':f'{v/100:.2f}×','ev':f'{v/10:+.1f} EV','temperature':f'{v} K'}
        self.controls[key].readout.setText(text.get(key,str(v)))

    def value(self,key):
        return self.state.get(key,[0])[0]

    def reset_magnification(self):
        slider=self.controls['zoom']
        slider.setValue(0)
        self.timers['zoom'].stop()
        self.camera.request('zoom',slider.base)

    def set_value(self,key,v):
        if key=='mode' and v==6 and not self.has_gimbal:
            self.notify('Tilt the camera mount toward your desk manually for DeskView.')
        if key=='mode':
            self.restoring_view=self.value('mode')==6 and v==0 and self.has_gimbal
        if key=='mode' and self.timers['zoom'].isActive():
            self.timers['zoom'].stop()
            if self.value('mode')!=6:
                self.camera.request('zoom',self.value('zoom'))
        if key=='mode' and v==SINGLE_TRACKING and (not self.has_gimbal or self.value('group')):
            v=GROUP_FRAMING
        self.state[key][0]=v
        if key=='f5': self.stop_video()
        self.camera.request('gestures' if key=='f4' else key,v)
        if key=='group' and self.value('mode') in TRACKING_MODES:
            # SetDefaultTrackMode alone only changes the next session's default.
            mode=GROUP_FRAMING if v else SINGLE_TRACKING
            self.state['mode'][0]=mode
            self.camera.request('mode',mode)
        self.availability()

    @property
    def has_gimbal(self):
        return self.model is None or self.model.gimbal

    def configure_model(self):
        self.model=MODELS.get(self.value('product'))
        name=f'Insta360 {self.model.name}' if self.model else ''
        if self.model and self.model.experimental:
            name+='  ·  Experimental'
        self.model_label.setText(name)
        self.mode_labels()
        self.gimbal_panel.setVisible(self.has_gimbal)
        self.preset_panel.setVisible(self.has_gimbal)
        self.privacy.setVisible(self.has_gimbal and (not self.state or 'privacy' in self.state))
        self.tracking_title.setText('AI tracking' if self.has_gimbal else 'Auto framing')
        self.modebuttons[6].setToolTip('Tilt the camera down to show your desk.' if self.has_gimbal
                                       else 'Tilt the mount toward the desk manually.')
        self.audio_modes=PICKUP_MODES if not self.model or self.model.pro else CAPTURE_MODES
        if self.value('product')==0x4c01:
            self.audio_modes=()
        self.audio_title.setText('Microphone pickup' if self.audio_modes else 'Microphone')
        for i,card in enumerate(self.pickups.buttons()):
            card.setVisible(i<len(self.audio_modes))
            if i<len(self.audio_modes):
                card.configure(self.audio_modes)

    def availability(self):
        audio=self.state.get('audio',[-1])[0]
        valid=0<=audio<len(self.audio_modes)
        self.pickups.setExclusive(False)
        for i,card in enumerate(self.pickups.buttons()):
            card.setEnabled(valid and i<len(self.audio_modes))
            card.setChecked(valid and i==audio)
        self.pickups.setExclusive(True)
        note='Pickup modes are unavailable on this camera.' if self.state else 'Connect your camera to select a pickup mode.'
        self.pickup_note.setText(self.audio_modes[audio][2] if valid else note)
        for key,w in self.controls.items():
            active=key in self.state
            visible=active or not self.state
            self.rows[key].setVisible(visible)
            if isinstance(w,QSlider): w.setVisible(visible)
            if key=='focus': active &= 'af' in self.state and not self.value('af')
            if key=='temperature': active &= 'awb' in self.state and not self.value('awb')
            if key in ('iso','shutter'): active &= 'ae' in self.state and not self.value('ae')
            if key=='ev': active &= bool(self.value('ae')) and (self.value('product')==0x4c06 or not self.value('f2'))
            if key in ('g1','g2','g3') and 'f4' in self.state: active &= bool(self.value('f4'))
            if isinstance(w,QComboBox): active &= w.count()>0
            w.setEnabled(active)
        manual=self.has_gimbal and 'pt' in self.state and 'bounds' in self.state and not self.value('mode') and not self.value('privacy')
        if audio==3:
            self.controls['noise'].setEnabled(False)
        self.controls['noise'].setChecked(audio!=3 and bool(self.value('noise')))
        if not manual or self.waking: self.camera.stop_motion()
        self.pad.setEnabled(manual and not self.waking)
        self.reset_zoom.setVisible(not self.state or 'zoom' in self.state)
        self.reset_zoom.setEnabled('zoom' in self.state and not self.waking)
        # Retain the original on-disk order for views saved by the first release.
        for i,b in enumerate(self.presets):
            b.setEnabled(manual and 'zoom' in self.state)
            saved=self.prefs.contains(self.preset_key(i))
            b.setText(f'View {i+1}' if saved else f'+  {i+1}')
            b.setToolTip('Recall view • Right-click to replace or clear' if saved else 'Save current position and zoom')
        tracking=self.value('mode') in TRACKING_MODES
        self.tracking_hint.setVisible(not self.has_gimbal or bool(self.value('group')))
        self.tracking_hint.setText('The lens is fixed. Auto Framing uses digital cropping.' if not self.has_gimbal else
                                   'Auto-framing everyone in view.' if tracking else
                                   'Select AI Tracking to frame everyone in view.')
        for v,b in self.modebuttons.items():
            b.setEnabled('mode' in self.state and not self.value('privacy') and not self.waking)
            b.setChecked(tracking if v==SINGLE_TRACKING else self.state.get('mode')==[v])
        self.coords.setText('Pan  %.1f°     Tilt  %.1f°'%tuple(n/3600 for n in self.state['pt'])
                            if 'pt' in self.state else 'Pan  —     Tilt  —')

    def changeEvent(self,event):
        if event.type()==QEvent.Type.ActivationChange and not self.isActiveWindow():
            self.camera.stop_motion()
        super().changeEvent(event)

    def move(self,x,y):
        if x or y:
            self.camera.request('drive',x,y,self.gimbal_speed.value())
        else:
            self.state['pt']=[0,0]
            self.camera.request('pt',0,0)
            self.availability()

    def preset_key(self,i):
        pid=self.value('product')
        return f'position{i}' if pid==0x4c06 else f'{pid:04x}/position{i}'

    def preset(self,i,replace=False):
        key=self.preset_key(i)
        if replace or not self.prefs.contains(key):
            self.prefs.setValue(key,[*reversed(self.state['pt']),self.value('zoom')])
        else:
            tilt,pan,zoom=map(int,self.prefs.value(key))
            self.state['pt']=[pan,tilt]
            self.camera.request('pt',pan,tilt)
            w=self.controls['zoom']
            w.setValue((zoom-w.base)//w.step)
        self.availability()

    def preset_menu(self,i,pt):
        menu=QMenu(self)
        menu.addAction('Save current view',lambda:self.preset(i,True))
        menu.addAction('Clear view',lambda:self.prefs.remove(self.preset_key(i)))
        menu.exec(self.presets[i].mapToGlobal(pt))
        self.availability()

    def sync(self,state):
        # A settings read may finish while a slider write is still debouncing.
        if state.get('product')!=self.state.get('product'):
            self.camera.before_desk=None
            if self.video.process:
                self.stop_video()
        if state and state.get('product')==self.state.get('product'):
            for key,timer in self.timers.items():
                if timer.isActive() and key in self.state:
                    state[key]=self.state[key]
        else:
            for timer in self.timers.values(): timer.stop()
        # A gesture or another controller may override the saved subject.
        if 'group' in state and state.get('mode',[0])[0] in TRACKING_MODES:
            state['group']=[int(state['mode'][0]==GROUP_FRAMING)]
        self.state=state
        self.configure_model()
        self.restoring_view=False
        woke=self.waking
        self.waking=False
        self.refresh.setEnabled(True)
        self.status.setText('●  Connected' if state else '●  Disconnected')
        self.status.setStyleSheet('color:#63dba3' if state else '')
        self.info.setText(f"USB     {self.camera.path}\nFirmware     {state.get('firmware','—')}" if state else 'No camera connected')
        self.privacy.setEnabled('privacy' in state)
        self.privacy.setChecked(bool(self.value('privacy')))
        if not state or self.value('privacy'): self.stop_video()
        fmt=self.formats.currentData()
        self.formats.clear()
        for w,h,fps in state.get('format',[]):
            self.formats.addItem(f'{w} × {h}  ·  {fps} fps',(w,h,fps))
        if not self.formats.count(): self.formats.addItem('No formats')
        selected=fmt or (1920,1080,30)
        for i in range(self.formats.count()):
            if self.formats.itemData(i)==selected: self.formats.setCurrentIndex(i)
        shutter=self.controls['shutter']
        shutter.clear()
        for (speed,) in state.get('choice',[]): shutter.addItem(f'1/{speed} s',speed)
        for key,w in self.controls.items():
            w.blockSignals(True)
            if isinstance(w,Switch): w.setChecked(bool(self.value(key)))
            elif isinstance(w,QComboBox):
                w.setCurrentIndex(w.findData(self.value(key)) if key in state else -1)
            elif key in state:
                cur,w.base,high,step,_=state[key]
                w.step=max(1,step)
                w.setRange(0,(high-w.base)//w.step)
                w.setValue((cur-w.base)//w.step)
                self.show_number(key,cur)
            else:
                w.setValue(0)
                w.readout.setText('—')
            w.blockSignals(False)
        self.availability()
        self.placeholder()
        if woke and self.preview.frame is not None:
            self.apply_preview_zoom()


    def placeholder(self):
        connected=bool(self.state)
        enabled=bool(connected and not self.value('privacy') and self.formats.currentData())
        sharing=self.output.process is not None
        self.share.setEnabled(sharing or (enabled and not self.waking))
        self.formats.setEnabled(bool(connected and self.formats.currentData()) and not self.waking and not sharing)
        self.play.setEnabled(enabled and not self.waking)
        self.expand.setEnabled(bool(self.video.process))
        self.action.setEnabled(True)
        if not connected:
            title,sub,action='No camera connected','Connect an Insta360 Link webcam via USB.','Find camera'
        elif self.waking:
            title,sub,action='Waking camera…','Waiting for the gimbal to return.','Please wait'
            self.action.setEnabled(False)
        elif self.value('privacy'):
            title,sub,action='Camera is parked','Start preview to wake the camera and exit privacy mode.','Wake && start preview'
        elif self.video.process:
            title,sub,action='Starting preview…','Waiting for the first frame.','Cancel'
        else:
            title,sub,action='Preview is off','Start a live preview to check your framing.','Start preview'
            self.action.setEnabled(enabled)
        self.heading.setText(title)
        self.detail.setText(sub)
        self.action.setText(action)

    def main_action(self):
        if not self.state: self.scan()
        elif self.value('privacy'): self.toggle_privacy(False)
        else: self.toggle_video()

    def toggle_privacy(self,on):
        if not on:
            self.wake()
            return
        self.stop_video()
        self.set_value('privacy',1)
        self.placeholder()
        self.privacy.setEnabled(False)
        self.action.setEnabled(False)

    def wake(self):
        if self.waking: return
        self.waking=True
        self.refresh.setEnabled(False)
        self.privacy.setEnabled(False)
        self.availability()
        if not self.video.process and self.formats.currentData():
            self.toggle_video()
            # A sleeping Link wakes when a stream opens. Allow the motor time
            # to move before checking whether manual recovery is necessary.
            process=self.video.process
            def recover():
                if self.waking and self.video.process is process:
                    self.camera.request('wake',0)
            QTimer.singleShot(850,recover)
        else:
            self.camera.request('wake',0)
        self.placeholder()

    def apply_preview_zoom(self):
        if (not self.restoring_view and 'zoom' in self.state and self.state.get('mode')==[0] and not self.value('privacy')
                and not self.controls['zoom'].isSliderDown()):
            self.camera.request('zoom',self.value('zoom'))

    def toggle_output(self):
        if self.output.process:
            self.stop_output()
            return
        self.share.setChecked(False)
        device=output_device()
        if device is None:
            offer_setup(self)
            return
        if not os.access(device,os.W_OK):
            self.notify('No write access to Link Virtual Camera. Check video device permissions.')
            return
        self.output_started_preview=self.video.process is None
        if self.output_started_preview:
            self.toggle_video()
        self.share.setChecked(True)
        self.share.setText('Starting…')
        self.output.start(device,self.formats.currentData()[2])
        self.placeholder()

    def output_live(self):
        self.share.setText('Stop virtual cam')
        self.notify(LIVE_NOTICE)

    def reset_output(self):
        self.output_started_preview=False
        self.output.stop()
        if self.notice.text()==LIVE_NOTICE:
            self.notice.hide()
        self.share.setChecked(False)
        self.share.setText('Virtual camera')

    def stop_output(self):
        if self.output_started_preview:
            self.stop_video()
        else:
            self.reset_output()
            self.placeholder()

    def output_error(self,text):
        self.stop_output()
        self.notify(text)

    def toggle_video(self):
        if self.video.process:
            self.stop_video()
        else:
            self.notice.hide()
            self.video.start(self.camera.path,self.formats.currentData())
            self.play.setText(' Stop preview')
            self.play.setIcon(icon('stop'))
            self.placeholder()

    def change_format(self):
        if self.video.process:
            self.stop_video()
            self.toggle_video()

    def stop_video(self):
        self.reset_output()
        self.waking=False
        self.privacy.setEnabled('privacy' in self.state)
        self.escape()
        self.video.stop()
        self.preview.frame=None
        self.preview.update()
        self.empty.show()
        self.play.setText(' Preview')
        self.play.setIcon(icon('camera'))
        self.availability()
        self.placeholder()

    def preview_error(self,text):
        self.refresh.setEnabled(True)
        self.stop_video()
        self.notify(text)

    def frame(self,image):
        if self.waking: return
        first=self.preview.frame is None
        self.empty.hide()
        self.preview.frame=image
        if first:
            self.availability()
            self.apply_preview_zoom()
            self.camera.request('position')
        self.preview.update()

    def toggle_grid(self,on):
        self.preview.grid=on
        self.preview.update()

    def expand_preview(self):
        self.full=True
        self.was_max=self.isMaximized()
        for w in [self.bar,self.panel,self.toolbar,self.modes]: w.hide()
        self.showFullScreen()
        self.notify('Press Esc to exit full screen.')

    def escape(self):
        if self.full:
            self.full=False
            for w in [self.bar,self.panel,self.toolbar,self.modes]: w.show()
            self.showMaximized() if self.was_max else self.showNormal()

    def scan(self):
        if self.camera.active or any(t.isActive() for t in self.timers.values()): return
        self.refresh.setEnabled(False)
        self.status.setText('Searching…')
        if not self.state: self.action.setEnabled(False)
        self.camera.request('scan')

    def position(self,data):
        if not self.state: return
        if self.waking: return
        if ('privacy' in data and data['privacy'][0]!=self.value('privacy')
                or ('mode' in data and data['mode'] != [255] and data['mode'] != self.state.get('mode'))):
            self.camera.request('read')
            return
        if 'pt' in data: self.state['pt']=data['pt']
        zoom=self.controls['zoom']
        if ('zoom' in data and 'zoom' in self.state and not zoom.isSliderDown()
                and not self.timers['zoom'].isActive()):
            value=data['zoom'][0]
            self.state['zoom'][0]=value
            zoom.blockSignals(True)
            zoom.setValue((value-zoom.base)//zoom.step)
            zoom.blockSignals(False)
            self.show_number('zoom',value)
        self.availability()

    def watch(self):
        if self.camera.active or self.waking: return
        if self.state:
            if not os.path.exists(self.camera.path):
                self.sync({})
                self.scan()
            else:
                node=Path('/sys/class/video4linux')/Path(self.camera.path).name
                product=usb_product(node)
                if product and product!=self.value('product'):
                    self.sync({})
                    self.scan()
                elif self.video.process:
                    self.camera.request('position')
        else:
            # Avoid querying unrelated webcams every few seconds.
            for node in Path('/sys/class/video4linux').glob('video*'):
                if usb_product(node) and (Path('/dev')/node.name).exists():
                    self.scan()
                    break

    def notify(self,text):
        self.notice.setText(text)
        self.notice.show()
        self.message_timer.start(5500)

    def closeEvent(self,event):
        self.output.stop()
        self.video.stop()
        self.camera.stop_motion()
        self.camera.settled.stop()
        self.camera.process.finished.disconnect()
        if self.camera.active=='drive':
            self.camera.process.waitForFinished(1600)
        self.camera.pending.clear()
        self.camera.process.kill()
        self.camera.process.waitForFinished(1000)
        event.accept()
