"""No real course material, account or network required."""
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from server import local, quiz


class TestDevices(unittest.TestCase):
    def test_persistent_library_and_stale_tab(self):
        with tempfile.TemporaryDirectory(dir='.') as path:
            store = local.Library(path)
            empty = store.read()
            data = dict(empty, books=[dict(name='第一章', events=[{'pick': 2}])])
            self.assertEqual(store.write(data)['revision'], 1)
            with self.assertRaises(ValueError):
                store.write(empty)
            self.assertEqual(local.Library(path).read()['books'], data['books'])
            store.path.write_bytes(b'not json')
            with self.assertRaises(ValueError):
                store.write(data)
            self.assertEqual(store.path.read_bytes(), b'not json')

    def test_configuration_is_scoped_to_request(self):
        env = {'ZHILIAN_BASE_URL': '', 'ZHILIAN_MODEL': '', 'ZHILIAN_API_KEY': 'unused'}
        connection = dict(BASE_URL='https://example.invalid/v1', MODEL='example')
        with patch.dict(os.environ, env):
            status = local.dispatch('configure', dict(connection=connection))
            self.assertTrue(status['ready'])
            self.assertFalse(status['keySet'])
            self.assertNotIn('unused', str(status))
            self.assertFalse(local.dispatch('configure')['ready'])

    def test_bridge(self):
        result = json.loads(local.android_request(b'["sample",{}]'))
        self.assertEqual(len(result['pages']), 6)
        self.assertIn('error', json.loads(local.android_request(b'["unknown",{}]')))

    def test_distinct_selected_quotes_on_same_page(self):
        a = '重复提取和间隔复习可以帮助回忆。'
        b = '练习后检查答案能够及时发现错误。'
        page = dict(id='abc', text='第 1 讲 学习方法\n'+a+'\n'+b, chapter='学习方法', page=1)
        wrong = [dict(source='abc', misses=1, pending=True, topic=t, quote=quote)
                 for t, quote in [('提取', a), ('反馈', b)]]
        res = local.dispatch('generate', dict(mode='rules', pages=[page], count=2, mistakes=wrong))
        self.assertEqual([(q['topic'], q['quote']) for q in res['questions']], [('提取', a), ('反馈', b)])

    def test_model_targeting(self):
        a, b = quiz.SAMPLE['questions'][:2]
        target = dict(source=a['source'], topic=a['topic'], quote=a['quote'],
                      misses=2, pending=True, selected=a['choices'][0], reason=a['why'][0])
        with patch('server.llm.generate', return_value=[b,dict(a, topic='无关知识点'),a]) as stub:
            out = local.dispatch('generate', dict(pages=quiz.SAMPLE['pages'], mode='model',
                                                   count=2, mistakes=[target]))
        context, _, errors = stub.call_args.args
        self.assertEqual([p['id'] for p in context], [a['source']])
        self.assertEqual(errors[0]['selected'], target['selected'])
        self.assertEqual(len(out['questions']), 1)
        self.assertEqual(out['questions'][0]['topic'], target['topic'])
