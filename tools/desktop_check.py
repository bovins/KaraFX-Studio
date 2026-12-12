"""Native offline host smoke test. Does not load the user's media."""
import sys
import os
import time
import tempfile
from pathlib import Path

runtime=Path(sys.executable).parent
if (runtime/'tcl').exists():
    os.environ['TCL_LIBRARY']=str(runtime/'tcl/tcl8.6')
    os.environ['TK_LIBRARY']=str(runtime/'tcl/tk8.6')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio.tk_host import Window
from karafx.project import Project
from karafx import restore

win=Window()
win.root.withdraw()
win.root.geometry('1440x900')
e=win.editor
e.width,e.height=1440,900
e.redraw=True
e.muted=True
def wait_until(pred,timeout=9):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        win.root.update()
        if pred():
            return
        time.sleep(.005)
    raise TimeoutError(e.preview.error or 'GUI timed out')

try:
    wait_until(lambda:e.preview.last is not None)
    dest=Path('output')
    dest.mkdir(exist_ok=True)
    e.redraw=True
    e.tick().save(dest/'desktop.png')
    e.choose(1)
    e.choose(3,ctrl=True)
    assert e.p.selected==[1,3]
    e.edit({'preset':'stardust'})
    e.layer(4)
    assert 4 in e.p.settings[1].hidden and e.p.settings[5].preset=='space'
    e.history()
    assert 4 not in e.p.settings[1].hidden
    e.history(True)
    assert 4 in e.p.settings[1].hidden
    e.edit({'locked':True})
    e.edit({'preset':'glow'})
    assert e.p.settings[1].preset=='stardust'
    e.choose(5)
    e.seek(e.row['start']+760)
    e.toggle('original')
    wait_until(lambda:not e.preview.pending)
    original=e.preview.last.tobytes()
    e.toggle('original')
    wait_until(lambda:not e.preview.pending)
    assert e.preview.last.tobytes()!=original
    saved_ff=e.preview.ff
    e.preview.ff=None
    e.refresh()
    wait_until(lambda:not e.preview.pending)
    assert not e.preview.error
    e.preview.ff=saved_ff
    e.play(True)
    wait_until(lambda:e.p.at>e.row['start']+450)
    e.play()
    e.loop=False
    with tempfile.TemporaryDirectory() as tmp:
        win.save=lambda title,name,ext:Path(tmp)/name
        win.info=lambda *args:None
        e.save(True)
        src=Project.load(e.path)
        assert src.settings==e.p.settings and e.path.exists()
        e.export()
        target=next(Path(tmp).glob('*.ass'))
        assert restore(target.read_bytes().decode('utf8'))==e.p.source
        e.open(e.path)
        assert e.p.settings==src.settings
        assert e.media is None
    print('PASS Tk desktop, video clock, original vs ASS, grouping, locks, undo, project load and export')
finally:
    e.close()
    win.root.destroy()
