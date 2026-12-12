"""Small deterministic animation IR. Units are ms and ASS script pixels."""
from dataclasses import dataclass, field
import random
import math
import re
from .ass import stamp


def point(x,y):
    return f'{x:.2f},{y:.2f}'


def color(rgb):
    if not re.fullmatch('#[0-9a-fA-F]{6}',rgb):
        raise ValueError('颜色应为 #RRGGBB')
    return '&H'+rgb[5:7]+rgb[3:5]+rgb[1:3]+'&'


@dataclass
class Layer:
    start: int
    end: int
    text: str
    z: int = 1
    tags: list = field(default_factory=list)

    def add(self,tag):
        self.tags.append(tag)
        return self

    def fade(self,a,b):
        dur = self.end-self.start
        return self.add(fr'\fad({min(a,dur//2)},{min(b,dur//2)})')

    def transform(self,a,b,tag):
        return self.add(fr'\t({a},{b},{tag})') if b>a else self

    def compile(self,e):
        p = e.fields.copy()
        p[0] = ' '+str(int(p[0])+self.z)
        p[1],p[2] = stamp(self.start), stamp(self.end)
        p[8] = f'KFX1:{e.number}'
        p[9] = '{'+''.join(self.tags)+'}'+self.text
        return 'Dialogue:'+','.join(p)


@dataclass
class Context:
    entry: object
    unit: object
    x: float
    y: float
    w: float
    h: float
    index: int
    seed: int
    accent: str
    strength: float
    layers: list = field(default_factory=list)

    def layer(self,start=None,end=None,text=None,z=1,dx=0,dy=0,motion=None):
        a = self.entry.start if start is None else start
        b = self.entry.end if end is None else end
        layer = Layer(a,b,self.unit.text if text is None else text,z)
        if b>a:
            self.layers.append(layer)
        x,y = self.x+dx,self.y+dy
        if motion:
            mx,my,t0,t1 = motion
            pos = fr'\move({point(x,y)},{point(x+mx,y+my)},{t0},{t1})'
        else:
            pos = fr'\pos({point(x,y)})'
        return layer.add(r'\an5\q2'+pos)


PRESETS = {}


def effect(name):
    def register(fn):
        PRESETS[name] = fn
        return fn
    return register


def compose(c,name):
    e,u = c.entry,c.unit
    t = max(0, min(u.start,e.end)-e.start)
    d = min(u.end,e.end)-e.start
    dur = e.end-e.start
    gain = c.strength
    h = c.h*gain
    tint = color(c.accent)
    a = min(340,dur//3)
    b = min(260,dur//3)
    lag = min(c.index*40,(dur//50)*10)
    offset = {}
    if name in ('rise','summer','slide'):
        dx,dy = (-h*.37,0) if name=='slide' else (0,h*.22)
        offset = dict(dx=dx,dy=dy,motion=(-dx,-dy,0,a))
    if name=='drift':
        offset = dict(motion=(h*.35,-h*.16,dur-b,dur))
    if name=='summer':
        c.layer(start=min(e.start+lag,u.start,e.end-10),z=0,**offset).add(
            fr'\1c{tint}\alpha&H9A&\shad0\bord0\blur{h*.13:.2f}').fade(a,b)
    start = e.start+(lag if name in ('summer','stardust','space','rise','slide','blur') else 0)
    # The first active unit must already exist when its syllable starts.
    start = min(start,u.start,e.end-10)
    base = c.layer(start=start,**offset).fade(a,b)
    if name in ('summer','space','stardust','blur'):
        base.add(fr'\blur{h*.09:.2f}').transform(0,a,r'\blur0')
    if name in ('summer','space','stardust'):
        base.add(r'\1c&HFFF9F6&\3c&H473221&\bord0.7\shad0.6')
    sx,sy = float(e.style['scalex']),float(e.style['scaley'])
    def scale(f):
        return fr'\fscx{sx*f:.2f}\fscy{sy*f:.2f}'
    if name=='zoom':
        base.add(scale(1-.22*gain)).transform(0,a,scale(1))
    if name=='spin':
        base.add(fr'\frz{-24*gain:.1f}').transform(0,a,r'\frz0')
    if d<=t:
        return
    t0,t1 = t+e.start-start,d+e.start-start
    mid = t0+max(1,(t1-t0)//3)
    if name in ('pulse','stardust'):
        base.transform(t0,mid,scale(1+.12*gain)).transform(mid,t1,scale(1))
    if name in ('tint','space','stardust'):
        target = fr'\1c{tint}'
        base.transform(t0,mid,target).transform(mid,t1,r'\1c&HFFFFFF&')
    if name in ('glow','stardust','summer'):
        c.layer(e.start+t,e.start+d,z=2).add(
            fr'\1c{tint}\bord0\shad0\blur{h*.065:.2f}\alpha&H64&').fade(100,140)
    if name in ('sweep','summer'):
        # A native karaoke fill spans exactly this timing window, even on long vowels.
        c.layer(e.start+t,e.start+d,z=3).add(
            fr'\bord0\shad0\1c{tint}\2a&HFF&\kf{(d-t)//10}').fade(30,120)
    if name=='stardust':
        rng = random.Random(f'{c.seed}/{e.number}/{c.index}')
        star = 'm 0 -9 l 2 -2 7 0 2 2 0 9 -2 2 -7 0 -2 -2'
        for _ in range(round(6*gain)):
            theta = rng.random()*math.tau
            duration = rng.randrange(38,86)*10
            life = min(duration,e.end-u.start)
            dx,dy = math.cos(theta)*h*.62,math.sin(theta)*h*.45
            radius = rng.uniform(23,63)*c.h/54
            col = rng.choice([tint,'&HFFFFFF&','&HBCD9FF&'])
            c.layer(u.start,u.start+life,star,4,dx,dy,
                    (dx*.95,dy-h*.55,0,life)).add(
                fr'\p1\shad0\bord0\blur0.55\1c{col}\fscx{radius:.1f}\fscy{radius:.1f}'
            ).transform(0,life,r'\frz75\fscx5\fscy5').fade(60,240)


BASIC = ('fade','rise','slide','zoom','spin','blur','pulse','tint','glow','sweep','drift')
THEMES = {'summer':'#89EDFF','stardust':'#B6ABFF','space':'#FFD597'}
for _name in (*BASIC,*THEMES):
    effect(_name)(lambda c, key=_name: compose(c,key))
