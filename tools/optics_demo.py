"""Reproducible original release demo and visual checkpoints for libass."""
import sys
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from karafx import restore
from karafx.project import Project
from studio.preview import binary

out = root/'output'
out.mkdir(exist_ok=True)
p = Project((root/'examples/sea.ass').read_bytes().decode(),'sea.ass')
p.media_name = 'sea.mp4'
p.at = 2340
p.change({
    1:dict(preset='space',optics=dict(particles='dust',shine='right',quality='fine',
          radius=110,amount=4,tint='#7CEAFF',life=860,link=True)),
    3:dict(preset='tint',accent='#FFD292',optics=dict(particles='orbit',shine='left',
          radius=79,amount=4,tint='#FFC485',life=680,link=True)),
    5:dict(preset='fade',optics=dict(particles='shards',shine='right',quality='fine',
          radius=86,amount=3,tint='#E7B9FF',life=810))
})
p.save(out/'Afterglow.kfxproj')
r = Project.load(out/'Afterglow.kfxproj').compile()
assert r.processed==3 and restore(r.text)==p.source
(out/'Afterglow.ass').write_bytes(r.text.encode())
print(r.events, 'events', r.warnings)
ff = binary('ffmpeg')
def run(*args):
    subprocess.run([ff,'-nostdin','-v','error','-y',*args],cwd=out,check=True)

name = 'KaraFX-Afterglow-0.4.0.mp4'
run('-i','sea.mp4','-vf','ass=Afterglow.ass','-c:v','libx264','-crf','16','-preset','veryfast',
    '-threads','4','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',name)
run('-i',name,'-vf',r'select=eq(n\,57)+eq(n\,106)+eq(n\,147)+eq(n\,253),crop=760:258:260:193,tile=1x4',
    '-frames:v','1','optics-frames.png')
