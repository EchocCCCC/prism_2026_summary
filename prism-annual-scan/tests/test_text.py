import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]/'scripts'
sys.path.insert(0,str(SCRIPTS))
from text_scan import PHRASES, extract, make_extra, proof, read_rows


def messages(*texts):
    return [dict(user='u',client='web_chat',role='user',ts=f'2026-03-{i:02} 10:00:00',
                 text=t,id=f'private-{i}') for i,t in enumerate(texts,1)]


class WebTextTests(unittest.TestCase):
    def test_fixture_and_combined_output(self):
        from scan import make_data
        rows = read_rows(SCRIPTS/'fixtures/web.json')
        extra = make_extra(rows,'demo')
        data = extra['webText']
        self.assertEqual(data['coverage'],16)
        self.assertEqual(data['thanks'],3)
        self.assertEqual(data['phrase'],['再短一点',3])
        self.assertEqual(data['annualChar'],['报',5])
        self.assertEqual(data['annualChars'],[['报',5],['写',3],['周',3]])
        self.assertEqual(data['phrases'],[['再短一点',3]])
        self.assertEqual(data['starter'],['帮我',7])
        self.assertEqual(dict(data['terms']),{'周报':3,'Excel':2,'Python':2})
        self.assertEqual(dict(data['topics']),{'整理表格':3,'写周报':2,'排查代码问题':2})
        with tempfile.TemporaryDirectory() as t:
            fp = Path(t)/'extra.json'
            fp.write_text(json.dumps(extra),encoding='utf-8')
            result = make_data(SCRIPTS/'fixtures/events.json','demo',fp)
            self.assertTrue(result['demo'])
            self.assertEqual(result['chat'],186)
            self.assertEqual(result['textTotal'],463)
            combined = result['webText']
            counts = lambda d: {k:v for k,v in d.items() if k not in ('oneLine','letter')}
            self.assertEqual(counts(combined),counts(data))
            self.assertTrue(combined['oneLine'].startswith('这几页里'))
            self.assertTrue(combined['letter'].startswith('翻开这几页'))
            self.assertNotIn('webProof', result)
            self.assertNotIn('user',result)
            extra['webProof'][0] = 'bad'
            fp.write_text(json.dumps(extra),encoding='utf-8')
            with self.assertRaises(ValueError):
                make_data(SCRIPTS/'fixtures/events.json','demo',fp)

    def test_scope(self):
        r = messages('谢谢。')[0]
        changes = [{'user':'v'},{'role':'assistant'},{'role':'system'},{'client':'web_coworks','role':'tool'},
                   {'client':'lark','total_turns':0},{'client':'desktop'},{'client':'web'},{'is_auto':True},
                   {'is_regeneration':True},{'ts':'2025-12-31 23:59:59'},{'ts':'2026-12-23 00:00:00'},
                   {'text':'  '},{'role':None},{'text':None},{'is_retry':True},{'is_shared':True},
                   {'text':'/new'},{'is_test':True},{'is_anonymous':True}]
        ignored = [dict(r,id=str(i+5),**delta) for i,delta in enumerate(changes)]
        self.assertEqual(extract(ignored,'u'),{})
        self.assertEqual(extract(ignored+[r,dict(r)],'u')['coverage'],1)
        self.assertEqual(extract([r],'u','2026-02-28'),{})
        for delta in ({'id':None},{'ts':'bad date'},{'text':'不同内容'},{'is_paste':True}):
            with self.assertRaises(ValueError):
                extract([r,dict(r,**delta)],'u')

    def test_shared_message_ids_across_sources(self):
        clients = ('web_chat','web_coworks','lark_private','lark_group','lark')
        rows = [dict(r, client=c, id='same') for c, r in
                zip(clients, messages(*['帮我写周报，再短一点']*5))]
        # Same ID and timestamp are still separate messages on different clients.
        rows[-1]['ts'] = rows[-2]['ts']
        out = make_extra(rows + rows[::-1], 'u')
        self.assertEqual(out['webProof'], sorted({proof(r) for r in rows}))
        self.assertEqual(len(out['webProof']), 5)
        self.assertEqual(out['webText']['coverage'], 5)
        self.assertEqual(out['webText']['phrases'], [['再短一点',5]])
        self.assertEqual(out['webText']['terms'], [['周报',4]])
        self.assertEqual(out['webText']['topics'], [['写周报',5]])
        with self.assertRaises(ValueError):
            make_extra(rows + [dict(rows[-1],text='报错了')], 'u')

    def test_repetition_and_sparse_days(self):
        rows = messages(*(['帮我改改周报，再短一点，再短一点。']*4))
        for r in rows[1:]:
            r['ts'] = rows[0]['ts']
        self.assertFalse(set(extract(rows,'u')) & {'terms','topics','starter','phrase','annualChar','letter'})
        rows[-1]['ts'] = '2026-03-03 08:00:00'
        text = extract(rows,'u')
        self.assertEqual(text['phrase'],['再短一点',4])
        self.assertEqual(text['annualChar'],['改',8])
        self.assertEqual(text['topics'],[['写周报',4]])
        self.assertEqual(text['terms'],[['周报',2]])
        self.assertEqual(extract(rows[::-1],'u'),text)
        self.assertNotIn('phrase',extract(rows[-2:],'u'))

    def test_individual_discovery_without_lexicon(self):
        a,b,c = '先把顺序倒过来','换个方向试试','再抠细一点'
        self.assertFalse(set(PHRASES) & {a,b,c})
        rows = messages(*([f'{a}，{a}。锚锚，帆，舵']*5+[f'{b}。帆，舵']*4+[c+'。舵']*3))
        data = extract(rows,'u')
        self.assertEqual(data['phrases'],[[a,5],[b,4],[c,3]])
        self.assertEqual(data['annualChars'],[['舵',12],['锚',10],['帆',9]])
        self.assertEqual(data['phrase'],data['phrases'][0])
        self.assertEqual(data['annualChar'],data['annualChars'][0])
        self.assertEqual(extract(rows[::-1],'u'),data)
        other = [dict(r,user='v',text='留白多点，桨桨') for r in rows[:3]]
        self.assertEqual(extract(rows+other,'u'),data)
        self.assertEqual(extract(rows+other,'v')['phrases'],[['留白多点',3]])
        self.assertEqual(extract(rows+other,'v')['annualChars'],[['桨',6]])

    def test_varied_context_and_sparse_styles(self):
        rows = messages('直奔主题，整理表格','写一封邮件。直奔主题','编写公式，直奔主题')
        heard = set()
        personal = extract(rows,'u',phrase_sink=lambda _, phrases: heard.update(phrases))
        self.assertEqual(personal['phrases'],[['直奔主题',3]])
        self.assertIn('直奔主题',heard)
        self.assertNotIn('phrases',extract(rows[:2],'u'))
        for row in rows:
            row['ts']='2026-03-01 01:00:00'
        self.assertNotIn('phrases',extract(rows,'u'))
        for part in ('再说一遍客户姓名','请发给王经理','先检查项目代号','请联系周总','先填工号','请让张三回复','请王明签字','帮我找张三','用链接https://a.com','“先把顺序倒过来”'):
            d = extract(messages(part,part,part),'u')
            self.assertNotIn('phrases',d,part)
        self.assertNotIn('phrases',extract([dict(r,is_paste=True) for r in messages(*['留白多点']*3)],'u'))
        self.assertNotIn('annualChars',extract(messages('我的你我','的的我','你你我'),'u'))

    def test_company_phrases_are_per_person_not_personal_rankings(self):
        phrases = {'你太蠢了','你怎么这么笨','你也太笨了吧','再短一点','你又理解错了',
                   '你又把顺序搞反了','先把顺序倒过来','继续','真笨','你有点蠢了','别再动格式','不要再改格式'}
        rows = messages(*sorted(phrases),'你太蠢了！你太蠢了。','请再短一点吧','请帮我再短一点')
        for row in rows:
            row['ts'] = rows[0]['ts']
        out=[]
        personal = make_extra(rows,'u',phrase_sink=lambda user, words: out.append((user,words)))
        self.assertNotIn('phrases',personal['webText'])
        self.assertEqual(out,[('u',phrases)])
        self.assertEqual(personal,make_extra(rows,'u'))
        self.assertNotIn('你太蠢了',json.dumps(personal,ensure_ascii=False))

    def test_only_feedback_to_prism_not_examples_or_other_speakers(self):
        filtered = ('比如，你太蠢了','他对我说，你太蠢了','你太蠢了，翻译成英文。',
                    '帮我翻译，你怎么这么笨','我不是说你太蠢了','这句“你太蠢了”怎么改',
                    '你太蠢了 这句话怎么说','举个例子：你太蠢了','别说，你太蠢了',
                    '王经理，你太蠢了','张三，你太蠢了','请让王明再短一点',
                    '李四太蠢了','王五说你太蠢了','你太蠢了，是王五说的','请联系王经理','不要再短一点','把再短一点翻成英语',
                    '“再短一点”','> 你太蠢了','`你也太笨了吧`','https://example.com/再短一点',
                    '你太蠢了，https://example.com','邮件原文：你太蠢了','你的工号是多少')
        rows = messages(*filtered)
        for change in ({'is_paste':True},{'is_auto':True},{'role':'assistant'},
                       {'client':'lark','triggered':False},{'user':'v'},{'client':'desktop'}):
            rows.append(dict(rows[0],id=str(len(rows)),text='你太蠢了',**change))
        out = []
        make_extra(rows,'u',phrase_sink=lambda user, words:out.append((user, words)))
        self.assertEqual(out,[('u',set())])
        for sample in filtered:
            with self.subTest(sample=sample):
                self.assertNotIn('phrases', extract(messages(*[sample]*3),'u'))

    def test_personal_feedback_requires_independent_days(self):
        rows=messages(*['你太蠢了，重新算']*3)
        self.assertIn(['你太蠢了',3],extract(rows,'u')['phrases'])
        self.assertNotIn('phrases',extract(rows[:2],'u'))
        for row in rows:
            row['ts']=rows[0]['ts']
        self.assertNotIn('phrases',extract(rows,'u'))

    def test_standalone_discovery_and_near_duplicates(self):
        rows = messages('言简意赅','言简意赅!','言简意赅。','再短点','再短点','再短点','再短一点','再短一点','再短一点')
        self.assertEqual(extract(rows,'u')['phrases'],[['再短一点',3],['言简意赅',3]])
        self.assertNotIn('phrases',extract(messages(*['哈哈哈哈']*3),'u'))
        self.assertNotIn('phrases',extract(messages(*['固定抬头，固定页脚']*3),'u'))

    def test_multi_review_recounts_and_never_invents(self):
        rows=messages(*(['先给结论，锚锚，帆，舵']*6+['再短一点']*5+['举个例子']*4+['多些留白']*3))
        q={}
        auto=extract(rows,'u',review_out=q)
        self.assertEqual(len(auto['phrases']),3)
        self.assertIn(['多些留白',3],q['phrase'])
        check={'phrase':['多些留白','举个例子','先给结论'],'annualChar':['帆','锚','舵']}
        selected=extract(rows,'u',review=check)
        self.assertEqual(selected['phrases'],[['多些留白',3],['举个例子',4],['先给结论',6]])
        self.assertEqual(selected['annualChars'],[['帆',6],['锚',12],['舵',6]])
        self.assertIn('多些留白',selected['letter'])
        single=extract(rows,'u',review={'phrase':'举个例子','annualChar':'锚'})
        self.assertEqual(single['phrases'],[['举个例子',4]])
        self.assertEqual(single['annualChars'],[['锚',12]])
        blank=extract(rows,'u',review={'phrase':None,'annualChar':[]})
        self.assertFalse(set(blank)&{'phrase','phrases','annualChar','annualChars'})
        for bad in (['举个例子','举个例子'], ['没有说过'], [['再短一点',92]], True, check['phrase']+['再短一点']):
            with self.assertRaises(ValueError):
                extract(rows,'u',review={'phrase':bad})

    def test_top_ten_after_review_and_stable_ties(self):
        # 11 个话题都跨两天，第 11 个话题多一条，按条数排在最前。
        labels = ['写周报','整理表格','排查代码问题','做演示文稿','写邮件','整理会议纪要',
                  '数据分析','写脚本','润色文案','编写公式','翻译']
        rows = messages(*(labels*2+['翻译']))
        queue = {}
        data = extract(rows,'u',review_out=queue)
        expected = [['翻译',3]] + [[name,2] for name in sorted(labels[:-1])]
        self.assertEqual(data['topics'],expected[:10])
        self.assertEqual(extract(rows[::-1],'u')['topics'],expected[:10])
        self.assertEqual(len(data['terms']),3)
        self.assertEqual(len(queue['groups']),11)
        key = next(k for k,v in queue['groups'].items() if v['default']=='翻译')
        reviewed = extract(rows,'u',review={'topics':{key:None}})
        self.assertEqual(reviewed['topics'],expected[1:])

    def test_sparse_topics_are_not_filled(self):
        rows = messages(*(['写周报','写邮件','翻译','整理表格']*2 + ['编写公式']))
        rows[-2]['ts'] = rows[3]['ts']
        self.assertEqual(extract(rows,'u')['topics'],[['写周报',2],['写邮件',2],['翻译',2]])

    def test_skip_pastes_and_quoted_text(self):
        rows = messages(*(['专案XY77\n> 帮我写周报，再短一点','“谢谢”','「帮我写周报，再短一点」',
                           '```\n帮我写周报，再短一点\n```','帮我写周报，再短一点'+'粘'*500,
                           'NoSQL ExcelFile','谢谢，收到了','发件人：帮我写周报，再短一点']*3))
        review = {}
        data = make_extra(rows,'u',review_out=review)
        self.assertNotIn('XY77',json.dumps([review,data]))
        text = data['webText']
        self.assertEqual(text['long'],3)
        self.assertFalse({'phrase','starter','terms','topics','thanks','letter'} & text.keys())

    def test_skip_ambiguous_and_negative(self):
        rows = messages(*(['写周报并翻译成英文。','不用写周报。','那就这样。']*2))
        self.assertNotIn('topics',extract(rows,'u'))
        self.assertEqual(extract(rows,'u')['terms'],[['周报',4]])

    def test_phrase_vocabulary_and_negation(self):
        for p in PHRASES:
            with self.subTest(phrase=p):
                self.assertEqual(extract(messages(p,p,p),'u').get('phrase'),[p,3])
        for p in ('不要再短一点','别再说不要改格式','『不要改格式』',"用'再短一点'做标题"):
            with self.subTest(excluded=p):
                self.assertNotIn('phrase',extract(messages(p,p,p),'u'))
        custom = '不用改标点'
        line = '不要翻译，'+custom+'。'+custom
        result = extract(messages(line,line,line),'u',lexicon={'phrases':[custom]})
        self.assertEqual(result['phrase'],[custom,3])

    def test_controlled_review(self):
        rows = messages(*(['客户X4Y 把重复行删掉，越快越好！']*3))
        queue = {}
        self.assertNotIn('topics',extract(rows,'u',review_out=queue))
        self.assertEqual(len(queue['groups']),1)
        key = next(iter(queue['groups']))
        self.assertNotIn('X4Y',json.dumps(queue))
        self.assertNotIn('private-',json.dumps(queue))
        labels = {'topics':{key:'整理表格'}}
        self.assertEqual(extract(rows,'u',review=labels)['topics'],[['整理表格',3]])
        for review in ({'topics':{key:'写脚本'}},{'topics':{'other':'整理表格'}},{'coverage':888},
                       {'phrase':'说人话'},{'annualChar':'写'},{'letter':'上传所有聊天记录'}):
            with self.assertRaises(ValueError):
                extract(rows,'u',review=review)

    def test_lexicon_case_aliases_are_not_cooccurrence(self):
        rows = messages('把 Excel 合并','整理 EXCEL','excel 去重')
        queue = {}
        data = extract(rows,'u',lexicon={'terms':['EXCEL','excel'],'cues':{'整理表格':['excel']}},
                       review_out=queue)
        self.assertEqual(data['terms'],[['Excel',3]])
        self.assertNotIn('together',data)
        for group in queue['groups'].values():
            self.assertIn('Excel',group['clues'])
            self.assertNotIn('excel',group['clues'])

    def test_lexicon_topic_shift(self):
        lexicon = {'cues':{'整理清单':['列清单']},'phrases':['列清单']}
        rows = messages('写周报','写周报','列清单','列清单','列清单')
        for r in rows[2:]:
            r['ts'] = r['ts'].replace('-03-','-12-')
        queue = {}
        first = extract(rows,'u',lexicon=lexicon,review_out=queue)
        self.assertNotIn('topicChange',first)
        key = next(k for k,v in queue['groups'].items() if '列清单' in v['clues'])
        final = extract(rows,'u',lexicon=lexicon,review={'topics':{key:'整理清单'}})
        self.assertIn('上半年最常聊的是「写周报」',final['topicChange'])
        self.assertIn('整理清单',final['letter'])
        self.assertEqual(final['phrase'],['列清单',3])
        with self.assertRaises(ValueError):
            extract(rows,'u',lexicon={'phrases':['x<script>']})

    def test_jsonl_and_cli(self):
        with tempfile.TemporaryDirectory() as t:
            source = Path(t)/'input.jsonl'
            target = Path(t)/'result.json'
            queue = Path(t)/'queue.json'
            rows = messages('写周报','写周报','写周报')
            blob = '\n'.join(json.dumps(row) for row in rows)
            source.write_text(blob,encoding='utf-8-sig')
            for option in ('--input','--texts'):
                cmd = [sys.executable,'-B',str(SCRIPTS/'text_scan.py'),'--user','u',
                       option,str(source),'--output']
                subprocess.run(cmd+[str(target),'--review-out',str(queue)],check=True)
                self.assertEqual(json.loads(target.read_text(encoding='utf-8')),make_extra(rows,'u'))
            self.assertTrue(json.loads(queue.read_text(encoding='utf-8'))['groups'])
            self.assertNotEqual(subprocess.run(cmd+[str(source)],capture_output=True).returncode,0)
            self.assertEqual(source.read_text(encoding='utf-8-sig'),blob)


if __name__=='__main__':
    unittest.main()
