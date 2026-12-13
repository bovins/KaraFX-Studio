"""PySide6 animation editor. Edits stay local until applied as one command."""
from copy import copy
from dataclasses import replace
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
from karafx.layout import layout
from karafx.motion import Track, RANGES, PHASES, EASES, MAX_KEYS, MAX_TRACKS
from .preview import Preview

Qt = C.Qt
LABELS = dict(t='时间 ‰', x='水平 X', y='垂直 Y', scale='缩放 %', opacity='不透明度 %',
              angle='旋转 °', blur='模糊')
STYLE = """
QDialog {background:#111218}
QWidget {color:#edeef7;font:13px "Microsoft YaHei UI"}
QLabel#section {font-weight:bold;color:#b9b0f7}
QLabel#status {color:#86ded5}
QPushButton,QComboBox,QLineEdit,QSpinBox,QListWidget {
 background:#24262f;border:1px solid #3b3d49;border-radius:5px;padding:5px 7px}
QPushButton:hover,QPushButton:checked {background:#40365e;border-color:#9686ed}
QPushButton#primary {background:#bcaaff;color:#17132a;font-weight:bold;padding:7px 18px}
QPushButton:disabled,QSpinBox:disabled {color:#797b90}
QComboBox QAbstractItemView {background:#24262f;selection-background-color:#4c4076}
QListWidget::item {padding:6px;border-radius:4px}
QListWidget::item:selected {background:#4b416a;color:#fff}
QSlider::groove:horizontal {height:4px;background:#353746}
QSlider::sub-page:horizontal {background:#a392f4}
QSlider::handle:horizontal {width:12px;margin:-4px 0;border-radius:6px;background:#c0afff}
QCheckBox {spacing:6px}
"""


def button(label, callback):
    b = W.QPushButton(label)
    b.setAutoDefault(False)
    b.clicked.connect(lambda checked=False: callback())
    return b


def caption(text):
    widget = W.QLabel(text)
    widget.setObjectName('section')
    return widget


def strip(parent, *items):
    row = W.QHBoxLayout()
    row.setSpacing(7)
    for item in items:
        if item is None:
            row.addStretch()
        else:
            row.addWidget(W.QLabel(item) if isinstance(item,str) else item)
    parent.addLayout(row)


def spin(bounds):
    widget = W.QSpinBox()
    widget.setRange(*bounds)
    widget.setKeyboardTracking(False)
    widget.setMinimumWidth(74)
    return widget


class Plot(W.QWidget):
    """Shared handle selection on a spatial path and a time/value curve."""
    def __init__(self, dialog, curve=False):
        super().__init__()
        self.d = dialog
        self.curve = curve
        self.drag = None
        self.setMinimumSize(440,115 if curve else 195)
        self.setMouseTracking(True)

    def geometry_map(self):
        d = self.d
        w,h = self.width(),self.height()
        if self.curve:
            field = d.attr.currentData()
            values = [getattr(k,field) for k in d.track.keys]
            pad = max(5,round((max(values)-min(values))*.2))
            low,high = min(values)-pad,max(values)+pad
            return (44,h-18+low*(h-36)/(high-low),(w-64)/1000,-(h-36)/(high-low))
        scale = min(w/d.p.doc.width,h/d.p.doc.height)*d.zoom.currentData()
        return w/2,h/2,scale,scale

    def point(self, key, geom):
        x,y,sx,sy = geom
        a,b = (key.t,getattr(key,self.d.attr.currentData())) if self.curve else (key.x,key.y)
        return C.QPointF(x+sx*a,y+sy*b)

    def paintEvent(self, event):
        d = self.d
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.Antialiasing)
        p.fillRect(self.rect(),G.QColor('#191b23'))
        w,h = self.width(),self.height()
        geom = self.drag or self.geometry_map()
        x,y,sx,sy = geom
        if self.curve:
            for i in range(5):
                xx = round(x+sx*i*250)
                yy = round(18+(h-36)*i/4)
                p.setPen(G.QColor('#303441'))
                p.drawLine(xx,12,xx,h-14)
                p.drawLine(44,yy,w-20,yy)
                if i%2==0:
                    p.setPen(G.QColor('#aaaabf'))
                    p.drawText(4,yy+4,str(round((yy-y)/sy)))
            px = round(x+sx*d.seek.value())
            p.setPen(G.QPen(G.QColor('#fa8eaa'),1))
            p.drawLine(px,4,px,h-4)
        else:
            if d.frame is not None:
                ax,ay = d.anchor
                dest = C.QRectF(x-ax*sx,y-ay*sy,d.p.doc.width*sx,d.p.doc.height*sy)
                p.setRenderHint(G.QPainter.SmoothPixmapTransform)
                p.drawImage(dest,d.frame)
            if not d.guides.isChecked():
                p.end()
                return
            p.setPen(G.QPen(G.QColor(210,210,255,115),1,Qt.DashLine))
            p.drawLine(0,int(y),w,int(y))
            p.drawLine(int(x),0,int(x),h)
        path = G.QPainterPath()
        for i in sorted(set(range(0,1001,5)) | {k.t for k in d.track.keys}):
            if self.curve:
                val = d.track.interpolate(i,d.attr.currentData())
                pt = C.QPointF(x+sx*i,y+sy*val)
            else:
                pt = C.QPointF(x+sx*d.track.interpolate(i,'x'),y+sy*d.track.interpolate(i,'y'))
            if not i:
                path.moveTo(pt)
            else:
                path.lineTo(pt)
        p.setPen(G.QPen(G.QColor('#85e8db'),2))
        p.drawPath(path)
        for j,key in enumerate(d.track.keys):
            pt = self.point(key,geom)
            p.setPen(G.QPen(G.QColor('#151621'),2))
            p.setBrush(G.QColor('#ffc78b' if j==d.k else '#b7abff'))
            r = 7 if j==d.k else 5
            p.drawEllipse(pt,r,r)
        p.end()

    def mousePressEvent(self, event):
        if not self.curve and not self.d.guides.isChecked():
            return
        pt = event.position()
        geom = self.geometry_map()
        candidates = [(self.point(key,geom)-pt).manhattanLength() for key in self.d.track.keys]
        if min(candidates)<16:
            self.drag = geom
            self.d.select_key(candidates.index(min(candidates)))
        elif self.curve:
            self.d.seek.setValue(round((pt.x()-geom[0])/geom[2]))

    def mouseReleaseEvent(self,event):
        self.drag = None
        self.update()

    def mouseMoveEvent(self,event):
        if self.drag is None:
            return
        x,y,sx,sy = self.drag
        a,b = round((event.position().x()-x)/sx),round((event.position().y()-y)/sy)
        d = self.d
        if self.curve:
            if d.k not in (0,len(d.track.keys)-1):
                d.values['t'].setValue(a)
            d.values[d.attr.currentData()].setValue(b)
        else:
            d.values['x'].setValue(a)
            d.values['y'].setValue(b)


class MotionDialog(W.QDialog):
    def __init__(self, host):
        super().__init__(host)
        self.setMinimumWidth(1000)
        self.setWindowTitle('KaraFX Studio   /   动画图层')
        self.setStyleSheet(STYLE)
        self.resize(1140,715)
        self.editor = host.editor
        self.p = self.editor.p
        self.revision = self.p.revision
        self.ids = tuple(self.p.selected)
        self.source = self.editor.id
        self.matches = [i for i in self.p.paired(self.source)
                        if i not in self.ids and not self.p.settings[i].locked]
        self.stack = list(self.editor.current.tracks) or [Track(tint=self.editor.current.accent)]
        self.idx = self.k = 0
        self.loading = False
        self.frame = None
        self.entry = self.p.doc.entries[self.source-1]
        setting = self.editor.current
        if setting.font:
            self.entry = replace(self.entry,style=dict(self.entry.style,fontname=setting.font))
        self.objects = list(layout(self.p.doc,self.entry,setting.mode,setting.band))
        if not self.objects:
            raise ValueError('当前行没有可用排版单元')
        self.preview = Preview()
        self.reference = next((i for i,(u,*_) in enumerate(self.objects)
                               if u.start<=self.p.at<u.end),0)
        self.anchor = self.objects[self.reference][1:3]
        outer = W.QVBoxLayout(self)
        outer.setContentsMargins(16,14,16,14)
        outer.setSpacing(10)
        title = caption(f'动画图层    /    {self.source:02}   ·   {self.editor.row["style"]}')
        title.setStyleSheet('font-size:16px')
        lyric = W.QLabel(self.editor.row['text'][:28])
        lyric.setTextFormat(Qt.PlainText)
        strip(outer,title,lyric,None,f'已选 {len(self.ids)} 行    ·    应用时替换选区的动画图层')
        body = W.QHBoxLayout()
        body.setSpacing(14)
        outer.addLayout(body,1)
        left = W.QVBoxLayout()
        center = W.QVBoxLayout()
        right = W.QVBoxLayout()
        body.addLayout(left)
        body.addLayout(center,1)
        body.addLayout(right)
        self.layers = W.QListWidget()
        self.layers.setFixedWidth(224)
        self.layers.setMinimumHeight(90)
        self.layers.currentRowChanged.connect(self.switch)
        self.add_btn = button('＋ 新增',self.add)
        strip(left,caption('叠加顺序'),None,self.add_btn)
        left.addWidget(self.layers,1)
        strip(left,button('上移',lambda:self.move(-1)),button('下移',lambda:self.move(1)),
              button('复制',lambda:self.add(True)),button('删除',self.remove))
        self.name = W.QLineEdit()
        self.name.setMaxLength(32)
        self.name.textEdited.connect(lambda v:self.change(name=v) if v.strip() and v.isprintable() else None)
        self.name.editingFinished.connect(lambda:self.name.setText(self.track.name))
        self.visible = W.QCheckBox('显示')
        self.visible.toggled.connect(lambda v:self.change(visible=v))
        strip(left,self.name,self.visible)
        self.phase = W.QComboBox()
        self.phase.addItems(['入场','待唱','演唱','唱后','退场','整句'])
        self.phase.currentIndexChanged.connect(lambda i:self.change(phase=PHASES[i]))
        self.unit = W.QComboBox()
        self.unit.setFixedWidth(116)
        self.unit.addItem('全部单元')
        for i,(u,*_) in enumerate(self.objects,1):
            self.unit.addItem(f'{i:02}   {u.text[:8]}')
        self.unit.currentIndexChanged.connect(lambda i:self.change(unit=self.unit.itemData(i) or i))
        left.addWidget(caption('时间锚点'))
        strip(left,self.phase,self.unit)
        self.offsets = {}
        for name,label in [('start','开始偏移'),('end','结束偏移'),('delay','逐个延迟')]:
            box = spin((-10000,10000))
            box.setSingleStep(10)
            box.valueChanged.connect(lambda v,n=name:self.change(**{n:v}))
            self.offsets[name] = box
            strip(left,label,None,box,'ms')
        self.tint = button('',self.choose_tint)
        left.addWidget(self.tint)
        self.zoom = W.QComboBox()
        for z in [1,2,3,4,6]:
            self.zoom.addItem(f'{z}×',z)
        self.zoom.setCurrentIndex(1)
        self.guides = W.QCheckBox('路径')
        self.guides.setChecked(True)
        self.view = Plot(self)
        self.guides.toggled.connect(self.view.update)
        self.zoom.currentIndexChanged.connect(lambda _:self.view.update())
        self.clock = W.QLabel()
        strip(center,caption('画布'),self.clock,None,self.guides,self.zoom)
        center.addWidget(self.view,3)
        self.seek = W.QSlider(Qt.Horizontal)
        self.seek.setRange(0,1000)
        self.seek.valueChanged.connect(self.request)
        self.play = button('播放动画',self.play_clip)
        strip(center,self.play,self.seek)
        self.attr = W.QComboBox()
        for key,name in list(LABELS.items())[1:]:
            self.attr.addItem(name,key)
        self.attr.setCurrentIndex(3)
        self.ease = W.QComboBox()
        self.ease.addItems(['线性','缓入','缓出','平滑'])
        self.ease.currentIndexChanged.connect(lambda i:self.change(ease=EASES[i]))
        self.graph = Plot(self,True)
        self.attr.currentIndexChanged.connect(lambda _:self.graph.update())
        strip(center,caption('属性曲线'),None,self.attr,self.ease)
        center.addWidget(self.graph,2)
        strip(right,caption('关键帧'),None,button('＋ 插入',self.insert_key),button('删除',self.delete_key))
        self.frames = W.QListWidget()
        self.frames.setFixedWidth(203)
        self.frames.setMinimumHeight(104)
        self.frames.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.frames.currentRowChanged.connect(self.select_key)
        right.addWidget(self.frames,1)
        self.values = {}
        for name,bounds in RANGES.items():
            box = spin(bounds)
            box.valueChanged.connect(lambda v,n=name:self.edit_key(n,v))
            self.values[name] = box
            strip(right,LABELS[name],None,box)
        right.addWidget(button('重置当前帧',self.reset_key))
        self.pair = W.QCheckBox('同步同轴异样式行（整行）')
        self.pair.setEnabled(bool(self.matches))
        self.pair.setText('同步同轴行 '+('、'.join(map(str,self.matches[:5]))+'（整行）' if self.matches else '· 无匹配'))
        self.pair.setToolTip('同步当前行相同起止时间、不同样式的未锁定行，仅本次应用。目标行号 '+str(self.matches))
        self.status = W.QLabel()
        self.status.setObjectName('status')
        self.status.setTextFormat(Qt.PlainText)
        self.status.setMinimumWidth(190)
        self.status.setSizePolicy(W.QSizePolicy.Ignored,W.QSizePolicy.Preferred)
        self.apply_btn = button('应用图层',self.apply)
        self.apply_btn.setObjectName('primary')
        outer.addWidget(self.status)
        self.pair.toggled.connect(self.request)
        strip(outer,self.pair,None,button('清空选区动画',lambda:self.apply(True)),
              button('取消',self.reject),self.apply_btn)
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(20)
        self.finished.connect(self.shutdown)
        self.switch(0)

    @property
    def track(self):
        return self.stack[self.idx]

    def switch(self, idx):
        if self.loading or idx<0:
            return
        self.loading = True
        self.idx = idx
        tr = self.track
        self.layers.clear()
        for i,item in enumerate(self.stack):
            self.layers.addItem(self.label(i,item))
        self.layers.setCurrentRow(idx)
        self.name.setText(tr.name)
        self.visible.setChecked(tr.visible)
        self.phase.setCurrentIndex(PHASES.index(tr.phase))
        self.ease.setCurrentIndex(EASES.index(tr.ease))
        while self.unit.count()>len(self.objects)+1:
            self.unit.removeItem(self.unit.count()-1)
        if tr.unit>len(self.objects):
            self.unit.addItem(f'{tr.unit}   缺失',tr.unit)
        self.unit.setCurrentIndex(min(self.unit.count()-1,tr.unit))
        for name,box in self.offsets.items():
            box.setValue(getattr(tr,name))
        self.color_button()
        self.loading = False
        self.select_key(min(1,len(tr.keys)-1))

    def label(self,i,tr):
        return ('●' if tr.visible else '○')+f'  {i+1:02}    {tr.name}'

    def change(self, **updates):
        if self.loading:
            return
        self.stack[self.idx] = replace(self.track,**updates)
        self.layers.item(self.idx).setText(self.label(self.idx,self.track))
        self.request()

    def color_button(self):
        self.tint.setText('图层颜色    '+self.track.tint)
        self.tint.setStyleSheet(f'border-left: 7px solid {self.track.tint}')

    def choose_tint(self):
        tint = self.parent().color(self.track.tint)
        if tint:
            self.change(tint=tint.upper())
            self.color_button()

    def move(self, delta):
        j = self.idx+delta
        if 0<=j<len(self.stack):
            self.stack.insert(j,self.stack.pop(self.idx))
            self.switch(j)

    def add(self, duplicate=False):
        if len(self.stack)>=MAX_TRACKS:
            self.status.setText('每行最多 8 层')
            return
        n = len(self.stack)+1
        self.stack.append(replace(self.track,name=self.track.name[:28]+' 副本') if duplicate
                          else Track(name=f'浮光 {n}',tint='#FFD59A'))
        self.switch(n-1)

    def remove(self):
        if len(self.stack)==1:
            self.status.setText('删除最后一层请用「清空选区动画」')
            return
        self.stack.pop(self.idx)
        self.switch(max(0,self.idx-1))

    def select_key(self,i):
        if self.loading or i<0:
            return
        self.loading = True
        self.k = i
        keys = self.track.keys
        self.frames.clear()
        for j,key in enumerate(keys):
            self.frames.addItem(self.key_label(j,key))
        self.frames.setCurrentRow(i)
        t = self.values['t']
        t.setEnabled(0<i<len(keys)-1)
        t.setRange(keys[i-1].t+1 if i else 0, keys[i+1].t-1 if i<len(keys)-1 else 1000)
        for name,box in self.values.items():
            box.setValue(getattr(keys[i],name))
        self.seek.setValue(keys[i].t)
        self.loading = False
        self.request()

    def key_label(self,j,key):
        return f'◆   {j+1:02}      {key.t/10:g}%     {key.opacity}%'

    def edit_key(self,name,value):
        if self.loading:
            return
        keys = list(self.track.keys)
        keys[self.k] = replace(keys[self.k],**{name:value})
        self.frames.item(self.k).setText(self.key_label(self.k,keys[self.k]))
        self.stack[self.idx] = replace(self.track,keys=keys)
        self.seek.setValue(keys[self.k].t)
        self.request()

    def insert_key(self):
        keys = list(self.track.keys)
        if len(keys)>=MAX_KEYS:
            self.status.setText('每层最多 12 帧')
            return
        t = self.seek.value()
        if t in [key.t for key in keys]:
            j = min(self.k,len(keys)-2)
            t = (keys[j].t+keys[j+1].t)//2
        if t in [key.t for key in keys]:
            self.status.setText('请在更宽的时间间隔内插入')
            return
        key = self.track.at(t)
        keys.append(key)
        keys.sort(key=lambda k:k.t)
        self.stack[self.idx] = replace(self.track,keys=keys)
        self.select_key(keys.index(key))

    def delete_key(self):
        keys = list(self.track.keys)
        if not 0<self.k<len(keys)-1:
            self.status.setText('首尾帧固定，仅可删除中间帧')
            return
        keys.pop(self.k)
        self.stack[self.idx] = replace(self.track,keys=keys)
        self.select_key(self.k-1)

    def reset_key(self):
        from karafx.motion import Key
        keys = list(self.track.keys)
        keys[self.k] = Key(keys[self.k].t)
        self.stack[self.idx] = replace(self.track,keys=keys)
        self.select_key(self.k)

    def interval(self):
        tr = self.track
        idx = tr.unit-1 if tr.unit else self.reference
        if idx>=len(self.objects):
            return self.entry.start,self.entry.start
        unit,x,y,_,_ = self.objects[idx]
        self.anchor = x,y
        return tr.window(self.entry,unit,idx)

    def request(self, *_args, play=False):
        if self.loading:
            return
        self.view.update()
        self.graph.update()
        a,b = self.interval()
        self.clock.setText(f'{a} – {b} ms')
        if b<=a:
            self.status.setText('当前单元无有效区间，请更换目标或调整偏移')
        elif not self.preview.ff:
            self.status.setText('缺少 FFmpeg，画布只显示路径和草稿')
        else:
            self.status.setText('拖动画布圆点调整位置，拖动曲线圆点调整属性')
        p = copy(self.p)
        p.settings = p.settings.copy()
        p._compiled = {}
        p._rows = p._rows.copy()
        for i,patch in self.patches(False).items():
            if not p.settings[i].locked:
                p.settings[i] = replace(p.settings[i],**patch)
        if play:
            self.play.setText('停止')
            self.preview.request(p,self.editor.media,(960,540),self.entry.start,self.entry.end,True,delay=0)
        else:
            self.play.setText('播放动画')
            at = a+round(max(0,b-a-10)*self.seek.value()/1000)
            at = min(self.entry.end-10,max(self.entry.start,at))
            self.preview.request(p,self.editor.media,(960,540),at,muted=True,delay=.14)

    def play_clip(self):
        self.request(play=not self.preview.playing)

    def poll(self):
        image,ms,done = self.preview.tick()
        if image:
            self.frame = G.QImage(image.tobytes(),image.width,image.height,3*image.width,
                                  G.QImage.Format_RGB888).copy()
            self.view.update()
            if self.preview.playing:
                a,b = self.interval()
                self.loading = True
                self.seek.setValue(round((ms-a)*1000/max(1,b-a)))
                self.loading = False
                self.graph.update()
        if done or self.preview.error:
            self.play.setText('播放动画')
        if self.preview.error:
            self.status.setText(self.preview.error)

    def patches(self,clear):
        tracks = () if clear else tuple(self.stack)
        changes = {}
        for i in self.ids:
            changes[i] = {'tracks':tracks} if clear else {'tracks':tracks,'enabled':True}
        if self.pair.isChecked():
            linked = tuple(replace(tr,unit=0) for tr in tracks)
            for i in self.matches:
                changes[i] = {'tracks':tracks} if clear else {'tracks':linked,'enabled':True,'mode':'line'}
        return changes

    def apply(self,clear=False):
        changes = self.patches(clear)
        try:
            with self.p.lock:
                if self.p.revision!=self.revision:
                    raise ValueError('工程已被修改，请取消后重新打开动画窗口')
                if not clear:
                    eligible = {i:v for i,v in changes.items() if not self.p.settings[i].locked}
                    self.p.compile(propose=eligible)
                count = self.p.change(changes,'编辑动画图层',expected=self.revision)
        except ValueError as error:
            self.status.setText(str(error))
            return
        self.editor.msg = f'动画图层   ·   已修改 {count} 行'
        self.editor.original = False
        self.editor.refresh()
        self.accept()

    def shutdown(self):
        self.timer.stop()
        self.preview.close()
