"""KaraFX headless API."""
from dataclasses import dataclass, replace
from .ass import Document, block, restore
from .effects import PRESETS, BASIC, THEMES, Context, effect, color
from .layout import layout
from .motion import overlay, tracks, read
from .optics import Optics, QUALITY, emit, successors, transition

__version__ = '0.6.0'


@dataclass
class Result:
    text: str
    warnings: list
    processed: int
    events: int


def inspect(doc):
    source = Document(doc)
    return dict(width=source.width,height=source.height,warnings=source.warnings,
                presets=list(PRESETS),lines=[
        dict(id=e.number,start=e.start,end=e.end,style=e.fields[3],
             text=e.text or e.fields[9],problem=e.problem,units=[vars(u) for u in e.units])
        for e in source.entries])


def generate(doc, preset='summer', *, mode='syllable', plain=False, seed=17,
             style=None, lines=None, output='full', accent=None, strength=1.0,
             overrides=None, _project=None):
    if output not in ('full','effects','clipboard','restore'):
        raise ValueError('输出模式错误')
    if output=='restore':
        return Result(restore(doc),[],0,0)
    source = _project.doc if _project else Document(doc)
    warnings = list(source.warnings)
    generated = {}
    overrides = overrides or {}
    total = 0
    optics = {i:read(Optics,v.get('optics',{})) for i,v in overrides.items()}
    links = successors(source) if any(fx.link for fx in optics.values()) else {}
    has_tracks = any(v.get('tracks') or optics[i].active for i,v in overrides.items())
    default_fx = Optics()
    for e in source.entries:
        if (lines is not None and e.number not in lines) or (style and e.fields[3]!=style):
            continue
        conf = overrides.get(str(e.number),{})
        fx = optics.get(str(e.number),default_fx)
        target = links.get(e.number) if fx.link else None
        linked = overrides.get(str(target.number),{}) if target else {}
        key = (conf,linked.get('font'),linked.get('mode'),linked.get('band'))
        if _project:
            cached = _project._rows.get(e.number)
            if cached and cached[0] == key:
                generated[e.index] = cached[1]
                warnings.extend(cached[2])
                total += len(cached[1])
                if has_tracks and total>200000:
                    raise ValueError("动画事件过多，请减少图层")
                continue
        extra = tracks(conf.get('tracks', ()))
        name = conf.get('preset',preset)
        if name not in PRESETS:
            raise ValueError('未知特效 '+str(name))
        gain = float(conf.get('strength',strength))
        if not 0<=gain<=2:
            raise ValueError('强度范围应为 0–2')
        tint = conf.get('accent',accent) or THEMES.get(name,'#8FE6FF')
        color(tint)
        tint = tint.upper()
        issue = e.problem
        face = conf.get('font','')
        if face:
            from .layout import fonts
            if any(c in face for c in '\\{}\r\n,') or face.casefold() not in fonts():
                raise ValueError('不可用的字体 '+face)
            e = replace(e, style=dict(e.style,fontname=face))
        if not issue and not plain and not any(u.tag for u in e.units):
            issue = '无 K 值，整行处理请启用 --plain'
        if not issue:
            try:
                objects = list(layout(source,e,conf.get('mode',mode),conf.get('band','source')))
                int(e.fields[0])
            except (KeyError,ValueError,IndexError,OSError) as ex:
                issue = str(ex)
        if issue:
            warnings.append(f'第 {e.number} 行跳过：{issue}')
            continue
        events = []
        notes = []
        def append(layer):
            nonlocal total
            if 'layer' in conf:
                layer.z += int(conf['layer'])
            events.append(layer.compile(e))
            total += 1
            if ((extra or fx.active) and len(events)>20000) or (has_tracks and total>200000):
                raise ValueError(f'第 {e.number} 行超出事件预算，请减小粒子强度、降低精度或缩小选区')
        for j,(u,x,y,w,h) in enumerate(objects):
            ctx = Context(e,u,x,y,w,h,j,seed,tint,gain)
            PRESETS[name](ctx)
            for z, motion in enumerate(extra, 5):
                overlay(ctx, motion, z, QUALITY[fx.quality][3])
            if fx.active:
                emit(ctx,fx)
            for layer in ctx.layers:
                vector = layer.z==16 or (layer.z==0 and any(r'\p1' in tag for tag in layer.tags))
                if not vector and layer.z in conf.get('hidden',()):
                    continue
                if face and layer.z!=4 and not vector:
                    layer.add(r'\fn'+face)
                append(layer)
        if fx.link:
            flights,warning = transition(source,e,objects,fx,target,linked)
            if warning:
                notes.append(f'第 {e.number} 行跳过转场：{warning}')
            for layer in flights:
                append(layer)
        warnings.extend(notes)
        if events:
            generated[e.index] = events
            if _project:
                _project._rows[e.number] = (key, events, notes)
    count = sum(map(len,generated.values()))
    if output=='clipboard':
        return Result(source.nl.join(row for group in generated.values() for row in group),
                      warnings,len(generated),count)
    parts = []
    for i,line in enumerate(source.lines):
        if i in generated:
            group = generated[i]
            parts.append(block(line,group,source.nl) if output=='full'
                         else source.nl.join(group)+source.nl)
        elif output=='full' or i not in source.events:
            parts.append(source.saved.get(i,line))
    return Result(''.join(parts),warnings,len(generated),count)
