"""Regenerate the original bilingual motion project, recoverable ASS and clip."""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from karafx import restore
from karafx.motion import Key, Track
from karafx.project import Project
from studio.preview import binary

out = root/'output'
out.mkdir(exist_ok=True)
p = Project((root/'examples/sea.ass').read_bytes().decode(),'sea.ass')
p.media_name = 'sea.mp4'
p.at = 2360
p.change({
    1: {'tracks':[Track(name='海风',end=150,keys=(
        Key(0,opacity=0), Key(240,x=1,y=-3,opacity=84),
        Key(650,x=16,y=-27,scale=110,angle=-6,opacity=42,blur=2),
        Key(1000,x=45,y=-52,scale=118,angle=-10,opacity=0,blur=5)))]},
    3: {'preset':'stardust','tracks':[Track(name='星芒',start=-90,end=80,tint='#FFDEA8',keys=(
        Key(0,y=8,opacity=0,blur=2),Key(350,scale=114,opacity=84),
        Key(1000,y=-22,scale=144,opacity=0,blur=6)))]},
    5: {'preset':'space','tracks':[Track(name='余晖',phase='exit',start=-460,
        delay=32,tint='#FFE3AF',ease='in',keys=(Key(0,opacity=0),Key(450,opacity=65),
        Key(1000,x=24,y=-36,opacity=0,blur=4)))]}
})
p.save(out/'Tide.kfxproj')
result = Project.load(out/'Tide.kfxproj').compile()
assert result.processed==3 and restore(result.text)==p.source
(out/'Tide.ass').write_bytes(result.text.encode())
print(result.events,'ASS events')
subprocess.run([binary('ffmpeg'),'-v','error','-y','-i','sea.mp4','-vf','ass=Tide.ass',
                '-c:v','libx264','-preset','veryfast','-crf','17','-threads','4','-pix_fmt','yuv420p',
                '-c:a','copy','-movflags','+faststart','KaraFX-Tide-0.3.0.mp4'],cwd=out,check=True)
