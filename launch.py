"""Local single-user preview. No uploaded files or remote model requests."""
import sys
import base64
import tempfile
import subprocess
import shutil
from karafx.layout import fonts
import threading
import webbrowser
import json
import secrets
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from karafx import generate, inspect

ROOT = Path(__file__).resolve().parent
TOKEN = secrets.token_urlsafe(24)


def page():
    html = (ROOT/'studio/index.html').read_text(encoding='utf8')
    if 'ms mincho' not in fonts() and 'microsoft yahei' in fonts():
        sample = (ROOT/'examples/sea.ass').read_text(encoding='utf8').replace('MS Mincho','Microsoft YaHei')
    else:
        sample = (ROOT/'examples/sea.ass').read_text(encoding='utf8')
    return html.replace('@@SESSION@@',TOKEN).replace('@@ASS@@',json.dumps(
        sample).replace('<',r'\u003c'))


def proof(body):
    ff = shutil.which('ffmpeg') or r'C:\Program Files\ffmpeg\bin\ffmpeg.exe'
    if not Path(ff).is_file():
        raise ValueError('实帧校样需要本机 FFmpeg（含 libass），请加入 PATH 或在 Aegisub 查看导出结果')
    t = int(body['at'])
    if not 0<=t<=86400000:
        raise ValueError('超出校样时间范围')
    bg = base64.b64decode(body['background'],validate=True)
    if not bg.startswith(b'\xff\xd8\xff'):
        raise ValueError('无效的画布帧')
    r = generate(body['text'],**body['settings'])
    with tempfile.TemporaryDirectory(prefix='kfx-proof-') as work:
        Path(work,'proof.ass').write_bytes(r.text.encode())
        cmd = [ff,'-nostdin','-v','error','-f','image2pipe','-c:v','mjpeg','-i','pipe:0',
               '-vf',f'settb=1/1000,setpts={t},ass=proof.ass','-frames:v','1','-c:v','png',
               '-f','image2pipe','pipe:1']
        result = subprocess.run(cmd,cwd=work,input=bg,capture_output=True,timeout=25)
        if not result.stdout.startswith(b'\x89PNG'):
            raise ValueError('校样失败，请检查 FFmpeg 的 libass 滤镜')
        return {'data':base64.b64encode(result.stdout).decode(),'events':r.events,'warnings':r.warnings}


class Handler(BaseHTTPRequestHandler):
    def send(self,raw,kind='application/json',status=200):
        self.send_response(status)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(raw)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.headers.get('Host')!=self.server.local:
            return self.send_error(403)
        if self.path=='/':
            return self.send(page().encode(),'text/html; charset=utf-8')
        if self.path=='/twilight.jpg':
            return self.send((ROOT/'studio/twilight.jpg').read_bytes(),'image/jpeg')
        self.send_error(404)

    def do_POST(self):
        if (self.headers.get('Host')!=self.server.local or self.headers.get('X-KFX')!=TOKEN
                or self.headers.get('Origin')!='http://'+self.server.local):
            return self.send_error(403)
        try:
            size = int(self.headers.get('Content-Length',0))
            if not 0<size<=16*1024*1024:
                raise ValueError('输入需小于 16 MiB')
            body = json.loads(self.rfile.read(size))
            if self.path=='/inspect':
                result = inspect(body['text'])
            elif self.path=='/proof':
                result = proof(body)
            elif self.path=='/compile':
                result = vars(generate(body['text'],**body['settings']))
            else:
                return self.send_error(404)
            self.send(json.dumps(result,ensure_ascii=False).encode())
        except (ValueError,KeyError,TypeError,AttributeError,IndexError,OverflowError,OSError,subprocess.TimeoutExpired) as ex:
            self.send(json.dumps({'error':str(ex)}).encode(),status=400)


if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        server.local = '127.0.0.1:'+str(server.server_port)
        url = 'http://'+server.local
        print('KaraFX Studio   '+url+'   |   Ctrl+C to stop',flush=True)
        if '--no-browser' not in sys.argv:
            threading.Timer(.4,lambda:webbrowser.open(url)).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
