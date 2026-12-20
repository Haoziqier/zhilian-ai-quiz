"""Decode browser uploads in memory, keeping a stable physical page number."""
import base64
import hashlib
import io
import os
import posixpath
import re
import shutil
import sys
import tempfile
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
MB = 1024 ** 2
DOC = ('.pdf', '.pptx', '.ppt')
LIMIT = 32 * MB


def digest(data):
    return hashlib.sha256(data).hexdigest()


def clean_name(s):
    parts = PurePosixPath(str(s).replace('\\', '/')).parts
    if not parts or '..' in parts or '/' in parts or ':' in parts[0]:
        raise ValueError('请使用相对文件名。')
    return '/'.join(parts)[-240:]


def archive(data):
    z = ZipFile(io.BytesIO(data))
    files = z.infolist()
    if len(files) > 4000 or sum(i.file_size for i in files) > 100 * MB:
        z.close()
        raise ValueError('压缩包解开后过大，请分批导入。')
    return z


def xml(z, name):
    raw = z.read(name)
    if len(raw) > 6 * MB or b'<!DOCTYPE' in raw.upper():
        raise ValueError('演示文稿内部结构不受支持。')
    return ET.fromstring(raw)


def pptx(data):
    with archive(data) as z:
        paths = {}
        for rel in xml(z, 'ppt/_rels/presentation.xml.rels'):
            if rel.get('Type', '').endswith('/slide') and rel.get('TargetMode') != 'External':
                paths[rel.get('Id')] = posixpath.normpath(
                    posixpath.join('ppt', rel.get('Target'))).lstrip('/')
        for slide in xml(z, 'ppt/presentation.xml').findall('.//{*}sldId'):
            rid = next(v for k, v in slide.attrib.items() if k.endswith('}id'))
            page = xml(z, paths[rid])
            yield '\n'.join(''.join(t.text or '' for t in p.findall('.//{*}t'))
                            for p in page.findall('.//{*}p'))


def pdf(data):
    try:
        from pypdf import PdfReader
    except ImportError:
        try:
            import pymupdf
        except ImportError:
            raise ValueError('请先按说明安装 requirements.txt，再读取 PDF。') from None
        with pymupdf.open(stream=data, filetype='pdf') as book:
            if book.needs_pass:
                raise ValueError('请先在本机解锁文档。')
            for page in book:
                yield page.get_text(sort=True)
        return
    book = PdfReader(io.BytesIO(data))
    if book.is_encrypted and not book.decrypt(''):
        raise ValueError('请先在本机解锁文档。')
    for page in book.pages:
        yield page.extract_text()


def legacy(data):
    if sys.platform == 'android':
        raise ValueError('旧版 PPT 请先另存为 PPTX 或 PDF 后导入。')
    import subprocess
    if not data.startswith(bytes.fromhex('d0cf11e0a1b11ae1')):
        raise ValueError('请检查 PPT 格式或另存为 PPTX。')
    tmp = (Path(sys.executable).parent if getattr(sys, 'frozen', False) else ROOT) / '.work'
    tmp.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=tmp) as folder:
        d = Path(folder)
        src, out = d / 'slides.ppt', d / 'slides.pdf'
        src.write_bytes(data)
        office = shutil.which('soffice') or shutil.which('libreoffice')
        commands = []
        if office:
            commands.append([office, '-env:UserInstallation=' + (d / 'profile').as_uri(),
                             '--headless', '--convert-to', 'pdf', '--outdir', folder, str(src)])
        if os.name == 'nt':
            script = ROOT / 'skills/study-practice/scripts/convert.ps1'
            for prog in ('PowerPoint.Application', 'kwpp.Application'):
                commands.append([shutil.which('pwsh') or 'powershell.exe', '-NoProfile', '-NonInteractive',
                                 '-ExecutionPolicy', 'RemoteSigned',
                                 '-File', str(script), str(src), str(out), prog])
        for cmd in commands:
            try:
                r = subprocess.run(cmd, timeout=90, capture_output=True,
                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                if r.returncode == 0 and out.is_file():
                    yield from pdf(out.read_bytes())
                    return
            except (OSError, subprocess.TimeoutExpired):
                continue
    raise ValueError('旧版 PPT 需要本机演示文稿转换工具，请安装后再试或另存为 PPTX。')


def parse(files):
    pages, warnings, seen = [], [], set()
    remaining, count, total = LIMIT, 0, 0

    def add(name, raw):
        nonlocal remaining, count, total
        name = clean_name(name)
        count += 1
        remaining -= len(raw)
        if remaining < 0 or count > 80:
            raise ValueError('请将文档分为每批最多 80 份、解压后共 32 MB 以内。')
        key = digest(raw)
        if key in seen:
            warnings.append(f'{name} 与已读取内容重复，已合并。')
            return
        seen.add(key)
        ext = Path(name).suffix.lower()
        if ext not in DOC:
            raise ValueError('请选择 PDF、PPT、PPTX 或 ZIP。')
        chapter, before = '', len(pages)
        try:
            for n, text in enumerate({'.pdf': pdf, '.pptx': pptx, '.ppt': legacy}[ext](raw), 1):
                if n > 600 or len(pages) >= 600:
                    raise ValueError('一次最多处理 600 页，请按章节拆分。')
                lines = [' '.join(l.split()) for l in text.splitlines() if l.strip()]
                if not lines:
                    warnings.append(f'{name} 第 {n} 页没有可读文字，已跳过。')
                    continue
                if re.match(r'^(第.{1,8}[章讲节]|chapter\s|[IVX]+\.\s|\d+\.\d+\s)', lines[0], re.I):
                    chapter = lines[0][:48]
                text = '\n'.join(lines)[:12000]
                total += len(text)
                if total > 1_800_000:
                    raise ValueError('文字过多，请分章节生成。')
                pages.append(dict(id=f'{key[:20]}-{n}', file=name, page=n, text=text,
                                  chapter=chapter or Path(name).stem[:50]))
        except ValueError as e:
            if type(e) is ValueError and str(e).startswith(('一次', '文字', '请先', '旧版', '请检查')):
                raise
            raise ValueError(f'{name} 无法解析，请检查格式或加密状态。') from None
        except Exception:
            raise ValueError(f'{name} 无法解析，请检查格式或加密状态。') from None
        if len(pages) == before:
            warnings.append(f'{name} 无文本层，请先做文字识别。')

    for f in files:
        name = clean_name(f['name'])
        data = f['raw'] if isinstance(f.get('raw'), bytes) else base64.b64decode(f['data'], validate=True)
        if name.lower().endswith('.zip'):
            with archive(data) as z:
                for member in z.infolist():
                    if member.filename.lower().endswith(DOC) and not member.filename.startswith('__MACOSX/'):
                        if member.file_size > remaining:
                            raise ValueError('解压后的资料超过 32 MB。')
                        fn = member.filename
                        if not member.flag_bits & 2048:
                            try:
                                fn = fn.encode('cp437').decode('gb18030')
                            except UnicodeError:
                                pass
                        add(name + '/' + clean_name(fn), z.read(member))
        else:
            add(name, data)
    if not pages:
        raise ValueError('找不到可用文字。请检查 ZIP 内容或先对扫描页做文字识别。')
    return dict(pages=pages, warnings=warnings, corpus=digest(''.join(sorted(seen)).encode()))
