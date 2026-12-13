"""Plan sections once per project snapshot. Subset review never renumbers the song."""
from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import asdict
from statistics import mean, median
import unicodedata

from .arrange import measure, suggest, contrast
from .scene import obstacles, placement

ROLES = ('verse','chorus','phrase')


def signature(text):
    return ''.join(c for c in unicodedata.normalize('NFKC',text).casefold() if c.isalnum())


def sections(p,info):
    """Use recurring two-line phrases, gaps and energy. Keep uncertain passages neutral."""
    ids = list(info)
    keys = [signature(p.rows[i-1]['text']) for i in ids]
    pairs = defaultdict(list)
    for j,(left,right) in enumerate(zip(keys,keys[1:])):
        if (left!=right and min(len(left),len(right))>=2 and
                info[ids[j]].section==info[ids[j+1]].section and
                p.rows[ids[j]-1]['end']<=p.rows[ids[j+1]-1]['start']):
            pairs[left,right].append(j)
    refrain = set()
    for positions in pairs.values():
        if len(positions)>1:
            for j in positions:
                refrain.update([ids[j],ids[j+1]])
    groups = defaultdict(list)
    number = 0
    last = None
    for i in ids:
        key = info[i].section,i in refrain
        if key!=last:
            number += 1
        groups[number].append(i)
        last = key
    volumes = [m.db for m in info.values() if m.db is not None and m.db>-60]
    typical = median(volumes) if volumes else None
    repeats = Counter(keys)
    roles = {}
    for n,group in groups.items():
        levels = [info[i].db for i in group if info[i].db is not None]
        repeated = any(len(k)>=4 and repeats[k]>1 for k in (signature(p.rows[i-1]['text']) for i in group))
        if group[0] in refrain:
            roles[n] = ('chorus','两句以上歌词重复')
        elif levels and typical is not None and repeated and mean(levels)>=typical+3:
            roles[n] = ('chorus','重复歌词，段落响度较高')
        elif len(groups)>1 and (refrain or (levels and typical is not None and mean(levels)<typical-2)):
            roles[n] = ('verse','与重复段或较强段对比')
        else:
            roles[n] = ('phrase','按歌词停顿分段')
    return dict(groups),roles


class Song:
    def __init__(self,p,features):
        self.project = p
        self.features = features
        self.info = measure(p,features,p.settings)
        self.groups,self.roles = sections(p,self.info)
        self.section = {i:n for n,ids in self.groups.items() for i in ids}
        self.zones = {}
        others = obstacles(p,self.info) if features.scene and self.info else {}
        last = {}
        for i in self.info:
            row = p.rows[i-1]
            prev = last.get(row['style'])
            previous = None
            if prev:
                end = p.rows[prev-1]['end']
                if row['start']-end < 1400 and bisect_right(features.cuts,end)==bisect_right(features.cuts,row['start']):
                    previous = self.zones[prev]['band']
            self.zones[i] = placement(p,features,i,others.get(i,()),previous)
            last[row['style']] = i

    def plan(self,mode='balanced',roles=None,avoid=True):
        patches = suggest(self.info,mode)
        for n,ids in self.groups.items():
            role = (roles or {}).get(n,self.roles[n][0])
            if role not in ROLES:
                raise ValueError('未知段落类型')
            # One main motif and palette per section. Keep individual K timing and emphasis.
            motif = Counter(patches[i]['preset'] for i in ids).most_common(1)[0][0]
            if role=='chorus':
                motif = 'summer' if mode=='soft' else 'stardust'
            elif role=='verse':
                motif = 'glow' if mode=='live' else 'space'
            colors = [bytes.fromhex(self.info[i].color[1:]) for i in ids if self.info[i].color]
            color = '#%02X%02X%02X'%tuple(round(median(c)) for c in zip(*colors)) if colors else None
            center = mean(patches[i]['strength'] for i in ids)
            for i in ids:
                patch = patches[i]
                zone = self.zones[i]
                if avoid:
                    patch['band'] = zone['band']
                band = patch.get('band',self.project.settings[i].band)
                light = zone['lights'].get(band,self.info[i].light)
                patch['accent'] = contrast(color,light or 0)
                patch['preset'] = 'sweep' if self.info[i].density>4.5 else motif
                factor = {'verse':.82,'chorus':1.18,'phrase':1}[role]
                if len(zone['cuts'])>=2:
                    factor *= .76
                patch['strength'] = round(min(2,(center*.54+patch['strength']*.46)*factor),2)
        return patches

    def report(self,ids,mode='balanced',avoid=True):
        wanted = set(self.project.validate_ids(list(ids)))
        patches = self.plan(mode,avoid=avoid)
        analysis,changes = {},{}
        for i,m in self.info.items():
            if i not in wanted:
                continue
            n = self.section[i]
            role,reason = self.roles[n]
            analysis[str(i)] = dict(asdict(m),section=n,role=role,evidence=reason,zone=self.zones[i])
            changes[str(i)] = patches[i]
        return dict(bpm=self.features.bpm,note=self.features.note,revision=self.project.revision,
                    analysis=analysis,changes=changes)
