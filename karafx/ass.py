"""A conservative, line-preserving ASS v4+ reader and reversible block writer."""
import re
import hashlib
from dataclasses import dataclass

K = re.compile(r'\\(kf|ko|K|k)(\d+)')
TAGS = re.compile(r'\{([^{}]*)\}')
EVENT = 'layer,start,end,style,name,marginl,marginr,marginv,effect,text'
STYLE = ('name,fontname,fontsize,primarycolour,secondarycolour,outlinecolour,backcolour,'
         'bold,italic,underline,strikeout,scalex,scaley,spacing,angle,borderstyle,'
         'outline,shadow,alignment,marginl,marginr,marginv,encoding')
PREFIX = 'KFX1/'
MARK = re.compile(r'^KFX1/(\d+)/([0-9a-f]{20})/(.*)$')


def stamp(ms):
    cs = max(0, round(ms / 10))
    return f'{cs//360000}:{cs//6000%60:02}:{cs//100%60:02}.{cs%100:02}'


def millis(value):
    m = re.fullmatch(r'(\d+):([0-5]\d):([0-5]\d)\.(\d\d?)', value.strip())
    if not m:
        raise ValueError('无效时间 ' + value)
    h, mi, s, cs = m.groups()
    return ((int(h)*60 + int(mi))*60 + int(s))*1000 + int(cs.ljust(2,'0'))*10


@dataclass(frozen=True)
class Unit:
    text: str
    start: int
    end: int
    tag: str = ''


def parse_units(text, start, end):
    """Absolute milliseconds. Empty and zero-duration units remain explicit."""
    if any(x in text for x in (r'\N',r'\n',r'\h')):
        raise ValueError('含换行或硬空格')
    pos, cursor, units = 0, start, []
    for m in TAGS.finditer(text):
        visible = text[pos:m.start()]
        if '{' in visible or '}' in visible:
            raise ValueError('标签括号不配对')
        if visible:
            if not units:
                units.append(Unit(visible, start, start))
            else:
                u = units[-1]
                units[-1] = Unit(u.text + visible,u.start,u.end,u.tag)
        if K.sub('',m[1]).strip():
            raise ValueError('含自定义行内标签')
        for k in K.finditer(m[1]):
            finish = cursor + int(k[2])*10
            units.append(Unit('',cursor,finish,k[1]))
            cursor = finish
        pos = m.end()
    tail = text[pos:]
    if '{' in tail or '}' in tail:
        raise ValueError('标签括号不配对')
    if not units:
        return [Unit(tail,start,end)]
    u = units[-1]
    units[-1] = Unit(u.text + tail,u.start,u.end,u.tag)
    return units


def fields(line):
    return line.rstrip('\r\n').split(':',1)[1].split(',',9)


def digest(source, rows):
    raw = '\n'.join(x.rstrip('\r\n') for x in [source,*rows])
    return hashlib.sha256(raw.encode()).hexdigest()[:20]


def block(source, rows, nl):
    parts = fields(source)
    parts[8] = f'{PREFIX}{len(rows)}/{digest(source,rows)}/' + parts[8]
    comment = 'Comment:' + ','.join(parts)
    return nl.join([comment, *rows]) + source[len(source.rstrip('\r\n')):]


def restore(doc, saved=None):
    lines = doc.splitlines(keepends=True)
    i, output = 0, []
    while i < len(lines):
        line = lines[i]
        i += 1
        if line.startswith('Comment:'):
            p = fields(line)
            m = MARK.fullmatch(p[8]) if len(p)==10 else None
            if m:
                count = int(m[1])
                p[8] = m[3]
                source = 'Dialogue:' + ','.join(p)
                rows = lines[i:i+count]
                if (not count or len(rows)!=count or digest(source,rows)!=m[2]
                        or any(not r.startswith('Dialogue:') or not fields(r)[8].startswith('KFX1:') for r in rows)):
                    raise ValueError('KFX1 区块已被编辑或不完整，请使用原稿或保留修改后手动合并')
                if saved is not None:
                    saved[len(output)] = line + "".join(rows)
                output.append(source + rows[-1][len(rows[-1].rstrip('\r\n')):])
                i += count
                continue
        output.append(line)
    return ''.join(output)


@dataclass
class Entry:
    number: int
    index: int
    fields: list
    start: int
    end: int
    style: dict
    units: list
    problem: str = ''

    @property
    def text(self):
        return ''.join(u.text for u in self.units)


class Document:
    def __init__(self, doc):
        self.saved = {}
        self.raw = restore(doc,self.saved)
        self.nl = '\r\n' if '\r\n' in doc else '\n'
        self.lines = self.raw.splitlines(keepends=True)
        self.entries, self.styles, self.warnings = [], {}, []
        self.events = set()
        self.width = self.height = 0
        section, fmt = '', []
        for i, line in enumerate(self.lines):
            t = line.lstrip('\ufeff').strip()
            if t.startswith('['):
                section = t.lower()
                fmt = (STYLE if section=='[v4+ styles]' else EVENT).split(',')
                continue
            name, sep, data = t.partition(':')
            if not sep:
                continue
            if section == '[script info]' and name.lower() in ('playresx','playresy'):
                setattr(self,'width' if name.lower().endswith('x') else 'height',int(data))
            elif name.lower()=='format':
                fmt = [v.strip().lower() for v in data.split(',')]
            elif section=='[v4+ styles]' and name.lower()=='style':
                d = dict(zip(fmt,(v.strip() for v in data.split(','))))
                self.styles[d['name']] = d
            elif section=='[events]' and name.lower() in ('dialogue','comment'):
                self.events.add(i)
                if not line.startswith('Dialogue:'):
                    continue
                if len(fields(line))==10 and fields(line)[8].startswith('KFX1:'):
                    self.warnings.append(f'文件行 {i+1} 是独立生成事件，无法从中恢复时轴')
                if ','.join(fmt)!=EVENT:
                    raise ValueError('只支持标准 ASS v4+ 事件列顺序')
                p = fields(line)
                if len(p)!=10:
                    self.warnings.append(f'文件行 {i+1} 字段不足，保留')
                    continue
                a,b,units,problem = 0,0,[],''
                style = self.styles.get(p[3].strip(),{})
                try:
                    a,b = millis(p[1]),millis(p[2])
                    if b<=a:
                        raise ValueError('时间范围无效')
                    units = parse_units(p[9],a,b)
                    if not style:
                        raise ValueError('样式不存在')
                    if p[8].strip():
                        raise ValueError('已设置外部 Effect')
                    if not any(u.text.strip() for u in units):
                        raise ValueError('空行')
                    if units[-1].end!=b:
                        self.warnings.append(f'文件行 {i+1} K 总长偏差 {units[-1].end-b:+}ms，保留原轴')
                    if any(u.end==u.start for u in units):
                        self.warnings.append(f'文件行 {i+1} 包含零时长音节')
                except ValueError as ex:
                    problem = str(ex)
                self.entries.append(Entry(len(self.entries)+1,i,p,a,b,style,units,problem))
        if min(self.width,self.height)<=0:
            raise ValueError('缺少有效的 PlayResX / PlayResY')
        if not self.events:
            raise ValueError('缺少 ASS Events')
