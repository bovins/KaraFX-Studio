"""A non-destructive preview of the same ASS event stream used by export."""
from copy import copy
from dataclasses import asdict, replace
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
from karafx.optics import Optics, PARTICLES, SHINES, QUALITY, successors
from .motion_dialog import STYLE, button, caption, strip, spin
from .preview import Preview
from .surface import tm

Qt = C.Qt


class Monitor(W.QWidget):
    def __init__(self):
        super().__init__()
        self.frame = None
        self.setMinimumSize(460,255)
        self.setSizePolicy(W.QSizePolicy.Expanding,W.QSizePolicy.Expanding)

    def paintEvent(self,event):
        p = G.QPainter(self)
        p.fillRect(self.rect(),G.QColor('#090a0f'))
        if self.frame is not None:
            w = min(self.width(),self.height()*16/9)
            h = w*9/16
            p.setRenderHint(G.QPainter.SmoothPixmapTransform)
            p.drawImage(C.QRectF((self.width()-w)/2,(self.height()-h)/2,w,h),self.frame)
        p.end()


class OpticsDialog(W.QDialog):
    def __init__(self,host):
        super().__init__(host)
        self.setWindowTitle('KaraFX Studio   /   粒子与光效')
        self.setStyleSheet(STYLE+"""
        QFrame#panel {background:#1c1e28;border-radius:10px}
        QLabel#title {font-size:18px;font-weight:bold}
        QLabel#note {font-size:12px;color:#aaadbe}
        QLabel#count {font-size:20px;font-weight:bold;color:#84e2d4}
        QPushButton {padding:6px 9px}
        QPushButton:checked {color:#d5c7ff;background:#40345e}
        """)
        screen = host.screen().availableGeometry()
        self.resize(min(1190,screen.width()-42),min(705,screen.height()-66))
        self.editor = host.editor
        self.p = self.editor.p
        self.rev = self.p.revision
        self.ids = tuple(i for i in self.p.selected if not self.p.settings[i].locked)
        self.line = self.editor.id
        self.entry = self.p.doc.entries[self.line-1]
        self.target = successors(self.p.doc).get(self.line)
        self.preview = Preview()
        self.fx = self.editor.current.optics
        if not self.fx.active:
            self.fx = replace(self.fx,particles='dust',shine='right',tint=self.editor.current.accent)
        self.playing = False
        self.busy = True
        self.candidate = None
        self.start,self.end = self.entry.start,self.entry.end
        self.at = min(self.end-10,max(self.start,self.p.at))
        outer = W.QVBoxLayout(self)
        outer.setSpacing(12)
        outer.setContentsMargins(18,14,18,14)
        title = W.QLabel('粒子与光效')
        title.setObjectName('title')
        name = W.QLabel(f'  /   {self.line:02}   {self.editor.row["style"]}    ·    {self.editor.row["text"][:25]}')
        name.setTextFormat(Qt.PlainText)
        name.setObjectName('note')
        self.compare = button('仅看原预设',self.request)
        self.compare.setCheckable(True)
        strip(outer,title,name,None,self.compare)
        body = W.QHBoxLayout()
        body.setSpacing(16)
        outer.addLayout(body,1)
        left = W.QVBoxLayout()
        left.setSpacing(12)
        body.addLayout(left,1)
        self.view = Monitor()
        left.addWidget(self.view,1)
        self.play = button('▶   播放',self.toggle)
        self.time = W.QLabel()
        self.time.setMinimumWidth(72)
        self.seek = W.QSlider(Qt.Horizontal)
        self.seek.valueChanged.connect(self.scrub)
        self.jump = button('看转场',self.jump_link)
        strip(left,self.play,self.time,self.seek,self.jump)
        summary = W.QFrame()
        summary.setObjectName('panel')
        box = W.QVBoxLayout(summary)
        self.count = W.QLabel('—')
        self.count.setObjectName('count')
        self.count.setMinimumWidth(108)
        self.total = W.QLabel()
        self.total.setObjectName('note')
        self.total.setMinimumWidth(225)
        self.total.setAlignment(Qt.AlignRight|Qt.AlignVCenter)
        self.note = W.QLabel()
        self.note.setTextFormat(Qt.PlainText)
        self.note.setObjectName('status')
        self.note.setMinimumHeight(23)
        self.note.setSizePolicy(W.QSizePolicy.Ignored,W.QSizePolicy.Preferred)
        strip(box,'当前行事件',self.count,None,self.total)
        box.addWidget(self.note)
        left.addWidget(summary)
        panel = W.QFrame()
        panel.setObjectName('panel')
        panel.setFixedWidth(328)
        body.addWidget(panel)
        right = W.QVBoxLayout(panel)
        right.setContentsMargins(14,12,14,12)
        right.setSpacing(9)
        self.groups = {}
        for field,label,choices,names in [
                ('particles','粒子形态',PARTICLES,('关闭','微粒','碎片','环绕')),
                ('shine','独立扫光',SHINES,('关闭','向右 →','← 向左')),
                ('quality','采样精度',tuple(QUALITY),('草稿','标准','精细'))]:
            right.addWidget(caption(label))
            group = W.QButtonGroup(self)
            row = W.QHBoxLayout()
            for n,(value,name) in enumerate(zip(choices,names)):
                b = button(name,lambda k=field,v=value:self.change(**{k:v}))
                b.setCheckable(True)
                group.addButton(b,n)
                row.addWidget(b,1)
            right.addLayout(row)
            self.groups[field] = (group,choices)
        self.values = {}
        self.sliders = {}
        for key,label,rng in [('amount','强度',(1,5)),('radius','半径 px',(5,400)),('life','寿命 ms',(100,3000))]:
            slider = W.QSlider(Qt.Horizontal)
            slider.setRange(*rng)
            value = spin(rng)
            value.setSingleStep(50 if key=='life' else 1)
            slider.valueChanged.connect(value.setValue)
            value.valueChanged.connect(slider.setValue)
            value.valueChanged.connect(lambda v,k=key:self.change(**{k:v}))
            self.values[key] = value
            self.sliders[key] = slider
            lab = W.QLabel(label)
            lab.setFixedWidth(58)
            strip(right,lab,slider,value)
        self.color = button('',self.pick)
        self.values['seed'] = spin((0,999999))
        self.values['seed'].valueChanged.connect(lambda v:self.change(seed=v))
        strip(right,self.color,None,'种子',self.values['seed'])
        right.addStretch()
        self.link = W.QCheckBox('跨行转场')
        self.link.toggled.connect(lambda v:self.change(link=v))
        target = f'→   {self.target.number:02}   ·   间隔 {self.target.start-self.entry.end} ms' if self.target else '本行无可连接目标'
        dest = W.QLabel(target)
        dest.setObjectName('note')
        strip(right,self.link,None,dest)
        self.info = W.QLabel('按 K 起点发射，遇行尾停止。跨行转场只连接同样式、间隔不超过 2 秒的下一句。')
        self.info.setObjectName('note')
        self.info.setWordWrap(True)
        right.addWidget(self.info)
        self.apply_btn = button('应用至选区',self.apply)
        self.apply_btn.setObjectName('primary')
        strip(outer,f'替换 {len(self.ids)} 行的光效设置   ·   跳过锁定行',None,
              button('清除光效',lambda:self.apply(True)),button('取消',self.reject),self.apply_btn)
        self.load()
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(16)
        self.finished.connect(self.shutdown)

    def load(self):
        self.busy = True
        for k,(group,choices) in self.groups.items():
            group.button(choices.index(getattr(self.fx,k))).setChecked(True)
        for k,box in self.values.items():
            box.setValue(getattr(self.fx,k))
            if k in self.sliders:
                self.sliders[k].setValue(getattr(self.fx,k))
        self.link.setChecked(self.fx.link)
        self.color.setStyleSheet(f'border-left:9px solid {self.fx.tint}')
        self.color.setText('  '+self.fx.tint)
        self.busy = False
        self.request()

    def pick(self):
        tint = self.parent().color(self.fx.tint)
        if tint:
            self.fx = replace(self.fx,tint=tint.upper())
            self.load()

    def change(self,**params):
        if self.busy:
            return
        self.fx = replace(self.fx,**params)
        self.request()

    def position(self,ms):
        self.at = max(self.start,min(ms,self.end-10))
        self.time.setText(tm(self.at))
        self.seek.blockSignals(True)
        self.seek.setRange(self.start,self.end-10)
        self.seek.setValue(self.at)
        self.seek.blockSignals(False)

    def scrub(self,ms):
        self.at = ms
        self.request()

    def jump_link(self):
        self.at = max(self.start,self.entry.end-470)
        self.request(True)

    def toggle(self):
        if not self.playing and self.at>=self.end-80:
            self.at = self.start
        self.request(not self.playing)

    def request(self,play=False):
        if self.busy:
            return
        linked = self.fx.link and self.target is not None
        self.jump.setEnabled(linked)
        self.end = min(self.target.end,self.target.start+680) if linked else self.entry.end
        self.position(self.at)
        self.playing = play
        self.play.setText('Ⅱ   暂停' if play else '▶   播放')
        with self.p.lock:
            q = copy(self.p)
            q._rows = self.p._rows.copy()
            q._rows.pop(self.line,None)
            q._compiled = {}
            q.settings = self.p.settings.copy()
        fx = Optics() if self.compare.isChecked() else self.fx
        for i in self.ids:
            q.settings[i] = replace(q.settings[i],enabled=True,optics=fx)
        self.candidate = q
        self.note.setText('正在合成…')
        self.count.setText('—')
        self.total.clear()
        self.preview.request(q,self.editor.media,(960,540),self.at,self.end if play else None,
                             muted=True,delay=0 if play else .16)

    def poll(self):
        frame,ms,done = self.preview.tick()
        if frame:
            self.view.frame = G.QImage(frame.tobytes(),frame.width,frame.height,frame.width*3,
                                       G.QImage.Format_RGB888).copy()
            self.view.update()
            self.position(ms)
            r = self.candidate._compiled.get('full')
            if r:
                row = self.candidate._rows.get(self.line)
                self.count.setText(str(len(row[1]) if row else 0))
                self.total.setText(f'全工程   {r.events:,} 条   /   200,000')
                message = next((w for w in r.warnings if w.startswith(f'第 {self.line} 行')),None)
                self.note.setToolTip(message or '')
                self.note.setText(message or ('对照中 · 暂时隐藏新光效' if self.compare.isChecked()
                                              else 'libass    /    24 fps    ·    静音预览'))
            else:
                self.note.setText('未检测到 FFmpeg，草稿不显示粒子和扫光')
        if done or self.preview.error:
            self.playing = False
            self.play.setText('▶   播放')
        if self.preview.error:
            self.note.setText(self.preview.error)

    def apply(self,clear=False):
        patch = {'optics':asdict(Optics() if clear else self.fx)}
        if not clear:
            patch['enabled'] = True
        changes = {i:patch for i in self.ids}
        try:
            with self.p.lock:
                if self.rev!=self.p.revision:
                    raise ValueError('工程已变化，请取消后重新打开')
                result = self.p.compile(propose=changes)
                n = self.p.change(changes,'粒子与光效',expected=self.rev)
        except ValueError as ex:
            self.note.setText(str(ex))
            return
        self.editor.original = False
        self.editor.msg = f'光效已更新   ·   {n} 行   ·   全工程 {result.events} 条事件'
        self.editor.refresh()
        self.accept()

    def shutdown(self):
        self.timer.stop()
        self.preview.close()
