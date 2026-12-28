"""重建验证只提供已判定的证据，不依赖模型或外部服务。"""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(TOOLS))

import batch
import memory
from memory_store import DB
from memory_render import Company, personal_extra
from scan import DEFAULT_END, safe_text, verify_profile
from scan_io import read_json, write_json


class Evidence:
    def __init__(self, labels):
        self.labels = labels
        self.done = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    def for_user(self, user, rows):
        for row in rows:
            yield (row['ts'][:10], *self.labels[row['id']])

    def finish(self):
        self.done = True


def row(mid, text, day=1, month=1, user='u1'):
    return dict(user=user, id=str(mid), ts=f'2026-{month:02}-{day:02} 10:12:30',
                text=text, role='user', client='web_chat')


class MemoryRender(unittest.TestCase):
    def test_current_evidence_supersedes_all_old_language(self):
        texts = [row(i, '帮我整理表格，再短一点', i+1) for i in range(3)]
        discarded = {r['id']:(None, [], None, []) for r in texts}
        skipped = personal_extra(Evidence(discarded), texts, 'u1', DEFAULT_END)
        for field in ('phrase','phrases','topics','topicChange','letter','oneLine'):
            self.assertNotIn(field, skipped['webText'])
        texts += [row(3, 'HIL 自动化', 1, 8), row(4, 'HIL 测试', 2, 8)]
        labels = {r['id']:('CAN 通信', ['再短一点','再短一点'], 'CAN', ['再短一点'])
                  for r in texts[:3]}
        labels.update({r['id']:('HIL 测试', [], 'HIL 测试', []) for r in texts[3:]})
        # Duplicate input, other people's messages and excluded rows have no effect.
        extra = personal_extra(Evidence(labels),
                               texts + [texts[0],row('x', '重复', user='u2'),dict(texts[0],is_auto=True)],
                               'u1', DEFAULT_END)
        self.assertEqual(len(extra['webProof']), 5)
        data = extra['webText']
        self.assertEqual(safe_text(data, 5), data)
        self.assertEqual(data['topics'], [['CAN 通信',3],['HIL 测试',2]])
        self.assertEqual(data['phrases'], [['再短一点',3]])
        self.assertEqual(data['phrase'], data['phrases'][0])
        self.assertNotIn('整理表格', data['letter']+data['oneLine'])
        self.assertIn('CAN 通信', data['topicChange'])
        self.assertIn('HIL 测试', data['letter'])
        for char, _ in data.get('annualChars', []):
            self.assertNotIn(char, '再短一点')

    def test_personal_limits_cross_day_and_full_company_votes(self):
        shared = Company()
        for user in ('a', 'b'):
            labels, texts = {}, []
            # Every topic tied. The last one cannot appear in the personal top ten.
            for i in range(11):
                for d in range(2):
                    mid = str(len(texts))
                    name = f'测试用例{i:02}'
                    texts.append(row(mid, name, 1+d, user=user))
                    labels[mid] = (name, [], '共享测试' if i==10 else None, [])
            for i, phrase in enumerate(['我先想想','先到这里','换个思路','重新来过','你再试试']):
                for j in range(3):
                    mid = str(len(texts))
                    texts.append(row(mid, phrase, 1+j if i<4 else 1, user=user))
                    labels[mid] = (None, [phrase], None, ['换个思路','换个思路'])
            texts.append(row('single', 'AUTOSAR，另换一个', user=user))
            labels['single'] = ('AUTOSAR', ['另换一个'], 'AUTOSAR', ['另换一个'])
            texts.append(row('day', 'AUTOSAR', user=user))
            labels['day'] = ('AUTOSAR', [], 'AUTOSAR', [])
            data = personal_extra(Evidence(labels), texts, user, DEFAULT_END, company=shared)['webText']
            self.assertEqual(data['topics'], [[f'测试用例{i:02}', 2] for i in range(10)])
            self.assertEqual(len(data['phrases']), 4)
            self.assertNotIn('你再试试', str(data['phrases']))
        self.assertIsNone(shared.finish(3))
        self.assertEqual(shared.finish(2), dict(people=2, threshold=2,
                         topics=[['AUTOSAR',2],['共享测试',2]],
                         phrases=[['另换一个',2],['换个思路',2]]))
        with self.assertRaises(ValueError):
            shared.add('a', set(), set())

    def test_company_distinct_limit_and_no_hidden_users(self):
        shared = Company()
        names = [f'新话题{i:02}' for i in range(13)]
        phrases = [f'短句{i:02}' for i in range(13)]
        for user in ('a','b'):
            shared.add(user, names+names, phrases+['English','发给经理'])
        shared.add('c', [], [])
        personal_extra(Evidence({}), [], 'empty', DEFAULT_END, company=shared)
        group = shared.finish(2)
        self.assertEqual(group['people'], 3)
        self.assertEqual(group['topics'], [[label,2] for label in names[:10]])
        self.assertEqual(group['phrases'], [[label,2] for label in phrases[:10]])

    def test_empty_topics_removed_before_ranking_votes_and_story(self):
        labels,rows={},[]
        names=['话题'+str(i) for i in range(10)]
        for name in ['排查']+names:
            for i in range(5 if name=='排查' else 2):
                mid=str(len(rows))
                rows.append(row(mid,'输入',day=i+1,month=1 if name=='排查' else 8))
                labels[mid]=(name,[],'不应计票' if name=='排查' else name,[])
        board=Company()
        p=personal_extra(Evidence(labels),rows,'u1',DEFAULT_END,company=board)['webText']
        self.assertEqual(dict(p['topics']),{s:2 for s in names})
        self.assertNotIn('topicChange',p)
        self.assertNotIn('排查',p['letter'])
        self.assertEqual(dict(board.finish(1)['topics']),{s:1 for s in names})
        self.assertIsNone(batch.company_language({'u':{'webText':{'coverage':7,'topics':[['排查',7]]}}},1,[]))

    def test_incomplete_reader_fails_before_any_report(self):
        reader = Evidence({})
        reader.for_user = lambda user, rows: iter(())
        with self.assertRaises(ValueError):
            personal_extra(reader, [row('i','翻译')], 'u1', DEFAULT_END)

    def test_batch_replays_everyone_and_checks_completion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            events, web, memory, out = [root/name for name in ('events.json','web.json','state','result')]
            memory.mkdir()
            texts = [row(1,'帮我看一下',user=u) for u in ('a','b')]
            write_json(events, texts+[row(2,'无正文',user='c')])
            write_json(web, texts)
            attrs = Evidence({'1':('CAN 信号',['帮我看一下'],'CAN 通信',['帮我看一下'])})
            args = ['batch.py','--company','--events',str(events),'--web',str(web),'--threshold','2',
                    '--memory',str(memory),'--out',str(out)]
            with patch.object(sys, 'argv', args[:-1]+[str(memory/'report')]), redirect_stderr(StringIO()):
                with self.assertRaises(SystemExit):
                    batch.main()
            self.assertFalse((memory/'report').exists())
            with patch('memory_store.Reader',return_value=attrs), patch.object(sys, 'argv', args), redirect_stdout(StringIO()):
                batch.main()
            self.assertTrue(attrs.done)
            manifest = read_json(out/'manifest.json')
            self.assertEqual(manifest['languageSource'], 'memory')
            copy = root/'another'
            args = ['batch.py','--company','--from-manifest',str(out),'--out',str(copy)]
            with patch.object(sys, 'argv', args), redirect_stdout(StringIO()):
                batch.main()
            self.assertEqual(manifest, read_json(copy/'manifest.json'))
            for user, path in manifest['profiles'].items():
                profile = read_json(out/path)
                verify_profile(profile)
                self.assertEqual(profile, read_json(copy/path))
                self.assertEqual(profile['companyLanguage'],
                                 dict(people=2, threshold=2, topics=[['CAN 通信',2]], phrases=[['帮我看一下',2]]))
                self.assertNotIn('topics',profile['webText'])
                self.assertNotIn('phrases',profile['webText'])
                if user == 'c':
                    self.assertEqual(profile['webText'], {})

            review = root/'incompatible.json'
            args[-1] = str(root/'mixed')
            with patch.object(sys,'argv',args+['--phrase-review-out',str(review)]), redirect_stderr(StringIO()):
                with self.assertRaises(SystemExit):
                    batch.main()
            self.assertFalse(review.exists())

    def test_reject_mixed_modes(self):
        base = ['batch.py','--company','--out','result','--memory','state']
        for args in (['--events','e'],['--from-manifest','m'],
                     ['--events','e','--web','w','--phrase-review','r'],
                     ['--events','e','--web','w','--phrase-review-out','r']):
            err = StringIO()
            with self.subTest(args=args), patch.object(sys,'argv',base+args), redirect_stderr(err):
                with self.assertRaises(SystemExit):
                    batch.main()
                self.assertIn('--memory',err.getvalue().split('error:')[-1])

    def test_mixed_batch_from_live_memory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, state, out = root/'messages.json', root/'state', root/'out'
            clients = ('web_chat','web_coworks','lark_private','lark_group','desktop')
            words = '帮我写周报，再短一点'
            rows = [dict(row(1,words,i,user='a'),client=c) for i,c in enumerate(clients,1)]
            rows += [dict(rows[2],role='tool'), dict(rows[3],role='assistant'),
                     dict(row(1,words,user='b'),client='lark_group',total_turns=1),
                     dict(row(1,words,user='c'),client='lark_group',triggered=False),
                     dict(row(1,words,user='c'),client='desktop')]
            write_json(source, rows)
            for command in (['sync','--texts',str(source)], ['local','--scope','all']):
                memory.execute(memory.parser().parse_args(['--state',str(state),*command]))
            args = ['batch.py','--company','--events',str(source),'--texts',str(source),
                    '--memory',str(state),'--threshold','2','--out',str(out)]
            with patch.object(sys,'argv',args), redirect_stdout(StringIO()):
                batch.main()
            m = read_json(out/'manifest.json')
            self.assertEqual((m['webChat'],m['webCoverage'],m['textTotal']), (1,5,5))
            for who, expected in [('a',4),('b',1),('c',0)]:
                p = read_json(out/m['profiles'][who])
                verify_profile(p)
                self.assertEqual(p['textTotal'],expected)
                self.assertEqual(p['webText'].get('coverage',0),expected)
                self.assertEqual(p['companyLanguage'],dict(people=2,threshold=2,
                                 topics=[['周报',2]],phrases=[['再短一点',2]]))
                if who == 'a':
                    self.assertEqual(p['webText']['phrase'],['再短一点',4])
                else:
                    self.assertNotIn('phrase', p['webText'])

    def test_incremental_withdrawal_rebuilds_both_rankings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state, source, delta = root/'state', root/'source.jsonl', root/'delta.jsonl'

            def save(path, rows):
                path.write_text(''.join(json.dumps(r, ensure_ascii=False)+'\n' for r in rows), encoding='utf8')

            def update(*args):
                return memory.execute(memory.parser().parse_args(['--state',str(state),*args]))

            def publish(name):
                args = ['batch.py','--company','--memory',str(state),'--events',str(source),
                        '--web',str(source),'--threshold','2','--out',str(root/name)]
                with patch.object(sys, 'argv', args), redirect_stdout(StringIO()):
                    batch.main()
                return read_json(root/name/'000001/profile.json')

            texts = [row(i, '再短一点' if i<3 else '帮我写周报', day=i+1, user=user)
                     for user in ('a','b') for i in range(5)]
            save(source, texts)
            update('sync','--texts',str(source))
            with self.assertRaises(SystemExit), redirect_stderr(StringIO()):
                publish('unfinished')
            update('local','--scope','all')
            first = publish('first')
            self.assertEqual(first['webText']['phrases'], [['再短一点',3]])
            self.assertEqual(first['companyLanguage']['phrases'], [['再短一点',2]])
            self.assertEqual(first['companyLanguage']['topics'][0][1], 2)

            save(delta, [dict(user='a', client='web_chat', id=str(i), deleted=True) for i in range(3)])
            update('sync','--web',str(delta),'--delta')
            with self.assertRaises(SystemExit), redirect_stderr(StringIO()):
                publish('stale')
            self.assertFalse((root/'stale').exists())
            save(source, texts[3:])
            second = publish('second')
            self.assertNotIn('phrases', second['webText'])
            self.assertNotIn('再短一点', second['webText']['letter'])
            self.assertEqual(second['companyLanguage']['phrases'], [])
            self.assertEqual(first['companyLanguage']['topics'], second['companyLanguage']['topics'])

            (state/DB).write_bytes(b'not a database')
            err = StringIO()
            with self.assertRaises(SystemExit), redirect_stderr(err):
                publish('corrupt')
            self.assertIn('无法读取记忆库', err.getvalue())
            self.assertFalse((root/'corrupt').exists())
