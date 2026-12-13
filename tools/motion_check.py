"""Native interaction, renderer and export checks for the motion workspace."""
import sys
import time
from pathlib import Path
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt, QPoint

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from studio.qt_host import Window
from studio.motion_dialog import MotionDialog
from karafx import restore

out = root/'output'
out.mkdir(exist_ok=True)
win = Window()
e = win.editor
e.muted = True
win.show()
errors = []
sys.excepthook = lambda t,ex,tb: errors.append(repr(ex))


def wait(pred):
    start = time.monotonic()
    while time.monotonic()-start<15:
        win.app.processEvents()
        if errors:
            raise RuntimeError(errors)
        if pred():
            return
        time.sleep(.008)
    raise TimeoutError('Qt rendering timed out')


def drag(plot,dx,dy):
    p = plot.point(d.track.keys[d.k],plot.geometry_map()).toPoint()
    QTest.mousePress(plot,Qt.LeftButton,pos=p)
    QTest.mouseMove(plot,p+QPoint(dx,dy))
    QTest.mouseRelease(plot,Qt.LeftButton,pos=p+QPoint(dx,dy))


try:
    initial = e.p.revision
    wait(lambda: e.preview.last is not None)
    d = MotionDialog(win)
    d.show()
    wait(lambda: d.frame is not None)
    assert d.preview.ff and not d.preview.error
    raw = d.frame.copy()
    drag(d.view,20,-18)
    assert d.track.keys[1].x>0 and d.track.keys[1].y < -18, d.track
    drag(d.graph,30,15)
    assert d.track.keys[1].t>400 and d.track.keys[1].opacity<88
    d.insert_key()
    assert len(d.track.keys)==4
    d.delete_key()
    assert len(d.track.keys)==3
    d.add_btn.click()
    assert len(d.stack)==2
    d.move(-1)
    d.remove()
    d.values['x'].setValue(34)
    d.values['y'].setValue(-42)
    d.values['opacity'].setValue(85)
    d.offsets['end'].setValue(160)
    d.pair.setChecked(True)
    d.zoom.setCurrentIndex(2)
    wait(lambda: not d.preview.pending)
    assert d.frame!=raw and not d.preview.error
    assert d.grab().save(str(out/'KaraFX-Animation-0.4.0.png'))
    d.play.click()
    wait(lambda: d.preview.clock is not None)
    assert d.preview.playing
    d.play.click()
    d.apply_btn.click()
    assert e.p.revision==initial+1 and e.p.settings[2].mode=='line' and e.p.settings[2].enabled
    assert e.p.settings[2].tracks==e.current.tracks
    assert e.current.tracks[0].keys[1].x==34
    wait(lambda:not e.preview.pending)
    compiled = e.p.compile()
    assert restore(compiled.text)==e.p.source
    (out/'motion.ass').write_bytes(compiled.text.encode())
    e.p.save(out/'motion.kfxproj')
    e.history()
    assert not e.current.tracks and not e.p.settings[2].enabled
    e.history(True)
    assert e.p.compile().text==compiled.text
    d = MotionDialog(win)
    d.show()
    d.add_btn.click()
    d.reject()
    assert len(e.current.tracks)==1
    d = MotionDialog(win)
    d.show()
    e.p.change({3:{'strength':1.2}})
    d.apply_btn.click()
    assert d.isVisible() and '取消' in d.status.text()
    d.reject()
    assert not errors, errors
    print('PASS canvas/curve input, keyframes, layer edits, preview, paired styles, undo/redo, cancel, concurrent edits, ASS recovery')
finally:
    sys.excepthook = sys.__excepthook__
    win.confirm = lambda *_: True
    win.close()
