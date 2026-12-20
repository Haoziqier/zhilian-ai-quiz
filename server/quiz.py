"""Select pages, build cloze questions, and validate every generated item."""
import json
import random
import re
from pathlib import Path
from . import llm
from .parse import digest

SAMPLE = json.loads((Path(__file__).resolve().parents[1] / 'eval/sample-questions.json').read_text('utf8'))
FACTORS = {'多步推理', '相近辨析', '跨概念', '情境迁移'}
MARK = re.compile(r'^\s*(?:(?:例题?|习题|练习|思考题|题目|作业|exercise|problem)\s*[\d.]*[：:、.)）]?\s*|[（(]?\d{1,3}[)）.、](?!\d))', re.I)


def norm(s):
    return re.sub(r'[\W_]+', '', s).casefold()


def exercises(page):
    unique = {}
    for line in page['text'].splitlines():
        stem = MARK.sub('', line).strip()
        if stem != line.strip() and len(norm(stem)) >= 4 and re.search(
                r'习题|练习|例题|思考题|求|判断|证明|计算|说明|[？?]|exercise|problem|show |find ', line, re.I):
            unique.setdefault(norm(stem), line[:150])
    return list(unique.values())


def page_rank(p):
    return 5 * min(4, len(exercises(p))) + min(3, len(p['text']) / 350)


def validate(raw, sources, seen):
    if not isinstance(raw, dict):
        return None
    q, opts, ans = raw.get('q'), raw.get('choices'), raw.get('answer')
    why, ref, quote = raw.get('why'), raw.get('source'), raw.get('quote')
    topic, factors = raw.get('topic'), raw.get('factors', [])
    if not (type(ans) is int and 0 <= ans < 4 and isinstance(why, list)
            and isinstance(opts, list) and len(opts) == len(why) == 4
            and all(isinstance(v, str) and 0 < len(v.strip()) <= 900
                    for v in [q, quote, topic, *opts, *why])
            and isinstance(ref, str) and ref in sources and len(quote.strip()) >= 6
            and quote in sources[ref]['text'] and norm(q) and norm(q) not in seen
            and len({re.sub(r'\s+', '', x).lower() for x in opts}) == 4
            and len(set(why)) == 4 and isinstance(factors, list)
            and all(isinstance(v, str) and v in FACTORS for v in factors)):
        return None
    seen.add(norm(q))
    basis = exercises(sources[ref])
    factors = sorted(set(factors))
    return dict(id=digest((ref + q).encode())[:20], q=q, topic=topic, choices=opts, answer=ans,
                why=why, source=ref, quote=quote, factors=factors, level=1+len(factors),
                stars=min(5, 1+len(basis)), evidence=basis[:4])


def rule_items(p, focus):
    lines = [x.strip() for x in re.split(r'(?<=[。！？；])|\n', p['text']) if len(x.strip()) >= 8]
    if not focus:
        sentences = [s for s in lines if len(s) >= 12 and s != p['chapter']
                     and not re.match(r'^(第.{1,6}[讲章]|chapter\s)', s, re.I)]
        lines = sentences or lines
    if focus:
        quote = focus.get('quote', '').strip()
        if len(quote) >= 8 and quote in p['text']:
            lines = [quote] + [s for s in lines if s != quote and (s in quote or quote in s)]
        else:
            lines = [s for s in lines if quote and quote in s]
        if not lines:
            return
    if not lines and len(p['text'].strip()) >= 8:
        lines = [p['text'].strip()]
    for shift in range(5):
        for line in lines[:25]:
            line = line[:160]
            spans = list(re.finditer(r'[一-鿿]{2,5}|[A-Za-z]{2,16}|\d+(?:\.\d+)?', line))
            if len(spans) < 2:
                continue
            pos = spans[(int(bool(focus)) + shift + len(spans)//2) % len(spans)]
            word = pos.group()
            rest = [x.group() for x in spans if x.group() != word]
            rest += [s for s in ('未给出', '以上均可', '与原文无关', '无对应文字') if s != word]
            options = [word, *list(dict.fromkeys(rest))[:3]]
            random.Random(line+str(shift)).shuffle(options)
            blank = line[:pos.start()] + '〔　　〕' + line[pos.end():]
            why = [f'原文空缺处是“{word}”，填回后与该页文字一致。' if x == word else
                   f'“{x}”无法还原原句。对照第 {p["page"]} 页，此处应为“{word}”。' for x in options]
            yield dict(q='按原文补全空缺。' + blank, source=p['id'], quote=line,
                       topic=(focus or {}).get('topic') or p['chapter'][:32],
                       choices=options, answer=options.index(word), why=why, factors=[])


def generate(data):
    pages, mode = data['pages'], data['mode']
    count = max(1, min(12, int(data.get('count', 6))))
    if not isinstance(pages, list) or not pages or len(pages) > 600:
        raise ValueError('请先解析课程资料。')
    by_id = {p['id']: p for p in pages}
    if len(by_id) != len(pages) or any(not isinstance(p['text'], str) or len(p['text']) > 12000 for p in pages):
        raise ValueError('页面格式异常，请重新导入。')
    focus = sorted(data.get('mistakes') or [],
                   key=lambda m: -(2*int(m['misses']) + int(m['pending'])))[:12]
    primary = list(dict.fromkeys(m['source'] for m in focus))
    if not all(k in by_id for k in primary):
        raise ValueError('错题与资料不匹配，请重新读取原题库。')
    chosen = [by_id[k] for k in primary] if focus else sorted(pages, key=page_rank, reverse=True)
    seen = {norm(q) for q in data.get('exclude', [])}
    result = []
    if mode == 'sample':
        for item in SAMPLE['questions']:
            if item['source'] not in by_id or (focus and item['source'] not in primary):
                continue
            if item['review'] != bool(focus):
                continue
            obj = validate(item, by_id, seen)
            if obj:
                result.append(obj)
        if focus:
            result.sort(key=lambda a: primary.index(a['source']))
    elif mode == 'rules':
        generators = ([rule_items(by_id[m['source']], m) for m in focus] if focus
                      else [rule_items(p, None) for p in chosen])
        # A weak source cannot be replaced by a second item on a different topic.
        for _ in range(1 if focus else count):
            for it in generators:
                if len(result) >= count:
                    break
                for raw in it:
                    obj = validate(raw, by_id, seen)
                    if obj:
                        result.append(obj)
                        break
    elif mode == 'model':
        context = []
        targets = [(by_id[m['source']], m) for m in focus] if focus else [(p, {}) for p in chosen[:12]]
        for p, match in targets:
            offset = max(0, p['text'].find(match.get('quote','')) - 300)
            context.append(dict(id=p['id'], text=p['text'][offset:offset+1600]))
        errors = [{k:str(m.get(k,''))[:300] for k in ('source','topic','q','quote','selected','reason')} for m in focus]
        items = llm.generate(context, count, errors)
        if not isinstance(items, list):
            raise ValueError('模型题库格式异常，请重试。')
        remaining = set(range(len(context)))
        for raw in items[:36]:
            obj = validate(raw, by_id, seen)
            if obj:
                for i, p in enumerate(context):
                    if obj['source'] != p['id'] or obj['quote'] not in p['text']:
                        continue
                    if focus and (i not in remaining or obj['topic'] != focus[i]['topic'][:300]):
                        continue
                    remaining.discard(i)
                    result.append(obj)
                    break
    else:
        raise ValueError('请选择出题方式。')
    if not result:
        raise ValueError('没有通过检查的新题。请核对原文长度、答案、重复题与页码，或切换出题模式。')
    return dict(questions=result[:count], warning=f'本轮生成 {len(result)} 题。其余题目重复或缺少有效原文，可换用其他出题方式。'
                if len(result) < count else '')

