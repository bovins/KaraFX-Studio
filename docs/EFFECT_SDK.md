# Python SDK 0.1
~~~python
from pathlib import Path
from karafx import effect, generate, inspect, restore

@effect('lift')
def lift(c):
    c.layer(dy=12, motion=(0,-12,0,180)).fade(180,140)
    if c.unit.end > c.unit.start:
        c.layer(c.unit.start, min(c.entry.end,c.unit.end), z=2).add(r'\bord0\blur3')

source = Path('examples/sea.ass').read_bytes().decode('utf-8')
result = generate(source, 'lift', style='JP')
assert restore(result.text) == source
print(result.processed, result.events, result.warnings)
~~~

Context 持有 entry、unit、x、y、w、h、index、seed、accent、strength。layer 可选 start/end 为绝对毫秒、z 为相对图层、dx/dy 为偏移、motion 为增量 x/y 与层内起止毫秒。fade 与 transform 都返回当前层，add 接受可信 ASS 标签，禁止插入换行。只在可信 Python 进程中使用装饰器。

generate 支持 mode、plain、seed、style、lines、output、accent、strength、overrides。lines 使用一基整数，overrides 的键是数字字符串，覆盖 preset、mode、strength、accent。输出有 full、effects、clipboard、restore。字符级位置动画应注意间距；外部脚本自动发现、随工程加载或沙箱均未启用。
