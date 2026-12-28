"""趋势只来自本人最终入榜的消息证据，且要求正文完整覆盖。"""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from language_trends import add_trends
from memory_render import personal_extra
from scan import DEFAULT_END, safe_text
from text_scan import make_extra


BASE = {1: 6, 3: 6, 10: 6, 12: 6}
KEYS = {'trendBase', 'topicTrends', 'phraseTrends'}


def monthly(counts):
    return [counts.get(month, 0) for month in range(1, 13)]


def rows(hits, base=BASE):
    clients = ('web_chat', 'web_coworks', 'lark_private', 'lark_group')
    result = []
    for month, total in base.items():
        for i in range(total):
            text = '帮我写周报，再短一点，再短一点' if i < hits.get(month, 0) else '谢谢'
            result.append(dict(user='u', role='user', client=clients[i % len(clients)],
                               id=str(len(result)), text=text, ts=f'2026-{month:02}-{i//2+1:02} 12:00:00'))
    # 相同消息重放、工具回复和桌面端都不进入分母。
    return result + [result[0], dict(result[0], role='tool'), dict(result[0], client='desktop')]


class Reviewed:
    def for_user(self, user, records):
        for row in records:
            topic, phrases = (('写周报', ['再短一点'] * 2) if '周报' in row['text'] else (None, []))
            yield row['ts'][:10], topic, phrases, None, []


def calculate(base, hits, end=DEFAULT_END):
    def daily(values):
        return Counter({f'2026-{m:02}-01': n for m, n in values.items()})
    data = dict(coverage=sum(base.values()), topics=[['翻译', sum(hits.values())]])
    add_trends(data, daily(base), {'翻译': daily(hits)}, {}, end)
    return data


class Trends(unittest.TestCase):
    def test_rule_and_reviewed_paths_count_messages(self):
        for direction, hits in [('up', {1:1,10:3,12:2}), ('down', {1:3,3:2,10:1}),
                                ('new', {10:3,12:2}), ('quiet', {1:3,3:2})]:
            source = rows(hits)
            direct = make_extra(source, 'u')['webText']
            reviewed = personal_extra(Reviewed(), source, 'u', DEFAULT_END)['webText']
            for mode, data in [('rule', direct), ('memory', reviewed)]:
                with self.subTest(direction=direction, mode=mode):
                    self.assertEqual(data['coverage'], 24)
                    self.assertEqual(data['trendBase'], monthly(BASE))
                    for key, label in [('topicTrends','写周报'), ('phraseTrends','再短一点')]:
                        self.assertEqual(data[key], [dict(label=label, direction=direction,
                                                         monthly=monthly(hits))])
                    self.assertEqual(safe_text(data, 24), data)
                    self.assertFalse(KEYS & safe_text(data, 25).keys())

    def test_review_exclusions_and_unranked_candidates(self):
        source = rows({10:3,12:2})
        review = {}
        make_extra(source, 'u', review_out=review)
        rejected = {key: None for key in review['groups']}
        kept = make_extra(source, 'u', review={'topics': rejected})['webText']
        self.assertNotIn('topicTrends', kept)
        self.assertIn('phraseTrends', kept)
        hidden = make_extra(source, 'u', review={'topics': rejected, 'phrase': None})['webText']
        self.assertFalse(KEYS & hidden.keys())

        class ManyLabels:
            def for_user(self, user, records):
                for r in records:
                    suffix = int(r['id']) % 11
                    high = r['ts'][5:7] in ('10', '12')
                    topic = f'研究主题{suffix:02}' if high else None
                    phrases = [f'再看看{suffix:02}'] if high else []
                    yield r['ts'][:10], topic, phrases, None, []

        many = rows({}, {1:6, 3:6, 10:33, 12:33})
        data = personal_extra(ManyLabels(), many, 'u', DEFAULT_END)['webText']
        for key, ranking in [('topicTrends','topics'), ('phraseTrends','phrases')]:
            allowed = {label for label, _ in data[ranking]}
            self.assertEqual(len(allowed), 10)
            self.assertTrue({item['label'] for item in data[key]} <= allowed)

    def test_no_trends_from_sparse_or_misleading_windows(self):
        cases = [
            ({1:5,3:6,10:6,12:6}, {10:3,12:2}),  # 起始窗口不足十二条
            ({1:12,10:6,12:6}, {10:3,12:2}),    # 起始窗口仅一个月
            ({1:6,3:6,10:6,12:5}, {1:3,3:2}),    # 末段窗口不足十二条
            (BASE, {10:6}),                       # 高侧全部发生在一个月
            (BASE, {10:2,12:2}),                  # 高侧少于五条
            (BASE, {1:2,10:3,12:2}),              # 差值不足四条
            (BASE, {1:3,3:2,10:5,12:4}),          # 占比不到两倍
            (BASE, {1:3,3:2,10:3,12:2}),          # 两侧相同
            ({1:6,3:6,10:30,12:30}, {1:2,10:4,12:4}),  # 条数变多、占比反而下降
            ({1:200,3:200,10:200,12:200}, {10:3,12:2}), # 占比差不足两个百分点
        ]
        for base, hits in cases:
            with self.subTest(base=base, hits=hits):
                self.assertFalse(KEYS & calculate(base, hits).keys())
        hits = {10:3,12:2}
        self.assertFalse(KEYS & calculate(BASE, hits, '2026-12-14').keys())
        self.assertEqual(calculate(BASE, hits, '2026-12-15')['topicTrends'][0]['direction'], 'new')
        prior = calculate({**BASE,6:1}, {**hits,6:1})
        self.assertEqual(prior['topicTrends'][0]['direction'], 'up')
        # 年初 4/200，年末 8/200。倍数、百分点差和绝对差均刚好达标。
        boundary = calculate({1:100,3:100,10:100,12:100}, {1:2,3:2,10:4,12:4})
        self.assertEqual(boundary['topicTrends'][0]['direction'], 'up')

    def test_multiple_phrases_can_overlap_but_topics_cannot(self):
        good = make_extra(rows({1:1,10:3,12:2}), 'u')['webText']
        good['phrases'].append(['别改格式', 6])
        good['phraseTrends'].append(dict(good['phraseTrends'][0], label='别改格式'))
        self.assertEqual(safe_text(good, 24), good)
        bad = deepcopy(good)
        bad['phraseTrends'][1]['label'] = bad['phraseTrends'][0]['label']
        with self.assertRaises(ValueError):
            safe_text(bad, 24)
        good['topics'].append(['写邮件', 6])
        good['topicTrends'].append(dict(label='写邮件', direction='new', monthly=monthly({10:4,12:2})))
        with self.assertRaises(ValueError):
            safe_text(good, 24)

    def test_forged_or_inconsistent_trends(self):
        good = make_extra(rows({1:1,10:3,12:2}), 'u')['webText']
        with self.assertRaises(ValueError):
            safe_text(good, 24, end='2026-12-14')
        bad_months = [
            [1] * 11, monthly({1:1,10:3,12:3}), monthly({1:-1,10:4,12:3}),
            monthly({1:True,10:3,12:2}), monthly({1:1,10:2,11:3}),
        ]
        for key in ('topicTrends', 'phraseTrends'):
            for change in [{'direction':'down'}, {'label':'没有这项'}] + [
                    {'monthly': bad} for bad in bad_months]:
                with self.subTest(key=key, change=change), self.assertRaises(ValueError):
                    altered = deepcopy(good)
                    altered[key][0].update(change)
                    safe_text(altered, 24)
        for base in ([1] * 11, monthly({1:6,3:6,10:6,12:5})):
            with self.subTest(base=base), self.assertRaises(ValueError):
                safe_text(dict(good, trendBase=base), 24)


if __name__ == '__main__':
    unittest.main()
