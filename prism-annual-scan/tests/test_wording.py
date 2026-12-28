"""名词、项目展示权限和常用词的证据与回放。全部为虚构数据。"""
from pathlib import Path
import json
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from memory_store import connect, ingest, Reader
from memory_review import next_packet, apply, local, phase, status
from memory_render import Company, personal_extra
from text_scan import extract, DEFAULT_END
from scan import safe_text
from open_candidates import extract as identify
from wording import Projects


def message(who,i,text,day=None):
    return dict(user=who,id=f'w{i}',client='web_chat',role='user',text=text,
                ts=f'2026-06-{(day or i):02d} 16:00:00')


def repeat(text):
    return [message('a',i,text) for i in range(1,4)]


class Wording(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.state=self.root/'state'
        self.file=self.root/'sample.jsonl'
        self.project=dict(name='星舟',aliases=['星舟项目','XZ-Test'])

    def sync(self,rows,quick=False):
        self.file.write_text(''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in rows))
        with connect(self.state,create=True) as db:
            ingest(db,self.file)
            if quick:
                with db:
                    local(db,'all')
            return status(db)

    def read(self,rows,lex=None):
        profiles={}
        board=Company()
        with Reader(self.state,DEFAULT_END) as reader:
            for u in sorted({r['user'] for r in rows}):
                data=personal_extra(reader,rows,u,DEFAULT_END,lexicon=lex,company=board)['webText']
                self.assertEqual(safe_text(data,data['coverage']),data)
                profiles[u]=data
            reader.finish()
        return profiles,board.finish(5)

    def test_project_alias_without_rescan(self):
        rows=[message(str(u),i,t) for u in range(5) for i,t in enumerate(
            ['分析星舟项目数据','核对 XZ-Test 的结果','核对星舟项目和 XZ-Test','核对星舟项目'],1)]
        before=self.sync(rows,True)
        personal,company=self.read(rows,{'projects':[self.project]})
        self.assertEqual(personal['0']['topics'],[['星舟',4]])
        self.assertEqual(dict(personal['0']['terms'])['星舟'],4)
        self.assertNotIn('XZ-Test',json.dumps(personal))
        self.assertNotIn('together',personal['0'])
        self.assertIsNone(company)
        public=dict(self.project,company='仿真平台')
        users,company=self.read(rows,{'projects':[public]})
        self.assertEqual(personal,users)
        self.assertEqual(company['topics'],[['仿真平台',5]])
        self.assertNotIn('星舟',str(company))
        self.assertEqual(self.sync(rows)['estimatedTokens'],before['estimatedTokens'])

    def test_cannot_publish_names_by_threshold_or_variation(self):
        rows=[message(str(u),i,t) for u in range(5)
              for i,t in enumerate(['分析星舟数据','星舟平台','星舟'],1)]
        self.sync(rows,True)
        personal,company=self.read(rows,{'projects':[self.project]})
        self.assertIsNone(company)
        self.assertNotIn('phrases',personal['0'])
        self.assertEqual(personal['0']['topics'],[['星舟',3]])

    def test_no_blanket_relaxation(self):
        p=Projects([self.project])
        for s in ('请张三跟进星舟项目','星舟项目客户资料','项目甲','请分析另一项目',
                  'XZ-TestOther','其他项目和星舟项目','“星舟项目”','举例：星舟项目','星舟项目保密'):
            self.assertFalse(p.match({'text':s}),s)
        self.assertFalse(p.match({'text':'星舟项目','is_paste':True}))
        self.assertFalse(identify(dict(text='星舟项目'))['hint'])
        for bad in ([dict(name='张三')],[dict(name='星舟',company='客户名称')],
                    [self.project,dict(name='日轮',aliases=['xz-test'])]):
            with self.assertRaises(ValueError):
                Projects(bad)
        self.assertNotIn('terms',extract(repeat('请张三跟进星舟项目'),'a',lexicon={'projects':[self.project]}))

    def test_noun_is_not_a_catchphrase(self):
        for label in ('动力电池','扭矩控制','星舟平台','电机标定'):
            self.assertEqual(identify({'text':label})['topic'],label)
            data=extract(repeat(label),'a')
            self.assertNotIn('phrases',data)
            self.assertEqual(data['topics'],[[label,3]])
            self.assertEqual(data['terms'],[[label,3]])
            self.assertNotIn('都是怎么',data['letter'])

    def test_open_picks_are_private_and_recounted(self):
        rows=repeat('先降噪，再降噪，核对声场分布')+repeat('检查报表')
        rows=[dict(r,user='b') if i>=3 else r for i,r in enumerate(rows)]
        self.sync(rows)
        with connect(self.state) as db:
            with db:
                p=next_packet(db)
            def decide(word):
                return dict(batch=p['batch'],decisions={r['id']:(['声场分布',[],{'terms':['声场'],'words':[word]}]
                    if '声场' in r['hint'] else [None,[]]) for r in p['items']})
            for invalid in ('降','截取无依据','声场'):
                with self.assertRaises(ValueError),db:
                    apply(db,decide(invalid))
            with db:
                apply(db,decide('降噪'))
                self.assertEqual(status(db)['companyLabels'],1)
                local(db,'company')
                self.assertEqual(phase(db),'done')
        profiles,_=self.read(rows)
        self.assertEqual(profiles['a']['terms'],[['声场',3]])
        self.assertEqual(dict(profiles['a']['annualWords'])['降噪'],3)
        self.assertNotIn('声场',str(profiles['b']))
        self.assertNotIn('annualChars',profiles['a'])
        self.sync(rows[1:])
        self.assertNotIn('annualWords',self.read(rows[1:])[0]['a'])

    def test_messages_not_occurrences_and_legacy_read(self):
        rows=repeat('先核对再核对，兼容，复现')
        data=extract(rows+[rows[0]],'a')
        self.assertEqual(dict(data['annualWords']),dict(核对=3,兼容=3,复现=3))
        self.assertNotIn('annualWords',extract([dict(r,ts=rows[0]['ts']) for r in rows],'a'))
        self.assertNotIn('annualChars',data)
        self.assertNotIn('annualWords',extract(repeat('报报报'),'a'))
        self.assertEqual(safe_text(dict(coverage=3,annualChars=[['改',6]]),3)['annualChars'],[['改',6]])
        for bad in ([['改',4]],[['核对',4]],[['核对',1]],[['张三',3]],[['HIL',3],['hil',3]]):
            with self.assertRaises(ValueError):
                safe_text(dict(coverage=3,annualWords=bad),3)


if __name__=='__main__':
    unittest.main()
