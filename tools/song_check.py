"""PySide review, cut playback and exact ASS roundtrip on generated demo media."""
import sys
import time
import threading
from pathlib import Path
from PySide6.QtTest import QTest
from PySide6.QtCore import QPoint, Qt

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from karafx import restore
from karafx.project import Project
from studio.qt_host import Window
from studio.arrange_dialog import ArrangeDialog

out = root/'output'
out.mkdir(exist_ok=True)
assets = root/'examples' if (root/'examples/Refraction-bg.mp4').is_file() else out
win = Window()
win.show()
e = win.editor
e.muted = True
errors = []
sys.excepthook = lambda typ,err,tb:errors.append(repr(err))
threading.excepthook = lambda args:errors.append(repr(args.exc_value))


def wait(pred):
    until = time.monotonic()+20
    while time.monotonic()<until:
        win.app.processEvents()
        if errors:
            raise RuntimeError(errors)
        if pred():
            return
        time.sleep(.006)
    raise TimeoutError('等待画面超时')


def rendered():
    wait(lambda:d.view.frame is not None and not d.preview.pending)
    assert not d.preview.error,d.preview.error
    win.app.processEvents()
    return d.view.frame.copy()


try:
    e.open(assets/'Refraction-source.ass')
    e.attach(assets/'Refraction-bg.mp4')
    wait(lambda:e.preview.last is not None)
    initial = e.p.compile()
    d = ArrangeDialog(win)
    d.design.setCurrentIndex(1)
    d.show()
    rendered()
    assert d.features.cuts==(3000,4500,9000,12000)
    assert len(d.song.groups)==4 and d.song.roles[2][0]=='chorus'
    QTest.mouseClick(d.overview,Qt.LeftButton,Qt.NoModifier,QPoint(int(d.overview.width()*.23),18))
    assert d.line==2 and d.jump.isEnabled()
    d.seek.setValue(4090)
    frame = rendered()
    assert d.changes[2]['band']=='lower'
    assert d.grab().save(str(out/'KaraFX-Song-0.6.0.png'))
    d.compare.click()
    assert rendered()!=frame
    d.compare.click()
    assert rendered()==frame
    d.jump.click()
    wait(lambda:d.at>=4600)
    d.play.click()
    rendered()
    d.segment.click()
    wait(lambda:d.line==3 and d.at>=6250)
    assert d.playing and d.preview.start==3100
    d.play.click()
    rendered()
    d.table.selectRow(1)
    d.role.setCurrentIndex(d.role.findData('verse'))
    assert all(d.changes[i]['preset']=='space' for i in [2,3])
    assert d.changes[5]['preset']=='stardust'
    d.role.setCurrentIndex(0)
    d.avoid.click()
    assert all('band' not in patch for patch in d.changes.values())
    d.band.setCurrentIndex(d.band.findData('upper'))
    assert d.changes[2]['band']=='upper'
    d.reset_patch()
    d.avoid.click()
    assert d.changes[2]['band']=='lower'
    d.scope.setCurrentIndex(1)
    assert d.ids==[1]
    d.scope.setCurrentIndex(0)
    expected = d.candidate.compile()
    assert expected.text==(assets/'Refraction.ass').read_bytes().decode()
    d.apply_btn.click()
    assert not d.isVisible()
    assert e.p.compile()==expected and restore(expected.text)==e.p.source
    assert Project.load(assets/'Refraction.kfxproj').compile()==expected
    e.history()
    assert e.p.compile()==initial
    e.history(True)
    assert e.p.compile()==expected
    print('PASS 4 cuts, repeat detection, section override, band preview, timeline, ASS, project and undo')
finally:
    win.confirm = lambda *_:True
    win.close()
    wait(lambda:not Path(e.preview.temp.name).exists())
    sys.excepthook = sys.__excepthook__
    threading.excepthook = threading.__excepthook__
    assert not errors,errors
