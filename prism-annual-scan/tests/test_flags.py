import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from scan import events_of
from text_scan import extract, messages


def row(i=1, **kw):
    return dict(dict(id=str(i), user='u', ts=f'2026-03-{i:02} 10:00:00',
                     client='web_chat', role='user', text='帮我翻译'), **kw)


def metadata(rows):
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / 'events.json'
        source.write_text(json.dumps(rows), encoding='utf-8')
        return list(events_of(source, 'u', '2026-12-22', False))


class MessageFlags(unittest.TestCase):
    def test_lark_trigger_and_turns(self):
        rows = [row(i, client='lark_group', **marker) for i, marker in enumerate([
            {}, {'triggered': True}, {'triggered': 1, 'total_turns': 3},
            {'triggered': False}, {'triggered': 0, 'total_turns': 2},
            {'triggered': 1, 'total_turns': 0}, {'total_turns': -1},
        ], 1)]
        self.assertEqual([r['id'] for r in metadata(rows)], ['1', '2', '3'])
        for key, values in [('triggered', ['false', '1', 1.0, None, 2]),
                            ('total_turns', ['0', True, False, 1.0, 0.5, None])]:
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaisesRegex(ValueError, key):
                    metadata([row(client='lark_private', **{key: value})])

    def test_identical_filtering(self):
        for reader in (metadata, lambda rows: list(messages(rows, 'u'))):
            rows = [row(1, is_test=0), row(2, is_shared=False), row(3, is_auto=True),
                    row(4, is_retry=1), row(5), row(6, user='other', is_shared='0')]
            self.assertEqual([r['id'] for r in reader(rows)], ['1', '2', '5'])
            for value in ('false', '0', 1.0, None, -1):
                with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'is_test'):
                    reader([row(is_test=value)])

    def test_paste_flag(self):
        with self.assertRaisesRegex(ValueError, 'is_paste'):
            extract([row(is_paste='false')], 'u')
        data = extract([row(1, is_paste=0), row(2, is_paste=False), row(3, is_paste=1)], 'u')
        self.assertEqual(data['coverage'], 3)
        self.assertEqual(data['topics'], [['翻译', 2]])

    def test_negated_request_is_not_a_habit(self):
        for prefix in ('不希望', '不是让你', '并不是要', '并不想'):
            for request in ('翻译成英文', '再短一点'):
                with self.subTest(prefix=prefix, request=request):
                    values = extract([row(i, text=prefix+request) for i in (1, 2, 3)], 'u')
                    self.assertFalse({'topics', 'phrase', 'letter'} & values.keys())


if __name__ == '__main__':
    unittest.main()
