"""Windows PySide6 preview, isolated edits and reversible export."""
import sys
import time
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from studio.qt_host import Window
from studio.optics_dialog import OpticsDialog
from karafx import restore

out = root/'output'
out.mkdir(exist_ok=True)
win = Window()
win.show()
e = win.editor
e.muted = True
errors = []
sys.excepthook = lambda typ,err,tb:errors.append(repr(err))


def wait(pred):
    deadline = time.monotonic()+16
    while time.monotonic()<deadline:
        win.app.processEvents()
        if errors:
            raise RuntimeError(errors)
        if pred():
            return
        time.sleep(.006)
    raise TimeoutError('Preview timed out')


def rendered():
    wait(lambda:not d.preview.pending)
    assert not d.preview.error, d.preview.error
    return d.view.frame.copy()


try:
    wait(lambda: e.preview.last is not None)
    assert e.preview.ff
    initial = e.p.compile()
    ver = e.p.revision
    d = OpticsDialog(win)
    d.show()
    d.groups['quality'][0].button(2).click()
    d.values['amount'].setValue(4)
    d.values['radius'].setValue(115)
    d.values['life'].setValue(900)
    d.link.click()
    d.seek.setValue(2370)
    actual = rendered()
    count = int(d.count.text())
    assert count>36 and d.jump.isEnabled()
    win.app.processEvents()
    assert d.count.width()>=d.count.fontMetrics().horizontalAdvance(d.count.text())
    assert d.total.width()>=d.total.fontMetrics().horizontalAdvance(d.total.text())
    assert d.grab().save(str(out/'KaraFX-Optics-0.4.0.png'))
    d.compare.click()
    assert rendered()!=actual
    assert int(d.count.text())<count
    d.compare.click()
    assert rendered()==actual
    d.jump.click()
    wait(lambda:d.preview.playing and d.at>=4330)
    d.play.click()
    rendered()
    assert e.p.revision==ver
    d.apply_btn.click()
    assert not d.isVisible() and e.p.revision==ver+1
    assert e.current.optics.link and e.current.optics.quality=='fine'
    result = e.p.compile()
    assert restore(result.text)==e.p.source and result.events>initial.events
    e.history()
    assert e.p.compile()==initial
    e.history(True)
    assert e.p.compile()==result
    d = OpticsDialog(win)
    d.show()
    d.groups['particles'][0].button(3).click()
    d.reject()
    assert e.p.compile()==result
    d = OpticsDialog(win)
    d.show()
    e.p.change({3:{'strength':1.35}})
    d.apply_btn.click()
    assert '工程已变化' in d.note.text()
    d.reject()
    assert not errors,errors
    print('PASS optics preview, A/B, seeded rendering, transition playback, undo, ASS recovery, cancel and revision guard')
finally:
    sys.excepthook = sys.__excepthook__
    win.confirm = lambda *_: True
    win.close()
