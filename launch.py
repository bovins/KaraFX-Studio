"""Local single-user preview. No uploaded files or remote model requests."""
import os
import sys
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
    return html.replace('@@SESSION@@',TOKEN).replace('@@ASS@@',json.dumps(
        (ROOT/'examples/sea.ass').read_text(encoding='utf8')).replace('<',r'\u003c'))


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
            elif self.path=='/compile':
                result = vars(generate(body['text'],**body['settings']))
            else:
                return self.send_error(404)
            self.send(json.dumps(result,ensure_ascii=False).encode())
        except (ValueError,KeyError,TypeError,AttributeError,IndexError,OverflowError) as ex:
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
