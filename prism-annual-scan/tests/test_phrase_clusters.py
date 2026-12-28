"""The company counts people; each individual page counts messages."""
from pathlib import Path
import json
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from phrase_clusters import PhraseClusters
from text_scan import make_extra
from scan_io import write_json, read_json


def collect(samples):
    c = PhraseClusters()
    for i,messages in enumerate(samples):
        u = f'private-user-{i}'
        rows = [dict(user=u,id=f'private-id-{j}',client='web_chat',role='user',text=text,
                     ts=f'2026-09-{j+1:02} 11:20:05') for j,text in enumerate(messages)]
        make_extra(rows,u,phrase_sink=c.add)
    return c


class CompanyPhraseTests(unittest.TestCase):
    def test_count_distinct_people_after_clustering(self):
        c = collect([['你太蠢了！你怎么这么笨？','你太蠢了。'],['你怎么这么笨'],['你也太笨了吧'],
                     ['你真是太蠢了'],['你是不是傻'],['你又理解错了'],['你搞反了'],
                     ['“你太蠢了”'],['请翻译你怎么这么笨'],['你一点也不笨'],['例如，你太蠢了。']])
        self.assertEqual(c.finish(2),[['你太蠢了',5],['你又理解错了',2]])
        self.assertEqual(c.finish(5),[['你太蠢了',5]])
        self.assertEqual(c.finish(6),[])

    def test_review_combines_unknown_forms_by_union_only(self):
        c=collect([['你太蠢了','你真是笨到家了'],['你真是笨到家了'],['你也太笨了吧'],
                   ['你又理解错了'],['发给王经理']])
        with tempfile.TemporaryDirectory() as td:
            q=Path(td)/'candidates.json'
            path=Path(td)/'decisions.json'
            self.assertEqual(c.finish(3,review_out=q),[])
            payload=read_json(q)
            snapshot=json.dumps(payload,ensure_ascii=False)
            for item in ('private-user','private-id','2026-09-','王经理'):
                self.assertNotIn(item,snapshot)
            ids={v['text']:v['id'] for v in payload['items']}
            members=[ids['你太蠢了'],ids['你真是笨到家了']]
            group=dict(label='你太蠢了',members=members)
            review=dict(batch=payload['batch'],groups=[group])
            write_json(path,review)
            self.assertEqual(c.finish(3,review=path),[['你太蠢了',3]])
            with self.assertRaises(ValueError):
                c.finish(4,review=path)
            for bad in ([group,group], [dict(group,people=100)],
                        [dict(group,label='没出现过')], [dict(group,members=['p99999'])],
                        [dict(group,members=members*2)], [dict(group,members=[])], ['bad']):
                write_json(path,dict(review,groups=bad))
                with self.assertRaises(ValueError):
                    c.finish(3,review=path)
            write_json(path,review)
            c.add('someone-else',['再短一点'])
            with self.assertRaises(ValueError):
                c.finish(3,review=path)

    def test_unknown_text_requires_an_explicit_decision(self):
        c=collect([['你太离谱了'],['你太离谱了']])
        self.assertEqual(c.finish(2),[])
        with tempfile.TemporaryDirectory() as td:
            candidate=Path(td)/'candidate.json'
            decision=Path(td)/'decision.json'
            c.finish(2,review_out=candidate)
            review=read_json(candidate)
            self.assertEqual(review['items'][0]['suggested'],None)
            write_json(decision,dict(batch=review['batch'],groups=[dict(label='你太离谱了',members=['p1'])]))
            self.assertEqual(c.finish(2,review=decision),[['你太离谱了',2]])
