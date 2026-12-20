"""只在本机提供练习和由用户主动触发的错题导出。Python 3.10+"""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import json,secrets,webbrowser,time,sys,os
root=Path(__file__).resolve().parent
conf=json.loads((root/'设置.json').read_text(encoding='utf-8-sig'))
out=(root/conf['folder']).resolve()
token=secrets.token_urlsafe(24)
class Page(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,payload,ctype='application/json; charset=utf-8',code=200):
        self.send_response(code)
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Type',ctype)
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Length',str(len(payload)));self.end_headers();self.wfile.write(payload)
    def do_GET(self):
        if self.path!='/' or self.headers.get('Host')!=host:return self.send_error(404)
        self.reply((root/'练习.html').read_text(encoding='utf-8').replace('__LOCAL_TOKEN__',token,1).encode(),'text/html; charset=utf-8')
    def do_POST(self):
        if self.path!='/export' or self.headers.get('Host')!=host or self.headers.get('Origin')!='http://'+host or self.headers.get('X-Practice-Token')!=token:return self.send_error(403)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=16_000_000: raise ValueError('记录过大')
            obj=json.loads(self.rfile.read(n))
            if obj['format']!='study-errors/1' or obj['corpus']!=conf['corpus'] or not isinstance(obj['events'],list):raise ValueError('记录不匹配')
            out.mkdir(parents=True,exist_ok=True)
            file=out/('错题_'+conf['corpus'][:8]+'_'+time.strftime('%Y%m%d_%H%M%S')+'_'+secrets.token_hex(2)+'.json')
            with file.open('x',encoding='utf-8') as fp: json.dump(obj,fp,ensure_ascii=False,indent=2)
            self.reply(json.dumps({'path':str(file)}).encode())
        except Exception:self.send_error(400)
if __name__=='__main__':
    port=20000+int(conf['bank'][:6],16)%22000
    try:server=ThreadingHTTPServer(('127.0.0.1',port),Page)
    except OSError:
        print('本套练习端口已在使用。请关闭旧的练习启动窗口再试。');sys.exit(1)
    host=f'127.0.0.1:{port}'
    print('练习地址  http://'+host+'\n错题目录  '+str(out)+'\n作答期间请保留此窗口，结束后按 Ctrl+C。')
    if '--quiet' not in sys.argv:webbrowser.open('http://'+host)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
