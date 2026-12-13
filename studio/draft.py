"""Offline visual timing aid. Never used for ASS generation."""
import math
import functools
from PIL import Image, ImageDraw
from .surface import font
from .preview import COVER


@functools.lru_cache(maxsize=3)
def background(size):
    return Image.open(COVER).convert('RGB').resize(size,Image.Resampling.BILINEAR)


def draft(p,at,size,original):
    from karafx.layout import split_units, BANDS
    im=background(size).copy()
    g=ImageDraw.Draw(im,'RGBA')
    w,h=size
    for e in p.doc.entries:
        if not e.start<=at<e.end or not e.units:
            continue
        s=p.settings[e.number]
        active=s.enabled and not original and not e.problem
        units=split_units(e.units,s.mode if active else 'syllable')
        try:
            align=int(e.style.get('alignment',2))
            height=float(e.style.get('fontsize',42))*h/p.doc.height
            mv=(int(e.fields[7]) or int(e.style.get('marginv',30)))*h/p.doc.height
        except (TypeError,ValueError):
            continue
        px=min(80,max(11,int(height*.8)))
        face=font(px)
        widths=[face.getlength(u.text)+2 for u in units]
        total=sum(widths)
        if total>w-40:
            px=max(9,int(px*(w-40)/total))
            face=font(px)
            widths=[face.getlength(u.text)+2 for u in units]
            total=sum(widths)
        x=(w-total)/2
        cy=mv+height/2 if align>6 else h-mv-height/2 if align<4 else h*.5
        if active and s.band in BANDS:
            cy = BANDS[s.band]*h
        for i,(u,advance) in enumerate(zip(units,widths)):
            hot=u.start<=at<u.end
            progress=(at-u.start)/max(1,u.end-u.start)
            enter=min(1,max(0,(at-e.start-min(40*i,240))/340))
            y=cy
            xx=x+advance/2
            rgba=(255,255,255,255)
            if active:
                alpha=int(255*min(enter,(e.end-at)/260))
                rgba=(255,255,255,alpha)
                if s.preset in ('summer','rise'):
                    y+=(1-enter)*height*.22*s.strength
                if s.preset=='slide':
                    xx-=(1-enter)*height*.37*s.strength
                if hot:
                    rgba=tuple(bytes.fromhex(s.accent[1:]))+(alpha,)
                    if s.preset in ('stardust','pulse'):
                        y-=height*.11*math.sin(progress*math.pi)*s.strength
                    if s.preset=='stardust' and 4 not in s.hidden:
                        for k in range(6):
                            t=k*math.pi/3
                            radius=height*(.52+.38*progress)
                            cx=xx+radius*math.cos(t)
                            yy=y+radius*math.sin(t)
                            g.line((cx-2,yy,cx+2,yy),rgba,1)
                            g.line((cx,yy-2,cx,yy+2),rgba,1)
            g.text((xx,y),u.text,font=face,anchor='mm',fill=rgba,stroke_width=1,
                   stroke_fill=(27,34,56,rgba[-1]//2))
            x+=advance
    return im
