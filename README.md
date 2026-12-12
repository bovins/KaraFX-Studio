# KaraFX Studio 0.2.0

供 Aegisub 已打好 K 轴的歌词使用。首选 Windows x64 免安装包。生成的 ASS 只依赖目标环境对应的字体和渲染器。

## 三分钟开始

1. 整包解压至可写目录，双击 **KaraFX.cmd**。程序打开桌面窗口，载入原创双语示例《潮汐通信》。三句依次配置夏風、星屑、余白。命令行窗口运行期间请保留。
2. 点击「打开」选择 UTF-8 的 ASS v4+，再用「载入视频」选择 MP4、FLV、MKV 等本地媒体。若提示字体缺失，可以应用建议替代，或先跳过、选中同样式后点击右侧字体框。替代字体仅写入生成事件。
3. 选择单行，或用 Ctrl / Shift 多选。「同样式」选择所有同名样式行，「全选」只选左侧当前过滤结果。点击预设即可立即应用，调整颜色、强度、分组与图层。默认有 K 的行使用夏風，无 K 和已存在的生成组默认保留。关闭「已启用」可以让选区沿用输入中的内容。
4. 双击行循环，空格播放，L 切换循环。上下键切句，左右键按 24 fps 步进。「原稿 / 特效」切换预览。Ctrl+Z 撤销，Ctrl+Y 重做。点击「锁定」保护选区。下方轨道可拖动定位。
5. Ctrl+S 保存 .kfxproj，Ctrl+Shift+S 另存。工程内嵌输入 ASS，记录每行设置、选区与时间，但仅保存视频文件名。再次打开后用「载入视频」重新关联，原媒体不会被复制。撤销历史只在本次会话保留。
6. Ctrl+E 导出完整 ASS 到新文件，导出结果可在 Aegisub 打开。仅特效与复制行模式不含源稿，粘贴时需有相应样式并注释原行。「恢复源稿」导出去除 KaraFX 已校验区块的原稿。保留原始 ASS，想再改特效请打开工程。
7. 需要外部 AI 编辑时，点击「AI 连接」，按提示选择只读试算或可编辑，参阅 [MCP 操作说明](docs/MCP_API.md)。不需要外部模型也可以使用所有手动编辑功能。

## 视频、字体和运行环境

- 视频合成使用本机 FFmpeg 与 libass，视频时长读取用 ffprobe。在程序根目录的 bin 子目录放置 ffmpeg.exe 和 ffprobe.exe，或使用 C:\Program Files\ffmpeg\bin 或 PATH。FFmpeg 未随包提供。
- 缺 FFmpeg 时自动用静态底图做静音节奏草稿，有简化的文字显示、进度提示和星点。此模式不会播放导入的视频，也不还原字体、复杂特效及真实像素。生成与导出仍可用。
- 实时监看固定 960×540 / 24 fps，按 30 秒分段解码，分段、跳转可能短暂停顿。背景音频由 Windows WAV 播放。最终效果仍建议按目标压制环境确认。
- 使用普通横排、单行 K 标签。带复杂定位、旋转、换行、外部 Effect、缺失字体或可能自动换行的行会跳过，完整导出保留输入。字体位置为近似度量，尚未实现竖排、复杂字形塑造和 VFR 逐帧时钟。缺字与未做特效的译文由目标渲染器处理。旧版 Lua 无迁移逻辑。
- 免安装版内置精简 Python、Pillow、Tcl/Tk。解压后无需联网。完整 ASS、工程、当前会话仅与本机交互；主动连接的外部 MCP 客户端可能按自身配置向模型传输数据。
- 源码使用 Python 3.10+。根目录执行 python -m pip install ".[desktop]" 安装 PySide6 Essentials 与 Pillow，然后用 python desktop.py --host qt。可用 python desktop.py --host tk 显式选择离线宿主。Qt 与 Tk 共用工作区、命令和渲染逻辑。旧浏览器原型仍可通过 python launch.py 运行，不包含 0.2 工程功能。

## Windows x64 桌面验收

源码目录的 KaraFX.cmd 优先使用随包 runtime，其次使用项目 .venv，最后使用系统 Python。以下命令可创建独立的 Qt 环境。测试需要 FFmpeg 和 libass，可先用 python tools/demo.py 生成演示视频。

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install "Pillow>=10"
.\.venv\Scripts\python.exe -m pip install --require-hashes -r tools/qt-win64.txt
.\.venv\Scripts\python.exe tools/pyside6_check.py
~~~

锁定文件适用于标准 Windows x64 CPython 3.10 至 3.14。已有 Pillow 且无法在线安装 Qt 时，将 PyPI 上 PySide6-Essentials 和 shiboken6 的 6.10.2 版 cp39-abi3-win_amd64.whl 放入 .local\wheels，在 Qt 安装命令中加入 --no-index --find-links=.local\wheels。验收脚本输出 output/PySide6-Studio.png，只读示例，不读取个人字幕。

## 命令行

在项目根目录执行。便携版可将 python 替换成 .\runtime\python.exe。

~~~powershell
python -m karafx inspect examples/sea.ass
python -m karafx presets
python -m karafx generate examples/sea.ass --preset summer --style JP -o demo.ass
python -m karafx generate examples/sea.ass --config presets/showcase.json -o mix.ass
python -m karafx generate examples/sea.ass --lines 1,3 --preset stardust --kind clipboard -o rows.txt
python -m karafx restore demo.ass -o original.ass
~~~

## 文档

[需求](docs/PRD.md) · [93 项决定](docs/DECISIONS.md) · [开发路线](docs/ROADMAP.md) · [当前进度](docs/PROGRESS.md) · [SDK](docs/EFFECT_SDK.md) · [MCP](docs/MCP_API.md) · [验证](docs/TEST_PLAN.md) · [Git 接续](docs/GIT.md)
