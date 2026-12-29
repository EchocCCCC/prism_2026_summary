"""Run python3 -B -m unittest discover -s card -p test_card.py from the project directory."""
import json
import re
from pathlib import Path
import tempfile
import unittest
try:
    from .build import build, budget, make_card, dumps, local_preview, IMG_PLACEHOLDER, URL_PLACEHOLDER
except ImportError:
    from build import build, budget, make_card, dumps, local_preview, IMG_PLACEHOLDER, URL_PLACEHOLDER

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
        self.assertIn('用户年度心声', voice['header']['title']['content'])
        self.assertEqual(dumps(card).count('助力'), 3)
        self.assertNotIn('voice_gallery', dumps(card))
        requests = panels_in(voice)
        self.assertEqual(list(requests), ['panel_cheer_' + k for k in COMICS])
        for name, topic in zip(COMICS, ['多休几天假', 'O 社、A 社、G 社、X 社，能不能都合理引进来？', '取消额度限制']):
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

    def test_rsi_optional_and_no_return_time(self):
        d = dict(data(), gapDays=18, returnTime='2026.08.18 10:10')
        for count in (12, 0, None):
            card = make_card(dict(d, rsiFeedbackCount=count))
            text = dumps(card)
            self.assertNotIn('2026.08.18 10:10', text)
            self.assertNotIn('隔了', text)
            voice = panels_in(card['body'])['panel_voice']
            self.assertEqual('RSI 自动收集' in dumps(voice), count is not None)
            if count is not None:
                self.assertIn(str(count), voice['elements'][0]['content'])
        d.pop('rsiFeedbackCount', None)
        self.assertNotIn('RSI 自动收集', dumps(make_card(d)))
        for bad in (True, -1, '12'):
            with self.assertRaises(ValueError):
                make_card(dict(d, rsiFeedbackCount=bad))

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
        self.assertEqual(len(panels), 12)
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

    def test_word_summary(self):
        words = panels_in(make_card(data())['body'])['panel_words']
        self.assertFalse(panels_in(words))
        raw = dumps(words)
        self.assertNotIn('戒掉', raw)
        for text in ('「再短一点」', '7 条消息', '26,408 字', '1,316 字', '「帮我」开头', '只有「谢谢」'):
            self.assertIn(text, raw)

    def test_three_phrases_and_chars(self):
        d = data()
        d['webText'].pop('annualWords', None)
        d['webText'].update(phrases=[['先看结论', 20], ['继续', 12], ['换个说法', 6]],
                            annualChars=[['拆', 111], ['列', 82], ['查', 39]],
                            phrase=['先看结论', 20], annualChar=['拆', 111])
        words = panels_in(make_card(d)['body'])['panel_words']
        self.assertIn('哪四个字出现在 **20 条消息** 里？', dumps(words['header']))
        raw = dumps(words)
        for term, count in d['webText']['phrases']:
            self.assertEqual(raw.count('「'+term+'」'), 1)
            self.assertIn(f'**{count} 条消息**', raw)
        for char, count in d['webText']['annualChars']:
            self.assertEqual(raw.count(f'**{char}**  {count} 次'), 1)
        self.assertEqual(words['elements'][0]['text_size'], 'heading-2')
        self.assertEqual(len(words['elements'][3]['columns']), 3)

    def test_frequent_words_with_sayings_and_starter(self):
        d = data()
        d['webText'] = dict(coverage=d['textTotal'], phrases=[['请给SQL', 12]], starter=['帮我', 6],
                            topics=[['排查 SQL 问题', 15]], terms=[['sql', 8], ['核对', 4], ['文档', 2]],
                            annualWords=[['SQL', 23], ['核对', 8], ['复现', 3]],
                            annualChars=[['改', 41]], annualChar=['改', 41])
        sections = panels_in(make_card(d)['body'])
        words = sections['panel_words']
        self.assertIn('口头禅', dumps(words['header']))
        self.assertIn('「请给SQL」', dumps(words))
        self.assertIn('「帮我」开头', dumps(words))
        self.assertIn('常用词', dumps(words))
        self.assertNotIn('41 次', dumps(words))
        row, = [item for item in words['elements'] if item['tag'] == 'column_set']
        self.assertEqual(len(row['columns']), 3)
        for column, (label, hits) in zip(row['columns'], d['webText']['annualWords']):
            self.assertIn(label, dumps(column))
            self.assertIn(f'{hits} 条消息', dumps(column))
        topics = dumps(sections['panel_topics'])
        self.assertNotIn('核对 · 4 天', topics)
        self.assertIn('文档 · 2 天', topics)

    def test_frequent_words_long_labels_and_duplicates(self):
        d = data()
        d['webText'] = dict(coverage=d['textTotal'], terms=[['canfd', 4]],
                            annualWords=[['CAN FD', 12], ['can fd', 12], ['自动驾驶测试用例', 6],
                                         ['AUTOSAR', 4], ['超出上限', 3]])
        sections = panels_in(make_card(d)['body'])
        self.assertNotIn('panel_topics', sections)
        words = sections['panel_words']
        self.assertIn('你最常用哪些词', dumps(words['header']))
        self.assertNotIn('column_set', dumps(words))
        lines = words['elements'][0]['content'].splitlines()
        self.assertEqual(lines[0], '**常用词**')
        self.assertEqual(len(lines), 4)
        for line, (label, hits) in zip(lines[1:], [('CAN FD', 12), ('自动驾驶测试用例', 6), ('AUTOSAR', 4)]):
            self.assertIn(label, line)
            self.assertIn(f'{hits} 条消息', line)

    def test_frequent_words_skip_exact_repeats_only(self):
        d = data()
        d['webText'] = dict(coverage=d['textTotal'], phrases=[['LGTM', 6]], starter=['麻烦', 9],
                            topics=[['处理故障码', 11]],
                            annualWords=[['lgtm', 6], ['麻烦', 10], ['故障码', 12]])
        words = dumps(panels_in(make_card(d)['body'])['panel_words'])
        self.assertEqual(words.casefold().count('lgtm'), 1)
        self.assertEqual(words.count('麻烦'), 1)
        self.assertIn('故障码', words)
        self.assertIn('12 条消息', words)
        for empty in ([], [['改', 6]]):
            d['webText'] = dict(coverage=d['textTotal'], annualWords=empty, annualChar=['改', 6])
            self.assertNotIn('panel_words', panels_in(make_card(d)['body']))

    def test_expression_overlap_and_caps(self):
        d = data()
        d['webText'] = dict(coverage=100, topics=[['整理表格', 6]],
                            terms=[['sql', 5], ['SIMPLE', 3], ['Excel', 2]],
                            phrases=[['改短一点', 15], ['请给SQL', 8], ['Simple', 4], ['不展示', 3]],
                            starter=['simple', 10],
                            annualChars=[['改', 16], ['给', 9], ['写', 4], ['绘', 3]])
        panels = panels_in(make_card(d)['body'])
        topics, words = dumps(panels['panel_topics']), dumps(panels['panel_words'])
        self.assertIn('Excel · 2 天', topics)
        self.assertNotIn('sql', topics.casefold())
        self.assertNotIn('simple', topics.casefold())
        self.assertIn('网页与飞书 共 463 条，仅 100 条可分析。', words)
        self.assertIn('「请给SQL」', words)
        self.assertEqual(words.casefold().count('simple'), 1)
        self.assertIn('**写**  4 次', words)
        for text in ('开头', '不展示', '**改**', '**给**', '**绘**'):
            self.assertNotIn(text, words)

    def test_few_expressions_and_no_padding(self):
        d = data()
        d['webText'] = dict(coverage=d['textTotal'], annualChars=[['填', 4], ['拆', 3]])
        words = panels_in(make_card(d)['body'])['panel_words']
        self.assertIn('书写习惯', dumps(words['header']))
        self.assertNotIn('口头禅', dumps(words))
        self.assertEqual(len(words['elements'][0]['columns']), 2)
        d['webText'] = dict(coverage=d['textTotal'], phrases=[['继续', 4], ['继续', 4], ['再来一次', 3]])
        words = dumps(panels_in(make_card(d)['body'])['panel_words'])
        self.assertEqual(words.count('「继续」'), 1)
        self.assertIn('「再来一次」', words)
        self.assertNotIn('「再短一点」', words)
        d['webText'] = dict(coverage=d['textTotal'], phrases=[], annualChars=[])
        self.assertNotIn('panel_words', panels_in(make_card(d)['body']))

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
        details = dumps(panels['panel_people']['elements'])
        for text in ('这一时刻前后各 10 分钟', '125 位同事', '每人只算一次'):
            self.assertIn(text, details)
        record = panels['panel_record']
        gap = d['maxima'][2] - d['weeks']
        self.assertIn(f'还差 **{gap} 周** 追平公司连续使用纪录', dumps(record['header']))
        self.assertIn(f"{d['maxima'][2]} 周", dumps(record['elements']))
        details = dumps(record['elements'])
        self.assertIn(f"{d['companySize']:,} 人参与比较", details)
        for row, unit in zip(d['records'], ['条', '天', '周', '条']):
            self.assertIn(f"公司最高 {row['max']:,} {unit} · 还差 {row['gap']:,} {unit}", details)
            self.assertIn(f"超过 {row['percent']:.1f}% 的用户", details)
        self.assertIn('2 人并列第一', details)

    def test_first_visits_and_web_comparison(self):
        d = data()
        d.update(previousWeb=141, previousChat=128)
        def first():
            return dumps(panels_in(make_card(d)['body'])['panel_first'])
        details = first()
        for key, label in [('web', '网页端'), ('desktop', '桌面端'), ('lark', '飞书端')]:
            self.assertIn(f"**{d['firstByPort'][key]}**　{label}", details)
        self.assertIn('各端首次见面', details)
        self.assertIn('网页端同期　**去年 141 条 → 今年 246 条**', details)
        self.assertNotIn('网页 Chat 同期', details)
        d.pop('previousWeb')
        d.pop('firstByPort')
        self.assertNotIn('同期', first())
        self.assertIn('初次见面', first())
        self.assert_full_link_only(make_card(d), URL_PLACEHOLDER)

    def test_product_entries(self):
        targets = {
            'web': ('打开网页端', 'https://biv.uaes.com'),
            'desktop': ('下载桌面端', 'https://biv.uaes.com/customized_service/ai_platform/api/v1/prism-desktop/download/latest'),
            'lark': ('打开飞书端', 'https://applink.feishu.cn/client/bot/open?appId=cli_aac9ae68e538dbea'),
        }
        url = 'https://reports.example.test/me'
        for key, (label, target) in targets.items():
            d = data()
            d['firstByPort'][key] = None
            d.update(first=None, met=None, previousWeb=None)
            with self.subTest(key=key), tempfile.TemporaryDirectory() as out:
                card = build(d, url, banner(), out, 'img_v3_23-4', COMICS)
                raw = dumps(card)
                self.assertIn('统计期内各端首次消息', raw)
                self.assertNotIn('从未', raw)
                self.assertNotIn('callback', raw)
                buttons = [x for x in walk(card) if x.get('tag') == 'button']
                self.assertEqual([b['text']['content'] for b in buttons], ['查看完整版', label])
                self.assertEqual([b['behaviors'][0]['default_url'] for b in buttons], [url, target])
                html = (Path(out)/'card.html').read_text(encoding='utf-8')
                self.assertNotIn(url, html)
                self.assertNotIn('@entries@', html)
                self.assertEqual(re.findall(r'"default_url":"(.*?)"', html), ['full.html', target])
                buttons[1]['behaviors'][0]['default_url'] += '?redirect=example.invalid'
                with self.assertRaises(ValueError):
                    local_preview(card)

    def test_weekday_ties(self):
        d = data()
        for counts, text in [
            ([17,17,17,14,12,8,7], '周一、周二、周三 并列最多，各 17 天'),
            ([11]*7, '周一、周二、周三、周四、周五、周六、周日 并列最多，各 11 天'),
            ([1,1,0,0,0,0,0], '周一、周二 并列最多，各 1 天'),
            ([11,15,14,13,14,14,11], '周二最多，共 15 天'),
        ]:
            with self.subTest(counts=counts):
                d.update(weekdays=counts, days=sum(counts), run=1, weeks=1)
                panel = panels_in(make_card(d)['body'])['panel_clock']
                self.assertIn(text, dumps(panel))
                chart = next(x for x in walk(panel) if x.get('element_id') == 'chart_week')
                self.assertEqual(chart['chart_spec']['color'].count('#cc452a'), counts.count(max(counts)))

    def test_legacy_moment_is_not_relabelled(self):
        d = data()
        d.pop('windowSeconds')
        self.assertNotIn('位同事', dumps(make_card(d)))

    def test_rest_highlights(self):
        d = data()
        d['restPeak'] = dict(date='2026.09.12', kind='普通周末', count=12,
                             first='08:55', last='12:10', minutes=195)
        d['holidayPeak'] = dict(date='2026.10.01', kind='国庆节', count=5,
                                first='09:25', last='10:25', minutes=60)
        def rest():
            return dumps(next(x for x in make_card(d)['body']['elements'] if x.get('element_id') == 'panel_rest'))
        raw = rest()
        self.assertIn('、'.join(d['holidayNames']), raw)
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

    def test_partial_text_coverage(self):
        for legacy, coverage in [(True, 150), (False, 186), (False, 300)]:
            with self.subTest(legacy=legacy, coverage=coverage):
                d = data()
                if legacy:
                    d.pop('textTotal')
                d['webText']['coverage'] = coverage
                total = '网页 Chat 共 186' if legacy else '网页与飞书 共 463'
                sections = panels_in(make_card(d)['body'])
                flagged = {key for key, panel in sections.items() if '条可分析' in dumps(panel)}
                self.assertEqual(flagged, {'panel_words', 'panel_topics', 'panel_letter'})
                for key in flagged:
                    self.assertIn(f'{total} 条，仅 {coverage} 条可分析。', sections[key]['elements'][0]['content'])
                self.assertIn('这些消息里', dumps(sections['panel_topics']['header']))
                self.assertEqual(sections['panel_letter']['elements'][1]['content'], d['webText']['letter'])

    def test_full_text_coverage(self):
        for legacy, scope in [(False, '网页与飞书'), (True, '网页 Chat')]:
            with self.subTest(scope=scope):
                d = data()
                if legacy:
                    d.pop('textTotal')
                    d['webText']['coverage'] = d['chat']
                sections = panels_in(make_card(d)['body'])
                self.assertIn(f'{scope} · 各话题的消息数', dumps(sections['panel_topics']))
                self.assertIn(f'{scope} 输入', dumps(sections['panel_words']))
                self.assertNotIn('条可分析', dumps(sections))
                self.assertEqual(sections['panel_letter']['elements'][0]['content'], d['webText']['letter'])

    def test_text_without_web_chat(self):
        d = data()
        d.update(web=0, chat=0, lark=463, textTotal=463)
        d['webText'] = dict(coverage=463, terms=[['Excel', 5]], phrases=[['再短一点', 3]])
        sections = panels_in(make_card(d)['body'])
        for key in ('panel_topics', 'panel_words'):
            self.assertIn('统计范围为网页与飞书', dumps(sections[key]))
            self.assertNotIn('网页 Chat', dumps(sections[key]))
        d['webText']['coverage'] = 464
        self.assertNotIn('panel_words', dumps(make_card(d)))

    def test_usage_letter_without_text(self):
        d = data()
        body = '今年有 92 天收到你的消息。\n我把这几页折了个角。'
        d.update(web=0, chat=0, lark=0, desktop=d['total'], textTotal=0, webText={'letter': body})
        sections = panels_in(make_card(d)['body'])
        self.assertNotIn('panel_words', sections)
        self.assertNotIn('panel_topics', sections)
        self.assertEqual(sections['panel_letter']['elements'][0]['content'], body)

    def test_word_units(self):
        d = data()
        d['webText'].pop('phrases', None)
        d['webText'].pop('annualChars', None)
        d['webText'].pop('annualWords', None)
        d['webText'].update(phrase=['请再改改', 3], annualChar=['改', 9],
                            topics=[['改稿', 5]], terms=[['稿件', 2]])
        raw = dumps(make_card(d))
        self.assertIn('哪四个字出现在 **3 条消息** 里？', raw)
        self.assertIn('「请再改改」', raw)
        self.assertNotIn('**改**  9 次', raw)
        self.assertEqual(d['webText']['annualChar'], ['改', 9])
        self.assertIn("改稿　<font color='blue'>**5 条**", raw)
        self.assertIn('稿件 · 2 天', raw)

    def test_ten_topics(self):
        d = data()
        expected = d['webText']['topics'][:]
        self.assertEqual(len(expected), 10)
        d['webText']['topics'].append(['编写公式', 2])
        topics = panels_in(make_card(d)['body'])['panel_topics']
        self.assertIn('这一年，你常聊什么？', dumps(topics['header']))
        grid, = [item for item in topics['elements'] if item['tag'] == 'column_set']
        self.assertEqual(len(grid['columns']), 2)
        lines = [line for col in grid['columns'] for line in col['elements'][0]['content'].splitlines()]
        self.assertEqual(lines, [f"{k} <font color='blue'>**{v} 条**</font>" for k, v in expected])
        raw = dumps(topics)
        self.assertNotIn('周报 · 13 天', raw)
        self.assertEqual(raw.count('Excel'), 1)
        self.assertIn('SQL · 9 天', raw)
        self.assertNotIn('编写公式', raw)

    def test_long_topics_use_full_width(self):
        d = data()
        d['webText']['topics'][0] = ['核对不同格式的表格', 42]
        topics = panels_in(make_card(d)['body'])['panel_topics']
        self.assertNotIn('column_set', dumps(topics))
        self.assertEqual(len(topics['elements'][1]['content'].splitlines()), 10)

    def test_overlapping_words(self):
        d = data()
        d['webText'] = dict(coverage=d['textTotal'], topics=[['排查 SQL 问题', 7]],
                            terms=[['sql', 4], ['帮我', 3], ['请写', 2]],
                            starter=['帮我', 8], phrase=['请写', 6], annualChar=['帮', 12])
        panels = panels_in(make_card(d)['body'])
        self.assertNotIn('关键词出现天数', dumps(panels['panel_topics']))
        words = dumps(panels['panel_words'])
        self.assertIn('「帮我」开头', words)
        self.assertNotIn('**帮**  12 次', words)
        d['webText'] = dict(coverage=d['textTotal'], phrase=['帮我', 8], starter=['帮我', 8],
                            terms=[['帮我', 4]], annualChar=['改', 63])
        panels = panels_in(make_card(d)['body'])
        self.assertNotIn('panel_topics', panels)
        words = dumps(panels['panel_words'])
        self.assertEqual(words.count('帮我'), 1)
        self.assertIn('**改**  63 次', words)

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
        d.update(demo=False, total=1, days=1, web=0, lark=1, desktop=0, chat=0, textTotal=1,
                 run=1, first=d['yearFirst'], firstPort='飞书端', yearPort='飞书端', met=4,
                 firstByPort=dict(web=None, desktop=None, lark=d['yearFirst']),
                 previousChat=0, previousWeb=0, first100=0, last100=0, returnTime=None, gapDays=0,
                 monthCounts=[1]+[0]*11, weeks=1, burstCount=1, peakCount=1,
                 anniversary=None, restDays=0, webText={}, others=None, busiestPeople=None,
                 busiestHourPeople=None, joinedAfter=0, records=None, maxima=None,
                 companySize=None, milestone=1)
        card = make_card(d)
        raw = dumps(card)
        for item in ('500 条', '平均每天', '最晚一条', '哪天船上最热闹', '已有 0 人', '还有 0 人',
                     '又有 0 人', '网页端同期', '打开飞书端', 'panel_record', 'panel_clock', '#words'):
            self.assertNotIn(item, raw)
        for item in ('今年首条', '飞书端', 'panel_voice', '没有人比你更晚'):
            self.assertIn(item, raw)
        self.assertEqual(raw.count('open_url'), 3)
        self.assertIn('打开网页端', raw)
        self.assertIn('下载桌面端', raw)
        d.update(others=12, moment=d['yearFirst'], momentPort='飞书端')
        people = dumps(panels_in(make_card(d)['body'])['panel_people'])
        for text in (d['yearFirst'], '今年 **第一条** 消息', '这一时刻前后各 10 分钟', '12 位同事'):
            self.assertIn(text, people)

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
