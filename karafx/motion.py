"""Immutable, validated per-unit overlays. All times resolve on the ASS grid."""
from dataclasses import dataclass
from math import ceil
from .effects import color

PHASES = ('enter', 'wait', 'sing', 'after', 'exit', 'line')
EASES = ('linear', 'in', 'out', 'smooth')
RANGES = {'t': (0, 1000), 'x': (-4096, 4096), 'y': (-4096, 4096),
          'scale': (1, 500), 'opacity': (0, 100), 'angle': (-720, 720), 'blur': (0, 50)}
MAX_TRACKS = 8
MAX_KEYS = 12


def integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'{name} 应为 {low} 到 {high} 的整数')


def read(cls, raw):
    if isinstance(raw, cls):
        return raw
    if type(raw) is not dict:
        raise ValueError('需要图层或关键帧对象')
    try:
        return cls(**raw)
    except TypeError as exc:
        raise ValueError('图层或关键帧字段不正确') from exc


@dataclass(frozen=True)
class Key:
    t: int
    x: int = 0
    y: int = 0
    scale: int = 100
    opacity: int = 100
    angle: int = 0
    blur: int = 0

    def __post_init__(self):
        for name, bounds in RANGES.items():
            integer(getattr(self, name), *bounds, name)


@dataclass(frozen=True)
class Track:
    name: str = '浮光'
    phase: str = 'sing'
    ease: str = 'smooth'
    start: int = 0
    end: int = 0
    delay: int = 0
    unit: int = 0
    tint: str = '#91F3FF'
    visible: bool = True
    keys: tuple = (Key(0, opacity=0), Key(400, y=-18, scale=112, opacity=88, blur=1),
                   Key(1000, y=-42, opacity=0, blur=4))

    def __post_init__(self):
        if type(self.name) is not str or not self.name.strip() or len(self.name)>32 or not self.name.isprintable():
            raise ValueError('图层名应为 1–32 个可见字符')
        if self.phase not in PHASES or self.ease not in EASES or type(self.visible) is not bool:
            raise ValueError('无效阶段、曲线或可见性')
        for name in ('start', 'end', 'delay'):
            integer(getattr(self, name), -10000, 10000, name)
        integer(self.unit, 0, 9999, '目标序号')
        if not isinstance(self.tint, str):
            raise ValueError('无效颜色')
        color(self.tint)
        if not isinstance(self.keys, (tuple,list)) or not 2 <= len(self.keys) <= MAX_KEYS:
            raise ValueError('每层需要 2–12 个关键帧')
        keys = tuple(read(Key, k) for k in self.keys)
        if keys[0].t != 0 or keys[-1].t != 1000 or any(a.t>=b.t for a,b in zip(keys,keys[1:])):
            raise ValueError('关键帧需从 0 递增至 1000')
        object.__setattr__(self, 'keys', keys)

    def window(self, e, unit, index):
        a,b = e.start,e.end
        u,v = max(a,min(b,unit.start)),max(a,min(b,unit.end))
        lo,hi = {'enter':(a,min(b,a+350)), 'wait':(a,u), 'sing':(u,v),
                 'after':(v,b), 'exit':(max(a,b-350),b), 'line':(a,b)}[self.phase]
        def bound(t):
            return min(b,max(a,round((t + index*self.delay)/10)*10))
        return bound(lo+self.start), bound(hi+self.end)

    def interpolate(self,t,field):
        for a,b in zip(self.keys,self.keys[1:]):
            if t<=b.t:
                f = max(0, (t-a.t)/(b.t-a.t))
                f = {'linear': f, 'in': f*f, 'out': f*(2-f), 'smooth': f*f*(3-2*f)}[self.ease]
                return getattr(a,field)*(1-f)+getattr(b,field)*f
        return getattr(self.keys[-1],field)

    def at(self, t):
        return Key(round(t), **{k:round(self.interpolate(t,k)) for k in RANGES if k!='t'})


def tracks(raw):
    if not isinstance(raw, (tuple,list)) or len(raw)>MAX_TRACKS:
        raise ValueError('每行最多 8 个动画图层')
    return tuple(read(Track,x) for x in raw)


def overlay(ctx, track, z, limit=8):
    if not track.visible or track.unit not in (0, ctx.index+1):
        return
    a,b = track.window(ctx.entry, ctx.unit, ctx.index)
    if b<=a:
        return
    style = ctx.entry.style
    def tags(k):
        sx,sy = (float(style[n])*k.scale/100 for n in ('scalex','scaley'))
        alpha = round(255*(1-k.opacity/100))
        return fr'\fscx{sx:.2f}\fscy{sy:.2f}\frz{k.angle}\blur{k.blur}\alpha&H{alpha:02X}&'
    # ASS move is linear. Approximate eased paths with bounded, adjacent centisecond spans.
    times = {a,b}
    for p,q in zip(track.keys,track.keys[1:]):
        count = 1 if track.ease=='linear' else min(limit,ceil((q.t-p.t)*(b-a)/(400000/limit)))
        for i in range(1,count+1):
            t = p.t+(q.t-p.t)*i/count
            times.add(a+round(t*(b-a)/10000)*10)
    start, left = a, track.keys[0]
    for end in sorted(times)[1:]:
        right = track.at((end-a)*1000/(b-a))
        move = (right.x-left.x,right.y-left.y,0,end-start) if (left.x,left.y)!=(right.x,right.y) else None
        layer = ctx.layer(start,end,z=z,dx=left.x,dy=left.y,motion=move)
        layer.add(fr'\bord0\shad0\1c{color(track.tint)}'+tags(left))
        if tags(left)!=tags(right):
            layer.transform(0,end-start,tags(right))
        start,left = end,right
