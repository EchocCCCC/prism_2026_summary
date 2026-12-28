"""动作和对象可同时取证。示例项目名仅用于测试。"""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from text_scan import extract
from wording import Projects, review_picks


def messages(*texts):
    return [dict(user='a',id=str(i),client='web_chat',role='user',text=text,
                 ts=f'2026-05-{i:02d} 16:00:00') for i,text in enumerate(texts,1)]


class Actions(unittest.TestCase):
    project={'name':'星舟','aliases':['XZ']}

    def test_action_and_terms_have_independent_slots(self):
        choices={'terms':['扭矩','电机','台架'],'verbs':['标定','复现','回滚'],'words':['复现']}
        hint='标定电机扭矩，在台架上复现，然后回滚'
        self.assertEqual(len(list(review_picks(choices,hint))),7)
        for field in [['回滚','回滚'],['回滚','复现','标定','回滚'],['回'],['修复'],['张三']]:
            with self.assertRaises(ValueError):
                list(review_picks({'verbs':field},hint))
        with self.assertRaises(ValueError):
            list(review_picks({'verbs':['roll']},'rollback'))

    def test_contextual_new_action_only_counts_reviewed_messages(self):
        rows=messages('请去毛刺再去毛刺','请去毛刺','去毛刺工艺','请去毛刺')
        evidence={('web_chat','1'):['去毛刺'],('web_chat','2'):['去毛刺'],('web_chat','3'):[]}
        picks=dict(verbs=['去毛刺'],actionEvidence=evidence)
        self.assertNotIn('verbs',extract(rows,'a',picks=picks))
        evidence[('lark','4')]=['去毛刺']
        self.assertNotIn('verbs',extract(rows,'a',picks=picks))
        evidence[('web_chat','4')]=['去毛刺']
        self.assertEqual(extract(rows,'a',picks=picks)['verbs'],['去毛刺'])
        rows[-1]['text']='依据不足'
        self.assertNotIn('verbs',extract(rows,'a',picks=picks))

    def test_terms_and_actions_from_same_message(self):
        rows=messages(*(['帮我标定电机']*3))
        data=extract(rows,'a')
        self.assertEqual(data['verbs'],['标定'])
        self.assertEqual(data['terms'],[['电机',3]])
        for noun in ('扭矩标定','标定平台','复现步骤'):
            rows=messages(*([noun]*3))
            self.assertNotIn('verbs',extract(rows,'a'))
        for action in ('排查','核对','回滚','复现','写脚本'):
            rows=messages(*(['帮我'+action+'，谢谢']*3))
            self.assertEqual(extract(rows,'a')['verbs'],[action])

    def test_project_mask_preserves_actions_and_objects(self):
        rows=messages(*(['核对星舟项目的动力电池，XZ']*3))
        data=extract(rows,'a',lexicon={'projects':[self.project]},
                     picks={'terms':['XZ','星舟','动力电池']})
        self.assertEqual(data['verbs'],['核对'])
        self.assertEqual(dict(data['terms']),{'星舟':3,'动力电池':3})
        rows=messages(*(['复现测试平台项目']*3))
        data=extract(rows,'a',lexicon={'projects':[dict(name='复现测试平台')]})
        self.assertNotIn('verbs',data)
        self.assertEqual(data['terms'],[['复现测试平台',3]])

    def test_keep_reviewed_task_and_normalize_project_in_compound(self):
        p=Projects([self.project])
        row={'text':'请写脚本排查XZ丢帧'}
        def result(topic,reviewed=True):
            return p.resolve(row,topic,[],'XZ丢帧',[],reviewed=reviewed)
        self.assertEqual(result('排查XZ丢帧'),('排查星舟丢帧',[],None,[]))
        self.assertEqual(result('排查 XZ 丢帧'),('排查星舟丢帧',[],None,[]))
        self.assertEqual(result('写脚本'),('写脚本',[],None,[]))
        self.assertEqual(result('写脚本',False),('星舟',[],None,[]))
        public=Projects([dict(self.project,company='总线诊断')])
        self.assertEqual(public.resolve(row,'排查XZ丢帧',[],'XZ',[],reviewed=True),
                         ('排查星舟丢帧',[],'总线诊断',[]))


if __name__=='__main__':
    unittest.main()
