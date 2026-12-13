"""Revocable loopback channel. No input path or export operation is accepted."""
import hmac
import json
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import http.client
from pathlib import Path
import secrets
import threading

from .project import atomic_write
from .arrange import eligible
from .song import Song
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
    tool('studio_submit','Submit a preset, strength, band and/or accent proposal for enabled K lines to the desktop for human review. Does not edit.',CHANGE),
    tool('studio_apply','Change unlocked lines in the active shared session as one undoable batch. Requires write permission.',CHANGE)
]
for spec in LIVE[1:]:
    spec['inputSchema']['required']=['revision','changes']


class Bridge:
    def __init__(self,project,path,writable=False,*,level=None,share=False):
        self.project = project
        self.level = level if level is not None else (4 if writable else 2)
        if type(self.level)!=int or not 1<=self.level<=4:
            raise ValueError('无效的会话权限')
        self.share = share
        self.features = None
        self.pending = None
        self.receipt = None
        self.path = Path(path)
        self.secret = secrets.token_urlsafe(32)
        self.writable = self.level == 4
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
                    result=bridge.call(request)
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

    def call(self,request):
        with self.project.lock:
            if not self.active:
                raise ValueError('会话已撤销')
            return self._call(request)

    def _call(self,request):
        p = self.project
        name = request['name']
        if self.pending and self.pending['revision']!=p.revision:
            self.resolve(self.pending,'expired')
        if name=='studio_state':
            data = handle(p,request,self.writable)
            data.update(level=self.level,shared=self.share,receipt=self.receipt)
            if self.share and self.features is not None:
                data['arrangement'] = Song(p,self.features).report(p.settings)
            return data
        if self.level<2:
            raise ValueError('当前权限仅允许读取')
        if name!='studio_submit':
            return handle(p,request,self.writable)
        if self.level<3:
            raise ValueError('未启用提案权限')
        if self.pending:
            raise ValueError('已有待审核提案，请等待处理')
        opts = request.get('arguments',{})
        if set(opts)!=set(CHANGE) or not isinstance(opts['changes'],dict):
            raise ValueError('需要版本和逐行修改')
        for patch in opts['changes'].values():
            if not isinstance(patch,dict) or set(patch)-{'preset','strength','accent','band'}:
                raise ValueError('审核仅支持 preset、strength、accent、band')
        checked = p.checked(opts['changes'],True)
        if not checked or set(map(int,opts['changes']))-set(eligible(p,p.settings)):
            raise ValueError('请修改已启用、可编辑的 K 轴行')
        result = handle(p,dict(name='studio_plan',arguments=opts),False)
        token = secrets.token_hex(8)
        self.pending = dict(id=token,revision=p.revision,changes={
            i:dict(preset=v.preset,strength=v.strength,accent=v.accent,band=v.band) for i,v in checked.items()})
        self.receipt = dict(id=token,status='pending')
        return dict(**result,**self.receipt)

    def resolve(self,proposal,status,ids=()):
        with self.project.lock:
            if not self.active or proposal is None or proposal is not self.pending:
                raise ValueError('提案已撤销或过期')
            self.receipt = dict(id=proposal['id'],status=status,accepted=list(ids))
            self.pending = None

    def close(self):
        with self.project.lock:
            self.active=False
            self.pending = self.features = None
        self.server.shutdown()
        self.server.server_close()
        if self.path.exists() and self.secret in self.path.read_text(encoding='utf8'):
            self.path.unlink()


def handle(p,req,writable):
    op=req['name']
    options=req.get('arguments',{})
    if op=='studio_state':
        return dict(revision=p.revision,writable=writable,selected=p.selected,at=p.at,
                    resolution=[p.doc.width,p.doc.height],bands=['source','upper','middle','lower'],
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
