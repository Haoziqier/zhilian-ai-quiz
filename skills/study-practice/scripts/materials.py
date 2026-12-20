"""将显式输入的课件转成带来源的本地索引。"""
import collections as co, hashlib, json, math, os, re, shutil, subprocess, tempfile, zipfile
from pathlib import Path
import pymupdf as pdf

def read(p): return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def save(p,v): Path(p).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def norm(s): return re.sub(r'\s+','',s).casefold()
def digest(b): return hashlib.sha256(b).hexdigest()
def filehash(p): return digest(Path(p).read_bytes())
types={'.pdf','.ppt','.pptx'}
def files(src,work):
    path=Path(src).resolve()
    if not path.exists(): raise FileNotFoundError(path)
    for p in sorted(path.rglob('*')) if path.is_dir() else [path]:
        if p.is_symlink() or not p.is_file() or p.name.startswith(('~$','.')) or work in p.resolve().parents: continue
        name=p.relative_to(path).as_posix() if path.is_dir() else p.name
        if p.suffix.lower() in types: yield name,p.read_bytes()
        elif p.suffix.lower()=='.zip':
            with zipfile.ZipFile(p) as z:
                items=[m for m in z.infolist() if not m.is_dir() and Path(m.filename).suffix.lower() in types and not m.filename.startswith('__MACOSX/') and not Path(m.filename).name.startswith('~$')]
                if len(items)>1500 or sum(m.file_size for m in items)>2_000_000_000: raise ValueError('压缩包过大，请按课程拆分')
                for m in items:
                    n=m.filename
                    if not (m.flag_bits & 2048):
                        try:n=n.encode('cp437').decode('gb18030')
                        except UnicodeError:pass
                    yield name+' / '+n,z.read(m)
def convert(data,ext,dest):
    with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
        d=Path(folder);src=d/('slides'+ext);src.write_bytes(data)
        out=d/'slides.pdf'
        if ext=='.pptx':
            with zipfile.ZipFile(src) as z:
                if any('vbaproject' in i.lower() for i in z.namelist()):raise ValueError('请先将含宏文稿导出为 PDF')
        opts=[]
        office=shutil.which('soffice') or shutil.which('libreoffice')
        if office: opts.append([office,'-env:UserInstallation='+(d/'profile').as_uri(),'--headless','--convert-to','pdf','--outdir',str(d),str(src)])
        if os.name=='nt':
            for app in ['PowerPoint.Application','kwpp.Application']:
                opts.append(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',str(Path(__file__).with_name('convert.ps1')),str(src),str(out),app])
        for cmd in opts:
            try:
                if out.exists():out.unlink()
                job=subprocess.run(cmd,capture_output=True,timeout=160,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                if job.returncode==0 and out.is_file() and out.stat().st_size:
                    shutil.copyfile(out,dest);return
            except (OSError,subprocess.TimeoutExpired):pass
        raise RuntimeError('请使用可导出 PDF 的 PowerPoint、WPS 演示或 LibreOffice，或先另存为 PDF。')
def tokens(t):
    for x in re.findall(r'[a-z0-9]+|[\u4e00-\u9fff]+',t.casefold()):
        if x.isascii() or len(x)==1: yield x
        else:yield from (x[i:i+2] for i in range(len(x)-1))
def rank(pages,q,k=5):
    docs=[co.Counter(tokens(p['text'])) for p in pages];n=len(docs)
    avg=sum(sum(d.values()) for d in docs)/max(1,n) or 1
    df=co.Counter(t for d in docs for t in d);keys=set(tokens(q));res=[]
    for d,p in zip(docs,pages):
        l=sum(d.values())
        s=sum(math.log(1+(n-df[t]+.5)/(df[t]+.5))*2.5*d[t]/(d[t]+1.5*(.25+.75*l/avg)) for t in keys if t in d)
        if s:res.append((s,p))
    return [p for _,p in sorted(res,key=lambda x:-x[0])[:k]]
def collect(srcs,work,ocr=None):
    work=Path(work).resolve();work.mkdir(exist_ok=True,parents=True)
    seen={};pages=[];omitted=[];errors=[]
    for src in srcs:
        for name,data in files(src,work):
            fid=digest(data)
            if fid in seen:omitted.append([name,seen[fid]]);continue
            ext=Path(name).suffix.lower()
            dst=work/(fid+'.pdf')
            try:
                if ext=='.pdf':dst.write_bytes(data)
                else:convert(data,ext,dst)
                group=[]
                with pdf.open(dst) as d:
                    if d.needs_pass:raise ValueError('文件有密码')
                    for p in d:
                        t=' '.join(p.get_text(sort=True).split())
                        if len(t)<8 and ocr:t=' '.join(p.get_text(textpage=p.get_textpage_ocr(language=ocr,full=True)).split())
                        group.append(dict(id=f'{fid[:16]}-{p.number+1}',name=name,file=fid,page=p.number+1,text=t,
                           exercise=bool(re.search(r'例题|习题|练习|试题|作业|思考题|自测|求解|选择题|简答题|[？?]|[（(]\s*[0-9]+\s*[)）]|[0-9]+[、．.]|exercise|quiz|problem',t,re.I))))
                seen[fid]=name;pages.extend(group)
            except Exception as e:errors.append([name,str(e)])
    if not pages:raise ValueError('没有可用的课件页面。'+str(errors))
    data=dict(corpus=digest(''.join(sorted(seen)).encode()),files=seen,pages=pages,duplicates=omitted,errors=errors)
    save(work/'index.json',data)
    save(work/'待核习题.json',[p for p in pages if p['exercise']])
    print('文档',len(seen),'页数',len(pages),'疑似习题页',sum(p['exercise'] for p in pages),'同文件副本',len(omitted),'文字过少',sum(len(p['text'])<8 for p in pages))
    if errors:raise ValueError('有文件未解析，请查看 index.json 的 errors 后处理。'+str(errors))
def picture(work,p):
    with pdf.open(Path(work)/(p['file']+'.pdf')) as d:
        page=d[p['page']-1];scale=min(1600/page.rect.width,2050/page.rect.height)
        return page.get_pixmap(matrix=pdf.Matrix(scale,scale),alpha=False).tobytes('jpeg',jpg_quality=85)
