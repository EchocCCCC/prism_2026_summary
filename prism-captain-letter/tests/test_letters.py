"""两项技能放在同一目录即可。通过实际命令验证出报和断点续写。"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1]
SCAN = SKILL.parent / 'prism-annual-scan' / 'scripts'
CLI = SKILL / 'scripts' / 'letters.py'


class Letters(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def read(self, name):
        return json.loads((self.root/name).read_text(encoding='utf-8'))

    def save(self, name, obj):
        (self.root/name).write_text(json.dumps(obj, ensure_ascii=False), encoding='utf-8')

    def cmd(self, *args, data=None, ok=True, state='local.db', script=CLI):
        opts = ['--state', state] if script == CLI else []
        r = subprocess.run([sys.executable, '-B', script, *opts, *args], cwd=self.root,
                           input=json.dumps(data), capture_output=True, encoding='utf-8')
        self.assertEqual(r.returncode == 0, ok, r.stderr or r.stdout)
        self.assertNotIn('Traceback', r.stderr)
        if ok and script == CLI:
            return json.loads(r.stdout)

    def single(self):
        self.cmd('--demo', '--output', 'one.json', script=SCAN/'scan.py')
        self.cmd('prepare', '--profile', 'one.json')
        return self.cmd('next')[0]

    def batch(self):
        rows, texts = [], []
        for i, user in enumerate(('secret-alice', 'secret-bob', 'secret-charlie')):
            for day in range(1, 5+i):
                item = dict(user=user, id=str(day), client='web_chat' if not i else 'desktop',
                            ts=f'2026-01-{day:02} 11:18:00')
                rows.append(item)
                if not i and day <= 3:
                    texts.append(dict(item, role='user', text='再短一点'))
        self.save('events.json', rows)
        self.save('web.json', texts)
        self.cmd('--company', '--events', 'events.json', '--web', 'web.json',
                 '--out', 'in', script=SCAN/'batch.py')
        return self.read('in/manifest.json')

    def test_full_no_previous_copy_or_identifiers(self):
        task = self.single()
        old = self.read('one.json')
        self.assertEqual(task['scope'], 'full')
        self.assertEqual(set(task), {'id', 'facts', 'scope'})
        payload = json.dumps(task, ensure_ascii=False)
        for hidden in (old['webText']['letter'].splitlines()[0], old['webText']['oneLine'],
                       'one.json', 'companyLanguage', 'rsiFeedbackCount', '你太蠢了'):
            self.assertNotIn(hidden, payload)
        body = '你说过好几次「再短一点」。\n这封信原来有三段。我把中间那段删了。'
        self.save('drafts.json', [dict(id=task['id'], use=['phrase1'], letter=body)])
        self.cmd('apply', '--drafts', 'drafts.json')
        self.cmd('finish', '--out', 'new')
        self.assertEqual(self.read('one.json'), old)
        old['webText']['letter'] = body
        self.assertEqual(self.read('new/profile.json'), old)
        self.cmd('finish', '--out', 'new', ok=False)

    def test_pi_without_chat_and_legacy_fallback(self):
        raw = [dict(user='p', client=client, id='same', ts=f'2026-11-0{i} 10:00:00')
               for i, client in enumerate(('lark_private','lark_group','web_coworks','desktop'), 1)]
        self.save('meta.json', raw)
        self.save('texts.json', [dict(r, role='user', text='再短一点') for r in raw])
        self.cmd('--events','meta.json','--company','--texts','texts.json',
                 '--out','batch',script=SCAN/'batch.py')
        m = self.read('batch/manifest.json')
        self.assertEqual((m['webChat'], m['textTotal'], m['webCoverage']), (0,3,3))
        self.cmd('prepare', '--manifest','batch')
        task = self.cmd('next')[0]
        self.assertEqual(task['scope'],'full')
        self.assertEqual(task['facts']['phrase1'],'再短一点')
        self.cmd('apply',data=[dict(id=task['id'], use=['phrase1'],
                                    letter='我读到你那句「再短一点」。\n好，纸的背面这回就用不上了。')])
        self.cmd('finish','--out','copy')
        p = self.read('copy/000001/profile.json')
        self.assertIn('纸的背面',p['webText']['letter'])
        self.assertEqual(p['webText']['coverage'],3)
        p.pop('textTotal')
        self.save('old.json', p)
        self.cmd('prepare','--profile','old.json',state='legacy.db',ok=False)
        p['webText'] = {}
        self.save('old.json', p)
        self.cmd('prepare','--profile','old.json',state='legacy.db')
        self.assertEqual(self.cmd('next',state='legacy.db')[0]['scope'],'none')

    def test_scoped_facts_and_topic_order(self):
        task = self.single()
        change = dict(id=task['id'], use=['change'])
        for body in ('上半年聊 Python，下半年改聊表格。\n我还记得。',
                     '我在桌边坐了半天。\n最后还是给你写封信吧。'):
            self.cmd('apply', data=[dict(change,letter=body)], ok=False)
        self.cmd('apply', data=[dict(change,letter='年初常聊表格，下半年又聊起了 Python。\n下回让它俩见个面？')])

    def test_skip_keeps_scanner_letter(self):
        task = self.single()
        self.cmd('prepare', '--profile', 'one.json', ok=False)
        self.cmd('apply', data=[dict(id=task['id'], skip=1)], ok=False)
        self.cmd('apply', data=[dict(id=task['id'], skip=True)])
        self.assertEqual(self.cmd('next'), [])
        self.assertEqual(self.cmd('finish', '--out', 'copy')['skipped'], 1)
        self.assertEqual(self.read('one.json'), self.read('copy/profile.json'))

    def test_invalid_drafts_do_not_advance(self):
        task = self.single()
        self.cmd('prepare', '--profile', 'one.json', state='another.db')
        self.cmd('apply', state='another.db', data=[dict(id=task['id'], skip=True)], ok=False)
        draft = dict(id=task['id'], use=['phrase1'], letter='你提过「再短一点」。\n这次我把开场白删了。')
        invalid = [dict(draft, use=['topic999']), dict(draft, name='someone'),
                   dict(draft, letter=draft['letter'].replace('短', '快'))]
        for suffix in ('感谢你的陪伴', 'http://example.com', '**注意**', '第 999 条', '你又加班了'):
            invalid.append(dict(draft, letter=draft['letter'] + suffix))
        for bad in ([], [draft, draft], *([x] for x in invalid)):
            with self.subTest(bad=bad):
                self.cmd('apply', data=bad, ok=False)
        self.assertEqual(self.cmd('next'), [task])

    def test_batch_resume_partial_no_text_and_skip(self):
        manifest = self.batch()
        self.cmd('prepare', '--manifest', 'in')
        tasks = self.cmd('next', '--limit', '3')
        self.assertNotIn('secret-', str(tasks))
        self.assertNotIn('profile.json', str(tasks))
        self.assertEqual([t['scope'] for t in tasks], ['partial', 'none', 'none'])
        self.assertNotIn('change', tasks[0]['facts'])
        d = dict(id=tasks[0]['id'], use=['phrase1'],
                 letter='翻开这几页，你说过「再短一点」。\n好，我刚刚又划掉了一行。')
        self.cmd('apply', data=[dict(d, letter=d['letter'].replace('翻开这几页', '这一年'))], ok=False)
        self.cmd('apply', data=[dict(d, id=tasks[1]['id'])], ok=False)
        self.cmd('apply', data=[d])
        self.assertEqual(self.cmd('apply', data=[d])['written'], 1)
        self.cmd('apply', data=[dict(id=d['id'], skip=True)], ok=False)
        self.cmd('finish', '--out', 'early', ok=False)
        self.assertFalse((self.root/'early').exists())
        self.assertEqual(self.cmd('next'), tasks[1:2])
        copies = [dict(id=t['id'], use=['total'], letter=f'我数了数，共有 {n} 条消息。\n信纸还剩一大半，先给你留着。')
                  for n, t in enumerate(tasks[1:], 5)]
        self.cmd('apply', data=copies, ok=False)
        self.assertEqual(self.cmd('status')['pending'], 2)
        self.cmd('apply', data=[copies[0], dict(id=tasks[2]['id'], skip=True)])
        self.cmd('finish', '--out', 'in/new', ok=False)
        self.assertEqual(self.cmd('finish', '--out', 'new'),
                         dict(total=3, written=2, skipped=1, pending=0))
        self.assertEqual(self.read('new/manifest.json'), manifest)
        for rel, draft in zip(manifest['profiles'].values(), (d, copies[0], None)):
            expected = self.read('in/'+rel)
            if draft:
                expected['webText']['letter'] = draft['letter']
            self.assertEqual(self.read('new/'+rel), expected)
        self.cmd('prepare', '--manifest', 'new/manifest.json', state='second.db')

    def test_batch_rejects_bad_paths_and_reused_endings(self):
        manifest = self.batch()
        self.cmd('prepare', '--manifest', 'in', state='in/state', ok=False)
        profiles = dict(manifest['profiles'], **{'secret-alice': '../profile.json'})
        self.save('in/manifest.json', dict(manifest, profiles=profiles))
        self.cmd('prepare', '--manifest', 'in', ok=False)
        self.save('in/manifest.json', dict(manifest, languageSource='memory'))
        self.cmd('prepare', '--manifest', 'in')
        tasks = self.cmd('next', '--limit', '3')
        starts = ('你写来了', '我收到', '这回有')
        drafts = [dict(id=t['id'], use=['total'],
                       letter=f'{s} {n} 条消息。\n信纸还剩一大半，先给你留着。')
                  for n, (s, t) in enumerate(zip(starts, tasks), 4)]
        self.cmd('apply', data=drafts[:2])
        self.cmd('apply', data=drafts[2:], ok=False)
        self.cmd('apply', data=[dict(id=tasks[2]['id'], skip=True)])
        self.cmd('finish', '--out', 'written')
        self.assertEqual(self.read('written/manifest.json'), self.read('in/manifest.json'))

    def test_manifest_integrity_and_recipient_binding(self):
        manifest = self.batch()
        path = 'in/manifest.json'
        self.save(path, dict(manifest, webCoverage=0))
        self.cmd('prepare', '--manifest', path, ok=False)
        self.save(path, manifest)
        self.cmd('prepare', '--manifest', path)
        tasks = self.cmd('next', '--limit', '3')
        self.cmd('apply', data=[dict(id=t['id'], skip=True) for t in tasks])
        renamed = {key+'-other': rel for key, rel in manifest['profiles'].items()}
        self.save(path, dict(manifest, profiles=renamed))
        self.cmd('finish', '--out', 'new', ok=False)
        self.save(path, manifest)
        rel = 'in/000003/profile.json'
        self.save(rel, dict(self.read(rel), rsiFeedbackCount=1))
        self.cmd('finish', '--out', 'new', ok=False)
        self.assertFalse((self.root/'new').exists())


if __name__ == '__main__':
    unittest.main()
