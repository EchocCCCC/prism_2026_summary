"""以逐人扫描为基准，检查批量命令的分组、公司统计和输出边界。"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(TOOLS))
from batch import company_language
from scan import DEFAULT_END, make_data
from text_scan import make_extra


def event(user, mid, ts, client='web_chat', **fields):
    return dict(user=user, id=str(mid), ts=ts, client=client, **fields)


class Batch(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.work = Path(directory.name)
        self.out = self.work/'reports'
        self.events = self.work/'events.jsonl'
        self.web = self.work/'web.jsonl'
        self.users = ['u01', 'u02', 'u03', 'u04', 'u05']
        self.rows = [event('u00', 'past', '2025-01-01 10:00:00')]
        self.texts = []
        # 每人倒序，末条在同一分钟。前两人第 10 条恰好达到里程碑。
        for user, count in zip(self.users, [10, 10, 4, 2, 1]):
            group = [event(user, i, f'2026-01-{19-i:02} 10:00:05') for i in range(count)]
            if user == 'u02':
                group[1]['client'] = 'desktop'
                group[2]['client'] = 'lark_private'
            self.rows.extend(group)
            if user == 'u01':
                self.rows.extend([group[0], event(user, 'past', '2025-01-02 11:00:00'),
                                  event(None, 'anon', '2026-01-10 08:00:00', 'desktop')])
                self.texts.extend(dict(r, role='user', text='再短一点') for r in group[:3])
                self.texts.append(self.texts[0])
            if user == 'u03':
                future = event(user, 'later', '2026-02-01 08:00:00')
                self.rows.append(future)
                self.texts.extend(dict(r, role='user', text='帮我整理表格') for r in group+[future])
        self.save(self.events, self.rows)
        self.save(self.web, self.texts)

    @staticmethod
    def save(path, rows):
        path.write_text(''.join(json.dumps(r)+'\n' for r in rows), encoding='utf-8')

    def invoke(self, *args):
        return subprocess.run([sys.executable, '-B', TOOLS/'batch.py', '--events', self.events,
                               '--company', '--out', self.out, *args], cwd=self.work,
                              capture_output=True, text=True)

    def rebuild(self, source, target, *args):
        return subprocess.run([sys.executable, '-B', TOOLS/'batch.py', '--from-manifest', source,
                               '--company', '--out', target, *args], cwd=self.work,
                              capture_output=True, text=True)

    def language_sample(self, *args):
        rows, texts = [], []
        for i,user in enumerate(self.users):
            words = ['再短一点']*3 + ['帮我整理 Excel 表格']*2
            if i<2:
                words += ['翻译']*2
            for day,word in enumerate(words,1):
                row = event(user,day,f'2026-01-{day:02} 10:00:05')
                rows.append(row)
                if i<3 or (i==3 and day==1):
                    texts.append(dict(row,role='user',text=word))
        self.save(self.events,rows)
        self.save(self.web,texts)
        result = self.invoke('--web',self.web,'--threshold','3','--end','2026-01-12',
                             '--full-history','--include-web-regenerations',*args)
        self.assertEqual(result.returncode,0,result.stderr)
        return json.loads((self.out/'manifest.json').read_text(encoding='utf-8'))

    def test_company_language_counts_people_and_filters_each_topic(self):
        review = self.work/'review.json'
        source = self.language_sample('--phrase-review-out',review)
        self.assertTrue(review.is_file())
        expected = dict(people=4,threshold=3,topics=[['整理表格',3]],phrases=[['再短一点',4]])
        for relative in source['profiles'].values():
            p = json.loads((self.out/relative).read_text(encoding='utf-8'))
            self.assertEqual(p['companyLanguage'],expected)
            self.assertEqual(list(p)[-1],'companyLanguage')
        self.assertEqual(p['webText'],{})

    def test_topic_ties_duplicates_and_empty_groups(self):
        names = ['写周报','整理表格','翻译','写邮件','整理会议纪要','数据分析',
                 '写脚本','润色文案','编写公式','做演示文稿','排查代码问题']
        profiles = {i:dict(webText=dict(coverage=30,topics=[[s,2] for s in names if s!=names[i]]))
                    for i in range(len(names))}
        words = company_language(profiles,10,[])
        self.assertEqual(words['topics'],[[s,10] for s in sorted(names)[:10]])
        self.assertFalse(words['phrases'])
        self.assertIsNone(company_language(profiles,11,[]))
        profiles = {1:dict(webText=dict(coverage=9,topics=[['翻译',2],[' 翻译 ',2],['项目经理',3]])),
                    2:dict(webText=dict(coverage=1,terms=[['Excel',1]]))}
        self.assertIsNone(company_language(profiles,2,[]))
        self.assertEqual(company_language(profiles,1,[])['topics'],[['翻译',1]])

    def test_rebuild_without_raw_text_uses_only_saved_expressions(self):
        manifest = self.language_sample()
        self.events.unlink()
        self.web.unlink()
        original = {}
        for user,relative in manifest['profiles'].items():
            path = self.out/relative
            p = json.loads(path.read_text(encoding='utf-8'))
            del p['companyLanguage']
            if user=='u01':
                del p['webText']['phrases']  # 旧版单值
            if user=='u02':
                del p['webText']['phrase']   # 仅有列表
            path.write_text(json.dumps(p),encoding='utf-8')
            original[relative] = p
        target = self.work/'rebuild'
        candidates = self.work/'candidates.json'
        result = self.rebuild(self.out,target,'--phrase-review-out',candidates)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads((target/'manifest.json').read_text(encoding='utf-8')),manifest)
        for relative,p in original.items():
            self.assertEqual(json.loads((self.out/relative).read_text(encoding='utf-8')),p)
            after = json.loads((target/relative).read_text(encoding='utf-8'))
            self.assertEqual(after.pop('companyLanguage'),dict(
                people=4,threshold=3,topics=[['整理表格',3]],phrases=[['再短一点',3]]))
            self.assertEqual(after,p)
        review = json.loads(candidates.read_text(encoding='utf-8'))
        decision = self.work/'decision.json'
        decision.write_text(json.dumps(dict(batch=review['batch'],groups=[
            dict(label=None,members=[item['id'] for item in review['items']])])),encoding='utf-8')
        final = self.work/'final'
        result = self.rebuild(target/'manifest.json',final,'--phrase-review',decision)
        self.assertEqual(result.returncode,0,result.stderr)
        p = json.loads((final/manifest['profiles']['u01']).read_text(encoding='utf-8'))
        self.assertEqual(p['companyLanguage']['phrases'],[])
        self.assertEqual(p['companyLanguage']['topics'],[['整理表格',3]])

    def test_rebuild_rejects_conflicting_settings_and_mixed_or_repeated_files(self):
        manifest = self.language_sample()
        source = self.out/'manifest.json'
        target = self.work/'new'
        for args in (['--end',manifest['end']],['--web',self.web],['--threshold','1'],
                     ['--phrase-review-out',self.out/'review.json'],
                     ['--phrase-review-out',target/'review.json'],
                     ['--phrase-review-out',self.events]):
            with self.subTest(args=args):
                self.assertNotEqual(self.rebuild(source,target,*args).returncode,0)
                self.assertFalse(target.exists())
        self.assertNotEqual(self.rebuild(source,self.out/'nested').returncode,0)
        self.assertNotEqual(self.rebuild(source,self.out).returncode,0)
        paths = manifest['profiles']
        for changed in (dict(end='2026-01-15'),dict(webCoverage=0),dict(fullHistory=False),
                        dict(profiles=dict(paths,u02=paths['u01'])),
                        dict(profiles=dict(paths,u01='../outside.json'))):
            with self.subTest(fields=changed):
                source.write_text(json.dumps(dict(manifest,**changed)),encoding='utf-8')
                self.assertNotEqual(self.rebuild(source,target).returncode,0)
                self.assertFalse(target.exists())
        source.write_text(json.dumps(manifest),encoding='utf-8')
        reused = self.out/paths['u02']
        reused.unlink()
        reused.symlink_to(self.out/paths['u01'])
        self.assertNotEqual(self.rebuild(source,target).returncode,0)
        reused.unlink()
        os.link(self.out/paths['u01'],reused)
        self.assertNotEqual(self.rebuild(source,target).returncode,0)
        self.assertFalse(target.exists())

    def compare(self, web=False, history=False, threshold=5, end=DEFAULT_END, calendar=None):
        args = ['--web', self.web] if web else []
        if history:
            args.append('--full-history')
        if threshold != 5:
            args.extend(['--threshold', str(threshold)])
        if end != DEFAULT_END:
            args.extend(['--end', end])
        if calendar:
            args.extend(['--calendar', calendar])
        result = self.invoke(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        paths = json.loads((self.out/'manifest.json').read_text(encoding='utf-8'))['profiles']
        self.assertEqual(set(paths), set(self.users))
        self.assertEqual(len(set(paths.values())), len(self.users))
        profiles = {}
        for user, relative in paths.items():
            with self.subTest(user=user):
                self.assertFalse(Path(relative).is_absolute())
                self.assertNotIn('..', Path(relative).parts)
                self.assertNotIn(user, relative)
                self.assertEqual(Path(relative).name, 'profile.json')
                actual = json.loads((self.out/relative).read_text(encoding='utf-8'))
                extra = None
                if web and any(r['user'] == user for r in self.texts):
                    extra = self.work/'extra.json'
                    extra.write_text(json.dumps(make_extra(self.texts, user, end)), encoding='utf-8')
                expected = make_data(self.events, user, extra=extra, company=True,
                                     full_history=history, threshold=threshold, end=end,
                                     calendar=calendar)
                self.assertEqual(actual, expected)
                profiles[user] = actual
        return profiles

    def test_partial_web_history_ties_and_custom_period(self):
        calendar = self.work/'calendar.json'
        calendar.write_text(json.dumps(dict(year=2026, holidays={'2026-01-19': '假期'},
                                            makeup=['2026-01-18'])), encoding='utf-8')
        profiles = self.compare(web=True, history=True, end='2026-01-19', calendar=calendar)
        p = profiles['u01']
        self.assertEqual((p['companySize'], p['grandTotal'], p['others']), (5, 6, 4))
        self.assertEqual((p['records'][0]['tiedFirst'], p['records'][0]['percent']), (2, 60.0))
        self.assertEqual((p['chat'], p['webText']['coverage']), (10, 3))
        self.assertEqual(p['webText']['phrase'], ['再短一点', 3])
        self.assertEqual(profiles['u02']['webText'], {})
        self.assertEqual(profiles['u03']['webText']['coverage'], 4)

    def test_ten_topics_survive_partial_text_coverage(self):
        topics = ['写周报','整理表格','翻译','写邮件','整理会议纪要','数据分析',
                  '写脚本','润色文案','编写公式','做演示文稿']
        for i, label in enumerate(topics*2):
            r = event('u05',f'topic-{i}',f'2026-02-{i+1:02} 10:00:00')
            self.rows.append(r)
            self.texts.append(dict(r, role='user', text=label))
        self.save(self.events,self.rows)
        self.save(self.web,self.texts)
        profile = self.compare(web=True)['u05']
        self.assertEqual((profile['chat'],profile['webText']['coverage']),(21,20))
        self.assertEqual(profile['webText']['topics'],[[name,2] for name in sorted(topics)])
        self.assertEqual(len(profile['webText']['terms']),3)

    def test_expressions_remain_personal_with_partial_text(self):
        # One shared set of metadata, but only this person's nine messages
        # contain all three phrases and the repeated characters.
        texts = ['再短一点','直接给结论','举个例子']*3
        for i, phrase in enumerate(texts):
            r = event('u05',f'words-{i}',f'2026-02-{i+1:02} 10:00:00')
            self.rows.append(r)
            self.texts.append(dict(r,role='user',text=phrase+'。改、写、查'))
        self.save(self.events,self.rows)
        self.save(self.web,self.texts)
        profiles = self.compare(web=True)
        p = profiles['u05']['webText']
        self.assertEqual((profiles['u05']['chat'],p['coverage']),(10,9))
        self.assertEqual(dict(p['phrases']),{s:3 for s in set(texts)})
        self.assertEqual(dict(p['annualChars']),{s:9 for s in '改写查'})
        self.assertEqual(p['phrase'],p['phrases'][0])
        self.assertEqual(p['annualChar'],p['annualChars'][0])
        self.assertIn(p['phrase'][0],p['letter'])
        self.assertEqual(profiles['u01']['webText']['phrases'],[['再短一点',3]])
        self.assertEqual(profiles['u02']['webText'],{})

    def test_web_regenerations_and_manifest(self):
        self.rows.append(event('u05','regen','2026-01-19 10:00:30',is_regeneration=True))
        self.save(self.events,self.rows)
        result=self.invoke('--include-web-regenerations')
        self.assertEqual(result.returncode,0,result.stderr)
        manifest=json.loads((self.out/'manifest.json').read_text(encoding='utf-8'))
        self.assertTrue(manifest['includeWebRegenerations'])
        p=json.loads((self.out/manifest['profiles']['u05']).read_text(encoding='utf-8'))
        self.assertEqual((p['total'],p['chat']), (2,1))
        self.assertEqual(p,make_data(self.events,'u05',company=True,include_web_regenerations=True))

    def test_exact_window_across_midnight_deduplicates_people_and_ports(self):
        # 第 10 条发生在 00:01:39，同端重复、跨端重合、多人同秒都按人归并。
        group = [event('u01', i, '2026-01-05 10:00:00') for i in range(9)]
        old = event('u01', 'past', '2025-01-02 09:30:01', 'web_coworks')
        left = event('u02', 1, '2026-01-05 23:51:39')
        rows = [event('u01', 9, '2026-01-06 00:01:39'), *group, old, old,
                left, left, event('u02', 2, '2026-01-06 00:01:39', 'lark_group'),
                event('u02', 3, '2026-01-06 00:11:39', 'desktop'),
                event('u03', 1, '2026-01-05 23:51:39'),
                event('u04', 1, '2026-01-06 00:11:39'),
                event('u05', 1, '2026-01-05 23:51:38'),
                event('u05', 2, '2026-01-06 00:11:40')]
        self.save(self.events, rows)
        profiles = self.compare(history=True, threshold=4)
        p = profiles['u01']
        self.assertEqual((p['milestone'], p['moment'], p['others']), (10, '2026.01.06 00:01', 3))
        self.assertEqual((p['previousWeb'], p['previousChat']), (1, 0))
        self.assertEqual(p['firstByPort']['web'], '2025.01.02 09:30')
        self.assertIsNone(profiles['u05']['others'])
        self.assertEqual(profiles['u03']['others'], 3)

    def test_metadata_only(self):
        profiles = self.compare()
        self.assertTrue(all(p['webText'] == {} and p['first'] is None for p in profiles.values()))

    def test_rsi_snapshot_and_rebuild_without_recounting_company_phrases(self):
        rsi = self.work/'rsi.jsonl'
        def count(user,n):
            return dict(user=user,end='2026-01-12',rsiFeedbackCount=n)
        self.save(rsi,[count('u99',10),count('u04',0),count('u01',12)])
        manifest = self.language_sample('--rsi',rsi)
        def profile(root,user):
            return json.loads((root/manifest['profiles'][user]).read_text(encoding='utf-8'))
        self.assertNotIn('u99',manifest['profiles'])
        self.assertEqual(profile(self.out,'u01')['rsiFeedbackCount'],12)
        self.assertEqual(profile(self.out,'u04')['rsiFeedbackCount'],0)
        self.assertNotIn('rsiFeedbackCount',profile(self.out,'u02'))
        # 全量扫描得到 4 人，个人前三句只能还原 3 人。补录不能让这个数发生变化。
        first = self.out/manifest['profiles']['u01']
        legacy = dict(profile(self.out,'u01'),gapDays=4,returnTime='2026.01.10 08:00')
        first.write_text(json.dumps(legacy),encoding='utf-8')
        self.save(rsi,[count('u02',7),count('u04',0)])
        target = self.work/'rsi-refresh'
        result = self.rebuild(self.out,target,'--rsi',rsi)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(profile(self.out,'u01'),legacy)
        self.assertEqual(profile(target,'u02')['rsiFeedbackCount'],7)
        self.assertNotIn('rsiFeedbackCount',profile(target,'u01'))
        self.assertNotIn('gapDays',profile(target,'u01'))
        self.assertNotIn('returnTime',profile(target,'u01'))
        self.assertEqual(profile(target,'u01')['companyLanguage']['phrases'],[['再短一点',4]])
        self.assertEqual(profile(target,'u04')['rsiFeedbackCount'],0)
        self.assertNotIn('u02',json.dumps(profile(target,'u02')))
        self.assertEqual(json.loads((target/'manifest.json').read_text()),manifest)

    def test_rsi_reject_invalid_snapshot_before_publishing(self):
        path = self.work/'rsi.jsonl'
        record = dict(user='u04',end=DEFAULT_END,rsiFeedbackCount=1)
        for rows in [[record, record], [dict(record,end='2026-01-12')], [dict(record,rsiFeedbackCount=False)]]:
            self.save(path,rows)
            self.assertNotEqual(self.invoke('--rsi',path).returncode,0)
            self.assertFalse(self.out.exists())

    def test_history_and_current_thresholds_are_independent(self):
        p = self.compare(history=True, threshold=6)['u01']
        self.assertEqual(p['grandTotal'], 6)
        self.assertIsNone(p['records'])
        self.assertIsNone(p['companySize'])

    def test_reject_unsorted_or_unmatched_input_without_publishing(self):
        last = self.texts[-1]
        for case, events, web in [
            ('events order', self.rows+[self.rows[1]], self.texts),
            ('web order', self.rows, self.texts+[self.texts[0]]),
            ('wrong id', self.rows, self.texts[:-1]+[dict(last, id='missing')]),
            ('wrong time', self.rows, self.texts[:-1]+[dict(last, ts='2026-02-01 08:00:01')]),
            ('unknown user at end', self.rows, self.texts+[dict(last, user='u99')]),
        ]:
            with self.subTest(case=case):
                self.save(self.events, events)
                self.save(self.web, web)
                result = self.invoke('--web', self.web)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.out.exists())

    def test_existing_directory_is_preserved(self):
        self.out.mkdir()
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertEqual(list(self.out.iterdir()), [])
        existing = self.out/'manifest.json'
        existing.write_bytes(b'previous')
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertEqual(existing.read_bytes(), b'previous')
        self.assertEqual(list(self.out.iterdir()), [existing])
