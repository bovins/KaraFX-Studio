# KaraFX Studio 0.1.0

为 Aegisub 已打好 K 值的歌词生成纯 ASS 特效。当前交付包含 Python 引擎、命令行、本地浏览器编辑原型和实验性 MCP 适配器。运行时不会自行向第三方发送歌词或视频。

## Windows 快速试用

1. 解压整个便携包，双击 **KaraFX.cmd**。保留命令行窗口，浏览器会打开本机随机端口。结束时关闭命令行窗口或按 Ctrl+C。
2. 可先使用自带的《潮汐通信》。点击「载入视频」，选择 examples/sea.mp4 原片。summer、stardust 和 space 三个 MP4 已有烧录字幕，适合对照，别作为底片重复叠加。示例音轨为原创合成器短曲，歌词是演示用原文，无演唱人声。
3. 在 Aegisub 中保存 UTF-8 的 ASS v4+。点「导入 ASS」，选中歌词，设置特效与范围。默认处理带 K 标签的可用歌词。只给日文加效果可选「与选中行同样式」。无 K 翻译默认保留。
4. 拖动时间指针。空格播放，↑ ↓ 切句，← → 按 24 fps 步进草稿。浏览器草稿只用于检查节奏与大致观感，字体位置等以实际 ASS 为准。点击「libass 校样」可用本机 FFmpeg 查看实际字幕合成帧。
5. 点「导出字幕」。推荐完整 ASS。也可选「特效行」复制到 Aegisub，先注释对应源行并确保目标文件已有同名样式。仅特效输出没有还原信息。
6. 用 Aegisub 打开结果。如果需要改轴，先通过「恢复原始 ASS」导出源稿，修改后重新导入。完整文件可直接重做所选行，其他已生成组继续保留。请另存原稿。

## 依赖与限制

- 便携版运行引擎无需系统 Python。使用系统字体，示例为 MS Mincho 与 Microsoft YaHei。电脑缺 MS Mincho 时，界面内置样本尝试使用微软雅黑。用户自己的文件不会自动替换字体。
- FFmpeg 未打入便携包。仅实帧校样、视频分析和开发渲染需要带 libass 的 FFmpeg，添加至 PATH 或使用 C:\Program Files\ffmpeg\bin\ffmpeg.exe。浏览器本地视频另受系统解码器限制。
- 原型只监听本机，导入上限 16 MiB。只对普通横排、单行、标准样式效果进行拆分。带复杂标签、非空 Effect、疑似自动换行或缺字体的行会保留并提示。没有旧版 Lua 工程迁移功能。
- 频繁连字、阿拉伯文、竖排、字体替代和复杂换行尚未实现精确塑形。对照最终压制渲染器检查。草稿统一布局，不还原所有 ASS 样式。当前每次导出应用一组设置，多行不同效果可反复导入完整 ASS 或用 JSON overrides。
- 源码版开发使用 CPython 3.10+ 与 Pillow。先运行 python -m pip install .，再运行 python launch.py。重建原创示例需额外安装 numpy。便携包内的 Python 是精简运行时，没有 pip。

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
