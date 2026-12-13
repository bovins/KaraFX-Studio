# 0.2 工程格式

.kfxproj 是 UTF-8 JSON，schema 为 karafx-project/1。source 包含完整 ASS；sha256 对 UTF-8 源文本校验。settings 用从 1 开始的 Dialogue 行号索引，锁定到快照，不能通过替换文本进行重排。只保存媒体文件名、游标毫秒 at 和选区 selected，不嵌入视频或令牌。重新打开时手动关联视频。历史栈仅在本次打开时有效。

每行独立保存 preset、strength（0–2）、accent（#RRGGBB）、mode（syllable/line/character）、enabled、locked、font、layer（偏移 0–9999）与 hidden（0 底光，2 演唱辉光，3 扫光，4 粒子）。主文字固定为 1，不可隐藏。缺失字体默认跳过。手动替代字体仅写入新生成的事件，不修改原样式和翻译。停用表示保留输入内容，包含原来就存在的生成组。

保存采用同目录临时文件和原子替换。未知格式、摘要错误和非法参数拒绝读取。批量改动先校验再提交，锁定行不允许外部修改。撤销与重做最多 80 组，保存后以内容比较判断未保存状态。

## 0.3 动画图层

每行可选 tracks 数组，缺省为空。数组由低到高叠在预设上，最多 8 层，层号为源层 + layer + 5 + 数组下标。图层字段包括 name、visible、tint（#RRGGBB）、unit（0 表示全部，正数按布局后的可见单元从 1 编号）、phase、start、end、delay、ease、keys。start 和 end 是时间锚点偏移，delay 是逐单元延迟，单位均为毫秒，范围 ±10000。整数参数拒绝布尔值和小数。

阶段 enter 为前 350 ms，wait 为行首至单元开始，sing 为单元演唱，after 为单元结束至行尾，exit 为末 350 ms，line 为整行。偏移可跨阶段，结果限制在行内，按厘秒对齐，空区间跳过。每层采用 linear、in、out 或 smooth 插值。每层 2 至 12 帧，t 从 0 严格递增至 1000。x、y 为相对排版中心的脚本像素，scale 与 opacity 为百分数，angle 为度，blur 为模糊量。曲线随图层保存。ASS 通过分段 move 和 t 近似，每段最多细分 8 次。新增动画每行最多 20000 条，含动画的工程总计最多 200000 条。

例子（将第 2 个 K 单元的回声向右上方移出）：

~~~json
{"tracks":[{"name":"回声","unit":2,"phase":"sing","end":180,"ease":"out","keys":[{"t":0,"opacity":80},{"t":1000,"x":36,"y":-60,"scale":126,"opacity":0}]}]}
~~~

## 0.4 光效

optics 为可选对象，缺省不生成附加事件。单行局部修改会保留其余光效参数，空对象恢复默认。示例：

~~~json
{"optics":{"particles":"dust","shine":"right","link":true,"quality":"standard","amount":3,"radius":74,"life":650,"seed":17,"tint":"#89EDFF"}}
~~~

particles 可选 off、dust、shards、orbit。shine 可选 off、left、right。link 是独立的跨行开关。quality 可选 draft、standard、fine，控制单位粒子数、轨道分段、转场粒子数和曲线细分。amount 为 1–5 的整数，radius 为 5–400 脚本像素，life 为 100–3000 毫秒的基准粒子寿命，seed 为 0–999999 的整数。光效不更改原始 K 或原行时间。单行 2 万和工程 20 万的事件预算同样适用于启用光效的工程。

## 0.6 垂直位置

每行设置 band 默认为 source，读取原样式和边距。upper、middle、lower 将生成文字的中心分别设为脚本高度的 18%、50%、82%，保留水平对齐和 K 轴。轨迹、光效与跨行转场引用同一位置。段落分类和分析数据不写入工程，仅保存实际应用的行参数。旧工程缺少 band 时使用 source。
