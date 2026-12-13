"""Compact, interactive song overview for the arrangement editor."""
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W

BAND_NAMES = {'source':'原样式','upper':'上方','middle':'中央','lower':'下方'}
ROLE_NAMES = {'verse':'主歌','chorus':'副歌','phrase':'乐段'}
COLORS = {'verse':('#204950','#91e4dc'),'chorus':('#503c71','#e0caff'),'phrase':('#343845','#d5d9ee')}


class SongStrip(W.QWidget):
    def __init__(self,dialog):
        super().__init__()
        self.d = dialog
        self.setFixedHeight(46)
        self.setCursor(C.Qt.PointingHandCursor)
        self.setToolTip('点击跳至当前范围内最近的歌词。橙色刻度是切镜候选，白色竖线表示播放位置。')

    def span(self):
        return max(1,max(self.d.p.rows[i-1]['end'] for i in self.d.song.info))

    def mousePressEvent(self,event):
        d = self.d
        if not d.ids:
            return
        pos = round(event.position().x()*self.span()/self.width())
        def distance(j):
            row = d.p.rows[d.ids[j]-1]
            return max(row['start']-pos,pos-row['end'],0)
        n = min(range(len(d.ids)),key=distance)
        d.table.setCurrentCell(n,1)
        d.seek.setValue(max(d.start,min(pos,d.end-10)))

    def paintEvent(self,event):
        d = self.d
        if not d.ids:
            return
        p = G.QPainter(self)
        w = self.width()
        scale = w/self.span()
        p.fillRect(self.rect(),G.QColor('#171923'))
        for n,ids in d.song.groups.items():
            role = d.roles.get(n,d.song.roles[n][0])
            x = round(d.p.rows[ids[0]-1]['start']*scale)
            end = round(max(d.p.rows[i-1]['end'] for i in ids)*scale)
            width = max(1,end-x-2)
            rect = C.QRect(x,7,width,30)
            bg,fg = COLORS[role]
            p.fillRect(rect,G.QColor(bg))
            p.setPen(G.QColor(fg))
            if width>=44:
                title = f'{n:02}  ' if width>=72 else ''
                p.drawText(rect,C.Qt.AlignCenter,title+ROLE_NAMES[role])
            if d.line in ids:
                p.fillRect(x,36,width,2,G.QColor(fg))
        for ms in d.features.cuts:
            p.fillRect(round(ms*scale),0,2,7,G.QColor('#ffb170'))
        p.fillRect(round(d.at*scale),4,2,38,G.QColor('white'))
        p.end()
