# 实验性 MCP stdio
运行入口为 Python 模块 karafx.mcp，协议 2025-06-18，UTF-8 JSON-RPC 每行一条。支持 initialize、ping、tools/list 与 tools/call。仅在本地可信客户端中注册。外部客户端可能把工具结果传给其模型供应商，请先确认隐私配置。

~~~powershell
python -m karafx.mcp examples/sea.ass --media output/sea.mp4 --out output
~~~

便携版的客户端配置示意（按解压位置替换路径，创建好输出目录）。没有媒体或输出需求就省略相应选项。启动时读取一份 ASS 快照，换源需重启服务。

~~~json
{
  "mcpServers": {
    "karafx": {
      "command": "D:\\KaraFX-Studio\\runtime\\python.exe",
      "args": ["-m","karafx.mcp","D:\\KaraFX-Studio\\examples\\sea.ass","--media","D:\\KaraFX-Studio\\examples\\sea.mp4","--out","D:\\KaraFX-Studio\\examples"]
    }
  }
}
~~~

|工具|输入与返回|
|---|---|
|lyrics_inspect|样式、分辨率、行、音节、提示|
|effects_list|返回已注册预设名|
|effects_plan|试算 preset、strength、accent、mode、lines、overrides，返回统计|
|ass_export|同试算；必须有 --out，随机新文件名，不覆盖原稿|
|video_frame|at_ms，返回宽 800 的 PNG|
|audio_energy|at_ms，最多 10 秒，每 250 ms 返回单声道 RMS dBFS|
|render_frame|at_ms 与试算配置，返回经 FFmpeg/libass 渲染的 PNG|

三项媒体命令依赖 --media 和本机 FFmpeg。预览以媒体流时间为准。试算不改变 GUI 状态。尚无图形界面共享会话。测试可执行 python tools/check_mcp.py。

[协议与传输](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports) · [初始化](https://modelcontextprotocol.io/specification/2025-06-18/basic/lifecycle) · [工具调用](https://modelcontextprotocol.io/specification/2025-06-18/server/tools)
