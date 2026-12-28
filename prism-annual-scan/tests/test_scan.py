"""PRISM 个人事件、群体比较及交叉校验回归。"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(TOOLS))
from scan import make_data, safe_text, scoped_text
from text_scan import make_extra, proof


def row(mid, ts='2026-01-05 12:00:00', client='web_chat', user='private', **kw):
    return dict(user=user, ts=ts, id=str(mid), client=client, **kw)


class Scan(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.work = Path(directory.name)

    def save(self, obj, name='raw.json', jsonl=False):
        path = self.work/name
        text = '\n'.join(map(json.dumps,obj)) if jsonl else json.dumps(obj)
        path.write_text(text, encoding='utf-8-sig')
        return path

    def data(self, rows, **kw):
        return make_data(self.save(rows), 'private', **kw)

    def test_demo_cli(self):
        target = self.work/'out'/'demo.json'
        subprocess.run([sys.executable, '-B', str(TOOLS/'scan.py'), '--demo',
                        '--output', str(target)], cwd=self.work, check=True)
        d = json.loads(target.read_text())
        self.assertTrue(d['demo'])
        self.assertEqual((d['total'],d['days'],d['run'],d['others']), (628,92,9,125))
        self.assertEqual((d['web'],d['lark'],d['desktop']), (246,217,165))
        self.assertEqual((d['first100'],d['last100']), (106,21))
        self.assertEqual(d['rsiFeedbackCount'],12)
        self.assertNotIn('gapDays',d)
        self.assertNotIn('returnTime',d)
        self.assertEqual((d['met'],d['chat'],d['previousChat']), (457,186,128))
        self.assertEqual(d['moment'],'2026.11.19 16:08')
        self.assertEqual(d['windowSeconds'],600)
        self.assertEqual(d['previousWeb'],128)
        self.assertEqual(d['firstByPort'], dict(web='2025.09.22 10:11',
                         desktop='2026.09.22 13:21', lark='2026.08.20 11:01'))
        self.assertEqual((d['restDays'],d['restMessages']), (29,176))
        self.assertEqual((d['weeks'],d['weekStart'],d['weekEnd']), (14,'2026.09.07','2026.12.13'))
        self.assertEqual((d['records'][2]['value'],d['records'][2]['gap']), (14,35))
        self.assertEqual(d['restPeak'], dict(date='2026.11.21', kind='普通周末', count=11,
                                             first='09:22', last='18:59', minutes=577))
        self.assertEqual(d['holidayPeak'], dict(date='2026.04.05', kind='清明节', count=8,
                                                first='09:22', last='19:06', minutes=584))
        self.assertEqual(d['webText']['annualWords'][0], ['核对',17])
        self.assertEqual(d['records'][0]['gap'], 3578)
        for label in ['monthCounts','hourCounts','bandCounts']:
            self.assertEqual(sum(d[label]), d['total'])
        self.assertEqual(sum(d['weekdays']), d['days'])
        with self.assertRaises(ValueError):
            make_data(demo=True,user='private')

    def test_rsi_optional_and_independent_of_messages(self):
        rows = [row('a')]
        baseline = self.data(rows)
        self.assertNotIn('rsiFeedbackCount',baseline)
        other = dict(user='other',end='2026-12-22',rsiFeedbackCount=51)
        path = self.save([other],'rsi.jsonl',True)
        self.assertEqual(self.data(rows,rsi=path),baseline)
        for n in (0,12):
            mine = dict(other,user='private',rsiFeedbackCount=n)
            path = self.save([other,mine],'rsi.jsonl',True)
            self.assertEqual(self.data(rows,rsi=path),dict(baseline,rsiFeedbackCount=n))
        with self.assertRaises(ValueError):
            make_data(demo=True,rsi=path)

    def test_rsi_strict_matching_and_safe_output_path(self):
        mine = dict(user='private',end='2026-01-05',rsiFeedbackCount=4)
        for bad in [[mine,mine],[dict(mine,end='2026-01-06')],[dict(mine,user=' ')],
                    [dict(mine,text='private')],[dict(user='private',end=mine['end'])],
                    *[[dict(mine,rsiFeedbackCount=v)] for v in (-1,False,'1',1.0,None,2**53)]]:
            with self.subTest(case=bad), self.assertRaisesRegex(ValueError,'RSI'):
                self.data([row(1)],end=mine['end'],rsi=self.save(bad,'rsi.json'))
        source = self.save([mine],'rsi.json')
        events = self.save([row(1)])
        command = [sys.executable,'-B',TOOLS/'scan.py','--events',events,'--user','private',
                   '--rsi',source,'--end',mine['end'],'--output']
        conflict = subprocess.run(command+[source],capture_output=True)
        self.assertNotEqual(conflict.returncode,0)
        target = self.work/'profile.json'
        subprocess.run(command+[target],check=True,capture_output=True)
        self.assertEqual(json.loads(target.read_text())['rsiFeedbackCount'],4)

    def test_metadata_only(self):
        sample = row('ghost', text='contact-data')
        rows = [sample, sample, row(2,'2026-01-06 00:00:00', 'desktop'),
                row(3,user='other'),row(4,client='desktop',user=None),
                row(5,client='lark_group',total_turns=0),
                row(6,role='assistant'),row(7,is_auto=True),
                row(8,is_regeneration=True),row(9,text='/new'),
                row(10,'2026-12-23 00:00:00'),row(11,'2025-01-05 13:00:00')]
        d = make_data(self.save(rows,'f.jsonl',True),'private')
        self.assertEqual((d['total'],d['days'],d['milestone']), (2,2,1))
        self.assertEqual(d['avgLast'],'06:00')
        self.assertEqual(d['webText'],{})
        for key in ['first','firstPort','previousChat','met','others','grandTotal','restPeak','holidayPeak',
                    'records','maxima','busiestDay','joinedAfter','companySize']:
            self.assertIsNone(d[key],key)
        for text in ['private','contact-data','ghost','webProof']:
            self.assertNotIn(text,json.dumps(d))
        h = self.data(rows, full_history=True, end='2026-01-05')
        self.assertNotIn('anniversary',h)
        self.assertEqual(h['previousChat'],1)
        self.assertEqual(h['total'],1)
        self.assertEqual(self.data([row(1),row(1,client='desktop')])['total'], 2)
        with self.assertRaises(ValueError):
            self.data([row(1), row(1,'2026-01-05 12:00:01')])
        with self.assertRaises(ValueError):
            self.data([row(1,'2026-12-23 00:00:00')])

    def test_first_by_port_and_comparable_web_totals(self):
        rows = [row(1, '2025-01-05 23:59:59', 'web_coworks'),
                row(2, '2025-01-06 00:00:00', 'web_chat'),
                row(3, '2025-01-03 13:00:00', 'web_chat', is_regeneration=True),
                row(4, '2025-01-01 00:00:00', 'web'),
                row(5, '2025-01-03 08:00:00', 'web_chat'),
                row(6, '2024-12-30 17:00:05', 'web_coworks'),
                row(7, '2026-01-02 21:02:00', 'lark_private'),
                row(8, '2026-01-02 09:03:45', 'lark_group'),
                row(9, '2026-01-03 22:00:01', 'web_chat'),
                row(10, '2026-01-02 22:02:22', 'web_coworks'),
                row(11, '2026-01-03 08:30:00', 'web_chat', is_regeneration=True),
                row(12, '2025-01-02 08:00:00', 'desktop'),
                row(13, '2026-01-06 09:03:45', 'desktop')]
        rows.append(rows[0])
        end = '2026-01-05'
        p = self.data(rows, end=end)
        self.assertIsNone(p['previousWeb'])
        self.assertEqual(p['firstByPort'], dict(web='2026.01.02 22:02', lark='2026.01.02 09:03', desktop=None))
        for regen in (False, True):
            p = self.data(rows, end=end, full_history=True, include_web_regenerations=regen)
            self.assertEqual((p['web'], p['previousWeb']), (2+regen, 3+regen))
            self.assertEqual((p['chat'], p['previousChat']), (1, 1))
            self.assertEqual(p['firstByPort'], dict(web='2024.12.30 17:00', lark='2026.01.02 09:03',
                                                   desktop='2025.01.02 08:00'))
            self.assertEqual(p['desktop'], 0)

    def test_window_clipped_and_threshold_counts_self(self):
        rows = [row('early', '2026-01-01 00:00:05'),
                row('inside', '2026-01-01 00:10:05', user='a'),
                row('outside', '2026-01-01 00:10:06', user='b'),
                row('prior', '2025-12-31 23:59:59', user='c')]
        p = self.data(rows, company=True, full_history=True, threshold=2)
        self.assertEqual((p['milestone'], p['companySize'], p['others']), (1,3,1))
        p = self.data(rows, company=True, full_history=True, threshold=3)
        self.assertIsNone(p['others'])
        self.assertEqual(p['companySize'],3)
        rows = [row('last', '2026-01-05 23:59:58'),
                row('later', '2026-01-06 00:00:01', user='b')]
        p = self.data(rows, company=True, end='2026-01-05', threshold=1)
        self.assertEqual(p['others'], 0)

    def test_fixture_paths(self):
        events = TOOLS/'fixtures/events.json'
        d = make_data(events,'demo')
        self.assertTrue(d['demo'])
        self.assertEqual(d['webText'],{})
        self.assertIsNone(d['records'])
        self.assertIsNone(d['previousChat'])
        h = make_data(events,'demo',full_history=True)
        self.assertTrue(h['demo'])
        self.assertEqual((h['previousChat'], h['chat']), (128, 186))
        self.assertIsNone(h['grandTotal'])

    def test_partial_topic_scope(self):
        rows = [row(i) for i in range(8)]
        text = dict(coverage=7, topics=[['写周报',4],['翻译',3]],
                    oneLine='今年常写周报。', topicChange='下半年开始翻译。',
                    letter='下半年开始翻译。')
        src = self.save(dict(user='private',end='2026-12-22',webText=text,
                             webProof=[proof(r) for r in rows[:7]]),'extra.json')
        partial = self.data(rows,extra=src,full_history=True)['webText']
        self.assertNotIn('topicChange', partial)
        self.assertNotRegex(partial['letter']+partial['oneLine'], '半年|这一年|今年')
        self.assertEqual(partial['topics'],text['topics'])
        self.assertEqual(self.data(rows[:-1],extra=src)['webText'],text)

    def test_comparisons(self):
        allrows = [row('x'+str(i),user=name) for name,count in [
            ('private',10), ('b',10), ('c',8), ('d',2), ('e',1)] for i in range(count)]
        allrows += [row('prior','2025-12-31 12:00:00',user='b'),
                    row('onlyprior','2025-12-31 12:00:00',user='z')]
        d = self.data(allrows,company=True,full_history=True)
        self.assertEqual(d['records'][0],dict(value=10,max=10,participants=5,tiedFirst=2,gap=0,percent=60.0))
        self.assertEqual(d['records'][1]['percent'],0)
        self.assertEqual(d['records'][2]['tiedFirst'],5)
        self.assertEqual(d['maxima'],[10,1,1,10])
        self.assertEqual(d['others'],4)
        self.assertEqual((d['grandTotal'],d['earlier'],d['sameDay'],d['joinedAfter']), (6,2,4,0))
        self.assertEqual((d['busiestPeople'],d['busiestHourPeople']),(5,5))
        d = self.data(allrows,company=True)
        self.assertIsNone(d['grandTotal'])
        hidden = self.data(allrows,company=True,threshold=6)
        for key in ('records','others','maxima','busiestDay','companySize'):
            self.assertIsNone(hidden[key])

    def test_week_boundaries_and_company(self):
        # 1 月 1、2 日同周，第 3 周空白，后面又连续两周，取最早一段。
        dates = {'private': [1,2,9,19,30], 'b': [2,6,15], 'c': [5,11,18,19],
                 'd': [12,13,14,15], 'e': [15,19]}
        rows = [row(d, f'2026-01-{d:02} 10:00:00', user=u) for u, days in dates.items() for d in days]
        result = self.data(rows, company=True)
        self.assertEqual((result['weeks'],result['weekStart'],result['weekEnd']),
                         (2,'2026.01.01','2026.01.11'))
        self.assertEqual(result['records'][2], dict(value=2,max=3,participants=5,tiedFirst=2,
                                                   gap=1,percent=20.0))
        self.assertEqual(result['maxima'][2],3)
        clipped = self.data([row(1,'2026-01-09 12:00:00'), row(2,'2026-01-12 09:00:00')],
                            end='2026-01-13')
        self.assertEqual((clipped['weeks'],clipped['weekStart'],clipped['weekEnd'],clipped['run']),
                         (2,'2026.01.05','2026.01.13',1))

    def test_rest_and_holiday_peaks(self):
        holiday = [row(1,'2026-01-01 08:30:59'), row(2,'2026-01-01 08:31:00','desktop'),
                   row(3,'2026-01-03 09:00:00'), row(4,'2026-01-03 20:10:00')]
        makeup = [row(i,'2026-01-04 20:00:00') for i in range(5,10)]
        regular = [row(10,'2026-01-10 23:59:59','lark_private'),row(11,'2026-01-10 00:00:00'),
                   row(12,'2026-01-10 11:45:23','desktop')]
        d = self.data(regular + makeup + holiday)
        self.assertEqual(d['restPeak'],dict(date='2026.01.10', kind='普通周末', count=3,
                                            first='00:00', last='23:59', minutes=1439))
        self.assertEqual(d['holidayPeak'],dict(date='2026.01.01', kind='元旦', count=2,
                                               first='08:30', last='08:31', minutes=1))
        equal = self.data(regular[:2] + holiday)
        self.assertEqual(equal['restPeak'], equal['holidayPeak'])
        one = self.data(regular[:1] + makeup)
        self.assertEqual(one['restPeak']['minutes'], 0)
        self.assertEqual(one['restPeak']['first'], one['restPeak']['last'])
        self.assertIsNone(one['holidayPeak'])
        self.assertIsNone(self.data(makeup)['restPeak'])
        same_minute = self.data([row(1,'2026-01-03 19:00:05'), row(2,'2026-01-03 19:00:47')])
        self.assertEqual(same_minute['holidayPeak']['minutes'],0)

    def test_timings(self):
        rows = [row(1,'2026-01-01 00:00:00'),row(2,'2026-01-01 00:29:59'),
                row(3,'2026-01-01 00:30:00'),row(4,'2026-01-04 23:58:00'),
                row(5,'2026-01-04 23:59:59'),row(6,'2026-01-05 00:01:00')]
        d = self.data(rows)
        self.assertEqual((d['burstCount'],d['burstStart'],d['burstEnd']),(2,'2026.01.01 00:00','00:30'))
        self.assertEqual(d['restDays'],1)  # 1 月 4 日补班
        self.assertEqual(d['run'],2)
        self.assertNotIn('gapDays',d)
        self.assertNotIn('returnTime',d)
        self.assertEqual(d['holidayNames'],['元旦'])
        self.assertEqual(d['weekendDays'],0)
        midnight = self.data(rows[3:])
        self.assertEqual((midnight['burstCount'],midnight['burstEnd']),(2,'24:00'))

    def test_text_alignment(self):
        r = row('m001')
        text = dict(user='private',end='2026-12-22',webProof=[proof(r)],
                    webText=dict(coverage=1,characters=45,raw='never show',
                                 terms=[['Excel',1],['<b>',2]]))
        def extra():
            return self.save(text,'extra.json')
        d = self.data([r],extra=extra())
        self.assertEqual(d['webText'],dict(coverage=1,characters=45,terms=[['Excel',1]]))
        self.assertNotIn(proof(r),json.dumps(d))
        with self.assertRaises(ValueError):
            self.data([row('m002')],extra=extra())
        with self.assertRaises(ValueError):
            self.data([r],extra=extra(),end='2026-12-21')
        text['user']='other'
        with self.assertRaises(ValueError):
            self.data([r],extra=extra())

    def test_require_provenance_and_bounded_counts(self):
        rows = [row(i) for i in range(3)]
        extra = dict(user='private', end='2026-12-22', webProof=list(map(proof,rows)),
                     webText=dict(coverage=3))
        for key in ('end','webProof','webText'):
            with self.assertRaises(ValueError):
                self.data(rows, extra=self.save({k:v for k,v in extra.items() if k!=key},'extra.json'))
        for field, value in [('phrase',['继续',888]), ('topics',[['翻译',2],['写周报',2]]),
                             ('terms',[['词',4]]), ('thanks',4), ('long',4)]:
            with self.assertRaises(ValueError):
                self.data(rows, extra=self.save(dict(extra, webText={'coverage':3,field:value}),'extra.json'))

    def test_language_limits_and_coverage(self):
        topics = [[f'话题{i}',2] for i in range(11)]
        terms = [[f'关键词{i}',2] for i in range(4)]
        text = dict(coverage=22,topics=topics,terms=terms)
        result = safe_text(text,22)
        self.assertEqual(result['topics'],topics[:10])
        self.assertEqual(result['terms'],terms[:3])
        with self.assertRaises(ValueError):
            safe_text(dict(text,coverage=19),22)

    def test_expressions_legacy_review_and_partial_profiles(self):
        # More than one phrase may occur in the same message. The reviewed
        # order can differ from frequency order and determines the lead phrase.
        phrases = [['举个例子',3],['再短一点',5],['直接给结论',4]]
        chars = [['查',4],['改',7],['写',5]]
        legacy = dict(coverage=6, characters=130, phrase=phrases[0], annualChar=chars[0])
        multiple = dict(legacy,phrases=phrases,annualChars=chars)
        arrays = dict(coverage=6,characters=130,phrases=phrases,annualChars=chars)
        for text in (legacy, multiple, arrays):
            with self.subTest(fields=list(text)):
                self.assertEqual(safe_text(text,6),text)
                part = scoped_text(dict(text,letter='今年常说的话。'),8)
                self.assertIn('举个例子',part['letter'])
                self.assertNotIn('今年',part['letter'])
                self.assertEqual({k:part[k] for k in text},text)

    def test_reviewed_expressions_keep_order_through_metadata_merge(self):
        rows = [row(i, f'2026-01-{i:02} 09:00:00') for i in range(1,14)]
        phrases = ['举个例子']*3+['再来一版']*4+['直接给结论']*5
        messages = [dict(r, role='user', text=s+'。改、写、查') for r,s in zip(rows,phrases)]
        extra = make_extra(messages,'private',review={'phrase':['举个例子','再来一版'],
                                                      'annualChar':['查','写']})
        text = self.data(rows,extra=self.save(extra,'reviewed.json'))['webText']
        self.assertEqual(text['phrases'],[['举个例子',3],['再来一版',4]])
        self.assertEqual(text['annualChars'],[['查',12],['写',12]])
        self.assertEqual(text['phrase'],text['phrases'][0])
        self.assertEqual(text['annualChar'],text['annualChars'][0])
        self.assertIn('举个例子',text['letter'])
        self.assertNotIn('直接给结论',text['letter'])

    def test_invalid_expression_entries_and_counts(self):
        invalid = [
            dict(phrases=[]), dict(annualChars=None), dict(phrases=['继续',3]),
            dict(phrases=[[f'换个方向{i}',3] for i in range(11)]),
            dict(annualChars=[[s,4] for s in '改写查算']),
            dict(phrases=[['继续',3],['继续',4]]), dict(annualChars=[['改',4],['改',4]]),
            dict(phrases=[['继续',3],['<b>',3]]), dict(annualChars=[['查',4],['改写',4]]),
            dict(annualChars=[['a',4]]), dict(phrases=[['再短一点',3.0]]),
            dict(phrases=[['继续',3],['再来一版',2]]), dict(annualChars=[['查',4],['改',2]]),
            dict(phrases=[['继续',3],['再来一版',6]]),
            dict(annualChars=[['改',4],['查',7]],characters=10),
            dict(phrases=[['继续',3]],phrase=['继续',4]),
            dict(annualChars=[['查',3]],annualChar=['改',3]),
            dict(coverage=0,phrases=[['继续',3]]), dict(coverage=1,annualChars=[['改',4]])
        ]
        for values in invalid:
            with self.subTest(values=values), self.assertRaises(ValueError):
                safe_text(dict({'coverage':5},**values),8)

    def test_explicit_web_regeneration_policy(self):
        rows=[row('a'), row('b',is_regeneration=True), row('b',is_regeneration=1),
              row('c',client='web_coworks',is_regeneration=True),
              row('d',client='desktop',is_regeneration=True),
              row('e',is_auto=True,is_regeneration=True),row('f',is_retry=True),
              row('g',user='other'),row('h',user='other',is_regeneration=True)]
        self.assertEqual(self.data(rows)['total'],1)
        result=self.data(rows,include_web_regenerations=True,company=True,threshold=2)
        self.assertEqual((result['total'],result['web'],result['chat']), (3,3,1))
        self.assertEqual(result['records'][0]['max'],3)
        self.assertEqual(result['records'][0]['percent'],50.)
        with self.assertRaises(ValueError):
            self.data(rows+[row('b')],include_web_regenerations=True)

    def test_small_milestones(self):
        for n,goal in [(1,1),(9,1),(12,10),(52,50),(199,100),(498,100),(500,500)]:
            d = self.data([row(i) for i in range(n)])
            self.assertEqual(d['milestone'],goal)
            self.assertEqual(d['first100'],int(n>=200))
        d = self.data([row(i) for i in range(9)]+[row(9,client='desktop')])
        self.assertIsNone(d['momentPort'])


if __name__ == '__main__':
    unittest.main()
