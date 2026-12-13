"""Bounded local shot and subtitle-band estimates. No raw frames in reports."""
from bisect import bisect_left, bisect_right
from statistics import mean
from .layout import baseline, BANDS

WIDTH, HEIGHT, FPS = 32, 18, 4
FRAME_MS = 1000//FPS


def video_stats(data,stop=None):
    stride = WIDTH*HEIGHT*3
    frames, scene, cuts = [], [], []
    previous = None
    for n in range(len(data)//stride):
        if stop and stop.is_set():
            raise ValueError('已取消分析')
        raw = data[n*stride:(n+1)*stride]
        channels = [raw[c::3] for c in range(3)]
        rgb = tuple(round(sum(c)/len(c)) for c in channels)
        if n%2==0:
            frames.append(rgb)
        luma = [(54*r+183*g+19*b)//256 for r,g,b in zip(*channels)]
        if previous is None:
            previous,prev_rgb = luma,raw
        delta = [abs(a-b) for a,b in zip(luma,previous)]
        diff = [abs(a-b) for a,b in zip(raw,prev_rgb)]
        # A palette change can have almost no luma delta. Require widespread change.
        changed = sum(max(diff[k:k+3])>30 for k in range(0,stride,3))
        cut = (sum(delta)/len(delta)>40 or sum(diff)/stride>30) and changed>WIDTH*HEIGHT*.5
        if cut and (not cuts or n*FRAME_MS-cuts[-1]>=500):
            cuts.append(n*FRAME_MS)
        rows = []
        # The central 75% covers most horizontal lyrics. Keep risk and light only.
        for y in range(HEIGHT):
            start = y*WIDTH+4
            line = luma[start:start+24]
            edge = sum(abs(a-b) for a,b in zip(line,line[1:]))/23
            if y:
                edge += sum(abs(a-b) for a,b in zip(line,luma[start-WIDTH:start-WIDTH+24]))/24
            motion = 0 if cut else sum(delta[start:start+24])/24
            light = sum(line)/24
            risk = edge*.94 + (max(line)-min(line))*.16 + motion*.64 + max(0,light-160)*.21
            rows.append((min(100,round(risk)),round(light/2.55)))
        scene.append(tuple(rows))
        previous,prev_rgb = luma,raw
    return tuple(frames),tuple(scene),tuple(cuts)


def obstacles(p,targets):
    """Keep overlapping lines for the few eligible rows, bounded on dense effects."""
    result = {}
    active = {}
    for e in sorted(p.doc.entries,key=lambda e:e.start):
        active = {i:a for i,a in active.items() if a.end>e.start}
        if e.number in targets:
            result[e.number] = list(active.values())[:17]
        for i in active.keys() & result.keys():
            if len(result[i])<17:
                result[i].append(e)
        active[e.number] = e
    return result


def _region(samples,y,h):
    lo = max(0,min(HEIGHT-1,int((y-h/2)*HEIGHT)))
    hi = max(lo+1,min(HEIGHT,int((y+h/2)*HEIGHT)+1))
    risks,light = [],0
    for frame in samples:
        rows = frame[lo:hi]
        risks.append(sum(r for r,_ in rows)/len(rows))
        light += sum(v for _,v in rows)/len(rows)
    # A brief transient should not displace an entire line.
    risks.sort()
    return round(.55*mean(risks)+.45*risks[int(.8*len(risks))]),round(light/len(samples))


def placement(p,f,i,others,previous=None):
    e = p.doc.entries[i-1]
    current = p.settings[i].band
    a,b = e.start,e.end
    cuts = f.cuts[bisect_right(f.cuts,a):bisect_left(f.cuts,b)]
    result = dict(band=current,cuts=cuts,scores={},lights={},blocked=[],reason='无画面，沿用当前位置')
    samples = f.scene[a//FRAME_MS:(b+FRAME_MS-1)//FRAME_MS]
    if not samples or b>len(f.scene)*FRAME_MS:
        return result
    if len(others)>16:
        result['reason'] = '多行重叠，保留位置'
        return result
    reserves = []
    try:
        for other in others:
            s = p.settings[other.number]
            if other.problem or p.rows[other.number-1]['existing'] or (s.enabled and p.rows[other.number-1]['karaoke']):
                result['reason'] = '伴随复杂或重叠字幕，保留位置'
                return result
            reserves.append(baseline(p.doc,other,s.band if s.enabled else 'source'))
        centers = {}
        for band in ('source',*BANDS):
            try:
                center,height = baseline(p.doc,e,band)
            except ValueError:
                result['blocked'].append(band)
                continue
            centers[band] = center
            y,h = center/p.doc.height,height/p.doc.height
            if min(y,1-y)<h/2+.05 or any(abs(center-c)<(height+size)/2+.018*p.doc.height for c,size in reserves):
                result['blocked'].append(band)
            risk,luma = _region(samples,y,h+.06)
            result['scores'][band] = risk
            result['lights'][band] = luma
    except (KeyError,IndexError,ValueError,OverflowError):
        result['reason'] = '无法确定字幕区域，保留位置'
        return result
    scores = result['scores']
    options = [k for k in scores if k not in result['blocked']]
    if not options:
        result['reason'] = '没有可以确认的空位，保留位置'
        return result
    def cost(k):
        switch = previous in centers and abs(centers[k]-centers[previous])>.06*p.doc.height
        return scores[k] + (0 if k==current else 9) + (13 if switch else 0)
    best = min(options,key=cost)
    if current in options and cost(current)<=cost(best)+2:
        best = current
    result['band'] = best
    result['reason'] = ('位置稳定' if best==current else
                        '避开边缘或重叠字幕' if current not in options else '避开高纹理或运动区域')
    return result
