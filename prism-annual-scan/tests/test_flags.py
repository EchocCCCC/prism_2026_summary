import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from message_flags import TEXT_CLIENTS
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
        for client in ('lark', 'lark_group', 'lark_private'):
            texts = [dict(r, client=client) for r in rows]
            self.assertEqual([r['id'] for r in messages(texts, 'u')], ['1', '2', '3'])
        for key, values in [('triggered', ['false', '1', 1.0, None, 2]),
                            ('total_turns', ['0', True, False, 1.0, 0.5, None])]:
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaisesRegex(ValueError, key):
                    metadata([row(client='lark_private', **{key: value})])
                with self.subTest(key=key, value=value), self.assertRaisesRegex(ValueError, key):
                    list(messages([row(client='lark_group', **{key: value})], 'u'))

    def test_only_own_user_input_can_contribute(self):
        for client in TEXT_CLIENTS:
            source = row(client=client)
            excluded = [dict(source, role=r) for r in ('assistant','tool','system','developer','bot',None)]
            excluded += [dict(source, **{key: True}) for key in
                         ('is_tool', 'is_bot', 'is_system', 'is_shared', 'is_anonymous', 'is_retry',
                          'is_regeneration', 'is_auto', 'is_control', 'is_test')]
            excluded += [dict(source, user='other'), dict(source, text='/new')]
            excluded.append({k: v for k, v in source.items() if k != 'role'})
            with self.subTest(client=client):
                self.assertEqual(list(messages(excluded, 'u')), [])
                self.assertEqual(list(messages([source], 'u')), [source])
        self.assertFalse(list(messages([row(client='desktop'), row(client='web')], 'u')))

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
