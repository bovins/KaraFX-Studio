"""Recreate the balanced, untouched local arrangement and reference movie."""
from pathlib import Path
import json
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from karafx import restore
from karafx.arrange import analyze, binary, report
from karafx.project import Project

out = root/'output'
p = Project((root/'examples/sea.ass').read_bytes().decode(),'sea.ass')
p.media_name = 'sea.mp4'
p.at = 2250
ff = binary('ffmpeg')
features = analyze(out/'sea.mp4',ff,max(r['end'] for r in p.rows))
plan = report(p,features,p.settings)
assert features.bpm==120 and features.frames
p.change(plan['changes'],'智能编排',plan['revision'],True)
p.save(out/'Cadence.kfxproj')
compiled = Project.load(out/'Cadence.kfxproj').compile()
assert compiled.processed==3 and restore(compiled.text)==p.source
(out/'Cadence.ass').write_bytes(compiled.text.encode())
(out/'Cadence.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf8')
name = 'KaraFX-Cadence-0.5.0.mp4'
subprocess.run([ff,'-v','error','-y','-i','sea.mp4','-vf','ass=Cadence.ass','-c:v','libx264',
                '-preset','veryfast','-threads','4','-crf','16','-c:a','copy','-movflags','+faststart',name],
               check=True,cwd=out)
subprocess.run([ff,'-v','error','-y','-i',name,'-vf',
                r'select=eq(n\,53)+eq(n\,147)+eq(n\,248),crop=708:164:286:250,tile=1x3',
                '-frames:v','1','cadence-frames.png'],check=True,cwd=out)
print(plan['changes'],compiled.events)
