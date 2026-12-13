## 桌面会话 · 0.2

在桌面点 AI 连接，选择只读试算或允许编辑，指定本机私有的 .kfxsession 临时文件。然后在本机 MCP 客户端启动以下命令（调整路径）。
~~~powershell
D:\KaraFX-Studio\runtime\python.exe -m karafx.mcp --session D:\Private\editing.kfxsession
~~~
该文件为一次性本机访问凭证。不要分享、提交或放到同步目录。连接会把歌词和选区提供给外部客户端，其模型能否使用这些信息取决于客户端隐私设置。点击断开、更换工程或关闭软件使连接失效。异常退出后请移除残留凭证。无需连接模型就能使用完整编辑器。

- studio_state 读取 revision、selected、at、settings、lines 和 presets。
- studio_plan 根据具体 revision 和 changes 试算。示例参数为 {"revision":0,"changes":{"1":{"preset":"stardust","strength":1.2},"3":{"preset":"space"}}}。
- studio_apply 使用相同结构，需明确开启写权限，整批只产生一个撤销步骤。不允许解锁、写入磁盘或读取视频。版本过期自动拒绝，重新读取后再提案。

会话模式与以下文件模式互斥；文件模式仍支持 7 个工具。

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

三项媒体命令依赖 --media 和本机 FFmpeg。预览以媒体流时间为准。试算不改变 GUI 状态。桌面共享会话见上文。测试可执行 python tools/check_mcp.py。

[协议与传输](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports) · [初始化](https://modelcontextprotocol.io/specification/2025-06-18/basic/lifecycle) · [工具调用](https://modelcontextprotocol.io/specification/2025-06-18/server/tools)

## 0.3 桌面动画编辑

studio_state 返回 resolution、motion 参数范围、示例和选中行的 paired 同时间异样式行号。studio_plan 与 studio_apply 的 changes 允许使用 [工程格式](PROJECT_FORMAT.md) 中的 tracks。数组按整组替换，保留旧层时先读取再合并，空数组清除自定义层。译文需显式传入目标 ID、enabled 和 mode。示例请求参数如下，实际使用时填入当前 revision。

~~~json
{"revision":0,"changes":{"1":{"tracks":[{"name":"浮光","phase":"sing","unit":3,"end":120}]},"2":{"enabled":true,"mode":"line","tracks":[{"phase":"enter"}]}}}
~~~

## 0.4 光效控制

studio_state.optics 提供合法值和默认参数。studio_plan、studio_apply 接收 [工程格式](PROJECT_FORMAT.md) 所列的 optics 对象。先试算事件量与转场警告，写入仍需可编辑会话、最新版本和未锁定行。示例参数如下。

~~~json
{"revision":0,"changes":{"1":{"optics":{"particles":"orbit","shine":"right","link":true,"quality":"draft"}}}}
~~~
