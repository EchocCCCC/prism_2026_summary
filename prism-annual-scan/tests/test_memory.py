"""Replays, interrupted imports, incremental review and retroactive corrections."""
import json
import sys
import tempfile
from pathlib import Path
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from memory_review import next_packet, apply, status, local, revisit, phase, lookup
from memory_store import connect, digest, ingest, get, identity, Reader
from memory_render import personal_extra, Company
from text_scan import DEFAULT_END


def row(uid,i,text,day='01-01'):
    return dict(id=str(i),user=uid,role='user',client='web_chat',
                ts=f'2026-{day} 11:00:00',text=text)


def answer(packet,decide):
    return dict(batch=packet['batch'],decisions={x['id']:decide(x) for x in packet['items']})


class Memory(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        self.state=self.root/'db'
        store=connect(self.state,create=True)
        self.db=store.__enter__()
        self.addCleanup(store.__exit__,None,None,None)

    def sync(self,rows,**opts):
        file=self.root/'web.jsonl'
        file.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
        ingest(self.db,file,**opts)

    def use(self,fn,*args,**kwargs):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            return fn(self.db,*args,**kwargs)

    def results(self,rows,minimum=1):
        company=Company()
        profiles={}
        with Reader(self.state,DEFAULT_END) as reader:
            for user in sorted({r['user'] for r in rows}):
                profiles[user]=personal_extra(reader,rows,user,DEFAULT_END,company=company)['webText']
            reader.finish()
        return profiles,company.finish(minimum)

    def test_sample_resume_budget_and_apply(self):
        rows=[row(f'private-{u}',m,f'探索新工具{m}呀',f'0{m}-02')
              for u in range(3) for m in range(1,4)]
        self.sync(rows,sample=6,chunk_size=3,max_chunks=1)
        self.assertEqual(status(self.db)['phase'],'sync')
        with self.assertRaises(ValueError):
            self.sync(rows[:-1],sample=6)
        with self.assertRaises(ValueError):
            self.results(rows)
        self.sync(rows,sample=6)
        self.assertEqual(status(self.db)['observations'],9)
        self.assertEqual(self.use(next_packet,budget=1)['phase'],'budget')
        self.assertEqual(get(self.db,'spent',0),0)
        packet=self.use(next_packet,budget=3000)
        self.assertEqual(packet['phase'],'sample')
        self.assertNotIn('private-',json.dumps(packet))
        self.assertEqual(len(packet['items']),6)
        self.assertEqual(len({i['person'] for i in packet['items']}),3)
        self.assertEqual(self.db.execute("""SELECT count(*) FROM (SELECT owner,month FROM units
                              WHERE phase='sample' GROUP BY owner,month)""").fetchone()[0],6)
        # A second process after a crash gets exactly the same job, with no second reservation.
        spent=get(self.db,'spent')
        with connect(self.state) as other:
            self.assertEqual(next_packet(other),packet)
        self.assertEqual(get(self.db,'spent'),spent)
        with self.assertRaises(ValueError):
            self.sync(rows)
        good=answer(packet,lambda i:['试用工具',[]])
        bad=answer(packet,lambda i:['试用工具',[]])
        bad['decisions']['6']=['试用工具',['编造原话']]
        with self.assertRaises(ValueError):
            self.use(apply,bad)
        self.assertEqual(status(self.db)['sampleLeft'],6)
        self.assertTrue(self.use(apply,good))
        self.assertFalse(self.use(apply,good))
        with self.assertRaises(ValueError):
            self.use(apply,bad)
        self.assertEqual(self.use(next_packet,budget=spent)['phase'],'budget')
        catalog=self.use(next_packet,budget=5000)
        self.assertEqual(catalog['phase'],'align')
        self.assertEqual(catalog['items'][0]['people'],3)
        self.use(apply,answer(catalog,lambda i:'新工具体验'))
        more=self.use(next_packet)
        self.assertEqual(more['phase'],'expand')
        self.assertEqual(more['company'],[['topic','新工具体验']])
        self.assertTrue(all(x['prior']==[['topic','试用工具',2]] for x in more['items']))
        self.use(apply,answer(more,lambda i:['试用工具',[]]))
        self.assertEqual(phase(self.db),'done')
        self.assertEqual(self.results(rows)[1]['topics'],[['新工具体验',3]])

    def test_dedup_and_delta_equal_snapshot(self):
        rows=[row('a',i,'你自己看看呀',f'04-0{i}') for i in (1,2,3)]
        self.sync(rows+[rows[0],dict(user='a',client='web_chat',role='assistant',text='回答')])
        self.assertEqual(status(self.db)['distinctInputs'],1)
        p=self.use(next_packet)
        self.assertEqual(p['items'][0]['n'],3)
        self.use(apply,answer(p,lambda i:[None,['你自己看看呀']]))
        self.use(local,'company')
        base=self.results(rows)
        self.assertEqual(base[0]['a']['phrase'],['你自己看看呀',3])
        self.sync(rows)
        self.assertEqual(phase(self.db),'done')
        self.assertEqual(self.results(rows),base)
        new=row('a',4,'你自己看看呀','04-05')
        for _ in range(2):
            self.sync([new],delta=True)
            self.assertEqual(phase(self.db),'done')
            self.assertEqual(self.results(rows+[new])[0]['a']['phrase'][1],4)
        with self.assertRaises(ValueError):
            self.results(rows)
        revised=row('a',1,'研究星云观测')
        self.sync([revised],delta=True)
        self.assertEqual(status(self.db)['personal']['pending'],1)
        self.use(local,'all')
        with self.assertRaises(ValueError):
            self.results(rows+[new])
        self.sync([dict(user='a',client='web_chat',id='4',deleted=True)],delta=True)
        now=[revised]+rows[1:]
        self.assertNotIn('phrase',self.results(now)[0]['a'])
        self.sync(now)
        self.assertEqual(phase(self.db),'done')
        self.sync([])
        self.assertEqual(status(self.db)['distinctInputs'],0)
        self.assertEqual(status(self.db)['companyLabels'],0)

    def test_mixed_sources_edit_withdraw_and_replay(self):
        clients = ('web_chat','web_coworks','lark_private','lark_group','lark')
        rows = [dict(row('a',7,'再短一点',f'01-0{i}'),client=c)
                for i,c in enumerate(clients,1)]
        self.assertEqual(identity(rows[0]), digest('web_chat','a','7'))
        self.sync(rows[:1])
        self.use(local,'all')
        self.sync(rows[1:] + [dict(rows[0],client='desktop'), dict(rows[3], user=None, is_bot=True)],
                  delta=True)
        # Identical wording reuses the old decision, never the old message count.
        self.assertEqual(status(self.db)['distinctInputs'],1)
        self.assertEqual(self.results(rows)[0]['a']['phrase'],['再短一点',5])
        revised = dict(rows[1],text='帮我写周报')
        self.sync([revised, dict(rows[2],role='assistant'), dict(rows[3],triggered=False),
                   dict(rows[4],role='tool')], delta=True)
        self.use(local,'all')
        rows[1] = revised
        self.assertEqual(self.results(rows)[0]['a']['phrase'],['再短一点',4])
        self.sync([dict(user='a',client='lark_group',id='7',deleted=True)], delta=True)
        with self.assertRaises(ValueError):
            self.results(rows)
        rows.pop(3)
        self.assertEqual(self.results(rows)[0]['a']['phrase'],['再短一点',3])
        # A full snapshot drops entries that lost their trigger, even with the same ID.
        rows[2]['total_turns'] = 0
        self.sync(rows)
        counts = self.results(rows)[0]['a']
        self.assertEqual(counts['coverage'],3)
        self.assertNotIn('phrase', counts)
        with self.assertRaises(ValueError):
            self.results([dict(rows[0], client='lark_private'),*rows[1:]])

    def test_company_votes_cross_sources_once_per_person(self):
        rows = [dict(row('a',1,'帮我写周报，再短一点',f'03-0{i}'),client=c)
                for i,c in enumerate(('web_chat','web_coworks','lark_group'),1)]
        rows.extend([dict(row('b',1,'帮我写周报，再短一点'),client='lark_private'),
                     dict(row('c',1,'帮我写周报，再短一点'),client='desktop'),
                     dict(row('d',1,'帮我写周报，再短一点'),client='lark_group',triggered=0)])
        self.sync(rows + [rows[1]])
        self.use(local,'all')
        profiles, board = self.results(rows,2)
        self.assertEqual(profiles['a']['phrases'],[['再短一点',3]])
        self.assertEqual(profiles['a']['topics'],[['周报',3]])
        self.assertNotIn('phrases',profiles['b'])
        self.assertEqual(profiles['c'],{})
        self.assertEqual(profiles['d'],{})
        self.assertEqual(board, dict(people=2,threshold=2,topics=[['周报',2]],phrases=[['再短一点',2]]))

    def test_no_hint_or_identity_leaks(self):
        rows=[row('a',1,'你再看看呀'),row('a',2,' '*320+'你再看看呀'),
              row('a',3,'\n'*9+'你再看看呀'),row('b',1,'你再看看呀'),
              row('a',4,'测试一下天气'*14+'甲'),row('a',5,'测试一下天气'*14+'乙')]
        self.sync(rows)
        self.assertEqual(status(self.db)['distinctInputs'],4)
        self.assertEqual(status(self.db)['filtered'],2)
        self.use(local,'all')
        self.sync(rows[::-1])
        self.assertEqual(phase(self.db),'done')
        with self.assertRaises(ValueError):
            self.sync([rows[0],dict(rows[0],text='另一个问题')],delta=True)
        with self.assertRaises(ValueError):
            self.results(rows)
        self.sync(rows,restart=True)
        self.assertEqual(status(self.db)['filtered'],2)

    def test_company_regroup_and_lost_representative(self):
        raw=['帮我再看看','再检查一遍','重新核对下']
        rows=[row(str(i),1,s) for i,s in enumerate(raw)]
        self.sync(rows)
        p=self.use(next_packet)
        self.use(apply,answer(p,lambda i:['产品验证',[i['hint']]]))
        p=self.use(next_packet)
        self.use(apply,answer(p,lambda i:'产品验证' if i['kind']=='topic'
                             else (None if i['label']==raw[0] else raw[0])))
        self.assertEqual(status(self.db)['companyLeft'],2)
        p=self.use(next_packet)
        with self.assertRaises(ValueError):
            self.use(apply,answer(p,lambda i:'没人说过'))
        self.use(apply,answer(p,lambda i:raw[1]))
        people,board=self.results(rows,2)
        self.assertEqual(board['phrases'],[[raw[1],2]])
        self.assertEqual(board['topics'],[['产品验证',3]])
        self.assertFalse(any('topics' in x or 'phrases' in x for x in people.values()))
        self.use(revisit,'company','topic','产品验证')
        p=self.use(next_packet)
        self.assertEqual(p['phase'],'align')
        self.use(apply,answer(p,lambda i:'功能验证'))
        self.assertEqual(self.results(rows)[1]['topics'],[['功能验证',3]])
        self.sync([rows[0],rows[2]])
        self.assertEqual(phase(self.db),'align')
        self.assertEqual(status(self.db)['companyLeft'],1)
        self.use(local,'company')
        self.assertEqual(self.use(revisit,'personal','topic','产品验证','2'),1)
        self.assertEqual(phase(self.db),'expand')
        self.use(apply,answer(self.use(next_packet),lambda i:['结构检查',[]]))
        self.use(local,'company')
        self.assertEqual(sorted(self.results([rows[0],rows[2]])[1]['topics']),
                         sorted([['功能验证',1],['结构检查',1]]))

    def test_private_tail_can_lead_both_company_boards(self):
        # Five people rank item 10 eleventh. Only the sixth has it at the top.
        rows=[row(str(u),f'{i}-{d}',f'话题{i:02}，再看{i:02}',f'02-0{d}')
              for u in range(6) for i in (range(12) if u<5 else [10]) for d in (1,2,3)]
        self.sync(rows,sample=7)
        stages=[]
        while phase(self.db)!='done':
            packet=self.use(next_packet,limit=8)
            stages.append(packet['phase'])
            def decide(item):
                if 'kind' in item:
                    return item['label']
                topic,phrase=item['hint'].split('，')
                return [topic,[phrase]]
            self.use(apply,answer(packet,decide))
        # One early alignment and another for new topics in the remaining messages.
        from itertools import groupby
        self.assertEqual([key for key,_ in groupby(stages)],['sample','align','expand','align'])
        self.assertEqual(status(self.db)['companyGroups'],{'topic':12,'phrase':12})
        profiles,board=self.results(rows,5)
        for field,name in [('topics','话题10'),('phrases','再看10')]:
            self.assertEqual(len(profiles['0'][field]),10)
            self.assertNotIn(name,dict(profiles['0'][field]))
            self.assertEqual(len(board[field]),10)
            self.assertEqual(board[field][0],[name,6])
        self.assertEqual(profiles['5']['phrases'],[['再看10',3]])
        self.sync(rows)
        self.assertEqual(phase(self.db),'done')
        self.assertEqual(self.results(rows,5),(profiles,board))

    def test_single_scope_isolation(self):
        rows=[row('a',1,'你自己看看呀'),row('b',1,'我想听个故事')]
        self.sync(rows,user='a')
        self.assertEqual(status(self.db)['observations'],1)
        for bad in (None,'b',''):
            with self.assertRaises(ValueError):
                self.sync(rows,user=bad)
        self.use(local,'personal')
        self.assertEqual(phase(self.db),'done')
        self.assertEqual(status(self.db)['companyLeft'],0)
        with self.assertRaises(ValueError):
            self.use(lookup,'phrase','看看')
        with Reader(self.state,DEFAULT_END,personal_only=True) as reader:
            self.assertEqual(len(list(reader.for_user('a',rows[:1]))),1)
            with self.assertRaises(ValueError):
                list(reader.for_user('b',[]))
        with self.assertRaises(ValueError):
            self.results(rows)
        with self.assertRaises(ValueError):
            self.use(revisit,'personal','hint','看看','')
        self.assertEqual(status(self.db)['personal'],dict(local=1))

    def test_lookup_and_private_history(self):
        self.sync([row('a',1,'你自己看看呀')])
        self.use(apply,answer(self.use(next_packet),lambda i:['CAN 故障',[i['hint']]]))
        self.use(apply,answer(self.use(next_packet),lambda i:'总线故障' if i['kind']=='topic' else i['label']))
        self.assertEqual(self.use(lookup,'topic','can'),dict(more=False,matches=[
            dict(raw='CAN 故障',group='总线故障',source='review')]))
        self.assertEqual(self.use(lookup,'topic','总线')['matches'][0]['raw'],'CAN 故障')
        with self.assertRaises(ValueError):
            self.use(lookup,'phrase','',99)
        self.sync([row('b',1,'分析总线故障')],delta=True)
        packet=self.use(next_packet)
        self.assertEqual(packet['company'],[['topic','总线故障']])
        self.assertNotIn('你自己看看呀',json.dumps(packet,ensure_ascii=False))

    def test_approved_local_only_and_stale_batch(self):
        rows=[row('a',1,'你自己看看呀')]
        self.sync(rows)
        first=self.use(next_packet)
        self.use(apply,answer(first,lambda i:[None,[i['hint']]]))
        self.use(apply,answer(self.use(next_packet),lambda i:i['label']))
        self.sync([row('a',2,'你自己看看呀！'),row('b',1,rows[0]['text']),row('c',1,'我想听个故事')],delta=True)
        self.use(local,'known')
        self.assertEqual(status(self.db)['personal'],dict(review=1,local=1,pending=2))
        p=self.use(next_packet)
        self.assertEqual(len(p['items']),2)
        self.assertTrue(all('prior' not in x for x in p['items']))
        bad=answer(p,lambda i:[None,[]])
        bad['batch']='stale'
        with self.assertRaises(ValueError):
            self.use(apply,bad)
        self.assertEqual(self.use(next_packet),p)
        with self.assertRaises(ValueError):
            self.use(apply,dict(batch=p['batch'],decisions={}))
        self.use(apply,answer(p,lambda i:[None,[]]))
        self.assertEqual(phase(self.db),'done')


    def test_action_is_evidence_not_automatically_a_topic(self):
        rows=[row('a',i,'排查一下，再短一点',f'02-0{i}') for i in (1,2,3)]
        self.sync(rows)
        self.use(apply,answer(self.use(next_packet),
                              lambda item:['排查',['再短一点'],{'verbs':['排查']}]))
        self.assertEqual(status(self.db)['companyLabels'],1)
        self.use(local,'company')
        profiles,company=self.results(rows)
        self.assertEqual(profiles['a']['verbs'],['排查'])
        self.assertNotIn('topics',profiles['a'])
        self.assertEqual(profiles['a']['phrase'],['再短一点',3])
        self.assertEqual(company['topics'],[])
        self.assertEqual(company['phrases'],[['再短一点',1]])

    def test_informative_topics_are_open_and_company_cannot_erase_detail(self):
        names=['去重','动力电池','总线丢帧','激光熔覆','解析 CAN 报文','生成 CAN 报文']
        rows=[row('a',str(i)+str(d),s,f'03-0{d}') for i,s in enumerate(names) for d in (1,2)]
        self.sync(rows)
        self.use(apply,answer(self.use(next_packet),lambda i:[i['hint'],[]]))
        self.use(apply,answer(self.use(next_packet),lambda i:
            '问题排查' if i['label']=='总线丢帧' else i['label']))
        profiles,company=self.results(rows)
        self.assertEqual(dict(profiles['a']['topics']),{s:2 for s in names})
        self.assertEqual(dict(company['topics']),{s:1 for s in names if s!='总线丢帧'})

    def test_old_weak_label_not_counted_or_recommended(self):
        rows=[row('a',i,'帮我排查',f'02-0{i}') for i in (1,2,3)]
        self.sync(rows)
        # Simulate an earlier store, including its old company-approved label.
        from unittest.mock import patch
        with patch('memory_review.informative_topic',return_value=True):
            self.use(apply,answer(self.use(next_packet),lambda i:['排查',[],{'verbs':['排查']}]))
            self.use(apply,answer(self.use(next_packet),lambda i:'排查'))
        spent=status(self.db)['estimatedTokens']
        profiles,company=self.results(rows)
        self.assertIsNone(company)
        self.assertNotIn('topics',profiles['a'])
        self.assertEqual(profiles['a']['verbs'],['排查'])
        self.assertEqual(status(self.db)['estimatedTokens'],spent)
        self.sync([row('a',4,'对账','03-02')],delta=True)
        packet=self.use(next_packet)
        self.assertEqual(packet['company'],[])
        self.assertNotIn('prior',packet['items'][0])

if __name__=='__main__':
    unittest.main()
