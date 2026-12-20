"""Run with python app.py [--open]. Only loopback clients are supported."""
import json
import mimetypes
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from server import llm, quiz, parse

STATIC = Path(__file__).parent / 'static'
MAX_REQUEST = 46 * 1024**2


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, body, kind='application/json', code=200):
        if kind == 'application/json':
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', kind + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy',
                         "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        host = self.headers.get('Host')
        port = self.server.server_port
        return host in (f'127.0.0.1:{port}', f'localhost:{port}') and (
            self.headers.get('Origin') in (None, 'http://' + host))

    def do_GET(self):
        if not self.allowed():
            return self.reply({'error': '仅限本机访问。'}, code=403)
        if self.path == '/api/status':
            return self.reply(llm.status())
        if self.path == '/api/sample':
            return self.reply({k:v for k,v in quiz.SAMPLE.items() if k != 'questions'})
        name = 'index.html' if self.path == '/' else self.path[1:]
        if name not in ('index.html', 'app.js', 'styles.css', 'book.svg', 'mark.svg'):
            return self.reply({'error':'文件不存在。'}, code=404)
        kind = 'text/javascript' if name.endswith('.js') else mimetypes.guess_type(name)[0]
        self.reply((STATIC/name).read_bytes(), kind)

    def do_POST(self):
        if not self.allowed() or self.headers.get_content_type() != 'application/json':
            return self.reply({'error':'请从本机页面操作。'}, code=403)
        try:
            size = int(self.headers.get('Content-Length', 0))
            if not 0 < size <= MAX_REQUEST:
                return self.reply({'error':'请将文件总量控制在 32 MB 以内。'}, code=413)
            data = json.loads(self.rfile.read(size))
            if self.path == '/api/parse':
                output = parse.parse(data['files'])
            elif self.path == '/api/generate':
                output = quiz.generate(data)
            else:
                return self.reply({'error':'未知操作。'}, code=404)
        except ValueError as exc:
            msg = str(exc)
            return self.reply({'error':msg if msg and '\u4e00' <= msg[0] <= '\u9fff'
                               else '读取失败，请检查文件、格式或题库参数。'}, code=400)
        except Exception:
            return self.reply({'error':'无法处理这批资料，请检查文件格式或拆分后重试。'}, code=400)
        self.reply(output)


if __name__ == '__main__':
    if sys.version_info < (3, 10):
        sys.exit('需要 Python 3.10 或更新版本。')
    port = int(llm.get('PORT') or 8765)
    with ThreadingHTTPServer(('127.0.0.1', port), Handler) as server:
        url = f'http://127.0.0.1:{server.server_port}/'
        print('知练已启动  ' + url + '   按 Ctrl+C 停止。', flush=True)
        if '--open' in sys.argv:
            threading.Timer(.4, webbrowser.open, args=(url,)).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
