"""Read-only static hosting, with explicit health check and no directory listings."""
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parent/'site'
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,directory=str(ROOT),**kwargs)
    def list_directory(self,path):
        self.send_error(404)
        return None
    def do_GET(self):
        if urlsplit(self.path).path=='/health':
            body=b'ok\n'
            self.send_response(200)
            self.send_header('Content-Type','text/plain; charset=utf-8')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()
    def end_headers(self):
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Permissions-Policy','camera=(), microphone=(), geolocation=()')
        self.send_header('Cache-Control','no-cache')
        super().end_headers()

if __name__=='__main__':
    if not (ROOT/'index.html').is_file() or not (ROOT/'runtime'/'pyodide.js').is_file():
        raise RuntimeError('Build incompleto')
    port=int(os.environ.get('PORT','8080'))
    server=ThreadingHTTPServer(('0.0.0.0',port),Handler)
    print(f'Sincronizador SEI listening on {port}',flush=True)
    server.serve_forever()
