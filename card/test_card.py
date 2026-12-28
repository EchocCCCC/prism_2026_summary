"""Run python3 -B -m unittest discover -s card -p test_card.py from the project directory."""
import json
import re
from pathlib import Path
import tempfile
import unittest
try:
    from .build import build, budget, make_card, dumps, IMG_PLACEHOLDER, URL_PLACEHOLDER
except ImportError:
    from build import build, budget, make_card, dumps, IMG_PLACEHOLDER, URL_PLACEHOLDER

BASE = Path(__file__).resolve().parents[1]
COMICS = {name: f'img_v3_23-{index}' for index, name in enumerate(('holiday', 'models', 'token'))}
PLACEHOLDERS = {name: 'img_REPLACE_' + name.upper() for name in COMICS}


def data():
    return json.loads((BASE/'demo.json').read_text(encoding='utf-8'))


def banner():
    return BASE/'web/banner.jpg'


def walk(obj):
    if isinstance(obj, dict):
        yield obj
        for value in obj.values():
            yield from walk(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from walk(value)


def panels_in(container):
    return {p['element_id']: p for p in container['elements'] if p['tag'] == 'collapsible_panel'}


class FeishuTests(unittest.TestCase):
    def assert_full_link_only(self, card, url):
        buttons = [x for x in walk(card) if x.get('tag') == 'button']
        self.assertEqual([x['text']['content'] for x in buttons], ['查看完整版'])
        actions = [a for x in walk(card) for a in x.get('behaviors', [])]
        self.assertEqual([(a['type'], a.get('default_url')) for a in actions], [('open_url', url)])
        self.assertNotIn('callback', dumps(card))

    def assert_voice(self, card, keys):
        voice = panels_in(card['body'])['panel_voice']
        self.assertIn('用户心声', voice['header']['title']['content'])
        self.assertEqual(dumps(card).count('助力'), 3)
        self.assertNotIn('voice_gallery', dumps(card))
        requests = panels_in(voice)
        self.assertEqual(list(requests), ['panel_cheer_' + k for k in COMICS])
        for name, topic in zip(COMICS, ['多休几天假', 'ChatGPT、cl**de', '取消额度限制']):
            row = requests['panel_cheer_' + name]
            self.assertFalse(row['expanded'])
            label = row['header']['title']['content']
            self.assertIn("<text_tag color='blue'>助力</text_tag>", label)
            self.assertIn(topic, label)
            image, = row['elements']
            self.assertEqual(image['tag'], 'img')
            self.assertEqual(image['element_id'], 'voice_' + name)
            self.assertEqual(image['img_key'], keys[name])
            self.assertTrue(image['preview'])
            self.assertEqual(image['scale_type'], 'fit_horizontal')
            self.assertNotIn('size', image)
            self.assertTrue(image['alt']['content'])

    def test_message(self):
        obj = make_card(data())
        raw = dumps(obj)
        self.assertEqual(obj['schema'], '2.0')
        self.assertFalse(obj['config']['enable_forward'])
        self.assertIn(IMG_PLACEHOLDER, raw)
        self.assertIn(URL_PLACEHOLDER, raw)
        self.assert_full_link_only(obj, URL_PLACEHOLDER)
        self.assertEqual(len(panels_in(obj['body'])), 9)
        panels = [i for i in walk(obj) if i.get('tag') == 'collapsible_panel']
        self.assertEqual(len(panels), 17)
        self.assertTrue(all(not x['expanded'] and x['elements'] for x in panels))
        ids = [x['element_id'] for x in walk(obj) if 'element_id' in x]
        self.assertEqual(len(set(ids)), len(ids))
        for element_id in ids:
            self.assertRegex(element_id, r'^[A-Za-z][A-Za-z0-9_]{0,19}$')
        self.assertLess(budget(obj)[0], 30000)
        self.assertEqual(budget(obj)[2], 3)
        self.assertIn('年度航海日志', raw)

    def test_local_replies(self):
        card = make_card(data())
        self.assert_voice(card, PLACEHOLDERS)
        panels = panels_in(card['body'])
        rest = panels['panel_rest']
        self.assertFalse(panels_in(rest))
        ask, = [x for x in walk(rest) if x.get('tag') == 'img']
        self.assertEqual(ask['element_id'], 'rest_holiday')
        self.assertEqual(ask['img_key'], PLACEHOLDERS['holiday'])
        self.assertEqual((ask['scale_type'], ask['size']), ('crop_top', '68px 68px'))
        self.assertTrue(ask['preview'])
        vows = panels_in(panels['panel_words'])
        self.assertEqual(set(vows), {f'panel_vow{i}' for i in range(5)})
        for vow in vows.values():
            self.assertTrue(any(x['tag'] == 'markdown' and x['content'].strip()
                                for x in vow['elements']))

    def test_weekly_record(self):
        d = data()
        d.update(weekStart='2026.09.14', weekEnd='2026.12.20', anniversary='2026.09.22 12:20')
        elements = make_card(d)['body']['elements']
        panels = {x['element_id']: x for x in elements if x['tag'] == 'collapsible_panel'}
        kpi = next(x for x in elements if x['tag'] == 'column_set')
        self.assertIn(f"**{d['weeks']} 周**", dumps(kpi))
        self.assertNotIn('周年再会', dumps(elements))
        self.assertIn('2026.09.14 — 2026.12.20', dumps(panels['panel_first']))
        self.assertIn('最热闹的一天', dumps(panels['panel_people']['header']))
        self.assertIn('1,286 人', dumps(panels['panel_people']['header']))
        self.assertNotIn('同一分钟', dumps(panels['panel_people']['header']))
        self.assertIn('36 位同事', dumps(panels['panel_people']['elements']))
        record = panels['panel_record']
        gap = d['maxima'][2] - d['weeks']
        self.assertIn(f'还差 **{gap} 周** 追平公司连续使用纪录', dumps(record['header']))
        self.assertIn(f"{d['maxima'][2]} 周", dumps(record['elements']))

    def test_rest_highlights(self):
        d = data()
        d['restPeak'] = dict(date='2026.09.12', kind='普通周末', count=12,
                             first='08:55', last='12:10', minutes=195)
        d['holidayPeak'] = dict(date='2026.10.01', kind='国庆节', count=5,
                                first='09:25', last='10:25', minutes=60)
        def rest():
            return dumps(next(x for x in make_card(d)['body']['elements'] if x.get('element_id') == 'panel_rest'))
        raw = rest()
        for field in ('2026.09.12', '12 条', '08:55–12:10', '3 小时 15 分钟', '2026.10.01',
                      '09:25–10:25', '相隔 **1 小时**'):
            self.assertIn(field, raw)
        d['restPeak'] = d['holidayPeak']
        self.assertEqual(rest().count('2026.10.01'), 1)
        d['restPeak'].update(last='09:25', minutes=0)
        self.assertIn('这一分钟', rest())
        d['restPeak'].update(count=1)
        self.assertIn('发送时间', rest())
        self.assertNotIn('相隔', rest())

    def test_online_links(self):
        url = 'https://reports.example.test/me?year=2026&lang=zh'
        card = make_card(data(), url, 'img_v3_23-4', COMICS)
        raw = dumps(card)
        self.assertNotIn(URL_PLACEHOLDER, raw)
        self.assertNotIn('img_REPLACE_', raw)
        self.assert_full_link_only(card, url)
        self.assert_voice(card, COMICS)
        self.assertEqual(raw.count(COMICS['holiday']), 2)

    def test_partial_web_coverage(self):
        d = data()
        d['webText']['coverage'] = 150
        panels = [x for x in make_card(d)['body']['elements'] if x['tag'] == 'collapsible_panel']
        found = set()
        for panel in panels:
            key = panel['element_id']
            if key in ('panel_words', 'panel_topics', 'panel_letter'):
                self.assertIn('网页 Chat 共 186 条，仅 150 条可分析。', panel['elements'][0]['content'])
                found.add(key)
            else:
                self.assertNotIn('条可分析', dumps(panel))
        self.assertEqual(len(found), 3)
        self.assertNotIn('条可分析', dumps(make_card(data())))

    def test_word_units(self):
        d = data()
        d['webText'].update(phrase=['请再改改', 3], annualChar=['改', 9],
                            topics=[['改稿', 5]], terms=[['稿件', 2]])
        raw = dumps(make_card(d))
        self.assertIn('哪四个字，出现在你的 **3 条消息** 里？', raw)
        self.assertIn('「**改**」出现了 **9 次**', raw)
        self.assertIn("改稿　<font color='blue'>**5 条**", raw)
        self.assertIn('稿件 · 2 天', raw)

    def test_personal_only(self):
        d = data()
        d.update(demo=False, webText={}, first=None, anniversary=None, met=None,
                 restDays=0, others=None, busiestPeople=None, busiestHourPeople=None,
                 joinedAfter=None, records=None, maxima=None, companySize=None, milestone=1)
        card = make_card(d)
        raw = dumps(card)
        for item in ('模拟数据','500 条','位同事','panel_words','panel_rest','panel_letter','公司最高'):
            self.assertNotIn(item, raw)
        self.assert_full_link_only(card, URL_PLACEHOLDER)
        self.assert_voice(card, PLACEHOLDERS)

    def test_no_text_has_voice(self):
        for body in [{}, {'coverage': 1}, {'coverage': 2, 'characters': 40}]:
            d = data()
            d.update(demo=False, webText=body)
            card = make_card(d, 'https://reports.example.test/me', 'img_v3_23-4')
            self.assert_full_link_only(card, 'https://reports.example.test/me')
            self.assert_voice(card, PLACEHOLDERS)
            self.assertNotIn('panel_letter', dumps(card))

    def test_single_message(self):
        d = data()
        d.update(demo=False, total=1, days=1, web=0, lark=1, desktop=0, chat=0,
                 run=1, first=d['yearFirst'], firstPort='飞书端', yearPort='飞书端', met=4,
                 previousChat=0, first100=0, last100=0, returnTime=None, gapDays=0,
                 monthCounts=[1]+[0]*11, weeks=1, burstCount=1, peakCount=1,
                 anniversary=None, restDays=0, webText={}, others=None, busiestPeople=None,
                 busiestHourPeople=None, joinedAfter=0, records=None, maxima=None,
                 companySize=None, milestone=1)
        raw = dumps(make_card(d))
        for item in ('500 条', '平均每天', '最晚一条', '哪天船上最热闹', '已有 0 人', '还有 0 人',
                     '又有 0 人', '网页 Chat 同期', '初次见面', 'panel_record', 'panel_clock', '#words'):
            self.assertNotIn(item, raw)
        for item in ('今年首条', '飞书端', 'panel_voice', '没有人比你更晚'):
            self.assertIn(item, raw)

    def test_company_record_tie(self):
        d = data()
        d['maxima'][2] = d['weeks']
        d['records'][2].update(max=d['weeks'], gap=0)
        d['burstStart'],d['burstEnd'] = '2026.11.19 23:53', '24:00'
        raw = dumps(make_card(d))
        self.assertIn('你保持着公司纪录', raw)
        self.assertNotIn('这半小时', raw)
        self.assertNotIn('还差 **0 周**', raw)

    def test_guardrails(self):
        for url in ('javascript:void(0)', 'http://bad', 'https://x#foo',
                    'https://name:pass@reports.test', 'https://wrong url', 'https://', URL_PLACEHOLDER):
            with self.assertRaises(ValueError):
                make_card(data(), url)
        with self.assertRaises(ValueError):
            make_card(data(), img_key='test')
        with self.assertRaises(ValueError):
            make_card(data(), img_key=IMG_PLACEHOLDER)
        for bad_keys in ({'holiday': COMICS['holiday']}, dict(COMICS, models='bad'),
                         dict(COMICS, models=COMICS['token']), PLACEHOLDERS):
            with self.subTest(keys=bad_keys), self.assertRaises(ValueError):
                make_card(data(), img_key='img_v3_23-4', comic_keys=bad_keys)
        d = data()
        d['webText']['letter'] = '<a href="https://bad">bad</a>'
        with self.assertRaises(ValueError):
            make_card(d)

    def test_preview(self):
        with tempfile.TemporaryDirectory() as out:
            card = build(data(), None, banner(), out)
            self.assertEqual(card, json.loads((Path(out)/'card.json').read_text(encoding='utf-8')))
            html = (Path(out)/'card.html').read_text(encoding='utf-8')
            self.assertEqual(re.findall(r'"default_url":"(.*?)"', html), ['full.html'])
            self.assertGreaterEqual(html.count('data:image/'), 4)
            self.assertNotIn('@card@', html)
            self.assertNotIn('@images@', html)

    def test_production_links_never_enter_html(self):
        url = 'https://reports.example.test/my-logbook?year=2026&lang=zh'
        with tempfile.TemporaryDirectory() as out:
            card = build(data(), url, banner(), out, 'img_v3_23-4', COMICS)
            html = (Path(out)/'card.html').read_text(encoding='utf-8')
            wire = (Path(out)/'card.json').read_text(encoding='utf-8')
            self.assertEqual(card, json.loads(wire))
            self.assertNotIn('reports.example.test', html)
            self.assertNotIn('example.invalid', html)
            self.assertNotIn('full.html', wire)
            self.assertNotIn('img_REPLACE_', wire)
            self.assert_full_link_only(card, url)
            self.assert_voice(card, COMICS)
            urls = re.findall(r'"default_url":"(.*?)"', html)
            self.assertEqual(urls, ['full.html'])


if __name__ == '__main__':
    unittest.main()
