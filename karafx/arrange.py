"""Local, reproducible suggestions. Media paths are provided by the host only."""
import array
import shutil
from bisect import bisect_left
import colorsys
import math
import os
import statistics
import subprocess
import sys
import time
from collections import Counter
from dataclasses import dataclass, asdict
from pathlib import Path

MODES = ('balanced', 'soft', 'live')
STEP = 20
LIMIT = 1200000


@dataclass(frozen=True)
class Features:
    levels: tuple = ()      # dBFS at 20 ms
    peaks: tuple = ()       # transient positions, absolute ms
    frames: tuple = ()      # mean RGB at 500 ms
    bpm: int | None = None
    note: str = ''
    scene: tuple = ()
    cuts: tuple = ()


def audio_stats(raw):
    samples = array.array('h', raw)
    if sys.byteorder != 'little':
        samples.byteswap()
    levels = []
    for i in range(0, len(samples)-79, 80):
        power = sum(x*x for x in samples[i:i+80])/80
        levels.append(round(max(-90, 10*math.log10(max(1, power)/32768**2)), 1))
    # Fast attacks above a local floor. Merge secondary attacks within 180 ms.
    attacks = []
    for i in range(2, len(levels)-1):
        gain = min(levels[i:i+2])-statistics.median(levels[max(0,i-6):i])
        if levels[i] < -48 or gain < 4:
            continue
        if attacks and i-attacks[-1][0] < 9:
            if gain > attacks[-1][1]:
                attacks[-1] = i, gain
        else:
            attacks.append((i, gain))
    peaks = tuple(i*STEP for i,_ in attacks)
    intervals = [b-a for a,b in zip(peaks,peaks[1:]) if 300 <= b-a <= 1000]
    bpm = None
    if len(intervals) >= 4:
        mode = Counter(intervals).most_common(1)[0][0]
        stable = [v for v in intervals if abs(v-mode) <= 40]
        if len(stable) >= max(4, .55*(len(peaks)-1)):
            bpm = round(60000/statistics.mean(stable))
    return tuple(levels), peaks, bpm


def _read(cmd, stop):
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)) as process:
        deadline = time.monotonic()+150
        try:
            while True:
                if stop and stop.is_set():
                    raise ValueError('已取消分析')
                if time.monotonic() > deadline:
                    raise ValueError('媒体分析超时，可移除视频后按 K 轴编排')
                try:
                    data,_ = process.communicate(timeout=.2)
                    return data if process.returncode == 0 else b''
                except subprocess.TimeoutExpired:
                    continue
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()


def binary(name):
    root = Path(__file__).resolve().parents[1]
    for directory in (root/'bin', Path('C:/Program Files/ffmpeg/bin')):
        path = directory/(name+'.exe')
        if path.is_file():
            return str(path)
    return shutil.which(name)


def analyze(media, ffmpeg, end, stop=None):
    if not media or not ffmpeg:
        return Features(note='未载入媒体' if not media else '未找到 FFmpeg')
    path = Path(media).resolve(strict=True)
    if not path.is_file():
        raise ValueError('请选择本机媒体文件')
    limit = min(LIMIT, max(1000,end))
    base = [str(ffmpeg),'-v','error','-nostdin','-protocol_whitelist','file',
            '-threads','4','-t',str(limit/1000),'-i',str(path),'-t',str(limit/1000)]
    raw = _read(base+['-map','0:a:0','-vn','-af','aresample=4000:async=1:first_pts=0',
                      '-ac','1','-ar','4000','-f','s16le','pipe:1'],stop)
    levels,peaks,bpm = audio_stats(raw)
    from .scene import video_stats, WIDTH, HEIGHT, FPS
    video = _read(base+['-map','0:V:0','-an','-vf',f'fps={FPS}:start_time=0,scale={WIDTH}:{HEIGHT}:flags=area',
                        '-pix_fmt','rgb24','-f','rawvideo','pipe:1'],stop)
    frames,scene,cuts = video_stats(video,stop)
    notes = []
    if not levels:
        notes.append('无可用音轨')
    if not frames:
        notes.append('无可用画面')
    if end > LIMIT:
        notes.append('仅分析前 20 分钟')
    return Features(levels,peaks,frames,bpm,' · '.join(notes),scene,cuts)


def eligible(p, ids):
    return sorted((i for i in p.validate_ids(list(ids)) if p.settings[i].enabled
                   and not p.settings[i].locked and p.rows[i-1]['karaoke']
                   and not p.rows[i-1]['problem'] and not p.rows[i-1]['existing']),
                  key=lambda i:(p.rows[i-1]['start'],i))


@dataclass(frozen=True)
class Measure:
    section: int
    db: float | None
    hits: int
    density: float
    color: str | None
    light: int | None
    motion: int | None


def measure(p, features, ids):
    result = {}
    section, end = 0, -10000
    for i in eligible(p, ids):
        row = p.rows[i-1]
        a,b = row['start'],row['end']
        if a-end >= 1400:
            section += 1
        end = max(b,end)
        levels = features.levels[a//STEP:(b+STEP-1)//STEP]
        db = round(10*math.log10(statistics.mean(10**(v/10) for v in levels)),1) if levels else None
        frames = features.frames[a//500:(b+499)//500]
        color = light = motion = None
        if frames:
            rgb = tuple(round(statistics.mean(c)) for c in zip(*frames))
            color = '#%02X%02X%02X'%rgb
            light = round(sum(x*y for x,y in zip(rgb,(.213,.715,.072)))/2.55)
            if len(frames)>1:
                motion = round(statistics.mean(sum(abs(x-y) for x,y in zip(u,v))/3
                                               for u,v in zip(frames,frames[1:])))
        units = [u for u in row['units'] if u['tag'] and u['text'].strip()]
        times = features.peaks
        hits = sum(bisect_left(times,max(a,u['start']-90)) < bisect_left(times,min(b,u['start']+91))
                   for u in units)
        result[i] = Measure(section,db,hits,round(len(units)*1000/max(1,b-a),2),color,light,motion)
    return result


def contrast(color, light):
    if not color:
        return '#99E5FF'
    r,g,b = bytes.fromhex(color[1:])
    h,s,_ = colorsys.rgb_to_hsv(r,g,b)
    hue = (h+.47)%1 if s>.08 else .58
    rgb = colorsys.hsv_to_rgb(hue,.79 if light>64 else .43,.66 if light>64 else 1)
    return '#%02X%02X%02X'%tuple(round(v*255) for v in rgb)


def suggest(measures, mode='balanced'):
    if mode not in MODES:
        raise ValueError('未知编排风格')
    volumes = [m.db for m in measures.values() if m.db is not None and m.db>-60]
    center = statistics.median(volumes) if volumes else -24
    changes = {}
    for i,m in measures.items():
        audio = 0 if m.db is None else max(-1,min(1,(m.db-center)/9))
        energy = max(0,min(1,.34+.29*audio+.09*(m.density-2)+min(.32,m.hits*.06)))
        if m.db is not None and m.db < -60:
            energy = 0
        if mode=='soft' or energy < .22 or (m.motion or 0)>36:
            preset = 'space' if energy<.38 else 'fade'
        elif m.density>4.5:
            preset = 'sweep'
        elif mode=='live' or energy>.64:
            preset = 'pulse' if m.hits and (m.light is None or m.light>=42) else 'stardust'
        elif m.light is not None and m.light<42:
            preset = 'glow'
        else:
            preset = 'summer' if m.section%2 else 'rise'
        strength = round((.52+energy*.94)*{'soft':.72,'balanced':1,'live':1.25}[mode],2)
        changes[i] = dict(preset=preset, strength=strength, accent=contrast(m.color,m.light))
    return changes


def report(p, features, ids, mode='balanced'):
    info = measure(p,features,ids)
    return dict(bpm=features.bpm, note=features.note, revision=p.revision,
                analysis={str(i):asdict(m) for i,m in info.items()},
                changes={str(i):patch for i,patch in suggest(info,mode).items()})
