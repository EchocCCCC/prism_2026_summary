"""无手工词表，模拟内网智能体在不同批次学习项目、动作与别名。"""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from memory_render import Company,personal_extra
from memory_review import apply,local,next_packet,phase,status,revisit
from memory_store import connect,ingest,Reader
from open_candidates import extract
from project_memory import merge
from text_scan import DEFAULT_END


def row(i,text,user='a'):
    return dict(id=str(i),text=text,user=user,client='web_chat',role='user',
                ts=f'2026-01-{i:02d} 08:00:00')


def link(name,*aliases):
    return dict(name=name,aliases=list(aliases))


class ProjectMemory(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.folder=root/'state'
        self.src=root/'rows.jsonl'
        state=connect(self.folder,create=True)
        self.db=state.__enter__()
        self.addCleanup(state.__exit__,None,None,None)

    def sync(self,rows,**kw):
        self.src.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
        ingest(self.db,self.src,**kw)

    def step(self,f,*args,**kw):
        with self.db:
            return f(self.db,*args,**kw)

    def decide(self,packet,choose):
        answers={item['id']:choose(item) for item in packet['items']}
        return self.step(apply,dict(batch=packet['batch'],decisions=answers))

    def reports(self,rows,config=None,public=False):
        company=Company()
        with Reader(self.folder,DEFAULT_END,company_projects=public) as reader:
            profiles={u:personal_extra(reader,rows,u,DEFAULT_END,lexicon=config,
                                        company=company)['webText'] for u in {r['user'] for r in rows}}
            reader.finish()
        return profiles,company.finish(1)

    def test_private_ai_alias_across_packets_recounts_earlier_messages(self):
        rows=[row(i,'排查 XZ 总线丢帧') for i in (1,2)]
        self.sync(rows)
        def decision(item):
            return ['排查总线丢帧',[],dict(verbs=['排查'],terms=['总线'],projects=[link('XZ')])]
        self.decide(self.step(next_packet),decision)
        self.step(local,'company')
        self.assertEqual(dict(self.reports(rows)[0]['a']['terms'])['XZ'],2)
        more=row(3,'排查星舟项目（XZ）的总线丢帧')
        self.sync([more],delta=True)
        packet=self.step(next_packet)
        self.assertEqual(packet,self.step(next_packet))
        self.assertEqual(packet['items'][0]['priorProjects'],[link('XZ')])
        def reviewed(item):
            return ['排查总线丢帧',[],dict(verbs=['排查'],terms=['总线'],projects=[link('星舟','XZ')])]
        self.assertTrue(self.decide(packet,reviewed))
        self.assertFalse(self.decide(packet,reviewed))
        rows.append(more)
        users,company=self.reports(rows)
        p=users['a']
        self.assertEqual(p['verbs'],['排查'])
        self.assertEqual(p['topics'],[['排查总线丢帧',3]])
        self.assertEqual(dict(p['terms']),{'星舟':3,'总线':3})
        self.assertEqual(company['topics'],[['排查总线丢帧',1]])
        self.assertNotIn('XZ',str(users))
        self.assertNotIn('星舟',str(company))
        spent=status(self.db)['estimatedTokens']
        self.sync(rows)
        self.assertEqual(phase(self.db),'done')
        self.assertEqual(self.reports(rows)[0]['a'],p)
        self.assertEqual(status(self.db)['estimatedTokens'],spent)
        self.sync([dict(user='a',id='3',client='web_chat',deleted=True)],delta=True)
        old=self.reports(rows[:2])[0]['a']
        self.assertNotIn('星舟',str(old))
        self.assertNotIn('verbs',old)
        self.assertEqual(dict(old['terms'])['XZ'],2)

    def test_two_owners_and_company_opt_in(self):
        rows=[row(i,f'{name}项目（XZ）',u) for u,name in [('a','星舟'),('b','星桥')] for i in (1,2)]
        self.sync(rows)
        self.decide(self.step(next_packet),lambda i:[i['suggest'][2]['projects'][0]['name'],[],i['suggest'][2]])
        self.assertEqual(phase(self.db),'done')
        users,board=self.reports(rows)
        self.assertIsNone(board)
        self.assertEqual(users['a']['topics'],[['星舟',2]])
        self.assertEqual(users['b']['topics'],[['星桥',2]])
        self.assertNotIn('星舟',str(users['b']))
        self.assertEqual(status(self.db)['companyLabels'],0)
        self.assertIsNone(self.reports(rows,public=True)[1])
        only_a=rows[:2]
        self.sync(only_a)
        self.assertEqual(self.reports(only_a,public=True)[1]['topics'],[['星舟',1]])
        self.assertIsNone(self.reports(only_a,config={'projects':[link('星舟')]},public=True)[1])

    def test_conflict_and_deleted_alias_across_messages(self):
        rows=[row(1,'星舟项目（XZ）'),row(2,'星桥项目（XZ）'),row(3,'XZ'),row(4,'XZ')]
        self.sync(rows)
        self.step(local,'all')
        before,board=self.reports(rows)
        self.assertNotIn('topics',before['a'])
        self.assertNotIn('terms',before['a'])
        self.assertIsNone(board)
        self.sync([dict(user='a',id='2',client='web_chat',deleted=True)],delta=True)
        after,board=self.reports(rows[:1]+rows[2:])
        self.assertEqual(after['a']['topics'],[['星舟',3]])
        self.assertEqual(after['a']['terms'],[['星舟',3]])
        self.assertIsNone(board)

    def test_old_filtered_project_same_snapshot_recovers_once(self):
        rows=[row(1,'核对星舟项目'),row(2,'核对星舟项目'),row(3,'再短一点')]
        with patch('memory_store.extract_for_review',extract):
            self.sync(rows)
            self.step(local,'all')
        self.assertEqual(status(self.db)['filtered'],2)
        self.sync(rows)
        self.assertEqual(status(self.db)['lastSync']['recovered'],2)
        packet=self.step(next_packet)
        self.assertEqual(len(packet['items']),1)
        self.decide(packet,lambda i:['星舟',[],dict(verbs=['核对'],projects=[link('星舟')])])
        self.assertEqual(self.reports(rows)[0]['a']['terms'],[['星舟',2]])
        self.sync(rows)
        self.assertEqual(status(self.db)['lastSync'],{'unchanged':3})

    def test_ai_unknown_name_and_exact_actions_are_not_default_candidates(self):
        rows=[row(i,'请给远帆模块去毛刺') for i in range(1,4)]
        self.sync(rows)
        packet=self.step(next_packet)
        self.assertEqual(len(packet['items'][0]['suggest']),2)
        for bad in [link('远帆','YF'),link('未提到')]:
            with self.assertRaises(ValueError):
                self.decide(packet,lambda i:[None,[],dict(projects=[bad])])
        self.decide(packet,lambda i:['模块去毛刺',[],dict(terms=['模块'],verbs=['去毛刺'],projects=[link('远帆')])])
        self.step(local,'company')
        users,_=self.reports(rows)
        self.assertEqual(dict(users['a']['terms']),{'远帆':3,'模块':3})
        self.assertEqual(users['a']['verbs'],['去毛刺'])
        self.assertEqual(self.step(revisit,'personal','hint','远帆'),1)
        self.assertEqual(status(self.db)['projectEvidence'],0)
        self.assertEqual(status(self.db)['actionEvidence'],0)

    def test_chain_manual_correction_and_ambiguous_cycle(self):
        a,b,c=link('星舟','XZ'),link('XZ','XZ-Test'),link('XZ-Test')
        self.assertEqual(merge([c,b,a]),([link('星舟','XZ','XZ-Test')],set()))
        self.assertEqual(merge([a,b,c]),merge([c,b,a]))
        self.assertEqual(merge([a,link('XZ','星舟')]),([],{'星舟','XZ'}))
        groups,ambiguous=merge([a,b,link('飞舟','XZ')])
        self.assertEqual(ambiguous,{'XZ','XZ-Test'})
        self.assertEqual({g['name'] for g in groups},{'星舟','飞舟'})
        manual=[link('测试平台','XZ')]
        resolved,conflicts=merge([a,b],manual)
        self.assertFalse(conflicts)
        self.assertIn(link('测试平台','XZ','XZ-Test'),resolved)
        self.assertEqual(manual,[link('测试平台','XZ')])

    def test_new_relation_hides_old_labels_and_ambiguous_word_picks(self):
        from memory_review import lookup
        rows=[row(1,'核对 XZ'),row(2,'核对 XZ')]
        self.sync(rows)
        self.decide(self.step(next_packet),lambda i:['XZ',[],{'terms':['XZ']}])
        self.step(local,'company')
        self.assertTrue(lookup(self.db,'topic','XZ')['matches'])
        for i,name in enumerate(('星舟','星桥'),3):
            rows.append(row(i,name+'项目（XZ）'))
            self.sync(rows[-1:],delta=True)
            self.decide(self.step(next_packet),lambda it:[name,[],it['suggest'][2]])
            self.assertFalse(lookup(self.db,'topic','XZ')['matches'])
        users,board=self.reports(rows)
        self.assertNotIn('terms',users['a'])
        self.assertNotIn('topics',users['a'])
        self.assertIsNone(board)

    def test_unnamed_project_still_has_actions_and_objects(self):
        rows=[row(i,'核对这个项目的测试数据') for i in (1,2,3)]
        self.sync(rows)
        self.decide(self.step(next_packet),lambda i:['核对测试数据',[],{'terms':['测试数据'],'verbs':['核对']}])
        self.step(local,'company')
        person=self.reports(rows)[0]['a']
        self.assertEqual(person['verbs'],['核对'])
        self.assertEqual(dict(person['terms'])['测试数据'],3)

    def test_upgrade_reopens_only_older_unhandled_alias_relations_once(self):
        rows=[row(1,'星舟简称 XZ'),row(2,'排查总线丢帧')]
        with patch('memory_store.extract_for_review',extract):
            self.sync(rows)
            self.step(local,'all')
        with self.db:
            self.db.execute("DELETE FROM meta WHERE k='projectDiscovery'")
        self.sync(rows)
        self.assertEqual(status(self.db)['lastSync']['aliasCluesReopened'],1)
        packet=self.step(next_packet)
        self.assertEqual([i['hint'] for i in packet['items']],['星舟简称 XZ'])
        self.decide(packet,lambda i:['星舟',[],i['suggest'][2]])
        self.sync(rows)
        self.assertEqual(phase(self.db),'done')
