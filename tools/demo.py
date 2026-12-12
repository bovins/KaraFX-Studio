"""Original procedural twilight backdrop and short instrumental for testing."""
import sys
from pathlib import Path
import subprocess as sp
import os
import wave
import json
import shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

root = Path(__file__).resolve().parents[1]
os.chdir(root)
sys.path.insert(0,str(root))
from karafx import generate, THEMES

ff = shutil.which('ffmpeg') or r'C:\Program Files\ffmpeg\bin\ffmpeg.exe'
out = Path('output')
out.mkdir(exist_ok=True)
rng = np.random.default_rng(43)
W,H,hz = 1280,720,480
Y,X = np.mgrid[0:H,0:W].astype('f')
moon = 889
dist = np.hypot(X-moon,Y-180)
sky = np.zeros((H,W,3),dtype='f')
for i,c in enumerate(zip((8,14,43),(20,54,103),(66,124,158),(235,158,147),(252,203,155))):
    sky[:,:,i] = np.interp(Y,[0,250,404,465,480],c)
sky += (np.exp(-dist/130)*50+np.exp(-dist/30)*85)[:,:,None]
sky += rng.normal(0,1.4,sky.shape[:2])[:,:,None]
sky[dist<30] = (255,248,222)
base = Image.fromarray(sky.clip(0,255).astype('uint8'))
d = ImageDraw.Draw(base,'RGBA')
for _ in range(1500):
    x,y = rng.integers(0,W),rng.integers(0,400)
    alpha = int(rng.integers(50,220)*(1-y/550))
    d.point((x,y),(225,240,255,alpha))
    if alpha>165:
        d.line((x-1,y,x+1,y),(240,245,255,100))
        d.line((x,y-1,x,y+1),(240,245,255,120))
for i in range(3):
    xx = np.arange(W)
    ridges = np.interp(xx,np.arange(0,W+60,60),rng.uniform(-25,26,len(np.arange(0,W+60,60))))
    ridges += np.interp(xx,np.arange(0,W+7,7),rng.uniform(-3,3,len(np.arange(0,W+7,7))))
    heights = hz+4-(110-24*i+ridges)*np.clip((np.abs(xx-755)-115-i*85)/550,0,1)
    d.polygon([(0,hz),*zip(xx.tolist(),heights.tolist()),(W,hz)],[(77,91,136),(43,68,106),(21,43,77)][i])
for _ in range(160):
    x = int(rng.choice([rng.integers(0,468),rng.integers(1070,W)]))
    y = int(rng.integers(464,479))
    d.line((x,y,x+rng.integers(1,4),y),(255,211,148,int(rng.integers(80,255))))
# Small sailboat with a fine reflected mast.
d.polygon([(292,483),(347,483),(340,489),(303,489)],(10,27,48))
d.line((321,425,321,484),(19,32,55),2)
d.polygon([(318,430),(318,479),(293,477)],(247,207,179))
d.polygon([(324,442),(343,479),(324,479)],(201,157,154))
arr = np.asarray(base).copy()
y,x = (Y[hz:]-hz)/240,X[hz:]
ocean = np.zeros_like(sky[hz:])
for k,c in enumerate(zip((182,132,136),(37,81,119),(7,22,53))):
    ocean[:,:,k] = np.interp(y,[0,.18,1],c)
noise = np.asarray(Image.fromarray(rng.integers(0,255,(242,135),dtype='uint8')).resize((W,240),Image.Resampling.BICUBIC)).astype('f')/255
def frame(t):
    w = np.sin(x*.018+y*90+np.sin(y*122)*2+t*1.2)
    waves = np.roll(noise,int(t*11),1)*.56+np.roll(noise,-int(t*17),1)*.44
    waves = waves+w*.1
    shimmer = np.exp(-((x-moon+24*w)/(34+y*130))**2)*np.clip((waves-.42)*5,0,1)**2
    sea = ocean + ((waves-.5)*64)[:,:,None]+shimmer[:,:,None]*np.array([166,154,115],dtype='f')
    arr[hz:] = sea.clip(0,255).astype('uint8')
    return arr

def music():
    sr = 44100
    audio = np.zeros(13*sr)
    for i,key in enumerate([50,57,64,69,74,76,73,69,47,54,62,66,71,74,69,66,43,50,59,62,69,71,66,62,50,57]):
        start = int(sr*(i*.5+.04))
        t = np.arange(min(len(audio)-start,3*sr))/sr
        f = 440*2**((key-69)/12)
        v = sum(np.sin(t*2*np.pi*f*r)*a for r,a in [(1,.75),(2.002,.18),(3,.07)])
        audio[start:start+len(t)] += v*np.exp(-t*1.7)*(1-np.exp(-t*80))
    audio[-sr:] *= np.linspace(1,0,sr)
    with wave.open('output/tone.wav','wb') as wav:
        wav.setparams((1,2,sr,0,'NONE','NONE'))
        wav.writeframes((audio*14000).astype('<i2').tobytes())

def run(*args):
    sp.run([ff,'-v','error','-y',*args],check=True)

if __name__=='__main__':
    music()
    Image.fromarray(frame(0)).save('studio/twilight.jpg',quality=94)
    if not (out/'sea.mp4').exists():
        p = sp.Popen([ff,'-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720','-r','24','-i','-',
                      '-i','output/tone.wav','-c:v','libx264','-threads','4','-preset','veryfast','-crf','17',
                      '-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','output/sea.mp4'],stdin=sp.PIPE)
        for i in range(312):
            p.stdin.write(frame(i/24).tobytes())
        p.stdin.close()
        assert p.wait()==0
    doc = Path('examples/sea.ass').read_text(encoding='utf-8')
    for name,accent in THEMES.items():
        config = dict(preset=name,style='JP',seed=17,accent=accent,strength=1.0)
        Path('presets',name+'.json').write_text(json.dumps(config,indent=2)+'\n',encoding='utf-8')
        r = generate(doc,**config)
        assert r.processed==3
        Path('examples',name+'.ass').write_text(r.text,encoding='utf-8',newline='')
        run('-i','output/sea.mp4','-vf',f'ass=examples/{name}.ass','-c:v','libx264','-threads','4',
            '-crf','17','-preset','veryfast','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',f'output/{name}.mp4')
        run('-ss','2.25','-i',f'output/{name}.mp4','-frames:v','1',f'output/{name}.png')
        print(name,r.events,flush=True)
