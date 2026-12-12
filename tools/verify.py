"""Compare restored source to original at three timings, then check every preset."""
from pathlib import Path
import hashlib
import subprocess as sp
import sys
import os
import shutil
import json
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
os.chdir(root)
from karafx import generate,restore,PRESETS
ff=shutil.which('ffmpeg') or r'C:\Program Files\ffmpeg\bin\ffmpeg.exe'
out=Path('output')
out.mkdir(exist_ok=True)
doc=Path('examples/sea.ass').read_text(encoding='utf-8')
def frames(doc):
    (out/'probe.ass').write_bytes(doc.encode())
    pix=sp.check_output([ff,'-v','error','-f','lavfi','-i','color=c=black:s=1280x720:r=4:d=13',
        '-vf',r'ass=output/probe.ass,select=eq(n\,9)+eq(n\,25)+eq(n\,41)',
        '-fps_mode','passthrough','-pix_fmt','gray','-f','rawvideo','-'])
    assert len(pix)==3*1280*720
    return pix
ref=frames(doc)
result={}
for name in PRESETS:
    r=generate(doc,name)
    assert restore(r.text)==doc
    actual=frames(r.text)
    assert actual!=ref and max(actual)>150
    result[name]=dict(events=r.events,sha256=hashlib.sha256(actual).hexdigest())
restored=frames(restore(generate(doc).text))
result['restore_pixel_difference']=sum(a!=b for a,b in zip(ref,restored))
assert result['restore_pixel_difference']==0
(out/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
print('PASS 14 x 3 checks, original vs restored pixel differences: 0')
