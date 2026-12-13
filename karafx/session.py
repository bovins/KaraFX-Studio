"""Revocable loopback channel. No input path or export operation is accepted."""
import hmac
import json
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import http.client
from pathlib import Path
import secrets
import threading

from .project import atomic_write
from .optics import Optics, PARTICLES, SHINES, QUALITY
from .motion import Track, PHASES, EASES, RANGES, MAX_KEYS, MAX_TRACKS
from dataclasses import asdict
from .mcp import tool, as_text

CHANGE = {
    'revision':{'type':'integer','minimum':0},
    'changes':{'type':'object','description':'Line IDs mapped to patches. Use fields from studio_state.settings, except locked. Replace tracks as an array using the motion schema returned by studio_state.'}
}
LIVE = [
    tool('studio_state','Read the currently shared project, revision, selected lines and settings.'),
    tool('studio_plan','Check a proposed batch against the shared revision without modifying the project.',CHANGE),
    tool('studio_apply','Change unlocked lines in the active shared session as one undoable batch. Requires write permission.',CHANGE)
]
for spec in LIVE[1:]:
    spec['inputSchema']['required']=['revision','changes']


class Bridge:
    def __init__(self,project,path,writable=False):
        self.path = Path(path)
        self.secret = secrets.token_urlsafe(32)
        self.writable = writable
        self.active = True
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass

            def do_POST(self):
                if (self.path!='/call' or self.headers.get('Origin') is not None
                        or not hmac.compare_digest(self.headers.get('X-KFX',''),bridge.secret)):
                    self.send_error(403)
                    return
                try:
                    size=int(self.headers.get('Content-Length',0))
                    if not 0<size<=256*1024:
                        raise ValueError('请求大小无效')
                    request=json.loads(self.rfile.read(size))
                    with project.lock:
                        if not bridge.active:
                            raise ValueError('会话已撤销')
                        result=handle(project,request,bridge.writable)
                    body=json.dumps({'result':result},ensure_ascii=False).encode()
                except Exception as ex:
                    body=json.dumps({'error':str(ex)}).encode()
                self.send_response(200)
                self.send_header('Content-Type','application/json')
                self.send_header('Content-Length',str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        self.server.timeout=.1
        atomic_write(self.path,json.dumps({'port':self.server.server_port,'token':self.secret}).encode())
        threading.Thread(target=self.server.serve_forever,args=(.1,),daemon=True).start()

    def close(self):
        self.active=False
        self.server.shutdown()
        self.server.server_close()
        if self.path.exists() and self.secret in self.path.read_text(encoding='utf8'):
            self.path.unlink()


def handle(p,req,writable):
    op=req['name']
    options=req.get('arguments',{})
    if op=='studio_state':
        return dict(revision=p.revision,writable=writable,selected=p.selected,at=p.at,
                    resolution=[p.doc.width,p.doc.height],
                    optics=dict(default=asdict(Optics()),particles=PARTICLES,shine=SHINES,quality=list(QUALITY),
                                amount=[1,5],radius=[5,400],life=[100,3000],seed=[0,999999]),
                    motion=dict(example=asdict(Track()),phases=PHASES,eases=EASES,ranges=RANGES,
                                max_tracks=MAX_TRACKS,max_keys=MAX_KEYS,
                                units='t: 0..1000, x/y: script pixels, start/end/delay: ms, unit: 0 all or 1-based'),
                    paired={str(i):p.paired(i) for i in p.selected},
                    settings=p.snapshot()['settings'],lines=p.rows,presets=p.info['presets'])
    if op not in ('studio_plan','studio_apply') or set(options)!=set(CHANGE):
        raise ValueError('不支持的命令或参数')
    if type(options['revision'])!=int or options['revision']!=p.revision:
        raise ValueError('待修改版本已过期')
    changes=options['changes']
    n=len(p.checked(changes,True))
    if op=='studio_plan':
        result=p.compile(propose=changes)
        return dict(changed=n,events=result.events,warnings=result.warnings,revision=p.revision)
    if not writable:
        raise ValueError('只读会话')
    if any('optics' in patch or 'tracks' in patch for patch in changes.values()):
        p.compile(propose=changes)
    p.change(changes,'AI · 批量编辑',options['revision'],True)
    return dict(changed=n,revision=p.revision)


def remote(path,name,params):
    auth=json.loads(Path(path).read_text(encoding='utf8'))
    c=http.client.HTTPConnection('127.0.0.1',int(auth['port']),timeout=20)
    try:
        c.request('POST','/call',json.dumps({'name':name,'arguments':params}).encode(),{'X-KFX':auth['token']})
        resp=c.getresponse()
        if resp.status!=200:
            raise ValueError('会话无效')
        payload=json.loads(resp.read())
        if 'error' in payload:
            raise ValueError(payload['error'])
        return as_text(payload['result'])
    finally:
        c.close()
