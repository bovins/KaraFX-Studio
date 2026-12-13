"""Generate an original 18s musical short with hard cuts and recurring lines."""
from pathlib import Path
import json
import subprocess
import sys
import wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from karafx import restore
from karafx.arrange import analyze, binary
from karafx.ass import stamp
from karafx.project import Project
from karafx.song import Song

out = root/'output'
out.mkdir(exist_ok=True)
ff = binary('ffmpeg')
W,H = 1280,720
fps = 24
rng = np.random.default_rng(66)
stars = rng.random((580,4))
x = np.linspace(-1,1,211)
y = np.linspace(-1,1,180)[:,None]
xx = np.linspace(-1,1,320)
palettes = [
    ([4,9,28],[17,74,115],[70,241,254],[152,145,255]),
    ([39,13,62],[163,61,116],[255,167,91],[255,212,195]),
    ([5,18,42],[16,65,96],[106,201,255],[124,252,228]),
    ([47,8,21],[178,62,31],[255,173,92],[255,236,167]),
]


def picture(t):
    shot = sum(t>=end for end in (3,4.5,9,12))
    base,fog,a,b = map(np.array,palettes[[0,1,2,3,1][shot]])
    center = [.53,.48,.46,.56,.49][shot]
    offset = .3*np.sin(.6*t)
    haze = np.exp(-((xx-offset)**2+(y-2*center+1)**2*2)*1.6)
    bg = (base+(fog-base)*haze[...,None]).astype('uint8')
    im = Image.fromarray(bg).resize((W,H),Image.Resampling.BILINEAR)
    strokes = Image.new('RGB',(W,H))
    pen = ImageDraw.Draw(strokes)
    for u,v,z,q in stars:
        px = ((u+.004*t*(1+z))%1)*W
        py = ((v+.006*t*(z-.3))%1)*H
        value = (.25+.18*np.sin(t*1.6+q*21))*z
        pen.ellipse((px,py,px+1.6*z,py+1.6*z),fill=tuple((a*value).astype(int)))
    pulse = np.exp(-6*(t%.5))
    for j in range(42):
        u = j/41
        phase = (u-.5)*3.4
        curve = (.112*np.sin(4*x+t*1.15+phase) + .048*np.cos(7*x-t*.85+phase*2)
                 + (u-.5)*.21*np.cos(2*x+t*.6))*(1+.11*pulse)
        py = (center+curve)*H
        color = (a*(1-u)+b*u)*(.42+.57*np.cos(u*6.28)**2)
        pts = list(zip(((x+1)*W/2).astype(int).tolist(),py.astype(int).tolist()))
        pen.line(pts,fill=tuple(color.astype(int)),width=1 if j%10 else 2)
        for k in range((j*13+int(t*9))%22,len(pts),22):
            cx,cy = pts[k]
            r = 1.7 if (k+j)%4==0 else .8
            pen.ellipse((cx-r,cy-r,cx+r,cy+r),fill=(254,243,225))
    haze = strokes.resize((320,180),Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(5))
    glow = np.asarray(haze.resize((W,H),Image.Resampling.BILINEAR),dtype='uint16')
    result = np.asarray(im)+glow*2+np.asarray(strokes)
    return result.clip(0,255).astype('uint8').tobytes()


def audio():
    rate = 44100
    song = np.zeros(18*rate)
    for j,chord in enumerate(((50,57,62,66),(47,54,62,69),(43,50,59,66),(45,52,61,64),
                              (47,54,62,69),(43,50,59,66))):
        for k,n in enumerate((0,1,2,3,2,1)):
            at = int((3*j+.5*k)*rate)
            t = np.arange(min(2*rate,len(song)-at))/rate
            phase = 2*np.pi*440*2**((chord[n]-69)/12)*t
            bell = (np.sin(phase)+.29*np.sin(phase*2.004)+.1*np.sin(phase*3))*np.exp(-3*t)
            bass = .45*np.sin(2*np.pi*(49*t-1.7*np.exp(-18*t)))*np.exp(-8*t)
            song[at:at+len(t)] += (bell+bass)*(1-np.exp(-200*t))*(.54 if j%3==0 else .94)
    song[-rate:] *= np.linspace(1,0,rate)
    with wave.open(str(out/'refraction.wav'),'wb') as f:
        f.setparams((1,2,rate,0,'NONE','NONE'))
        f.writeframes((song*23000/np.max(abs(song))).astype('<i2').tobytes())


def source():
    header = (root/'examples/sea.ass').read_text(encoding='utf8').split('Dialogue:')[0]
    header = header.replace('潮汐通信 / Letters from the tide','折光 / Refraction').replace('JP,MS Mincho,64','Lead,Microsoft YaHei,62')
    for j,line in enumerate(['向夜色借一束光','让星辰落在掌心','让回声越过海洋','听风把时间折叠','让星辰落在掌心','让回声越过海洋']):
        a = j*3000+100
        text = ''.join(r'{\k%d}'%v+c for v,c in zip((40,30,40,40,40,40,50),line))
        header += f'Dialogue: 0,{stamp(a)},{stamp(a+2800)},Lead,,0,0,0,,{text}\n'
    return header


def main():
    audio()
    name = 'Refraction-bg.mp4'
    cmd = [ff,'-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720',
           '-r',str(fps),'-i','-','-i','refraction.wav','-c:v','libx264','-crf','21',
           '-preset','veryfast','-threads','4','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k',name]
    if '--reuse' not in sys.argv:
        with subprocess.Popen(cmd,stdin=subprocess.PIPE,cwd=out) as proc:
            for n in range(18*fps):
                proc.stdin.write(picture(n/fps))
            proc.stdin.close()
            assert proc.wait()==0
    p = Project(source(),'Refraction-source.ass')
    (out/p.name).write_bytes(p.source.encode())
    p.media_name = name
    p.at = 4100
    data = analyze(out/name,ff,18000)
    assert data.cuts==(3000,4500,9000,12000),data.cuts
    song = Song(p,data)
    plan = song.report(p.settings)
    print(data.cuts,song.roles,plan['changes'])
    (out/'Refraction.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf8')
    p.change(plan['changes'],'全曲设计',plan['revision'],True)
    p.save(out/'Refraction.kfxproj')
    r = Project.load(out/'Refraction.kfxproj').compile()
    assert r.processed==6 and restore(r.text)==p.source
    print(r.events,r.warnings)
    (out/'Refraction.ass').write_bytes(r.text.encode())
    movie = 'KaraFX-Refraction-0.6.0.mp4'
    subprocess.run([ff,'-v','error','-y','-i',name,'-vf','ass=Refraction.ass','-c:v','libx264',
                    '-preset','veryfast','-crf','16','-threads','4','-c:a','copy','-movflags','+faststart',movie],
                   cwd=out,check=True)
    subprocess.run([ff,'-v','error','-y','-i',movie,'-vf',
                    r'select=eq(n\,32)+eq(n\,97)+eq(n\,170)+eq(n\,250),scale=480:270,tile=2x2',
                    '-frames:v','1','song-frames.png'],cwd=out,check=True)


if __name__=='__main__':
    main()
