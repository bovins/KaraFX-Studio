"""Horizontal LTR approximation for the conservative v0.1 subset."""
import functools
import os
from pathlib import Path
import unicodedata
from PIL import ImageFont
from .ass import Unit


@functools.lru_cache(maxsize=1)
def fonts():
    index = {}
    dirs = [Path(os.getenv('WINDIR','C:/Windows'))/'Fonts',
            Path(os.getenv('LOCALAPPDATA','.'))/'Microsoft/Windows/Fonts',
            Path('/usr/share/fonts'), Path('/Library/Fonts'), Path.home()/'.fonts']
    for root in dirs:
        if not root.is_dir():
            continue
        for p in sorted(root.rglob('*')):
            if p.suffix.lower() not in ('.ttf','.ttc','.otf','.otc'):
                continue
            for i in range(32 if p.suffix.lower().endswith('c') else 1):
                try:
                    family, style = ImageFont.truetype(str(p),24,index=i).getname()
                except (ValueError, OSError):
                    break
                desc = (style.lower(),str(p),i)
                index.setdefault(family.casefold(),[]).append(desc)
                if style.lower() not in ('regular','normal','book'):
                    index.setdefault((family+' '+style).casefold(),[]).append(desc)
    for alias,target in {'微软雅黑':'Microsoft YaHei','宋体':'SimSun','游明朝':'Yu Mincho',
                         '黑体':'SimHei','ＭＳ 明朝':'MS Mincho','メイリオ':'Meiryo'}.items():
        if target.casefold() in index:
            index[alias] = index[target.casefold()]
    return index


@functools.lru_cache(maxsize=128)
def font_for(name,bold,italic):
    face = fonts().get(name.casefold())
    if not face:
        raise ValueError('字体缺失或名称未识别 '+name)
    def score(item):
        s = item[0]
        return (('bold' in s)!=bold, ('italic' in s)!=italic, s not in ('regular','normal','book'))
    _,path,idx = min(face,key=score)
    return ImageFont.truetype(path,512,index=idx,layout_engine=ImageFont.Layout.BASIC)


def split_units(units,mode):
    if mode=='syllable':
        return units
    if mode=='line':
        return [Unit(''.join(s.text for s in units),units[0].start,units[-1].end)]
    if mode!='character':
        raise ValueError('未知分组')
    out = []
    for u in units:
        chars = []
        for c in u.text:
            if chars and (unicodedata.combining(c) or c in '\ufe0f\u3099\u309a'):
                chars[-1] += c
            else:
                chars.append(c)
        for j,c in enumerate(chars):
            def at(k):
                return u.start + round((u.end-u.start)*k/len(chars)/10)*10
            out.append(Unit(c,at(j),at(j+1),u.tag))
    return out


BANDS = {'upper': .18, 'middle': .5, 'lower': .82}


def baseline(doc,e,band='source'):
    s = e.style
    height = float(s['fontsize'])*float(s['scaley'])/100
    if band=='source':
        vertical = int(e.fields[7]) or int(s['marginv'])
        y = [doc.height-vertical-height/2,doc.height/2,vertical+height/2][(int(s['alignment'])-1)//3]
    elif isinstance(band,str) and band in BANDS:
        y = doc.height*BANDS[band]
        if height/2 > min(y,doc.height-y):
            raise ValueError('当前字号超出位置范围')
    else:
        raise ValueError('未知字幕位置')
    return y,height


def layout(doc,e,mode,band='source'):
    s,p = e.style,e.fields
    if float(s['angle']) or s['fontname'].startswith('@') or s['borderstyle']!='1':
        raise ValueError('旋转、竖排或特殊边框')
    font = font_for(s['fontname'],bool(int(s['bold'])),bool(int(s['italic'])))
    size = float(s['fontsize'])
    scale = float(s['scalex'])/100
    height = size*float(s['scaley'])/100
    if min(height,scale,size)<=0:
        raise ValueError('无效字号或缩放')
    def length(text):
        return (font.getlength(text)*size/sum(font.getmetrics()) + float(s['spacing'])*len(text))*scale
    def margin(idx):
        return int(p[idx]) or int(s[('marginl','marginr','marginv')[idx-5]])
    left,right = map(margin,(5,6))
    an = int(s['alignment'])-1
    units = split_units(e.units,mode)
    total = sum(length(u.text) for u in units)
    if total>doc.width-left-right:
        raise ValueError('文本可能自动换行')
    x = [left,(doc.width-total)/2,doc.width-right-total][an%3]
    y,_ = baseline(doc,e,band)
    for u in units:
        w = length(u.text)
        indent = length(u.text[:len(u.text)-len(u.text.lstrip(' '))])
        clean = u.text.strip(' ')
        if clean:
            yield Unit(clean,u.start,u.end,u.tag),x+indent+length(clean)/2,y,length(clean),height
        x += w
