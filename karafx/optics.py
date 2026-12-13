"""Deterministic glyph sampling, light bands and inter-line ASS vector events."""
from dataclasses import dataclass, replace
from functools import lru_cache
from math import cos, sin, tau
import random

from PIL import Image, ImageDraw, ImageFilter, ImageChops
from .effects import color, Layer, point
from .layout import font_for, layout
from .motion import integer

PARTICLES = ('off', 'dust', 'shards', 'orbit')
SHINES = ('off', 'right', 'left')
# density per unit, orbit segments, bridge points, curve subdivisions
QUALITY = {'draft':(4,3,10,3), 'standard':(9,5,22,8), 'fine':(16,8,36,12)}
DIAMOND = 'm 0 -5 l 1 -1 4 0 1 1 0 5 -1 1 -4 0 -1 -1'
MOTE = 'm -2 -1 l -1 -2 1 -2 2 -1 2 1 1 2 -1 2 -2 1'


@dataclass(frozen=True)
class Optics:
    particles: str = 'off'
    shine: str = 'off'
    link: bool = False
    quality: str = 'standard'
    amount: int = 3
    radius: int = 74
    life: int = 650
    seed: int = 17
    tint: str = '#89EDFF'

    def __post_init__(self):
        if self.particles not in PARTICLES or self.shine not in SHINES or self.quality not in tuple(QUALITY):
            raise ValueError('未知的粒子、扫光或精度模式')
        if type(self.link) is not bool or type(self.tint) is not str:
            raise ValueError('转场开关或色值无效')
        color(self.tint)
        integer(self.amount,1,5,'强度')
        integer(self.radius,5,400,'扩散半径')
        integer(self.life,100,3000,'持续时间')
        integer(self.seed,0,999999,'随机种子')

    @property
    def active(self):
        return self.link or self.shine!='off' or self.particles!='off'


@lru_cache(maxsize=320)
def glyph(text, face, bold, italic):
    """Sample the face actually selected for layout; bound raster and cached data."""
    if not text or len(text)>256:
        return (),()
    font = font_for(face,bold,italic).font_variant(size=64)
    advance = font.getlength(text)
    width = min(1024,max(16,round(advance)+8))
    height = sum(font.getmetrics())+8
    if height>256 or advance>4096:
        return (),()
    mask = Image.new('L',(round(advance)+8,height))
    ImageDraw.Draw(mask).text((4,4),text,fill=255,font=font,anchor='lt')
    box = mask.getbbox()
    if not box:
        return (),()
    # Centre ink vertically without stretching narrow strokes to the full em.
    ink = mask.crop(box)
    mask = Image.new('L',mask.size)
    mask.paste(ink,(box[0],(height-ink.height)//2))
    if mask.width!=width:
        mask = mask.resize((width,height))
    mask = mask.point(lambda v:255 if v>=72 else 0)
    edge = ImageChops.subtract(mask,mask.filter(ImageFilter.MinFilter(3)))
    pts = [(x%width,x//width) for x,val in enumerate(edge.tobytes()) if val]
    if not pts:
        return (),()
    # Small vector fragments are actual glyph ink runs in an 8 px cell.
    cells = sorted(set((x//8*8,y//8*8) for x,y in pts))
    def sample(items,n):
        step = len(items)/min(len(items),n)
        return items if step<=1 else [items[int(i*step)] for i in range(n)]
    def coords(x,y):
        return ((x-width/2)/max(1,width-8),(y-height/2)/(height-8))
    shards = []
    for x,y in sample(cells,48):
        path = []
        for j in range(y,min(y+8,height)):
            start = None
            for i in range(x,x+9):
                ink = i<x+8 and i<width and mask.getpixel((i,j))
                if ink and start is None:
                    start = i
                if not ink and start is not None:
                    a,b,c = start-x,i-x,j-y
                    path.append(f'm {a} {c} l {b} {c} {b} {c+1} {a} {c+1}')
                    start = None
        if path:
            shards.append((*coords(x+4,y+4),' '.join(path)))
    return tuple(coords(x,y) for x,y in sample(pts,160)),tuple(shards)


def samples(e,u):
    s = e.style
    return glyph(u.text,s['fontname'],bool(int(s['bold'])),bool(int(s['italic'])))


def band(ctx,fx,a,b):
    if fx.shine=='off':
        return
    # A translating rectangular clip passes over stationary text.
    x,y,w,h = ctx.x,ctx.y,ctx.w,ctx.h
    thick = max(3,h*(.08+.025*fx.amount))
    for n,width in enumerate((thick*2.3,thick)):
        def clip(center):
            return fr'\clip({round(center-width/2)},{round(y-h)},{round(center+width/2)},{round(y+h)})'
        lo,hi = x-w/2-width,x+w/2+width
        if fx.shine=='left':
            lo,hi = hi,lo
        rgb = color(fx.tint if not n else '#FFFFFF')
        alpha = 150-15*fx.amount if not n else 100-16*fx.amount
        layer = ctx.layer(a,b,z=13+n)
        layer.add(fr'\bord0\shad0\1c{rgb}\alpha&H{alpha:02X}&\blur{0.35 if n else 2.6}')
        layer.add(clip(lo)).transform(0,b-a,clip(hi))


def vector(e,z,a,b,p,q,path,rgb,size,finish,opacity=0,fade=True,spin=0):
    layer = Layer(a,b,path,z)
    layer.add(fr'\an5\move({point(*p)},{point(*q)},0,{b-a})\p1\bord0\shad0\blur0.55')
    layer.add(fr'\1c{rgb}\alpha&H{opacity:02X}&\fscx{size:.1f}\fscy{size:.1f}')
    layer.transform(0,b-a,fr'\fscx{finish:.1f}\fscy{finish:.1f}\frz{spin}')
    if fade:
        layer.fade(50,180)
    return layer


def emit(ctx,fx):
    u,e = ctx.unit,ctx.entry
    a,b = max(u.start,e.start),min(u.end,e.end)
    if b<=a:
        return
    band(ctx,fx,a,b)
    if fx.particles=='off':
        return
    pts,shards = samples(e,u)
    if not pts:
        return
    density,steps,_,_ = QUALITY[fx.quality]
    rng = random.Random(f'{ctx.seed}/{fx.seed}/{e.number}/{ctx.index}')
    r = fx.radius*(.55+.15*fx.amount)
    count = max(1,round(density*(.4+.2*fx.amount)))
    for i in range(count):
        start = a + (min(b-a-10,240)//10*i//count)*10
        end = min(e.end,start+round(fx.life*rng.uniform(.7,1.23)/10)*10)
        if end<=start:
            continue
        shape = DIAMOND if i%4==0 else MOTE
        x,y = rng.choice(pts)
        size = rng.uniform(42,106)*min(2,ctx.h/52)
        if fx.particles=='shards' and shards:
            x,y,shape = rng.choice(shards)
            size = min(300,max(20,ctx.h*1.65))
        p = ctx.x+x*ctx.w,ctx.y+y*ctx.h
        rgb = color(rng.choice([fx.tint,fx.tint,'#FFFFFF']))
        if fx.particles!='orbit':
            q = p[0]+rng.uniform(-.65,.85)*r,p[1]-r*rng.uniform(.35,1.25)
            ctx.layers.append(vector(e,16,start,end,p,q,shape,rgb,size,6,spin=rng.randrange(-90,90)))
            continue
        theta = rng.random()*tau
        def orbit(t):
            angle = theta+t*tau*.85
            z = sin(angle)
            perspective = 3/(3-z)
            return ((ctx.x+cos(angle)*r*.74*perspective,
                     ctx.y+(z*.23+.2-t*.48)*r*perspective),size*perspective,z)
        n = min(steps,(end-start)//10)
        for j in range(n):
            p,sz,depth = orbit(j/n)
            q,stop,_ = orbit((j+1)/n)
            lo,hi = (start+round(k*(end-start)/n/10)*10 for k in (j,j+1))
            layer = vector(e,16 if depth>=0 else 0,lo,hi,p,q,shape,rgb,sz,stop,
                           opacity=18 if depth>=0 else 128,fade=False)
            layer.fade(50 if j==0 else 0,100 if j==n-1 else 0)
            ctx.layers.append(layer)


def successors(doc):
    """Immediate next line of the same style in time order. No skipping conflicts."""
    next_row,by_style = {},{}
    for e in sorted(doc.entries,key=lambda e:(e.start,e.number),reverse=True):
        style = e.fields[3].strip()
        target = by_style.get(style)
        if target and not target.problem and 0<=target.start-e.end<=2000:
            next_row[e.number] = target
        by_style[style] = e
    return next_row


def cloud(e,objects):
    points = []
    for unit,x,y,w,h in objects:
        pts,_ = samples(e,unit)
        points.extend((x+dx*w,y+dy*h) for dx,dy in pts[::5])
    return sorted(points)


def transition(doc,e,objects,fx,target,conf):
    if target is None:
        return [],'无可连接的同样式下一行（需不重叠且间隔不超过 2 秒）'
    a = max(e.start,e.end-min(360,fx.life//2//10*10))
    b = min(target.end,target.start+min(360,fx.life//2//10*10))
    if conf.get('font'):
        target = replace(target, style=dict(target.style,fontname=conf['font']))
    try:
        dst = cloud(target,layout(doc,target,conf.get('mode','syllable'),conf.get('band','source')))
    except (ValueError,KeyError,OSError,IndexError):
        return [],'下一行无法排版'
    src = cloud(e,objects)
    if not src or not dst or b-a<40:
        return [],'缺少可用轮廓或转场时长不足'
    rng = random.Random(f'link/{fx.seed}/{e.number}/{target.number}')
    layers = []
    count = max(3,round(QUALITY[fx.quality][2]*fx.amount/3))
    for i in range(count):
        p,q = (arr[int((i+rng.random())*len(arr)/count)] for arr in (src,dst))
        mid = ((p[0]+q[0])/2+rng.uniform(-.3,.3)*fx.radius,
               (p[1]+q[1])/2-fx.radius*rng.uniform(.2,1.2))
        split = a+max(10,min(b-a-10,round((b-a)*rng.uniform(.35,.65)/10)*10))
        shape = DIAMOND if i%5==0 else MOTE
        rgb = color(fx.tint if i%3 else '#FFFFFF')
        layers.append(vector(e,17,a,split,p,mid,shape,rgb,45,104,fade=False).fade(110,0))
        layers.append(vector(e,17,split,b,mid,q,shape,rgb,104,42,fade=False).fade(0,120))
    return layers,''
