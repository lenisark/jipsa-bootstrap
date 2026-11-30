"""llm.ask — API 요청 모양(오늘 날짜 system·이미지 블록·모델 별칭)과 잘림 시 실패 처리. 실제 호출 없음."""
import importlib.util, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace as NS

SRC = Path(__file__).resolve().parents[1] / 'templates/scripts/slack-jipsa/llm.py'


class FakeMessages:
    def __init__(self, stop='end_turn'):
        self.stop, self.kw = stop, None

    def create(self, **kw):
        self.kw = kw
        return NS(stop_reason=self.stop, _request_id='req_x',
                  content=[NS(type='thinking'), NS(type='text', text=' 답 ')])


class LlmTest(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('llm_uut', SRC)
        self.m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.m)
        self.fake = FakeMessages()
        self.m._client = NS(messages=self.fake)

    def test_request_shape(self):
        with tempfile.TemporaryDirectory() as t:
            img = Path(t) / 'c.png'
            img.write_bytes(b'\x89PNG')
            out = self.m.ask('읽어라', 'sonnet', system='페르소나', images=[img], effort='low')
        kw = self.fake.kw
        self.assertEqual(out, '답')
        self.assertEqual(kw['model'], 'claude-sonnet-5-5')
        self.assertEqual(kw['output_config'], {'effort': 'low'})
        self.assertRegex(kw['system'], r'^오늘은 \d{4}-\d\d-\d\d\(.\) \d\d:\d\d KST 입니다\.\n\n페르소나$')
        blocks = kw['messages'][0]['content']
        self.assertEqual(blocks[0]['source']['media_type'], 'image/png')
        self.assertEqual(blocks[-1], {'type': 'text', 'text': '읽어라'})

    def test_truncated_reply_raises(self):
        self.fake.stop = 'max_tokens'
        with self.assertRaises(RuntimeError):
            self.m.ask('x')

    def test_no_key(self):
        self.m._client = None
        with self.assertRaises(RuntimeError):
            self.m.ask('x')


if __name__ == '__main__':
    unittest.main()
