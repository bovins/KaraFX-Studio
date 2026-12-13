# Windows 便携版组件

KaraFX 源代码见根目录 LICENSE。便携版通过独立的动态库使用 Qt、PySide6 Essentials 和 shiboken6 6.10.2。Qt 和 Qt for Python 为 The Qt Company Ltd. 及贡献者的作品。选用 LGPLv3，协议文本随包位于 runtime/Qt-licenses。未修改这些库，只选取桌面运行与测试所需模块。可替换 runtime 下的 PySide6 和 shiboken6 两个目录，以调试或修改兼容库。

- Qt 源码 https://download.qt.io/archive/qt/6.10/6.10.2/submodules/
- Qt for Python 源码 https://code.qt.io/cgit/pyside/pyside-setup.git/tree/?h=v6.10.2
- 官方二进制包 https://pypi.org/project/PySide6-Essentials/6.10.2/ 和 https://pypi.org/project/shiboken6/6.10.2/
- CPython、Pillow、Tcl 与 Tk 的许可说明随运行时一并提供。FFmpeg、字体与用户数据不随包分发。

构建时使用 Windows x64 Python 3.14、Pillow、tools/qt-win64.txt 所锁定的组件和 FFmpeg。将 GNU GPLv3 与 LGPLv3 原文分别放到 .local/licenses/GPL-3.0.txt 和 .local/licenses/LGPL-3.0.txt。准备好演示视频及验证结果后运行 python tools/motion_demo.py 、python tools/optics_demo.py、python tools/arrange_demo.py、python tools/song_demo.py（需要 NumPy）和 python tools/portable.py。打包脚本仅使用 Git 跟踪的代码与列明的资源。
