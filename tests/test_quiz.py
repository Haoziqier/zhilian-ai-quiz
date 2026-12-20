"""Run with python -m unittest discover -s tests -v. No network service required."""
import base64
import io
import json
import os
import threading
import unittest
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

from server import quiz, parse, llm


def zipped(files):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as z:
        for name, content in files.items():
            z.writestr(name, content)
    return data.getvalue()


def upload(name, data):
    return dict(name=name, data=base64.b64encode(data).decode())


class TestQuiz(unittest.TestCase):
    def setUp(self):
        self.pages = quiz.SAMPLE['pages']
        self.data = dict(mode='sample', pages=self.pages)
        self.raw = quiz.SAMPLE['questions'][0]
        self.refs = {p['id']: p for p in self.pages}

    def test_fixture(self):
        seen = set()
        for item in quiz.SAMPLE['questions']:
            obj = quiz.validate(item, self.refs, seen)
            self.assertIsNotNone(obj)
            self.assertEqual(obj['level'], item['level'])
            self.assertEqual(obj['stars'], item['stars'])
        self.assertEqual(len(seen), 12)
        self.assertEqual(self.raw['choices'][self.raw['answer']], '7ℏω/2')

    def test_invalid(self):
        for edit in [dict(answer=True),dict(answer=4),dict(quote='不在原文中的引句'),
                     dict(choices=['x']*4),dict(source='absent'),dict(why=[]),dict(factors=['未知'])]:
            self.assertIsNone(quiz.validate(dict(self.raw,**edit), self.refs, set()))
        seen = set()
        quiz.validate(self.raw, self.refs, seen)
        self.assertIsNone(quiz.validate(self.raw,self.refs,seen))

    def test_rules(self):
        data = dict(self.data,mode='rules')
        group = quiz.generate(data)['questions']
        self.assertEqual(len(group), 6)
        for q in group:
            filled = q['q'].removeprefix('按原文补全空缺。').replace('〔　　〕', q['choices'][q['answer']])
            self.assertEqual(filled,q['quote'])

    def test_review(self):
        for mode in ['rules','sample']:
            args=dict(self.data,mode=mode)
            qs=quiz.generate(args)['questions']
            wrong=dict(qs[0],misses=1,pending=True)
            prev=[q['q'] for q in qs]
            item=quiz.generate(dict(args,mistakes=[wrong],exclude=prev,count=1))['questions'][0]
            self.assertNotIn(item['q'],prev)
            self.assertEqual(item['source'],wrong['source'])

    def test_priority(self):
        wrong=[dict(source='p1',misses=1,pending=False),dict(source='p2',misses=2,pending=True)]
        qs=quiz.generate(dict(self.data,mistakes=wrong))['questions']
        self.assertEqual([q['source'] for q in qs],['p2','p1'])

    def test_pptx_zip_folder(self):
        slides={'ppt/presentation.xml':'<a xmlns:r="urn:s"><sldId r:id="b"/><sldId r:id="a"/></a>',
                'ppt/_rels/presentation.xml.rels':'<a><r Type="a/slide" Id="a" Target="slides/1.xml"/><r Type="a/slide" Id="b" Target="slides/2.xml"/></a>',
                'ppt/slides/1.xml':'<s><p><t>第二页</t></p></s>',
                'ppt/slides/2.xml':'<s><p><t>第一页</t></p></s>'}
        file=zipped(slides)
        result=parse.parse([upload('子目录/x.pptx',file),upload('课程.zip',zipped({'y.pptx':file}))])
        self.assertEqual([p['text'] for p in result['pages']],['第一页','第二页'])
        self.assertEqual(len(result['warnings']),1)

    def test_empty_archive(self):
        with self.assertRaises(ValueError):
            parse.parse([upload('空.zip',zipped({'readme.txt':'nothing'}))])

    def test_plain_remote_disabled(self):
        with patch.dict(os.environ,dict(ZHILIAN_BASE_URL='http://example.invalid',ZHILIAN_MODEL='test')):
            self.assertFalse(llm.status()['ready'])

    def test_local_adapter(self):
        fixture=self.raw
        class Stub(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass

            def do_POST(self):
                self.server.path=self.path
                self.server.payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                text=json.dumps(dict(questions=[fixture,fixture]))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(dict(choices=[dict(message=dict(content=text))])).encode())

        with HTTPServer(('127.0.0.1',0),Stub) as stub:
            url=f'http://127.0.0.1:{stub.server_port}/v1'
            thread=threading.Thread(target=stub.serve_forever,daemon=True)
            thread.start()
            try:
                with patch.dict(os.environ,dict(ZHILIAN_BASE_URL=url,ZHILIAN_MODEL='test',
                                               ZHILIAN_API_KEY='',NO_PROXY='127.0.0.1')):
                    qs=quiz.generate(dict(self.data,mode='model'))['questions']
                self.assertEqual(len(qs),1)
                self.assertEqual(stub.path,'/v1/chat/completions')
                self.assertNotIn(self.pages[0]['file'],stub.payload['messages'][1]['content'])
            finally:
                stub.shutdown()

