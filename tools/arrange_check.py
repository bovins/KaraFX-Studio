"""Real media, desktop and authenticated client round trip for 0.5."""
import json
import sys
import tempfile
import threading
import time
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from studio.qt_host import Window
from studio.arrange_dialog import ArrangeDialog, Qt
from karafx import restore
from karafx.session import Bridge, remote

out = root/'output'
out.mkdir(exist_ok=True)
win = Window()
win.show()
e = win.editor
e.muted = True
errors = []
threading.excepthook = lambda args:errors.append(repr(args.exc_value))
sys.excepthook = lambda typ,err,tb:errors.append(repr(err))


def wait(pred):
    until = time.monotonic()+20
    while time.monotonic()<until:
        win.app.processEvents()
        if errors:
            raise RuntimeError(errors)
        if pred():
            return
        time.sleep(.005)
    raise TimeoutError('Preview timed out')


def rendered():
    wait(lambda:d.view.frame is not None and not d.preview.pending)
    assert not d.preview.error, d.preview.error
    return d.view.frame.copy()


def show():
    dialog = ArrangeDialog(win)
    dialog.show()
    return dialog


try:
    wait(lambda:e.preview.last is not None)
    before = e.p.compile()
    rev = e.p.revision
    d = show()
    frame = rendered()
    assert d.ids==[1,3,5] and d.features.bpm==120 and d.info[1].hits>=2
    assert d.info[3].color and d.info[5].db
    win.app.processEvents()
    assert d.grab().save(str(out/'KaraFX-Arrange-0.6.0.png'))
    d.compare.click()
    assert frame!=rendered()
    d.compare.click()
    assert frame==rendered()
    d.select_none.click()
    assert not d.apply_btn.isEnabled()
    d.style.setCurrentIndex(1)
    assert not d.changes
    d.style.setCurrentIndex(0)
    d.select_all.click()
    d.gain.setValue(135)
    assert d.changes[1]['strength']==1.35
    d.preset.setCurrentIndex(d.preset.findData('slide'))
    assert d.changes[1]['preset']=='slide'
    d.reset_patch()
    assert d.changes[1]['preset']=='glow'

    d.scope.setCurrentIndex(1)
    assert d.ids==[1]
    d.scope.setCurrentIndex(0)
    d.style.setCurrentIndex(2)
    d.table.selectRow(1)
    assert d.line==3
    d.play.click()
    wait(lambda:d.playing and d.at>=4800)
    d.play.click()
    rendered()
    assert e.p.revision==rev
    d.table.item(2,0).setCheckState(Qt.Unchecked)
    expected = d.candidate.compile()
    d.apply_btn.click()
    assert e.p.revision==rev+1 and e.p.settings[5].preset=='space'
    assert e.p.compile()==expected and restore(expected.text)==e.p.source
    e.history()
    assert e.p.compile()==before
    d = show()
    e.p.change({3:{'locked':True}})
    d.apply()
    assert '工程已变化' in d.foot.text()
    d.reject()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'analysis.kfxsession'
        e.bridge = Bridge(e.p,path,level=3,share=True)
        e.features = None
        d = show()
        rendered()
        d.reject()
        def call(name='studio_state',**args):
            return json.loads(remote(path,name,args)['text'])
        state = call()
        assert sorted(state['arrangement']['changes'])==['1','5']
        plan = dict(revision=e.p.revision,changes=state['arrangement']['changes'])
        call('studio_submit',**plan)
        wait(lambda:e.last_pending is not None)
        d = show()
        assert d.proposal and d.ids==[1,5]
        d.decline.click()
        assert call()['receipt']['status']=='rejected'
        call('studio_submit',**plan)
        d = show()
        d.table.item(1,0).setCheckState(Qt.Unchecked)
        d.apply_btn.click()
        assert call()['receipt']['accepted']==[1]
        assert e.p.settings[3].locked and e.p.settings[5].preset=='space'
        e.history()
        assert e.p.compile()==before
        e.disconnect()
    for _ in range(3):
        d = show()
        rendered()
        d.reject()
        wait(lambda:not Path(d.preview.temp.name).exists())
    assert not errors,errors
    print('PASS 120 BPM, real picture, A/B, scope, playback, partial approval, undo, stale proposal and MCP receipt')
finally:
    sys.excepthook = sys.__excepthook__
    win.confirm = lambda *_:True
    win.close()
    wait(lambda:not Path(e.preview.temp.name).exists())
    threading.excepthook = threading.__excepthook__
    assert not errors,errors
