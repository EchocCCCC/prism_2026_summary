"""Run mapped user inputs from Chat and Pi through the shared coverage contract."""
from pathlib import Path
from types import SimpleNamespace
import json
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1]/'scripts'
sys.path.insert(0, str(TOOLS))
from prepare_texts import combine
from scan import make_data, verify_profile
from text_scan import make_extra, read_rows


class Sources(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.a = SimpleNamespace(end='2026-12-22', out=self.root/'combined.jsonl',
                                 chat=None, coworks=None, lark=None)
        self.events = [dict(user='u', id='1', client=client, ts=f'2026-10-0{i} 12:34:56')
                       for i, client in enumerate(('web_chat','web_coworks','lark_private',
                                                   'lark_group','desktop'), 1)]
        self.lark = dict(self.events[3], total_turns=4, type='message',
                         message=dict(role='user', content=[
                             dict(type='text', text='写一份周报'),
                             dict(type='image', data='private'),
                             dict(type='text', text='再短一点')]))

    def save(self, name, data):
        path = self.root/name
        path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        return path

    def test_mapped_sources_to_letter_and_legacy_scope(self):
        chat, works, private, group, desktop = self.events
        self.a.chat = self.save('chat', [dict(chat, role='user', text='再短一点')])
        self.a.coworks = self.save('coworks', [
            dict(works, message=dict(role='user', content='再短一点')),
            dict(works, message=dict(role='assistant', content='private'))])
        self.a.lark = self.save('lark', [self.lark, self.lark,
            dict(self.lark, message=dict(role='toolResult',content='private')),
            dict(private, role='user', text='写一份周报'),
            dict(group, role='user', text='/new', id='cmd'),
            dict(group, role='user', text='private', id='skip', total_turns=0),
            dict(desktop, role='user', text='private')])
        self.assertEqual(combine(self.a), {r['client']:1 for r in self.events[:-1]})
        rows = list(read_rows(self.a.out))
        self.assertNotIn('private', str([r['text'] for r in rows]))
        self.assertIn('写一份周报\n再短一点', [r['text'] for r in rows])
        self.assertTrue(all(set(row) == {'user','id','ts','client','role','text'} for row in rows))
        extra = make_extra(rows, 'u')
        meta = self.save('events', self.events)
        p = make_data(meta, 'u', self.save('extra', extra))
        verify_profile(p)
        self.assertEqual((p['total'],p['chat'],p['textTotal'],p['webText']['coverage']), (5,1,4,4))
        self.assertEqual(p['webText']['phrase'], ['再短一点',3])
        with self.assertRaises(ValueError):
            verify_profile(dict(p, textTotal=p['total']))
        legacy = dict(p, webText={'coverage':1})
        del legacy['textTotal']
        verify_profile(legacy)
        with self.assertRaises(ValueError):
            verify_profile(dict(legacy, webText={'coverage':2}))
        with self.assertRaises(ValueError):
            make_data(self.save('subset', self.events[:-2]), 'u', self.save('extra', extra))

    def test_group_members_filters_and_order(self):
        self.a.lark = self.save('people',[self.lark,dict(self.lark,user='v')])
        self.assertEqual(combine(self.a),{'lark_group':2})
        self.assertEqual([r['user'] for r in read_rows(self.a.out)],['u','v'])
        with self.assertRaises(ValueError):
            combine(self.a)
        self.a.out = self.root/'new'
        for invalid in ([dict(self.lark,user='v'),self.lark],
                        [dict(self.lark,user='')], [dict(self.lark,client='web_coworks')],
                        [self.lark,dict(self.lark,message=dict(role='user',content='其他'))],
                        [dict(self.lark,deleted=True)], [dict(self.lark,triggered=False)]):
            self.a.lark = self.save('people', invalid)
            with self.assertRaises(ValueError):
                combine(self.a)
            self.assertFalse(self.a.out.exists())

    def test_partial_coverage_excludes_regeneration_and_untyped_web(self):
        extra = make_extra([dict(self.events[2], role='user', text='早上好')], 'u')
        rows = self.events + [dict(self.events[1],id='r',is_regeneration=True),
                              dict(self.events[0],id='unknown',client='web')]
        p = make_data(self.save('meta',rows), 'u',self.save('extra',extra),
                      include_web_regenerations=True)
        self.assertEqual((p['total'],p['textTotal'],p['webText']['coverage']),(7,4,1))
        verify_profile(p)
