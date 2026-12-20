"""Shared operations for the portable desktop program and the Android app."""
import json
import os
import sys
import tempfile
import threading
from pathlib import Path

from . import quiz, llm, parse


class Library:
    """Reject stale windows rather than overwriting more recent answers."""

    def __init__(self, directory):
        self.path = Path(directory) / 'library.json'
        self.lock = threading.RLock()

    def read(self):
        with self.lock:
            try:
                doc = json.loads(self.path.read_bytes())
            except FileNotFoundError:
                return dict(revision=0, books=[])
            except (OSError, ValueError):
                raise ValueError('无法读取学习记录，请保留原文件并检查存储空间和权限。') from None
            if not (isinstance(doc, dict) and isinstance(doc.get('books'), list)
                    and type(doc.get('revision')) is int):
                raise ValueError('学习记录格式异常，已停止写入。')
            return doc

    def write(self, doc):
        with self.lock:
            current = self.read()
            if doc.get('revision') != current['revision']:
                raise ValueError('其他窗口已更新记录，请先导出本页错题，再刷新页面。')
            revision = current['revision'] + 1
            if not isinstance(doc.get('books'), list):
                raise ValueError('记录格式异常。')
            payload = json.dumps(dict(books=doc['books'], revision=revision),
                                 ensure_ascii=False, separators=(',', ':')).encode()
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as out:
                temp = Path(out.name)
                try:
                    out.write(payload)
                    out.flush()
                    os.fsync(out.fileno())
                    out.close()
                    os.replace(temp, self.path)
                finally:
                    out.close()
                    temp.unlink(missing_ok=True)
            return dict(revision=revision)


platform = ('android' if sys.platform == 'android' else
            'windows' if getattr(sys, 'frozen', False) else 'browser')
library = None
if platform == 'windows':
    library = Library(Path(sys.executable).parent / 'data')
elif platform == 'android':
    library = Library(os.environ['ZHILIAN_PRIVATE'])


def dispatch(action, data=None):
    data = data or {}
    if action == 'status':
        return dict(llm.status(), storage=platform)
    if action == 'sample':
        return {k: v for k, v in quiz.SAMPLE.items() if k != 'questions'}
    if action == 'parse':
        return parse.parse(data['files'])
    if action == 'library' and library:
        return library.read()
    if action == 'save' and library:
        try:
            return library.write(data)
        except OSError:
            raise ValueError('保存失败，请检查可用空间和目录写入权限，先导出错题。') from None
    if action in ('generate', 'configure'):
        # Settings supplied by one UI request never inherit a server-side key.
        config = data.get('connection')
        settings = {}
        if config is not None:
            settings = {k: str(config.get(k, '')).strip() for k in
                        ('BASE_URL', 'MODEL', 'API_KEY', 'PROVIDER')}
        token = llm.overrides.set(settings)
        try:
            if action == 'configure':
                status = llm.status()
                if config is not None and not status['ready']:
                    raise ValueError('请填写 HTTPS 接口前缀和模型名，本机回环地址也支持 HTTP。')
                return dict(status, storage=platform)
            return quiz.generate(data)
        finally:
            llm.overrides.reset(token)
    raise ValueError('未知操作。')


def android_request(raw):
    """Called only by the app's worker thread. No listening socket on Android."""
    try:
        action, body = json.loads(raw)
        if action == 'picked':
            folder = Path(os.environ['ZHILIAN_PICKED'])
            names = body['names']
            if not 0 < len(names) <= 80:
                raise ValueError('请选择 1 至 80 份资料。')
            result = parse.parse(dict(name=name, raw=(folder / str(i)).read_bytes())
                                 for i, name in enumerate(names))
            result['name'] = names[0] if len(names) == 1 else f'{names[0]} 等 {len(names)} 份资料'
        else:
            result = dispatch(action, body)
    except Exception as exc:
        msg = str(exc)
        result = dict(error=msg if isinstance(exc, ValueError) and msg and '\u4e00' <= msg[0] <= '\u9fff'
                      else '操作失败，请检查文件和存储空间。')
    return json.dumps(result, ensure_ascii=False).encode('utf-8')
