"""Shared, reversible editing session, independent of UI and the MCP transport."""
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from threading import RLock
import hashlib
import json
import os
import tempfile
import re
from . import generate, inspect, PRESETS, THEMES
from .ass import Document
from .layout import fonts, BANDS
from .motion import tracks, read
from .optics import Optics

MAX_HISTORY = 80
FORMAT = 'karafx-project/1'


@dataclass(frozen=True)
class Settings:
    preset: str = 'summer'
    strength: float = 1
    accent: str = '#89EDFF'
    mode: str = 'syllable'
    enabled: bool = True
    locked: bool = False
    font: str = ''
    layer: int = 0
    hidden: tuple = ()
    tracks: tuple = ()
    optics: Optics = Optics()
    band: str = 'source'

    def __post_init__(self):
        object.__setattr__(self,'tracks',tracks(self.tracks))
        object.__setattr__(self,'optics',read(Optics,self.optics))
        if self.band not in ('source',*BANDS):
            raise ValueError('未知字幕位置')
        if self.preset not in PRESETS or self.mode not in ('syllable','line','character'):
            raise ValueError('无效的特效或分组')
        if type(self.strength) not in (int,float) or not 0<=self.strength<=2:
            raise ValueError('动效强度范围 0–2')
        if type(self.layer)!=int or not 0<=self.layer<=9999:
            raise ValueError('图层偏移需在 0 至 9999 之间')
        if type(self.enabled)!=bool or type(self.locked)!=bool:
            raise ValueError('开关值无效')
        if not isinstance(self.accent,str) or not re.fullmatch('#[0-9a-fA-F]{6}',self.accent):
            raise ValueError('强调色应为 #RRGGBB')
        if not isinstance(self.font,str) or len(self.font)>128 or re.search(r'[,\\{}\x00-\x1f]',self.font):
            raise ValueError('字体名无效')
        if not isinstance(self.hidden,(list,tuple)) or any(type(n)!=int or n not in (0,2,3,4) for n in self.hidden):
            raise ValueError('不支持隐藏此图层')
        object.__setattr__(self,'hidden',tuple(sorted(set(self.hidden))))

    def patch(self, values):
        if not isinstance(values,dict) or not values or set(values)-set(asdict(self)):
            raise ValueError('未知或空的参数')
        if 'preset' in values and 'accent' not in values:
            values = dict(values,accent=THEMES.get(values['preset'],'#89EDFF'))
        if isinstance(values.get('optics'),dict) and values['optics']:
            values = dict(values,optics={**asdict(self.optics),**values['optics']})
        return replace(self,**values)


def atomic_write(path, data):
    path = Path(path)
    fd,tmp = tempfile.mkstemp(dir=path.parent,suffix='.tmp')
    try:
        with os.fdopen(fd,'wb') as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp,path)
    finally:
        Path(tmp).unlink(missing_ok=True)


class Project:
    def __init__(self,source,name='lyrics.ass'):
        self.lock = RLock()
        self.source = source
        self.name = Path(name).name
        self.doc = Document(source)
        self.info = inspect(source)
        self.rows = self.info['lines']
        if not self.rows:
            raise ValueError('没有可编辑的 Dialogue 行')
        self.digest = hashlib.sha256(source.encode()).hexdigest()
        self.settings = {}
        for row,e in zip(self.rows,self.doc.entries):
            row['font'] = e.style.get('fontname','')
            row['karaoke'] = any(u['tag'] for u in row['units'])
            row['existing'] = e.index in self.doc.saved
            self.settings[row['id']] = Settings(enabled=row['karaoke'] and not row['problem'] and not row['existing'])
        self.selected = [next((n for n,s in self.settings.items() if s.enabled),1)]
        self.at = self.rows[self.selected[0]-1]['start']
        self.media_name = ''
        self.revision = 0
        self.undo_stack = []
        self.redo_stack = []
        self._clean = self.settings.copy()
        self._clean_media = ''
        self.last_action = '已打开'
        self._compiled = {}
        self._rows = {}

    @property
    def dirty(self):
        return self.settings != self._clean or self.media_name != self._clean_media

    def validate_ids(self,ids):
        if not isinstance(ids,(list,tuple)) or not ids or any(type(i)!=int or i not in self.settings for i in ids):
            raise ValueError('无效行号')
        return list(dict.fromkeys(ids))

    def select(self,ids):
        with self.lock:
            self.selected = self.validate_ids(ids)

    def paired(self, i):
        """Other styles with identical start and end. Never guess near matches."""
        row = self.rows[i-1]
        return [r['id'] for r in self.rows if r['style'] != row['style']
                and not r['problem'] and (r['start'],r['end']) == (row['start'],row['end'])]

    def checked(self,changes,external=False):
        if not isinstance(changes,dict) or not changes:
            raise ValueError('未指定修改')
        out = {}
        for k,patch in changes.items():
            if not isinstance(k,(str,int)) or not str(k).isdecimal() or str(int(k))!=str(k):
                raise ValueError('无效行号')
            i = self.validate_ids([int(k)])[0]
            if not isinstance(patch,dict):
                raise ValueError('修改参数应为对象')
            old = self.settings[i]
            if external and ('locked' in patch or old.locked):
                raise ValueError(f'AI 不可更改锁定状态或锁定行 {i}')
            if old.locked and patch!={'locked':False}:
                continue
            value = old.patch(patch)
            if value.font and value.font.casefold() not in fonts():
                raise ValueError('本机无此字体 '+value.font)
            if value!=old:
                out[i]=value
        return out

    def change(self,changes,label='更新参数',expected=None,external=False):
        with self.lock:
            if expected is not None and (type(expected)!=int or self.revision!=expected):
                raise ValueError('工程版本已变化，请重新读取')
            after = self.checked(changes,external)
            if not after:
                return 0
            before = {i:self.settings[i] for i in after}
            self.undo_stack.append((before,after,label))
            del self.undo_stack[:-MAX_HISTORY]
            self.redo_stack.clear()
            self._update(after,label)
            return len(after)

    def _update(self,values,label):
        self.settings.update(values)
        self.revision += 1
        self.last_action = label
        self._compiled.clear()

    def history(self,redo=False):
        with self.lock:
            src,dst = (self.redo_stack,self.undo_stack) if redo else (self.undo_stack,self.redo_stack)
            if not src:
                return False
            before,after,label = src.pop()
            dst.append((before,after,label))
            self._update(after if redo else before,('重做 · ' if redo else '撤销 · ')+label)
            return True

    def compile(self,kind='full',propose=None):
        with self.lock:
            if propose is None and kind in self._compiled:
                return self._compiled[kind]
            settings = self.settings.copy()
            if propose is not None:
                settings.update(self.checked(propose,True))
            overrides = {str(i):asdict(s) for i,s in settings.items() if s.enabled}
            for i in overrides:
                face=overrides[i]['font']
                if face and face.casefold() not in fonts():
                    raise ValueError(f'请重选第 {i} 行的替代字体 {face}')
            result=generate(self.source,plain=True,output=kind,lines=set(map(int,overrides)),overrides=overrides,
                            _project=self if propose is None else None)
            if propose is None:
                self._compiled[kind]=result
            return result

    def snapshot(self):
        with self.lock:
            return dict(schema=FORMAT,name=self.name,source=self.source,sha256=self.digest,
                        settings={str(i):asdict(s) for i,s in self.settings.items()},
                        media=Path(self.media_name).name,selected=list(self.selected),at=self.at)

    def save(self,path):
        if Path(path).suffix.lower()!='.kfxproj':
            raise ValueError('工程扩展名必须为 .kfxproj')
        with self.lock:
            atomic_write(path,json.dumps(self.snapshot(),ensure_ascii=False,indent=2).encode())
            self._clean = self.settings.copy()
            self._clean_media = self.media_name

    @classmethod
    def load(cls,path):
        data=json.loads(Path(path).read_text(encoding='utf-8-sig'))
        if not isinstance(data,dict) or data.get('schema')!=FORMAT:
            raise ValueError('不支持的工程格式')
        p = cls(data['source'],data['name'])
        if p.digest!=data.get('sha256') or set(data['settings'])!=set(map(str,p.settings)):
            raise ValueError('工程摘要或行号不一致')
        p.settings = {int(i):Settings(**s) for i,s in data['settings'].items()}
        p.select(data['selected'])
        p.at = min(86400000,max(0,int(data['at'])))
        p.media_name = Path(data['media']).name
        p._clean = p.settings.copy()
        p._clean_media = p.media_name
        return p
