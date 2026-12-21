"""Create only allowlisted static files, for hosting at any directory URL."""
import base64
import hashlib
import json
import tarfile
from pathlib import Path
from urllib.request import urlopen

PWA = Path(__file__).resolve().parent
ROOT = PWA.parent
WORK = ROOT / '.work' / 'pwa'
DIST = WORK / 'site' / 'zhilian-ai-quiz'
VERSION = '6.5.438'
INTEGRITY = 'vg8Pw1x+AFKy4AMDvhuWl5cOYV8d698UoEANoFFhc79hqXDnZQqnOXoxw3HG907WHOg1JYOvLhP756boddFxpA=='

def build():
    DIST.mkdir(parents=True, exist_ok=True)
    pkg = WORK / f'pdfjs-dist-{VERSION}.tgz'
    if not pkg.is_file():
        with urlopen('https://registry.npmjs.org/pdfjs-dist/-/' + pkg.name, timeout=120) as r:
            pkg.write_bytes(r.read())
    if base64.b64encode(hashlib.sha512(pkg.read_bytes()).digest()).decode() != INTEGRITY:
        raise ValueError('PDF.js integrity check failed')
    assets = {}
    for name in ('app.js','styles.css','book.svg','mark.svg'):
        assets[name] = (ROOT/'static'/name).read_bytes()
    for name in ('engine.js','parse.js','online.js','online.css','manifest.webmanifest',
                 'icon-192.png','icon-512.png','maskable.png','apple-touch-icon.png'):
        assets[name] = (PWA/name).read_bytes()
    assets['sample.json'] = (ROOT/'eval/sample-questions.json').read_bytes()
    assets['LICENSE.txt'] = (ROOT/'LICENSE').read_bytes()
    with tarfile.open(pkg) as tar:
        for name in ('pdf','pdf.worker'):
            assets[name+'.mjs'] = tar.extractfile('package/legacy/build/'+name+'.min.mjs').read()
        assets['pdfjs-LICENSE.txt'] = tar.extractfile('package/LICENSE').read()
        assets['cmaps-LICENSE.txt'] = tar.extractfile('package/cmaps/LICENSE').read()
        maps = {Path(n).name:base64.b64encode(tar.extractfile(n).read()).decode()
                for n in tar.getnames() if n.startswith('package/cmaps/') and n.endswith('.bcmap')}
        assets['cmaps.json'] = json.dumps(maps, separators=(',', ':')).encode()
    html = (ROOT/'static/index.html').read_text('utf8').replace('href="/','href="./').replace('src="/','src="./')
    html = html.replace('<title>', '''<meta name="theme-color" content="#087967">
<meta name="apple-mobile-web-app-title" content="知练">
<meta name="mobile-web-app-capable" content="yes">
<meta name="referrer" content="no-referrer">
<meta name="description" content="导入 PDF、PPTX 或 ZIP，在浏览器里出题、判分、查原文，按勾选错题专项复练。">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self'; worker-src 'self'; connect-src 'self' https:; object-src 'none'; base-uri 'none'; form-action 'none'; frame-src 'none'">
<link rel="manifest" href="./manifest.webmanifest">
<link rel="apple-touch-icon" href="./apple-touch-icon.png">
<title>''')
    html = html.replace('<script defer src="./app.js">','''<link rel="stylesheet" href="./online.css">
<script defer src="./online.js"></script>
<script defer src="./app.js">''')
    assets['index.html'] = html.encode()
    worker = (PWA/'sw.js').read_text('utf8')
    h = hashlib.sha256(worker.encode())
    for name, content in sorted(assets.items()):
        h.update(name.encode())
        h.update(hashlib.sha256(content).digest())
    assets['sw.js'] = worker.replace('__VERSION__',h.hexdigest()[:16]).replace(
        '__PRECACHE__',json.dumps(sorted(assets))).encode()
    assets['.nojekyll'] = b''
    unexpected = [f.name for f in DIST.iterdir() if f.name not in assets and f.name != '.git']
    if unexpected:
        raise ValueError('Unknown files in publish directory: '+str(unexpected))
    for name,content in assets.items():
        (DIST/name).write_bytes(content)
    print('Built',len(assets),'files;',sum(map(len,assets.values())),'bytes;',h.hexdigest()[:16])

if __name__ == '__main__':
    build()
