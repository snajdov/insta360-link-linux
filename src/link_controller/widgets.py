# SPDX-License-Identifier: GPL-3.0-or-later
from PyQt6.QtCore import Qt, QSize, QRectF
from PyQt6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPixmap, QPen, QRadialGradient
from PyQt6.QtWidgets import (QWidget, QLabel, QPushButton, QHBoxLayout,
                             QVBoxLayout, QGridLayout)

CENTER = Qt.AlignmentFlag.AlignCenter
GOLD = '#ffd132'
PATHS = {
    'refresh':'M20 10a8 8 0 1 0-1 6M20 4v6h-6',
    'privacy':'M5 11h14v10H5zM8 11V7a4 4 0 0 1 8 0v4M12 15v2',
    'play':'M7 4l13 8-13 8z',
    'stop':'M5 5h14v14H5z',
    'normal':'M3 8V4h5m8 0h5v4m0 8v4h-5m-8 0H3v-4M8 12a4 4 0 1 0 8 0 4 4 0 1 0-8 0',
    'track':'M3 8V4h5m8 0h5v4m0 8v4h-4m-10 0H3v-4M9 9a3 3 0 1 0 6 0 3 3 0 1 0-6 0M7 18a5 4 0 0 1 10 0',
    'desk':'M2 15h20M5 15v5m14-5v5M6 11l3-6h6l3 6z',
    'board':'M3 4h18v13H3zM12 17v4M8 21h8M7 13l4-4 3 2 3-4',
    'home':'M3 11l9-8 9 8M6 9v11h12V9M10 20v-6h4v6',
    'up':'M6 15l6-6 6 6','left':'M15 6l-6 6 6 6',
    'right':'M9 6l6 6-6 6','down':'M6 9l6 6 6-6',
    'grid':'M8 3v18M16 3v18M3 8h18M3 16h18',
    'expand':'M3 9V3h6m6 0h6v6m0 6v6h-6M9 21H3v-6',
    'plus':'M5 12h14M12 5v14',
    'camera':'M3 6h12v12H3zM15 10l6-3v10l-6-3',
}

def icon(name, color='#dadce1'):
    source = ('<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" '
              'viewBox="0 0 24 24"><path fill="none" stroke="%s" stroke-width="1.8" '
              'stroke-linecap="round" stroke-linejoin="round" d="%s"/></svg>')
    result = QIcon()
    for state, ink in [(QIcon.State.Off,color),(QIcon.State.On,GOLD)]:
        pm = QPixmap()
        pm.loadFromData((source % (ink,PATHS[name])).encode(), 'SVG')
        result.addPixmap(pm, QIcon.Mode.Normal,state)
    return result

def label(text, name=''):
    w = QLabel(text)
    w.setObjectName(name)
    w.setTextFormat(Qt.TextFormat.PlainText)
    return w

def button(text, callback, name='', symbol='', tip=''):
    w = QPushButton(text)
    w.setObjectName(name)
    if symbol:
        w.setIcon(icon(symbol, '#191a1c' if name=='primary' else '#dedfe3'))
        w.setIconSize(QSize(20,20))
    if tip:
        w.setToolTip(tip)
        w.setAccessibleName(tip)
    w.clicked.connect(callback)
    return w

def box(vertical=False, name='', margin=0, gap=10):
    w = QWidget()
    w.setObjectName(name)
    lay = (QVBoxLayout if vertical else QHBoxLayout)(w)
    lay.setContentsMargins(*([margin]*4))
    lay.setSpacing(gap)
    return w, lay

def divider():
    w = QWidget()
    w.setObjectName('rule')
    w.setFixedHeight(1)
    return w

class Switch(QPushButton):
    def __init__(self):
        super().__init__()
        self.setCheckable(True)
        self.setFixedSize(40,24)

    def paintEvent(self,event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(1 if self.isEnabled() else .36)
        p.setPen(QColor('white') if self.hasFocus() else Qt.PenStyle.NoPen)
        on = self.isChecked()
        p.setBrush(QColor(GOLD if on else '#51535b'))
        p.drawRoundedRect(1,1,38,22,11,11)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#18191b' if on else '#eee'))
        p.drawEllipse(20 if on else 4,4,16,16)

class Pad(QWidget):
    def __init__(self,move,stop):
        super().__init__()
        self.setFixedSize(184,184)
        lay = QGridLayout(self)
        lay.setContentsMargins(12,12,12,12)
        lay.setSpacing(0)
        for symbol,x,y in [('left',-1,0),('up',0,1),('right',1,0),('down',0,-1),('home',0,0)]:
            tip = 'Center gimbal' if symbol=='home' else 'Move '+symbol
            b = QPushButton()
            b.setObjectName('flat')
            b.setIcon(icon(symbol))
            b.setToolTip(tip)
            b.setAccessibleName(tip)
            if x or y:
                b.pressed.connect(lambda a=x,b=y: move(a,b))
                b.released.connect(stop)
            else:
                b.clicked.connect(lambda: move(0,0))
            b.setFixedSize(48,48)
            b.setIconSize(QSize(23,23))
            b.setStyleSheet('border-radius:24px;')
            lay.addWidget(b,1-y,1+x,CENTER)

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QColor('#46474d'))
        p.setBrush(QColor('#2b2c30'))
        p.drawEllipse(2,2,180,180)
        p.setBrush(QColor('#1b1c1f'))
        p.drawEllipse(63,63,58,58)
        p.translate(92,92)
        for n in range(48):
            p.setPen(QPen(QColor('#87888e' if n%12==0 else '#505157'),1.5))
            p.drawLine(0,-84,0,-78 if n%12==0 else -81)
            p.rotate(7.5)

class Preview(QWidget):
    grid = False
    frame = None

    def paintEvent(self,event):
        p = QPainter(self)
        w,h = self.width(),self.height()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        grad = QRadialGradient(w/2,h*.36,w*.63)
        grad.setColorAt(0,QColor('#27292f'))
        grad.setColorAt(1,QColor('#0c0d0f'))
        outline = QPainterPath()
        outline.addRoundedRect(QRectF(.5,.5,w-1,h-1),14,14)
        p.save()
        p.setClipPath(outline)
        p.fillRect(self.rect(),grad)
        if self.frame:
            size = self.frame.size().scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatio)
            x,y = (w-size.width())//2,(h-size.height())//2
            w,h = size.width(),size.height()
            p.translate(x,y)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.drawImage(QRectF(0,0,w,h),self.frame)
        else:
            p.setPen(QColor(255,255,255,9))
            for x in range(w//2%40,w,40): p.drawLine(x,1,x,h-2)
            for y in range(h//2%40,h,40): p.drawLine(1,y,w-2,y)
            p.setPen(QPen(QColor('#55575e'),2))
            for x,a in [(24,1),(w-24,-1)]:
                for y,b in [(24,1),(h-24,-1)]:
                    p.drawLine(x,y,x+18*a,y)
                    p.drawLine(x,y,x,y+18*b)
        if self.grid:
            p.setPen(QColor(255,255,255,80))
            for i in (1,2):
                p.drawLine(w*i//3,0,w*i//3,h)
                p.drawLine(0,h*i//3,w,h*i//3)
        p.restore()
        p.setPen(QColor('#323338'))
        p.drawPath(outline)

# SDK AudioDirectionMode order. Music is named Original in Link Controller.
PICKUP_MODES = (
    ('Standard','Everyday voice','Enhances voices and lightly reduces surrounding noise.'),
    ('Wide','Group calls','Picks up voices across the front and reduces sound from behind.'),
    ('Focus','Near voice','Prioritizes speech within about 1 m directly in front of the camera.'),
    ('Original','Music & ambience','Captures sound from all around without noise reduction.'),
)

# AudioCaptureMode uses different values and labels on Link 2 / 2C.
CAPTURE_MODES = (
    ('Near','Nearby voice','Capture speech close to the camera.'),
    ('Far','Distant voices','Capture speech from farther away.'),
    ('Live broadcast','Streaming','Use the camera’s live broadcast audio mode.'),
)

class PickupCard(QPushButton):
    def __init__(self,index):
        super().__init__()
        self.index=index
        self.configure(PICKUP_MODES)
        self.setCheckable(True)
        self.setFixedHeight(152)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setObjectName('pickup')

    def configure(self,modes):
        self.modes=modes
        name,caption,description=modes[self.index]
        self.setAccessibleName(name)
        self.setAccessibleDescription(description)
        self.setToolTip(description)
        self.update()

    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled(): p.setOpacity(.45)
        selected=self.isChecked()
        ink=QColor(GOLD if selected else '#a6bfdc')
        p.translate(self.width()/2,50)
        p.setPen(QPen(QColor(255,255,255,24),1))
        for r in (14,27,40):
            p.drawEllipse(QRectF(-r,-r,r*2,r*2))
        # Top-down diagrams. The lens points toward the top edge.
        diagram=self.index if self.modes is PICKUP_MODES else (2,1,3)[self.index]
        angle=(360,170,65,360)[diagram]
        radius=32 if diagram==2 else 40
        grad=QRadialGradient(0,0,radius)
        for distance,alpha in [(0,130),(.65,58),(1,26)]:
            tint=QColor(ink)
            tint.setAlpha(alpha)
            grad.setColorAt(distance,tint)
        p.setBrush(grad)
        p.setPen(QPen(ink,1.2))
        shape=QRectF(-radius,-radius,2*radius,2*radius)
        if angle==360:
            p.drawEllipse(shape)
        else:
            p.drawPie(shape,int((90-angle/2)*16),angle*16)
        if diagram==3:
            p.setPen(QPen(ink,2.2,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
            for n,h in enumerate((2,5,3,8,4,6,2)):
                p.drawLine(5*n-15,-20-h,5*n-15,-20+h)
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ink)
            for x,y in [[(0,-25)],[(-25,-13),(0,-27),(25,-13)],[(0,-21)]][diagram]:
                p.drawEllipse(QRectF(x-3,y-5,6,6))
                p.drawRoundedRect(QRectF(x-5,y+2,10,5),2.5,2.5)
        p.setPen(QPen(QColor('#17191d'),1.5))
        p.setBrush(QColor('#eff1f5'))
        p.drawRoundedRect(QRectF(-10,-5,20,12),4,4)
        p.drawRoundedRect(QRectF(-5,-8,10,4),1,1)
        p.setBrush(QColor('#191c20'))
        p.drawEllipse(QRectF(-2,0,4,4))
        if selected:
            p.setBrush(ink)
            p.setPen(Qt.PenStyle.NoPen)
            p.translate(self.width()/2-16,-34)
            p.drawEllipse(QRectF(-8,-8,16,16))
            p.setPen(QPen(QColor('#191b20'),1.8))
            p.drawLine(-4,0,-1,3)
            p.drawLine(-1,3,4,-3)
        p.resetTransform()
        name,caption,_=self.modes[self.index]
        for text,y,size,color in [(name,97,15,GOLD if selected else '#f2f2f4'),
                                  (caption,120,12,'#b4b8c2')]:
            font=p.font()
            font.setBold(size==15)
            font.setPixelSize(size)
            p.setFont(font)
            p.setPen(QColor(color))
            p.drawText(QRectF(0,y,self.width(),22),CENTER,text)
