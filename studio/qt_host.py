"""Native Qt desktop host. Use PySide6, with a compatible PyQt5 test backend."""
import sys
try:
    from PySide6 import QtWidgets as W, QtCore as C, QtGui as G
except ImportError:
    from PyQt5 import QtWidgets as W, QtCore as C, QtGui as G
from .editor import Editor

Qt=C.Qt


class Window(W.QWidget):
    def __init__(self):
        self.app=W.QApplication.instance() or W.QApplication(sys.argv[:1])
        super().__init__()
        self.setWindowTitle('KaraFX Studio 0.5   ·   歌词特效工作室')
        self.setMinimumSize(1050,675)
        screen=self.app.primaryScreen().availableGeometry()
        self.resize(min(1440,screen.width()-24),min(900,screen.height()-52))
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.frame=None
        self.editor=Editor(self)
        self.timer=C.QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(16)

    def permissions(self):
        from .arrange_dialog import permissions
        return permissions(self)

    def arrange(self):
        from .arrange_dialog import ArrangeDialog
        if self.editor.preview.playing:
            self.editor.play()
        dialog = ArrangeDialog(self)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def optics(self):
        from .optics_dialog import OpticsDialog
        self.edit_dialog(OpticsDialog)

    def motion(self):
        if not C.__name__.startswith('PySide6'):
            raise ValueError('动画编辑需要 PySide6')
        from .motion_dialog import MotionDialog
        self.edit_dialog(MotionDialog)

    def edit_dialog(self,cls):
        editor = self.editor
        if editor.current.locked or editor.row['problem']:
            raise ValueError(editor.row['problem'] or '请先解锁当前行')
        if editor.preview.playing:
            editor.play()
        dialog = cls(self)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def run(self):
        self.show()
        self.app.exec()

    def tick(self):
        im=self.editor.tick()
        if im is not None:
            self.frame=G.QImage(im.tobytes(),im.width,im.height,3*im.width,G.QImage.Format_RGB888).copy()
            self.update()

    def paintEvent(self,event):
        painter=G.QPainter(self)
        if self.frame is not None:
            painter.drawImage(0,0,self.frame)
        painter.end()

    def resizeEvent(self,ev):
        self.editor.width=self.width()
        self.editor.height=self.height()
        self.editor.redraw=True

    def call(self,fn,*args):
        try:
            fn(*args)
        except Exception as ex:
            W.QMessageBox.warning(self,'KaraFX Studio',str(ex))

    def mousePressEvent(self,ev):
        self.press(ev)

    def mouseDoubleClickEvent(self,ev):
        self.press(ev,True)

    def press(self,ev,double=False):
        flags=ev.modifiers()
        self.call(self.editor.click,ev.pos().x(),ev.pos().y(),bool(flags & Qt.ControlModifier),
                  bool(flags & Qt.ShiftModifier),double)

    def mouseReleaseEvent(self,ev):
        self.call(self.editor.drag,ev.pos().x(),True)

    def mouseMoveEvent(self,ev):
        x,y=ev.pos().x(),ev.pos().y()
        hot=any(a<=x<=b and v<=y<=z for (a,v,b,z),_,_ in self.editor.widgets)
        self.setCursor(Qt.PointingHandCursor if hot else Qt.ArrowCursor)
        self.editor.drag(x)

    def wheelEvent(self,ev):
        self.editor.wheel(-3 if ev.angleDelta().y()>0 else 3)

    def keyPressEvent(self,ev):
        key={Qt.Key_Space:'space',Qt.Key_Left:'left',Qt.Key_Right:'right',
             Qt.Key_Up:'up',Qt.Key_Down:'down'}.get(ev.key(),chr(ev.key()).lower() if ev.key()<128 else '')
        if ev.modifiers() & Qt.ControlModifier:
            key='ctrl+'+('shift+' if ev.modifiers() & Qt.ShiftModifier else '')+key
        self.call(self.editor.key,key)

    def dragEnterEvent(self,event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self,event):
        for url in event.mimeData().urls():
            if url.isLocalFile():
                file=url.toLocalFile()
                self.call(self.editor.open if file.lower().endswith(('.ass','.kfxproj')) else self.editor.attach,file)

    def closeEvent(self,event):
        if not self.editor.can_close():
            event.ignore()
        else:
            self.editor.close()
            event.accept()

    def confirm(self,title,text):
        return W.QMessageBox.question(self,title,text,W.QMessageBox.Yes|W.QMessageBox.No,
                                      W.QMessageBox.No)==W.QMessageBox.Yes

    def info(self,title,text):
        W.QMessageBox.information(self,title,text)

    def text(self,title,text,value):
        val,ok=W.QInputDialog.getText(self,title,text,text=value)
        return val if ok else None

    def color(self,old):
        val=W.QColorDialog.getColor(G.QColor(old),self)
        return val.name() if val.isValid() else None

    def clipboard(self,value):
        self.app.clipboard().setText(value)

    def open(self,title,types):
        return W.QFileDialog.getOpenFileName(self,title,'',f'适用文件 ({types})')[0]

    def save(self,title,name,ext):
        return W.QFileDialog.getSaveFileName(self,title,name,f'目标文件 (*{ext})')[0]

    def menu(self,entries):
        menu=W.QMenu(self)
        menu.setStyleSheet('QMenu{color:white;background:#24252c} QMenu::item{padding:6px 25px} QMenu::item:selected{background:#51427a}')
        for label,fn in entries:
            menu.addAction(label).triggered.connect(lambda checked=False,fn=fn:self.call(fn))
        menu.exec(G.QCursor.pos())
        menu.deleteLater()
