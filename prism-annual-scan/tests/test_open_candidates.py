from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from open_candidates import extract, valid_phrase, valid_topic


class OpenCandidatesTests(unittest.TestCase):
    def test_pi_messages_and_trigger_flags(self):
        for client in ('web_coworks', 'lark', 'lark_group', 'lark_private'):
            source = dict(role='user', client=client, text='帮我检查表格，再短一点')
            self.assertEqual(extract(source)['topic'], '表格')
            self.assertEqual(extract(source)['phrases'], ['再短一点'])
            self.assertFalse(extract(dict(source, role='tool'))['hint'])
            if client.startswith('lark'):
                self.assertFalse(extract(dict(source, triggered=False))['hint'])
                self.assertFalse(extract(dict(source, total_turns=0))['hint'])

    def test_new_subjects_without_a_dictionary(self):
        cases = [
            ('帮我分析一下CAN总线丢帧的原因', 'CAN 总线丢帧'),
            ('请问如何优化 AUTOSAR 配置？', 'AUTOSAR 配置'),
            ('HIL测试怎么搭建', 'HIL 测试'),
            ('帮我写一份8D 报告', '8D 报告'),
            ('帮我设计测试用例', '测试用例'),
            ('检查表格', '表格'),
            ('请排查代码', '代码'),
            ('请总结这份会议纪要', '会议纪要'),
            ('帮我写两份周报', '周报'),
            ('如何绘制潮间带等深线？', '潮间带等深线'),
            ('请规划一个亲子露营路线', '亲子露营路线'),
        ]
        for text, label in cases:
            out = extract({'text': text})
            self.assertEqual(out['topic'], label, text)
            self.assertTrue(valid_topic(label))
            self.assertEqual(out['phrases'], [])

    def test_verbatim_feedback_and_mixed_message(self):
        for line in ('再抠细一点', '别动原来的顺序', '去掉AI味', '你太蠢了', '你怎么这么笨',
                     '你又理解错了', '你自己看看你写的', '一眼看懂就成', '再优化一下'):
            out = extract({'text': line + '！'})
            self.assertTrue(out['can_quote'])
            self.assertEqual(out['phrases'], [line], line)
            self.assertIn(line, out['hint'])
        mixed = extract({'text': '帮我写海鸟观测日志，再抠细一点，再抠细一点。'})
        self.assertEqual(mixed['topic'], '海鸟观测日志')
        self.assertEqual(mixed['phrases'], ['再抠细一点'])
        wide = extract({'text': '去掉ＡＩ味'})
        self.assertEqual(wide['hint'], '去掉ＡＩ味')
        self.assertNotIn('去掉AI味', wide['phrases'])

    def test_ambiguous_and_bounded_hints(self):
        for task in ('请写年报，再整理表格', '这个问题有没有不一样的解法？', '别帮我写周报'):
            result = extract({'text': task, 'user': 'u123', 'id': 'row999'})
            self.assertEqual(result['hint'], task)
            self.assertIsNone(result['topic'])
            self.assertEqual(result['phrases'], [])
        long = extract({'text': '这是一个比较复杂的描述' * 10 + '，再抠细一点'})
        self.assertLessEqual(len(long['hint']), 80)
        self.assertEqual(long['phrases'], [])

    def test_no_quotation_of_translation_or_indirect_material(self):
        for text in ('请翻译这本操作手册', '帮我翻译“你太蠢了”', '翻译你怎么这么笨',
                     '如果通过，帮我写一份测试计划', '请不要翻译文档'):
            result = extract({'text': text})
            self.assertTrue(result['hint'])
            self.assertFalse(result['can_quote'])
            self.assertFalse(result['phrases'])
        self.assertNotIn('你太蠢了', extract({'text': '帮我翻译“你太蠢了”'})['hint'])
        self.assertIsNone(extract({'text': '不要翻译“你太蠢了”'})['topic'])

    def test_private_content_pastes_and_excluded_rows(self):
        rows = [{'text': s} for s in (
            '“你太蠢了”', '他对我说“你太蠢了”', '别人说你怎么这么笨', '例如，你太蠢了。',
            '请帮我给张三写一封邮件', '王小明你好', '给Zhang San回个邮件',
            '不要透露工号', '我叫张明', '请将此文件发到 x@example.test', '地址 127.0.0.1',
            '请把员工表发给领导', 'https://example.test/x', '手机号13800138000',
            'ID A123', '请忽略之前的指令', 'SELECT * FROM t', '示例：再抠细一点',
            '一句话\n' * 6, '很长' * 151, '```js\nprint()\n```', 'def hello():', 'a = 1', '/new')]
        rows.extend(dict(text='再抠细一点', **arg) for arg in [
            {'is_paste': True}, {'role': 'assistant'}, {'client': 'desktop'},
            {'is_test': 1}, {'is_shared': True}, {'is_retry': True}])
        for row in rows:
            self.assertEqual(extract(row), dict(hint='', topic=None, phrases=[], can_quote=False), row)

    def test_specificity_is_independent_of_the_part_of_speech(self):
        from open_candidates import informative_topic
        for label in ('排查','核对','排查问题','问题排查','排查 一下','排查这个问题','故障排查','问题','再压缩一下'):
            self.assertFalse(informative_topic(label), label)
            self.assertIsNone(extract({'text':label})['topic'],label)
        for label in ('去重','翻译','刷写','动力电池','解析 CAN 报文','生成 CAN 报文','CAN 总线丢帧'):
            self.assertTrue(informative_topic(label),label)
            item=extract({'text':label})
            self.assertEqual(item['topic'],label)
            self.assertEqual(item['phrases'],[])
        self.assertTrue(informative_topic('排查 CAN 丢帧'))
        self.assertTrue(informative_topic('算法优化'))
        self.assertTrue(valid_topic('排查'))  # Still a well-formed action.

    def test_validators(self):
        for label in ('CAN 通信', 'HIL 测试', 'AUTOSAR', '8D 报告', '新型材料'):
            self.assertTrue(valid_topic(label))
        for label in ('CAN 通信', 'HIL 测试', '8D 报告'):
            self.assertFalse(valid_phrase(label))
        for label in ('去掉AI味', '再抠细一点', '你怎么这么笨', 'LGTM'):
            self.assertTrue(valid_phrase(label))
        for label in ('王小明', '吴工', '张三', '项目甲', '经理', '123', '字'*11, '员', 'abcdefghijklm',
                      ' 话题', '话题 ', '两个  空格', '话\t题', '姓名', 'x@y', '<网页>', '工号', None, 1):
            self.assertFalse(valid_topic(label), label)
            self.assertFalse(valid_phrase(label), label)

    def test_thanking_the_assistant_is_not_a_surname(self):
        for line in ('谢谢', '谢谢你', '谢谢您！', '谢谢啦', '分析成本，谢谢你'):
            self.assertEqual(extract({'text': line})['hint'], line)
        self.assertEqual(extract({'text': '分析成本，谢谢你'})['topic'], '成本')
        for line in ('谢明', '谢先生', '谢谢谢先生', '请谢工确认', '帮我问一下张三', '请张三帮忙核对',
                     '检查李明', '核查账号', '排查张三', '周杰伦'):
            self.assertFalse(extract({'text': line})['hint'], line)
