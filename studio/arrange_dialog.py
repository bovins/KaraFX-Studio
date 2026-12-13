"""Local analysis and review of proposed edits, without mutating the active project."""
from copy import copy
from queue import Queue
from threading import Thread, Event, RLock
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
from karafx.arrange import MODES, STEP, Features, analyze, measure, suggest
from karafx.song import Song
from .song_strip import SongStrip, ROLE_NAMES, BAND_NAMES
from .editor import PRESETS
from .motion_dialog import STYLE, button, caption, strip
from .optics_dialog import Monitor
from .preview import Preview
from .surface import tm

Qt = C.Qt
SHEET = STYLE + """
QLabel#title {font-size:19px;font-weight:bold}
QLabel#sub {color:#abb2c8;font-size:12px}
QFrame#panel {background:#1b1d27;border-radius:10px}
QTableWidget {background:#1b1d27;border:none;outline:none;selection-background-color:#39334f}
QTableWidget::item {padding:6px;border-bottom:1px solid #292c38}
QHeaderView::section {background:#252835;color:#bec4db;border:0;padding:8px;text-align:left}
QTableCornerButton::section {background:#252835;border:0}
QPushButton#primary:disabled {background:#37394b;color:#969aaf}
QComboBox {min-height:19px}
QToolTip {background:#222433;color:#eee;border:1px solid #514974}
"""


def label(text='',role='sub'):
    item = W.QLabel(text)
    item.setObjectName(role)
    item.setTextFormat(Qt.PlainText)
    return item


def permissions(host):
    d = W.QDialog(host)
    d.setWindowTitle('AI 连接   /   会话权限')
    d.setStyleSheet(SHEET)
    layout = W.QVBoxLayout(d)
    layout.setContentsMargins(20,20,20,20)
    layout.setSpacing(14)
    layout.addWidget(caption('允许本机 MCP 客户端执行的操作'))
    levels = W.QComboBox()
    levels.addItems(['L1    只读工程','L2    读取与试算','L3    提交方案，逐句审核后应用','L4    直接修改未锁定行，可撤销'])
    levels.setCurrentIndex(2)
    layout.addWidget(levels)
    share = W.QCheckBox('同时共享本地分析摘要与推荐')
    layout.addWidget(share)
    layout.addWidget(label('摘要含各行音量、重音数与画面均色。不会发送原媒体。\n外部客户端可将共享内容发送给它配置的模型。'))
    strip(layout,None,button('取消',d.reject),button('继续',d.accept))
    if d.exec():
        return levels.currentIndex()+1,share.isChecked()


def worker(media,ff,end,stop,queue):
    try:
        result = analyze(media,ff,end,stop)
    except Exception as ex:
        result = Features(note='分析失败 · '+str(ex))
    queue.put(result)


class Envelope(W.QWidget):
    def __init__(self,dialog):
        super().__init__()
        self.dialog = dialog
        self.setFixedHeight(66)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip('点击定位。紫色为音量，青色标记为音频起音，下方刻度为 K 起点。')

    def mousePressEvent(self,event):
        d = self.dialog
        if d.ids:
            d.seek.setValue(d.start+round(event.position().x()*(d.end-d.start)/self.width()))

    def paintEvent(self,event):
        d = self.dialog
        if not d.ids:
            return
        p = G.QPainter(self)
        w = self.width()
        p.fillRect(self.rect(),G.QColor('#161823'))
        def x(t):
            return round((t-d.start)*w/max(1,d.end-d.start))
        values = d.features.levels
        for k in range(0,w,4):
            a = (d.start+k*(d.end-d.start)//w)//STEP
            b = (d.start+(k+4)*(d.end-d.start)//w)//STEP
            v = max(values[a:max(b,a+1)],default=-70)
            h = max(1,round(22*10**((v+10)/40)))
            p.fillRect(k,31-h,2,2*h,G.QColor('#9983e8' if v>-65 else '#42465d'))
        for t in d.features.cuts:
            if d.start<=t<d.end:
                p.fillRect(x(t),0,2,55,G.QColor('#ffad72'))
        for t in d.features.peaks:
            if d.start<=t<d.end:
                p.fillRect(x(t),2,3,7,G.QColor('#70e4d6'))
        for u in d.p.rows[d.line-1]['units']:
            if u['tag']:
                p.fillRect(x(u['start']),54,2,9,G.QColor('#ffd391'))
        p.fillRect(x(d.at),0,2,self.height(),G.QColor('#ffffff'))
        p.end()


class ArrangeDialog(W.QDialog):
    def __init__(self,host):
        super().__init__(host)
        self.setWindowTitle('KaraFX Studio   /   智能编排')
        self.setStyleSheet(SHEET)
        area = host.screen().availableGeometry()
        self.resize(min(1270,area.width()-32),min(774,area.height()-62))
        self.editor = e = host.editor
        self.p = p = e.p
        self.media = e.media
        self.bridge = e.bridge
        with p.lock:
            self.rev = p.revision
            self.proposal = self.bridge.pending if self.bridge else None
            if self.proposal and self.proposal['revision']!=self.rev:
                self.bridge.resolve(self.proposal,'expired')
                self.proposal = None
            self.base = copy(p)
            self.base.lock = RLock()
            self.base.settings = p.settings.copy()
            self.base._rows = p._rows.copy()
            self.base._compiled = p._compiled.copy()
            self.selection = list(p.selected)
        self.preview = Preview()
        self.queue = Queue()
        self.cancel = Event()
        self.ids = []
        self.excluded = set()
        self.custom = {}
        self.playing = self.busy = False
        self.song = None
        self.roles = {}
        self.follow = []
        self.following = False
        self.features = e.features
        self.line = e.id
        self.start,self.end,self.at = 0,1,p.at
        outer = W.QVBoxLayout(self)
        outer.setContentsMargins(18,15,18,15)
        outer.setSpacing(13)
        self.origin = label('外部 AI  /  待审核' if self.proposal else '本地规则  /  离线分析','status')
        self.scope = W.QComboBox()
        self.scope.addItems(['全部可用 K 轴行','仅当前选区'])
        if len(self.selection)>1:
            self.scope.setCurrentIndex(1)
        self.style = W.QComboBox()
        self.style.addItems(['均衡','柔和','动感'])
        self.design = W.QComboBox()
        self.design.addItems(['逐句推荐','全曲设计'])
        self.avoid = W.QCheckBox('自动避让')
        self.avoid.setChecked(True)
        self.avoid.setToolTip('估计边缘、运动和字幕重叠。整句固定在一个位置。')
        self.avoid.hide()
        if self.proposal:
            self.design.setCurrentIndex(1)
            self.design.hide()
        self.design.currentIndexChanged.connect(self.populate)
        self.avoid.toggled.connect(self.populate)
        self.scope.currentIndexChanged.connect(self.populate)
        self.style.currentIndexChanged.connect(self.populate)
        strip(outer,label('智能编排','title'),self.origin,None,self.design,self.avoid,self.scope,self.style)
        if self.proposal:
            self.scope.hide()
            self.style.hide()
        body = W.QHBoxLayout()
        body.setSpacing(16)
        outer.addLayout(body,1)
        left = W.QVBoxLayout()
        body.addLayout(left,6)
        self.view = Monitor()
        left.addWidget(self.view,1)
        self.overview = SongStrip(self)
        self.overview.hide()
        left.addWidget(self.overview)
        self.wave = Envelope(self)
        left.addWidget(self.wave)
        self.seek = W.QSlider(Qt.Horizontal)
        self.seek.valueChanged.connect(self.scrub)
        self.play = button('▶   试听',self.toggle)
        self.clock = label('00:00.00')
        self.clock.setMinimumWidth(70)
        self.compare = button('对照原效果',self.request)
        self.compare.setCheckable(True)
        self.segment = button('播放本段',self.play_segment)
        self.segment.hide()
        strip(left,self.play,self.segment,self.clock,self.seek,self.compare)
        self.reason = label()
        self.reason.setWordWrap(True)
        self.reason.setMinimumHeight(42)
        left.addWidget(self.reason)
        side = W.QFrame()
        side.setObjectName('panel')
        side.setMinimumWidth(484)
        body.addWidget(side,5)
        right = W.QVBoxLayout(side)
        right.setContentsMargins(13,13,13,13)
        right.setSpacing(10)
        self.stats = label('正在本机分析音频和画面…','status')
        self.stats.setWordWrap(True)
        right.addWidget(self.stats)
        self.table = W.QTableWidget(0,4)
        self.table.setHorizontalHeaderLabels(['采用','行号 / 歌词','原效果 → 方案','强度'])
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(46)
        self.table.setEditTriggers(W.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(W.QAbstractItemView.SingleSelection)
        self.table.setSelectionBehavior(W.QAbstractItemView.SelectRows)
        self.table.setShowGrid(False)
        self.table.horizontalHeader().setSectionResizeMode(1,W.QHeaderView.Stretch)
        self.table.setColumnWidth(0,54)
        self.table.setColumnWidth(2,167)
        self.table.setColumnWidth(3,74)
        self.table.itemChanged.connect(self.rebuild)
        self.table.currentCellChanged.connect(self.focus_line)
        right.addWidget(self.table,1)
        self.why = label('','status')
        self.why.setWordWrap(True)
        self.why.setMinimumHeight(36)
        right.addWidget(self.why)
        self.choices = W.QWidget()
        pickers = W.QHBoxLayout(self.choices)
        pickers.setContentsMargins(0,0,0,0)
        self.role = W.QComboBox()
        self.role.addItem('自动判断',None)
        for key,title in ROLE_NAMES.items():
            self.role.addItem(title,key)
        self.role.currentIndexChanged.connect(self.change_role)
        self.band = W.QComboBox()
        for key,title in BAND_NAMES.items():
            self.band.addItem(title,key)
        self.band.currentIndexChanged.connect(self.edit_patch)
        self.jump = button('看切镜',self.jump_cut)
        for widget in (label('本段'),self.role,label('本句位置'),self.band,self.jump):
            pickers.addWidget(widget)
        self.choices.hide()
        right.addWidget(self.choices)
        self.details = label()
        self.details.setWordWrap(True)
        self.details.setMinimumHeight(42)
        right.addWidget(self.details)
        self.tune = W.QWidget()
        row = W.QHBoxLayout(self.tune)
        row.setContentsMargins(0,0,0,0)
        self.preset = W.QComboBox()
        for key,name in PRESETS.items():
            self.preset.addItem(name,key)
        self.gain = W.QSpinBox()
        self.gain.setRange(0,200)
        self.gain.setSuffix('%')
        self.gain.setKeyboardTracking(False)
        self.tint = button('强调色',self.pick)
        self.preset.currentIndexChanged.connect(self.edit_patch)
        self.gain.valueChanged.connect(self.edit_patch)
        for item in (self.preset,self.gain,self.tint,button('恢复推荐',self.reset_patch)):
            row.addWidget(item)
        right.addWidget(self.tune)
        self.tune.hide()
        self.select_all = button('全选',lambda:self.check_all(True))
        self.select_none = button('清空勾选',lambda:self.check_all(False))
        self.count = label()
        strip(right,self.select_all,self.select_none,None,self.count)
        self.foot = label('仅修改预设、动效强度与强调色。保留 K 轴、图层及光效。')
        self.foot.setMinimumWidth(395)
        self.foot.setSizePolicy(W.QSizePolicy.Ignored,W.QSizePolicy.Preferred)
        self.apply_btn = button('应用勾选行',self.apply)
        self.apply_btn.setObjectName('primary')
        self.decline = button('退回方案',self.decline_plan)
        self.decline.setVisible(bool(self.proposal))
        strip(outer,self.foot,None,self.decline,button('关闭',self.reject),self.apply_btn)
        self.enable(False)
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(16)
        self.finished.connect(self.shutdown)
        if self.features is None:
            Thread(target=worker,args=(self.media,self.preview.ff,max(r['end'] for r in p.rows),
                                       self.cancel,self.queue),daemon=True).start()
        else:
            self.populate()

    def enable(self,ok):
        for widget in (self.play,self.compare,self.seek,self.apply_btn,self.select_all,self.select_none):
            widget.setEnabled(ok)

    def change_role(self):
        if self.busy or not self.ids or not self.song:
            return
        n = self.song.section[self.line]
        if self.role.currentData():
            self.roles[n] = self.role.currentData()
        else:
            self.roles.pop(n,None)
        self.populate()

    def jump_cut(self):
        cuts = self.song.zones[self.line]['cuts']
        if cuts:
            target = next((ms for ms in cuts if ms>self.at+500),cuts[0])
            self.at = max(self.start,target-450)
            self.request(True)

    def custom_key(self,i):
        return (self.design.currentIndex(),self.style.currentIndex(),i)

    def populate(self):
        if self.features is None:
            return
        self.busy = True
        scope = self.selection if self.scope.currentIndex() else self.base.settings
        if self.proposal:
            scope = self.proposal['changes']
        self.whole = self.design.currentIndex()==1
        self.avoid.setVisible(self.whole and not self.proposal)
        mood = MODES[self.style.currentIndex()]
        if self.whole:
            if self.song is None:
                self.song = Song(self.base,self.features)
            wanted = set(scope)
            self.info = {i:m for i,m in self.song.info.items() if i in wanted}
            plan = self.song.plan(mood,self.roles,self.avoid.isChecked())
            self.patches = {i:plan[i] for i in self.info}
        else:
            self.info = measure(self.base,self.features,scope)
            self.patches = suggest(self.info,mood)
        if self.proposal:
            self.patches = self.proposal['changes']
        self.ids = list(self.info)
        self.segment.setVisible(self.whole and bool(self.ids))
        self.overview.setVisible(self.whole and bool(self.ids))
        self.choices.setVisible(self.whole and bool(self.ids) and not self.proposal)
        self.tune.setVisible(bool(self.ids) and not self.proposal)
        if not self.proposal:
            for i in self.ids:
                override = self.custom.get(self.custom_key(i))
                if override:
                    self.patches[i].update(override)
        self.table.setRowCount(0)
        self.table.setRowCount(len(self.ids))
        for j,i in enumerate(self.ids):
            before,after = self.base.settings[i],self.patches[i]
            row = self.p.rows[i-1]
            title = f"{i:02}   {row['text']}"
            change = PRESETS[before.preset]+' → '+PRESETS[after['preset']]
            if self.whole:
                change = PRESETS[after['preset']]+'   /   '+BAND_NAMES[after.get('band',before.band)]
            for k,value in enumerate(('',title,change,f"{after['strength']:.0%}")):
                cell = W.QTableWidgetItem(value)
                if k==0:
                    cell.setFlags(cell.flags()|Qt.ItemIsUserCheckable)
                    cell.setCheckState(Qt.Unchecked if i in self.excluded else Qt.Checked)
                if k==2:
                    cell.setForeground(G.QColor('#c6b8ff'))
                cell.setToolTip(f'第 {i} 行   ·   {value}')
                self.table.setItem(j,k,cell)
        tempo = f'约 {self.features.bpm} BPM' if self.features.bpm else '无稳定拍速'
        self.table.horizontalHeaderItem(2).setText('方案 / 位置' if self.whole else '原效果 → 方案')
        parts = [tempo,f'{len(self.ids)} 句可编排']
        if self.whole:
            parts.extend((f'{len(self.song.groups)} 段',f'{len(self.features.cuts)} 处切镜候选'))
        self.stats.setText('   ·   '.join(filter(None,[*parts,self.features.note])))
        self.enable(bool(self.ids))
        if not self.ids:
            self.preview.stop()
            self.view.frame = None
            self.view.update()
            self.wave.update()
            self.details.clear()
            self.why.clear()
            self.foot.clear()
            self.clock.clear()
            self.count.clear()
            self.reason.setText('范围内没有可用歌词。请检查 K 轴、启用状态与锁定状态。')
        else:
            j = self.ids.index(self.line) if self.line in self.ids else 0
            self.table.setCurrentCell(j,1)
        self.busy = False
        if self.ids:
            self.rebuild()

    def check_all(self,checked):
        self.busy = True
        for j in range(len(self.ids)):
            self.table.item(j,0).setCheckState(Qt.Checked if checked else Qt.Unchecked)
        self.busy = False
        self.rebuild()

    def rebuild(self):
        if self.busy or not self.ids:
            return
        self.changes = {i:self.patches[i] for j,i in enumerate(self.ids)
                        if self.table.item(j,0).checkState()==Qt.Checked}
        self.excluded.difference_update(self.changes)
        self.excluded.update(set(self.ids)-self.changes.keys())
        self.count.setText(f'已选 {len(self.changes)} / {len(self.ids)}')
        q = copy(self.base)
        q.lock = RLock()
        q._compiled = {}
        q._rows = self.base._rows.copy()
        q.settings = self.base.settings.copy()
        if self.changes:
            try:
                q.settings.update(self.base.checked(self.changes,True))
            except ValueError as ex:
                self.enable(False)
                self.select_none.setEnabled(True)
                self.foot.setText(str(ex))
                self.preview.stop()
                return
        self.enable(True)
        self.candidate = q
        self.apply_btn.setEnabled(bool(self.changes))
        self.focus_line(self.table.currentRow())

    def focus_line(self,j,*args):
        if self.busy or not 0<=j<len(self.ids):
            return
        self.line = i = self.ids[j]
        r = self.p.rows[i-1]
        self.start,self.end = r['start'],r['end']
        if not self.start<=self.at<self.end:
            self.at = (self.start+self.end)//2
        m = self.info[i]
        after = self.patches[i]
        old = self.base.settings[i]
        db = f'{m.db:.1f} dBFS   ·   {m.hits} 个 K 起点贴近重音' if m.db is not None else '无音量数据'
        light = f'画面均色 {m.color}   ·   亮度 {m.light}%' if m.color else '无画面数据'
        self.reason.setText(f'第 {i} 行    /    {db}    ·    每秒 {m.density:g} 个音节\n{light}    ·    青色标记为起音，金色为 K 起点')
        self.details.setText(f"第 {i} 行    {PRESETS[old.preset]}  →  {PRESETS[after['preset']]}     "
                             f"{old.strength:.0%}  →  {after['strength']:.0%}\n强调色    {old.accent}  →  {after['accent']}")
        self.preset.blockSignals(True)
        self.gain.blockSignals(True)
        self.preset.setCurrentIndex(self.preset.findData(after['preset']))
        self.gain.setValue(round(after['strength']*100))
        self.preset.blockSignals(False)
        self.gain.blockSignals(False)
        self.tint.setText('  '+after['accent'])
        self.tint.setStyleSheet('border-left:10px solid '+after['accent'])
        if self.whole:
            n = self.song.section[i]
            role,evidence = self.song.roles[n]
            zone = self.song.zones[i]
            band = after.get('band',old.band)
            self.role.blockSignals(True)
            self.role.setCurrentIndex(self.role.findData(self.roles[n]) if n in self.roles else 0)
            self.role.blockSignals(False)
            self.band.blockSignals(True)
            self.band.setCurrentIndex(self.band.findData(band))
            self.band.blockSignals(False)
            self.jump.setEnabled(bool(zone['cuts']))
            self.details.setText(self.details.text()+'    ·    '+BAND_NAMES[old.band]+' → '+BAND_NAMES[band])
            scores = '    '.join(BAND_NAMES[k]+' '+('避开' if k in zone['blocked'] else str(zone['scores'].get(k,'—')))
                                 for k in ('upper','middle','lower'))
            self.reason.setText(f'{db}    ·    {light}\n区域干扰（越低越好）    {scores}    ·    橙色为切镜')
            if band in zone['blocked']:
                reason = '此位置可能与其他字幕或边缘重叠'
            elif self.proposal:
                reason = '外部提案，请核对位置与效果'
            elif self.custom_key(i) in self.custom:
                reason = '本句已微调'
            elif not self.avoid.isChecked():
                reason = '保留当前位置'
            else:
                reason = zone['reason']
            evidence = '手动指定' if n in self.roles else evidence
            title = ROLE_NAMES[self.roles.get(n,role)]
            self.why.setText(f'第 {n} 段  ·  {title}  /  {evidence}\n{reason}    ·    本句切镜 {len(zone["cuts"])} 处')
            if not self.following:
                self.request()
            return
        if self.proposal:
            note = '外部提案。请核对原效果和修改后的画面。'
        elif self.custom_key(i) in self.custom:
            note = '已手动调整。点「恢复推荐」可还原本句。'
        else:
            note = {'pulse':'K 起点贴近重音，用缩放强调演唱节奏。',
                    'glow':'画面偏暗，用柔光突出当前音节。',
                    'stardust':'动感较强，用星屑突出音节起点。',
                    'sweep':'音节密集，用连续填充减少跳动。',
                    'fade':'减弱视线干扰，让歌词平稳进出。',
                    'space':'保留柔和的演唱变色，减少大幅移动。',
                    'summer':'用上浮和扫光提示正在演唱的字。',
                    'rise':'换段时逐字上浮，提示新段落。'}[after['preset']]
        self.why.setText(f'段落 {m.section:02}    /    '+note)
        self.request()

    def edit_patch(self, *args, color=None):
        if self.busy or self.proposal or not self.ids:
            return
        patch = self.custom.setdefault(self.custom_key(self.line),{})
        if color:
            patch['accent'] = color
        elif self.sender() is self.band:
            patch['band'] = self.band.currentData()
        elif self.sender() is self.preset:
            patch['preset'] = self.preset.currentData()
        else:
            patch['strength'] = self.gain.value()/100
        self.populate()

    def reset_patch(self):
        self.custom.pop(self.custom_key(self.line),None)
        self.populate()

    def pick(self):
        color = self.parent().color(self.patches[self.line]['accent'])
        if color:
            self.edit_patch(color=color.upper())

    def position(self,at):
        self.at = at
        self.clock.setText(tm(at))
        self.seek.blockSignals(True)
        self.seek.setRange(self.start,max(self.start,self.end-10))
        self.seek.setValue(at)
        self.seek.blockSignals(False)
        self.wave.update()
        self.overview.update()

    def toggle(self):
        if not self.playing:
            self.at = self.start
        self.request(not self.playing)

    def scrub(self,value):
        self.at = value
        self.request()

    def play_segment(self):
        n = self.song.section[self.line]
        group = set(self.song.groups[n])
        rows = [j for j,i in enumerate(self.ids) if i in group]
        self.table.setCurrentCell(rows[0],1)
        self.at = self.start
        self.request(True,rows)

    def request(self,play=False,follow=None):
        self.follow = follow or []
        self.position(self.at)
        self.playing = play
        self.play.setText('Ⅱ   停止' if play else '▶   试听')
        target = self.base if self.compare.isChecked() else self.candidate
        self.foot.setText('正在合成…')
        end = self.end
        if self.follow:
            end = max(self.p.rows[self.ids[j]-1]['end'] for j in self.follow)
        self.preview.request(target,self.media,(960,540),self.at,end if play else None,
                             muted=self.editor.muted,delay=0 if play else .12)

    def poll(self):
        if self.features is None and not self.queue.empty():
            self.features = self.queue.get_nowait()
            if self.media==self.editor.media and self.p is self.editor.p:
                with self.p.lock:
                    self.editor.features = self.features
                    if self.bridge and self.bridge.active and self.bridge.share:
                        self.bridge.features = self.features
            self.populate()
        frame,ms,done = self.preview.tick()
        if frame:
            self.view.frame = G.QImage(frame.tobytes(),frame.width,frame.height,
                                       frame.width*3,G.QImage.Format_RGB888).copy()
            self.view.update()
            if self.follow and ms>=self.end:
                for j in self.follow:
                    r = self.p.rows[self.ids[j]-1]
                    if r['start']<=ms<r['end']:
                        self.following = True
                        try:
                            self.table.setCurrentCell(j,1)
                        finally:
                            self.following = False
                        break
            self.position(ms)
            target = self.base if self.compare.isChecked() else self.candidate
            result = target._compiled.get('full')
            kind = '原效果' if self.compare.isChecked() or self.line not in self.changes else '编排预览'
            summary = f'全工程 {result.events:,} 条事件' if result else '草稿预览'
            self.foot.setText(f'{kind}    ·    {summary}    ·    保留 K 轴、动画图层与独立光效')
        if done or self.preview.error:
            self.playing = False
            self.follow = []
            self.play.setText('▶   试听')
        if self.preview.error:
            self.foot.setText(self.preview.error)
            self.view.frame = None
            self.view.update()
        if self.stale():
            self.apply_btn.setEnabled(False)
            self.foot.setText('工程或提案已变化，请关闭后重新打开。')

    def stale(self):
        return (self.p is not self.editor.p or self.p.revision!=self.rev or self.editor.media!=self.media
                or self.proposal is not None and self.bridge.pending is not self.proposal)

    def decline_plan(self):
        if self.proposal and not self.stale():
            self.bridge.resolve(self.proposal,'rejected')
        self.reject()

    def apply(self):
        try:
            if self.stale():
                raise ValueError('工程已变化，请重新打开')
            result = self.candidate.compile()
            with self.p.lock:
                if self.stale():
                    raise ValueError('工程已变化，请重新打开')
                n = self.p.change(self.changes,'AI · 审核方案' if self.proposal else '智能编排',self.rev,True)
                if self.proposal:
                    self.bridge.resolve(self.proposal,'accepted',self.changes)
        except (ValueError,OSError) as ex:
            self.foot.setText(str(ex))
            return
        self.editor.original = False
        self.editor.msg = f'已编排 {n} 行   ·   全工程 {result.events} 条事件   ·   Ctrl+Z 撤销'
        self.editor.refresh()
        self.accept()

    def shutdown(self):
        self.cancel.set()
        self.timer.stop()
        self.preview.close()
