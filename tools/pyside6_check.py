"""Exercise the real PySide6 host and FFmpeg renderer using only demo material."""
import sys
import tempfile
import time
from pathlib import Path

import PySide6
from PySide6 import QtCore, QtWidgets
from PySide6.QtTest import QTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studio.qt_host import C, Window
from karafx import restore
from karafx.project import Project


def main():
    if C is not QtCore or not issubclass(Window, QtWidgets.QWidget):
        raise RuntimeError('Expected PySide6 as the active Qt binding')
    if not __debug__:
        raise RuntimeError('Run tests without -O')
    win = Window()
    e = win.editor
    e.muted = True
    qt = C.Qt
    errors = []
    win.confirm = lambda *_: False
    win.info = lambda *_: None
    QtWidgets.QMessageBox.warning = lambda *args: errors.append(str(args[-1]))
    sys.excepthook = lambda typ, error, tb: errors.append(repr(error))

    def wait(pred):
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            win.app.processEvents()
            if errors or e.preview.error:
                raise RuntimeError(errors or e.preview.error)
            if pred():
                return
            time.sleep(.005)
        raise TimeoutError('Timed out waiting for the Qt event loop or renderer')

    def row(i, modifiers=qt.KeyboardModifier.NoModifier):
        a, b, x, y = next(rect for rect, key, val in e.widgets if key == 'row' and val == i)
        QTest.mouseClick(win, qt.MouseButton.LeftButton, modifiers, C.QPoint(int((a+x)/2), int((b+y)/2)))

    ctrl = qt.KeyboardModifier.ControlModifier
    try:
        print('PySide6', PySide6.__version__, 'Qt', C.qVersion(), win.app.platformName(), flush=True)
        assert e.preview.ff, 'FFmpeg required for this test'
        win.resize(1440, 900)
        win.show()
        wait(lambda: e.preview.last is not None and win.frame is not None and not e.preview.pending)
        out = ROOT / 'output'
        out.mkdir(exist_ok=True)
        assert win.grab().save(str(out / 'PySide6-Studio.png'))
        print('Rendered', e.media, e.preview.last.size)
        row(1)
        row(3, ctrl)
        assert e.p.selected == [1, 3]
        e.edit({'preset': 'stardust'})
        e.layer(4)
        assert 4 in e.p.settings[1].hidden and e.p.settings[5].preset == 'space'
        QTest.keyClick(win, qt.Key.Key_Z, ctrl)
        assert 4 not in e.p.settings[1].hidden
        QTest.keyClick(win, qt.Key.Key_Y, ctrl)
        assert 4 in e.p.settings[1].hidden
        e.edit({'locked': True})
        e.edit({'preset': 'glow'})
        assert e.p.settings[1].preset == 'stardust'
        row(5)
        e.seek(e.row['start'] + 760)
        e.toggle('original')
        wait(lambda: not e.preview.pending)
        original = e.preview.last.tobytes()
        e.toggle('original')
        wait(lambda: not e.preview.pending)
        assert e.preview.last.tobytes() != original
        start = e.p.at
        QTest.keyClick(win, qt.Key.Key_Space)
        wait(lambda: e.p.at >= start + 500)
        QTest.keyClick(win, qt.Key.Key_Space)
        assert not e.preview.playing
        print('Muted playback advanced', e.p.at - start, 'ms')
        with tempfile.TemporaryDirectory() as tmp:
            win.save = lambda title, name, ext: Path(tmp) / name
            QTest.keyClick(win, qt.Key.Key_S, ctrl | qt.KeyboardModifier.ShiftModifier)
            assert e.path and e.path.exists(), errors
            saved = Project.load(e.path)
            assert saved.settings == e.p.settings
            QTest.keyClick(win, qt.Key.Key_E, ctrl)
            target, = Path(tmp).glob('*.ass')
            assert restore(target.read_bytes().decode('utf8')) == e.p.source
            e.open(e.path)
            assert e.p.settings == saved.settings
            wait(lambda: not e.preview.pending)
        assert not errors, errors
        print('PASS PySide6 paint, selection, edits, locks, undo/redo, libass A/B, playback, save/reopen, ASS round trip')
    finally:
        sys.excepthook = sys.__excepthook__
        win.timer.stop()
        win.confirm = lambda *_: True
        win.close()


if __name__ == '__main__':
    main()
