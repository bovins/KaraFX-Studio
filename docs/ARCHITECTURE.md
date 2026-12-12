# 桌面增量
desktop.py → Qt 或 Tk 宿主 → studio.editor.Editor / studio.surface → karafx.project.Project → 原编译器。配置以只读 Settings 值保存，一次命令就是一组行级替换。撤销栈、版本检查及编译缓存都集中在 Project。场景切换和关窗撤销 MCP 会话。studio.preview.Preview 执行异步解码、ASS 合成、临时 WAV 准备，最多缓存五帧，取消后丢弃旧一代任务和缓冲区。engine 无 GUI 依赖。

# 架构
- karafx.ass.Document 将源文本解析为事件、样式与时序对象，同时保留原行和完整块。
- karafx.layout 读取本机字体并计算横排几何信息。karafx.effects 接收上下文，产出 Layer 动画描述。编译器输出事件，最终由 generate 组装。
- CLI、launch.py 和 karafx.mcp 只依赖公开 API。服务限定回环、检查 Host 与 Origin、每次运行生成新令牌；请求只传文本与参数，不能指定服务器任意文件。
- 浏览器视频仅本地播放，校样发送一帧 JPEG 给回环服务。校样进程使用随机临时目录和固定的滤镜路径。处理完成后删除临时帧目录。
- 预设仅为已注册函数。模型不能通过 MCP 注入脚本。后续命令总线应先做权限检查，再写入快照、应用命令、失效相关缓存、追踪结果。
- 指标按输入行、输出事件、实际压制速度和首帧延迟分别报告；运行时与源仓分离。
