# 0.2 工程格式

.kfxproj 是 UTF-8 JSON，schema 为 karafx-project/1。source 包含完整 ASS；sha256 对 UTF-8 源文本校验。settings 用从 1 开始的 Dialogue 行号索引，锁定到快照，不能通过替换文本进行重排。只保存媒体文件名、游标毫秒 at 和选区 selected，不嵌入视频或令牌。重新打开时手动关联视频。历史栈仅在本次打开时有效。

每行独立保存 preset、strength（0–2）、accent（#RRGGBB）、mode（syllable/line/character）、enabled、locked、font、layer（偏移 0–9999）与 hidden（0 底光，2 演唱辉光，3 扫光，4 粒子）。主文字固定为 1，不可隐藏。缺失字体默认跳过。手动替代字体仅写入新生成的事件，不修改原样式和翻译。停用表示保留输入内容，包含原来就存在的生成组。

保存采用同目录临时文件和原子替换。未知格式、摘要错误和非法参数拒绝读取。批量改动先校验再提交，锁定行不允许外部修改。撤销与重做最多 80 组，保存后以内容比较判断未保存状态。
