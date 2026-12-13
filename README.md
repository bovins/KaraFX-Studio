# KaraFX Studio 0.6.0

供 Aegisub 已打好 K 轴的歌词使用。首选 Windows x64 免安装包。生成的 ASS 只依赖目标环境对应的字体和渲染器。

## 三分钟开始

1. 整包解压至可写目录，双击 **KaraFX.cmd**。程序打开桌面窗口，载入原创双语示例《潮汐通信》。三句依次配置夏風、星屑、余白。命令行窗口运行期间请保留。
2. 点击「打开」选择 UTF-8 的 ASS v4+，再用「载入视频」选择 MP4、FLV、MKV 等本地媒体。若提示字体缺失，可以应用建议替代，或先跳过、选中同样式后点击右侧字体框。替代字体仅写入生成事件。
3. 选择单行，或用 Ctrl / Shift 多选。「同样式」选择所有同名样式行，「全选」只选左侧当前过滤结果。点击预设即可立即应用，调整颜色、强度、分组与图层。默认有 K 的行使用夏風，无 K 和已存在的生成组默认保留。关闭「已启用」可以让选区沿用输入中的内容。
4. 双击行循环，空格播放，L 切换循环。上下键切句，左右键按 24 fps 步进。「原稿 / 特效」切换预览。Ctrl+Z 撤销，Ctrl+Y 重做。点击「锁定」保护选区。下方轨道可拖动定位。
5. Ctrl+S 保存 .kfxproj，Ctrl+Shift+S 另存。工程内嵌输入 ASS，记录每行设置、选区与时间，但仅保存视频文件名。再次打开后用「载入视频」重新关联，原媒体不会被复制。撤销历史只在本次会话保留。
6. Ctrl+E 导出完整 ASS 到新文件，导出结果可在 Aegisub 打开。仅特效与复制行模式不含源稿，粘贴时需有相应样式并注释原行。「恢复源稿」导出去除 KaraFX 已校验区块的原稿。保留原始 ASS，想再改特效请打开工程。
7. 需要外部 AI 编辑时，点击「AI 连接」，默认 L3 送审，分享分析摘要需另行勾选，参阅 [MCP 操作说明](docs/MCP_API.md)。不需要外部模型也可以使用所有手动编辑功能。

## 全曲设计 · 0.6

1. 打开便携包 examples/Refraction-source.ass，载入 examples/Refraction-bg.mp4。点击「智能编排」，把「逐句推荐」切换成「全曲设计」。也可直接打开已应用的 Refraction.kfxproj 并重新关联视频。原稿和成稿 Refraction.ass 均随包提供。
2. 全曲模式根据所有已启用、未锁定、可用的 K 行分析重复歌词、停顿和相对响度，推测主歌、副歌或普通乐段。选择「仅当前选区」不会改变全曲段号。勾选决定应用哪些行。段落颜色条可点击定位，橙色刻度为切镜候选。点击「播放本段」从范围内本段第一句播到最后一句，「看切镜」试听当前句内的镜头变化。
3. 用「本段」修正段落类型。副歌默认使用星屑，柔和模式使用夏風，主歌适当降低强度。密集音节优先连续填充。用「本句位置」可在原样式、上方、中央、下方之间选择。单句手动值优先于自动建议，「恢复推荐」清除本句微调。切换回逐句推荐保留工程中的原有位置。
4. 全曲模式下默认开启自动避让。关闭后不自动改位置，保留明确指定的单句位置。对照原效果后点击「应用勾选行」，Ctrl+Z 可整批撤销。仅保存实际应用的预设、强度、颜色和位置，未提交的段落判断与分析结果只在本次窗口或会话中使用。
5. 视频按每秒 4 帧采样为 32×18 色块，用亮度与颜色变化估计切镜。画面中央 75% 宽度内的纹理、运动和过亮区域会提高干扰分。避让参考同时显示的字幕、画面边缘和上句位置。遇到无法判定的复杂字幕或没有视频时保留当前位置。估计不涵盖人脸、人物轮廓、全部粒子和动画边界。请检查译文和复杂镜头，必要时手动调整。

命令行加 --song 使用全曲设计，加 --keep-position 可保持原位置。默认仍为逐句推荐。

~~~powershell
python -m karafx arrange examples/Refraction-source.ass --media examples/Refraction-bg.mp4 --song -o output-song.ass
~~~

## 智能编排 · 0.5

1. 启动 PySide6 桌面，打开含 K 轴的 ASS 并载入本地视频或音频。点击「智能编排」后台分析。没有媒体或 FFmpeg 时按 K 轴密度和停顿给出建议。便携版直接打开自带示例即可体验。
2. 多选时默认仅当前选区，单选时默认全部可用 K 轴行。排除锁定、未启用、无 K、有解析问题和已识别的生成组。选择均衡、柔和或动感。对照原效果，点击音量图或拖动滑块定位，点击试听从句首播放。青色标记是音频起音，金色标记来自 K 轴。
3. 本地方案可以改每句的预设、强度和强调色，也可以恢复推荐。切换风格仍会记住取消勾选的行。点击「应用勾选行」一次提交，Ctrl+Z 整批撤销。关闭窗口放弃未应用的本地修改。只改这三个参数，保留原始时轴、动画图层和独立光效。部分基础预设不使用强调色。
4. 演示工程 examples/Cadence.kfxproj 可重新关联 examples/sea.mp4。Cadence.json 记录均衡推荐，Cadence.ass 和 Cadence.mp4 分别为导出和成片。启动时的默认预设和载入原始海面字幕的默认值不同，应用全部推荐后生成相同效果。
5. 外部模型通过 MCP 客户端接入。L3 模型调用 studio_submit 后，顶部入口变为「待审核」。可逐行预览、勾选采纳或退回。关闭审核窗口暂存该提案，断开连接清除。未勾选共享分析时客户端仍可读取工程内的歌词与参数。详见 [MCP 说明](docs/MCP_API.md)。

本地编排无需账号，使用规则推断。音频以 20 ms 为单位分析响度，统计距 K 起点 90 ms 内的起音，只在连续间隔较稳定时估计 BPM，弱起和切分音可能影响结果。逐句推荐使用每秒两次的全帧均色和亮度。选中歌词间隔至少 1.4 秒时划分新段。分析至末行结束，最多前 20 分钟，后续仅按 K 轴推断。重新载入媒体清空分析缓存。未包含人声分离、语义理解或内置云模型。

命令行省略 -o 时只输出 JSON。指定 -o 时另存完整 ASS，未命中的行保持原样。可选 --lines 1,3 及 --mood balanced、soft、live。此命令不会覆盖已有文件。

~~~powershell
python -m karafx arrange examples/sea.ass --media examples/sea.mp4 --mood balanced -o arranged.ass
~~~

## 粒子与光效 · 0.4

1. 在便携版中打开 examples/Afterglow.kfxproj，再点「载入视频」选择 examples/sea.mp4。第一句是青色微粒和正向扫光，第二句是金色环绕和逆向扫光，第三句是紫色笔画碎片。成片对照见 examples/Afterglow.mp4，可恢复字幕见 examples/Afterglow.ass。
2. 选一行，点击时间轴旁的「粒子与光效」。初次打开会试放微粒和扫光。粒子与扫光可单独关闭，关闭粒子后仍可单用跨行转场。原预设自带的扫光和星光由右侧图层开关控制。
3. 「草稿 / 标准 / 精细」决定采样密度和曲线分段。强度调节发射数量、幅度和光带，半径使用脚本像素，寿命为毫秒。相同字体、配置和种子可重复生成。建议先用标准精度调一行，检查事件数后再批量应用。
4. 开启「跨行转场」会显示下一句编号。「看转场」从当前句末尾附近开始静音播放。转场粒子可以越过行尾，原始 K 值和行时间不变。无相邻同样式行、重叠或间隔超过 2 秒时跳过。
5. 「仅看原预设」临时隐藏选区的附加光效。点击「应用至选区」替换未锁定行的光效参数并启用这些行，保留原预设和动画栈。点击「清除光效」只清除附加光效。所有操作支持批量撤销。光效面板需 PySide6，实际画面合成需 FFmpeg 和 libass。

## 动画图层 · 0.3

1. 选一行歌词，点下方时间轴的「◆ 动画图层」。没有图层时会提供一层浮光供试用。可复制、新增、改名、显隐或移动，每行最多 8 层，列表靠下的层绘制在上方。主文字沿用原预设。
2. 左栏选择入场、待唱、演唱、唱后、退场或整句，设置目标单元、起止偏移和延迟。全部单元以当前游标所在的单元展示路径。单元编号按当前分组计算，超出目标行的编号不产生动画。
3. 右栏选关键帧。拖动画布控制点调整位置，拖动下方曲线控制点改变时间和数值。播放头移到所需位置后点「插入」。时间 0 至 1000 对应阶段的 0% 至 100%。「播放动画」静音预览整句。路径参考脚本排版中心，画布按脚本比例映射，非等比例素材带黑边时定位可能有偏差。
4. 「应用图层」会将当前动画栈替换到选中的未锁定行并启用它们。可勾选同步与当前行完全同轴的其他样式，按整行应用一次。后续修改互相独立。清空只移除自定义层。取消不会改变工程，应用后可用 Ctrl+Z 整批撤销。
5. 便携版可打开 examples/Tide.kfxproj，再关联 examples/sea.mp4。Tide.ass 是生成结果。源码版运行 python tools/motion_demo.py 可在 output 生成该组样本，需要先准备 sea.mp4。动画编辑器要求 PySide6，Tk 备用界面可以读写工程、预览和导出已保存的动画。

[运行时说明](docs/RUNTIME.md) · [动画参数](docs/PROJECT_FORMAT.md)

## 视频、字体和运行环境

- 视频合成使用本机 FFmpeg 与 libass，视频时长读取用 ffprobe。在程序根目录的 bin 子目录放置 ffmpeg.exe 和 ffprobe.exe，或使用 C:\Program Files\ffmpeg\bin 或 PATH。FFmpeg 未随包提供。
- 缺 FFmpeg 时自动用静态底图做静音节奏草稿，有简化的文字显示、进度提示和星点。此模式不会播放导入的视频，也不还原字体、复杂特效及真实像素。生成与导出仍可用。
- 实时监看固定 960×540 / 24 fps，按 30 秒分段解码，分段、跳转可能短暂停顿。背景音频由 Windows WAV 播放。最终效果仍建议按目标压制环境确认。
- 使用普通横排、单行 K 标签。带复杂定位、旋转、换行、外部 Effect、缺失字体或可能自动换行的行会跳过，完整导出保留输入。字体位置为近似度量，尚未实现竖排、复杂字形塑造和 VFR 逐帧时钟。缺字与未做特效的译文由目标渲染器处理。旧版 Lua 无迁移逻辑。
- 免安装版内置精简 Python、Pillow、PySide6 6.10.2 与备用 Tcl/Tk。解压后无需联网。完整 ASS、工程、当前会话仅与本机交互；主动连接的外部 MCP 客户端可能按自身配置向模型传输数据。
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
