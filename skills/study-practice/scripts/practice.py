"""知练：索引、检索、编译、复练计划。"""
from pathlib import Path
import base64,json,shutil,os,re,argparse
from materials import read,save,norm,digest,collect,rank,picture
base=Path(__file__).resolve().parents[1]
def check(test,msg):
    if not test:raise ValueError(msg)
def logs(inputs,index):
    unique={};foreign=0
    for arg in inputs:
        for path in sorted(Path(arg).glob('*.json')) if Path(arg).is_dir() else [Path(arg)]:
            obj=read(path)
            if not isinstance(obj,dict) or obj.get('format')!='study-errors/1':
                if not Path(arg).is_dir():raise ValueError(str(path)+' 不是错题文件')
                continue
            if obj['corpus']!=index['corpus']:foreign+=1;continue
            for e in obj['events']:
                check(all(isinstance(e.get(k),str) and e[k] for k in ['id','topic','title','page','qid','q','reason','selected','solution','time','bank']), '错题记录字段不全')
                check(type(e['ok']) is bool and e['page'] in {p['id'] for p in index['pages']},'错题来源不符')
                check(e['id'] not in unique or unique[e['id']]==e,'同一作答编号内容冲突')
                unique[e['id']]=e
    if foreign:print('已排除其他资料版本记录',foreign)
    return sorted(unique.values(),key=lambda e:(e['time'],e['id']))
def plan(idx,paths,out):
    events=logs(paths,idx);groups={}
    for e in events:groups.setdefault(e['topic'],[]).append(e)
    result=[]
    for key,g in groups.items():
        misses=[e for e in g if not e['ok']]
        if not misses:continue
        last=misses[-1]
        result.append(dict(id=key,title=last['title'],page=last['page'],misses=len(misses),pending=not g[-1]['ok'],
            priority=2*len(misses)+int(not g[-1]['ok']),focus=last['reason'],wrong=last['selected'],correct=last['solution'],
            old=list(dict.fromkeys(x['q'] for x in g)),history=[(x['time'],x['reason']) for x in misses]))
    result.sort(key=lambda x:-x['priority'])
    check(result,'找不到与当前资料匹配的错题。请提供导出时使用的原始课件和错题文件。')
    save(out,dict(corpus=idx['corpus'],tasks=result,events=events))
    print('去重后作答',len(events),'需巩固的知识点',len(result))
def qnorm(q):return re.sub(r'[\W_]+','',q).casefold()
def compile_bank(work,bank,out,folder,planfile):
    work=Path(work);out=Path(out)
    idx=read(work/'index.json');pages={p['id']:p for p in idx['pages']}
    check(not idx['errors'],'索引仍有解析错误')
    book=read(bank)
    check(book['title'].strip() and book['topics'],'题库为空')
    source={};seen=set();used=set();focus={}
    if planfile:
        pl=read(planfile);check(pl['corpus']==idx['corpus'],'复练材料版本不一致')
        focus={g['id']:g for g in pl['tasks']}
        check(set(focus)=={t['id'] for t in book['topics']},'专项练习需覆盖计划中所有错题知识点')
        book['topics'].sort(key=lambda t:-focus[t['id']]['priority'])
    def evidence(k,quote):
        check(k in pages and len(norm(quote))>=4 and norm(quote) in norm(pages[k]['text']),f'请核对原文 {k} {quote}')
        if k not in source:
            p=pages[k];source[k]=dict(name=p['name'],n=p['page'],img=base64.b64encode(picture(work,p)).decode())
    for t in book['topics']:
        key=t['id']
        check(re.fullmatch('[a-zA-Z0-9_-]{1,64}',key) and key not in seen and key not in ['__proto__','constructor','prototype'],'知识点编号不合法或重复')
        seen.add(key);evidence(t['page'],t['quote'])
        check(all(isinstance(t.get(k),str) and t[k].strip() for k in ['title','chapter','tip']),'知识点信息不全')
        ex={}
        for r in t['exercises']:
            evidence(r['page'],r['quote'])
            label=qnorm(re.sub(r'^(?:例题|练习|习题|第)?\s*\d+\s*[题.、．:：]','',r['quote']))
            check(bool(label),'请提供完整原题关键句')
            ex.setdefault(label,r)
        t['exercises']=list(ex.values())
        count=len(ex)
        t['stars']=min(5,count+1)
        t['weightReason']=f'原资料中有 {count} 道不同习题涉及这个知识点。' if count else '未关联到明确习题，按基础复习项列为一星。'
        check(len(t['items'])>=2,'每个知识点至少配两道题')
        if focus:
            g=focus[key]
            check(t['page']==g['page'] and isinstance(t.get('target'),str) and t['target'].strip(),'请保留来源并写明本轮训练目标')
            t['rank']=g['priority']
        for a in t['items']:
            sig=qnorm(a['q'])
            check(sig and sig not in used,'本轮题干重复')
            if focus:check(all(sig!=qnorm(q) for q in g['old']),'须更换上一轮题干')
            used.add(sig)
            check(len(a['choices'])==len(a['why'])==4 and len(set(norm(x) for x in a['choices']))==4 and type(a['answer'])==int and 0<=a['answer']<=3 and all(isinstance(x,str) and x.strip() for x in a['choices']+a['why']),'选项、答案或解析不完整')
            check(len(set(a['factors']))==len(a['factors']) and set(a['factors'])<={'多步推理','跨概念','情境迁移','相近辨析'},'难度因素不合法')
            a['level']=1+len(a['factors']);a['uid']=digest(sig.encode())[:20]
    book['corpus']=idx['corpus']
    book['bank']=digest(json.dumps([idx['corpus'],book['topics']],ensure_ascii=False,sort_keys=True).encode())
    book['round']=bool(focus)
    book['sources']=source
    book['past']=pl['events'] if focus else []
    fixed=base.parent.parent/'错题记录'
    dest=Path(folder).resolve() if folder else (fixed if fixed.is_dir() else Path.home()/'Documents'/'知练错题记录')
    dest.mkdir(parents=True,exist_ok=True);out.mkdir(parents=True,exist_ok=True)
    save(out/'设置.json',dict(corpus=idx['corpus'],bank=book['bank'],folder=os.path.relpath(dest,out.resolve()) if dest.drive==out.resolve().drive else str(dest)))
    raw=json.dumps(book,ensure_ascii=False).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    page=(base/'assets/practice.html').read_text(encoding='utf-8-sig').replace('__DATA__',raw)
    (out/'练习.html').write_text(page,encoding='utf-8')
    shutil.copyfile(base/'scripts/launch.py',out/'launch.py')
    (out/'启动练习.cmd').write_bytes(b'@echo off\r\ncd /d "%~dp0"\r\npython -X utf8 launch.py\r\nif errorlevel 1 pause\r\n')
    print('已生成',len(seen),'个知识点，',len(used),'道题。错题保存到',dest)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest='cmd',required=True)
    for name in ('index','search','plan','build'):
        sp=sub.add_parser(name);sp.add_argument('work',type=Path)
        if name=='index':
            sp.add_argument('sources',nargs='+');sp.add_argument('--ocr')
        if name=='search':sp.add_argument('query')
        if name=='plan':
            sp.add_argument('output');sp.add_argument('errors',nargs='+')
        if name=='build':
            sp.add_argument('bank');sp.add_argument('out');sp.add_argument('--folder');sp.add_argument('--plan')
    a=parser.parse_args()
    if a.cmd=='index':collect(a.sources,a.work,a.ocr)
    elif a.cmd=='build':compile_bank(a.work,a.bank,a.out,a.folder,a.plan)
    elif a.cmd=='plan':plan(read(a.work/'index.json'),a.errors,a.output)
    else:
        for p in rank(read(a.work/'index.json')['pages'],a.query):
            print(p['id'],p['name'],'第',p['page'],'页',p['text'][:420])
