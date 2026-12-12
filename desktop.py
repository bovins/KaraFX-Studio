"""Windows desktop entry point; no networking or package installation on launch."""
import argparse
import os
import sys
from pathlib import Path


def main():
    p=argparse.ArgumentParser()
    p.add_argument('path',nargs='?')
    p.add_argument('--media')
    p.add_argument('--host',choices=['auto','qt','tk'],default='auto')
    args=p.parse_args()
    if sys.platform=='win32':
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()
    runtime=Path(sys.executable).parent
    if (runtime/'tcl').exists():
        os.environ['TCL_LIBRARY']=str(runtime/'tcl/tcl8.6')
        os.environ['TK_LIBRARY']=str(runtime/'tcl/tk8.6')
    if args.host=='tk':
        from studio.tk_host import Window
    else:
        try:
            from studio.qt_host import Window
        except ImportError:
            if args.host=='qt':
                raise
            from studio.tk_host import Window
    win=Window()
    if args.path:
        win.call(win.editor.open,args.path)
    if args.media:
        win.call(win.editor.attach,args.media)
    win.run()


if __name__=='__main__':
    main()
