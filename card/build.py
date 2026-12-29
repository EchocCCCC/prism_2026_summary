"""Render one PRISM report into an interactive Feishu 2.0 card and its local preview."""
import argparse
import base64
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
URL_PLACEHOLDER = "https://example.invalid/replace-with-private-report"
IMG_PLACEHOLDER = "img_REPLACE_BANNER"
TITLE = "PRISM 2026 年度航海日志"
PORTS = {
    'web': ('网页端', '打开网页端', 'https://biv.uaes.com'),
    'desktop': ('桌面端', '下载桌面端', 'https://biv.uaes.com/customized_service/ai_platform/api/v1/prism-desktop/download/latest'),
    'lark': ('飞书端', '打开飞书端', 'https://applink.feishu.cn/client/bot/open?appId=cli_aac9ae68e538dbea'),
}


def validate_url(url):
    if not isinstance(url, str) or re.search(r"[\s<>\\#\x00-\x1f\x7f]", url):
        raise ValueError("请使用无片段的个人报告 HTTPS 地址。")
    u = urlsplit(url)
    if u.scheme != 'https' or not u.hostname or u.username is not None or u.password is not None:
        raise ValueError("请使用无账号密码的个人报告 HTTPS 地址。")
    if u.hostname == 'example.invalid':
        raise ValueError("请填写有效的个人报告链接，生成预览模板时可不传地址。")
    _ = u.port
    return url


def plain(s):
    """Disallow markup in all variable content sent to Feishu."""
    if (not isinstance(s, str) or len(s) > 340 or
            re.search(r"[<>\x00-\x09\x0b-\x1f\x7f\[\]{}*|`@\\]|https?://", s, re.I)):
        raise ValueError("请检查数据中是否含有未清理的长文本、外部链接或富文本。")
    return s


def validate_data(x):
    if isinstance(x, dict):
        for value in x.values():
            validate_data(value)
    elif isinstance(x, list):
        for value in x:
            validate_data(value)
    elif isinstance(x, str):
        plain(x)


def dumps(x):
    return json.dumps(x, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def budget(card):
    raw = dumps(card)
    wire = dumps(dict(receive_id='x' * 96, msg_type='interactive', content=raw))
    sizes = len(wire.encode()), raw.count('"tag":'), raw.count('"tag":"chart"')
    if sizes[0] >= 30000 or sizes[1] > 200 or sizes[2] > 5:
        raise ValueError("超过单卡预留大小，请检查报告地址长度或压缩文案。")
    return sizes


def md(content, size='normal', align='left', **kw):
    obj = dict(tag='markdown', content=content, **kw)
    if size != 'normal':
        obj['text_size'] = size
    if align != 'left':
        obj['text_align'] = align
    return obj


def emphasis(content, color='blue'):
    return f"<font color='{color}'>**{content}**</font>"


def note(content, align='left', **kw):
    return md(f"<font color='grey'>{content}</font>", 'notation', align, **kw)


def col(*items, weight=1):
    return dict(tag='column', width='weighted', weight=weight, vertical_spacing='1px',
                elements=list(items))


def grid(*cols, spacing='4px', **kw):
    return dict(tag='column_set', flex_mode='none', horizontal_spacing=spacing,
                columns=list(cols), **kw)


def kpis(pairs, size='heading-2'):
    return grid(*(col(md(emphasis(v, color), size, 'center'), note(k, 'center'))
                  for k, v, color in pairs))


def panel(key, label, title, items, color='blue'):
    return dict(tag='collapsible_panel', element_id='panel_' + key, expanded=False,
                vertical_spacing='6px',
                header=dict(title=md(f"<text_tag color='{color}'>{label}</text_tag>  {title}"),
                            padding='6px 8px',
                            icon=dict(tag='standard_icon', token='down-small-ccm_outlined')),
                padding='4px 10px 11px 10px',
                border=dict(color='grey-100', corner_radius='7px'), elements=items)


def link(title, url, primary=False):
    return dict(tag='button', text=dict(tag='plain_text', content=title), width='fill',
                type='primary_filled' if primary else 'default',
                size='medium' if primary else 'small',
                behaviors=[dict(type='open_url', default_url=url)])


def entry_links(d):
    # Old profiles without per-port data cannot tell us which ports to suggest.
    seen = d.get('firstByPort') or {}
    return {'entry_' + key: (action, url) for key, (_, action, url) in PORTS.items()
            if key in seen and seen[key] is None}


def first_visits(d):
    seen = d.get('firstByPort') or {}
    visits = []
    year_marked = False
    for key, (label, _, _) in PORTS.items():
        if not seen.get(key):
            continue
        is_first = (seen[key], label) == (d['yearFirst'], d['yearPort'])
        year_marked |= is_first
        visits.append(f"**{seen[key]}**　{label}" + (' · 今年首条' if is_first else ''))
    heading = '各端首次见面' if d.get('first') else '统计期内各端首次消息'
    items = [md(f"**{heading}**"), md('\n'.join(visits), 'notation')] if visits else []
    buttons = [dict(link(action, url), element_id=key) for key, (action, url) in entry_links(d).items()]
    if buttons:
        items.append(note('这些入口暂无记录，试试看？' if d.get('first') else '统计期内这些入口暂无记录，试试看？'))
        items.append(grid(*(col(button) for button in buttons)) if len(buttons) > 1 else buttons[0])
    return items, year_marked


def bars(key, category, labels, values, unit='条'):
    field = '消息数' if unit == '条' else '天数'
    palette = ['#cc452a' if n == max(values) else '#306db0' for n in values]
    spec = dict(type='bar', data=dict(values=[{category: k, field: v} for k, v in zip(labels, values)]),
                xField=category, yField=field, seriesField=category, color=palette,
                animation=False, legends=dict(visible=False), background='transparent',
                padding=[4, 0, 0, 0], barMaxWidth=22,
                axes=[dict(orient='bottom', tick=dict(visible=False), domainLine=dict(visible=False),
                           label=dict(style=dict(fontSize=11, fill='#516474'), autoHide=False)),
                      dict(orient='left', visible=False, min=0, nice=False, max=max(1, max(values) * 1.4))],
                label=dict(visible=len(values) <= 7 and max(values) < 10000,
                           position='top', style=dict(fontSize=11, fill='#334c60', lineWidth=0)))
    return dict(tag='chart', element_id='chart_' + key, chart_spec=spec, height='88px', preview=True)


def rest_highlight(peak, label):
    heading = f"{label}\n**{peak['date']}** · {peak['kind']} · **{peak['count']:,} 条**"
    if peak['count'] == 1:
        return md(heading + f"\n发送时间　**{peak['first']}**")
    if peak['minutes'] == 0:
        return md(heading + f"\n都发在 **{peak['first']}** 这一分钟。")
    hours, minutes = divmod(peak['minutes'], 60)
    span = ' '.join(f'{n} {unit}' for n, unit in [(hours, '小时'), (minutes, '分钟')] if n)
    return md(heading + f"\n**{peak['first']}–{peak['last']}**　首末消息相隔 **{span}**")


STORIES = {
    'holiday': ('工作强度太大了', '希望能多休几天假。', '船长举着打叉的请假单说「我只是个船长，不是董事长。我的也没批。」'),
    'models': ('想用全球旗舰模型', 'O 社、A 社、G 社、X 社，能不能都合理引进来？', '申请单上写着 O / A / G / X。船长刚盖完章，海鸥警官就到了。等一下！我说的是合理，没说合法啊！'),
    'token': ('Token 根本不够用', '强烈要求取消额度限制！', '周五 17:59，领导说「周一要用，搞个 O 家同款！」船长指着「今日额度已用完」问「这个弹窗，能给我留着吗？」'),
}
PLACEHOLDERS = {k: 'img_REPLACE_' + k.upper() for k in STORIES}


def check_keys(img_key, comic_keys):
    if comic_keys is not None and (not isinstance(comic_keys, dict) or comic_keys.keys() != STORIES.keys()):
        raise ValueError('漫画映射需要 holiday、models 和 token 三个键。')
    keys = ([] if img_key is None else [img_key]) + list((comic_keys or {}).values())
    if any(not isinstance(key, str) or key.startswith('img_REPLACE_') or
           not re.fullmatch(r'img_[A-Za-z_0-9-]{1,180}', key) for key in keys) or len(set(keys)) != len(keys):
        raise ValueError('请检查飞书图片键，每张图应分别上传。')
    return comic_keys or PLACEHOLDERS


def reply(key, title, item):
    el = panel(key, '', '', [item])
    el['header'].update(title=md(title), padding='6px 8px')
    el['padding'] = '2px 4px 6px 4px'
    return el


def voices(images, rsi_count=None):
    """Each request expands locally, with the complete comic and caption inside."""
    requests = []
    if rsi_count is not None:
        if type(rsi_count) is not int or rsi_count < 0:
            raise ValueError('RSI 自动收集的反馈条数应为非负整数。')
        requests.append(md(f"RSI 自动收集了你的 {emphasis(f'{rsi_count:,}')} 条反馈", 'notation'))
    for kind, (title, wish, alt) in STORIES.items():
        image = dict(tag='img', element_id='voice_' + kind, img_key=images[kind],
                     scale_type='fit_horizontal', corner_radius='7px', preview=True,
                     alt=dict(tag='plain_text', content=alt))
        header = f"**{title}**  <text_tag color='blue'>助力</text_tag>\n{wish}"
        request = reply('cheer_' + kind, header, image)
        request['border']['color'] = 'blue-100'
        requests.append(request)
    return panel('voice', '用户年度心声', '哪句说中了你？', requests, 'orange')


def holiday_reply(images):
    image = dict(tag='img', element_id='rest_holiday', img_key=images['holiday'],
                 scale_type='crop_top', size='68px 68px', corner_radius='6px', preview=True,
                 alt=dict(tag='plain_text', content='船长，能多放几天假吗？点图看船长的回信。'))
    picture = dict(tag='column', width='68px', elements=[image])
    caption = col(md('**船长，能多放几天假吗？**'), note('点左图看船长的回信'))
    caption.update(vertical_align='center', vertical_spacing='3px')
    return grid(picture, caption, spacing='10px', margin='4px 0px 0px 0px')


def make_card(d, url=None, img_key=None, comic_keys=None):
    validate_data(d)
    images = check_keys(img_key, comic_keys)
    url = validate_url(url) if url is not None else URL_PLACEHOLDER
    total, days, run, weeks = d['total'], d['days'], d['run'], d['weeks']
    if (total != d['web'] + d['lark'] + d['desktop'] or not 1 <= run <= days <= total
            or not 1 <= weeks <= days):
        raise ValueError('请核对三端总消息数、使用天数、连续天数和连续周数。')
    subtitle = ' · 模拟数据' if d.get('demo') else ''
    els = [
        dict(tag='img', img_key=img_key or IMG_PLACEHOLDER, scale_type='fit_horizontal',
             alt=dict(tag='plain_text', content=TITLE), margin='0px -12px 3px -12px', preview=True),
        kpis([('发出消息', f'{total:,} 条', 'red'), ('使用天数', f'{days} 天', 'blue'),
              ('最长连续使用', f'{weeks} 周', 'blue')], 'heading-1'),
        grid(*(col(note(label + f' {d[key]:,} 条', 'center'))
               for label, key in [('网页', 'web'), ('飞书', 'lark'), ('桌面', 'desktop')]),
             margin='0px 0px 3px 0px'),
        link('查看完整版', url, True)
    ]
    # A dense chronology and month-by-month counts live inside the first drawer.
    first = d.get('first')
    dates, year_marked = first_visits(d)
    trail = [] if year_marked else [(d['yearFirst'], '今年首条', d['yearPort'])]
    if first and first != d['yearFirst'] and not d.get('firstByPort'):
        trail.append((first, '初次见面', d['firstPort']))
    if d['milestone'] > 1:
        trail.append((d['moment'], f"第 {d['milestone']:,} 条", d['momentPort'] or ''))
    if trail:
        dates.append(md('\n'.join('**' + t + '**　' + what + (' · ' + value if value else '')
                                  for t, what, value in sorted(trail)), 'notation'))
    if weeks > 1 and d.get('weekStart') and d.get('weekEnd'):
        dates.append(md(f"**{d['weekStart']} — {d['weekEnd']}**\n连续 **{weeks} 周**，我们周周见。"))
    if d.get('first100') and d.get('last100'):
        dates.append(kpis([('最初 100 条用时', f"{d['first100']} 天", 'blue'),
                           ('最近 100 条用时', f"{d['last100']} 天", 'blue')], 'heading-3'))
    if d.get('previousWeb') is not None and (d['previousWeb'] or d['web']):
        dates.append(md(f"网页端同期　**去年 {d['previousWeb']:,} 条 → 今年 {d['web']:,} 条**", 'notation'))
    counts = d['monthCounts'][:int(d['end'][5:7])]
    if sum(bool(n) for n in counts) > 1:
        dates += [md(f"**{d['month']} 月** 发得最多，共 **{d['monthCount']:,} 条**。"),
                  bars('month', '月份', list(map(str, range(1, len(counts)+1))), counts)]
    title = f"我们已经认识 **{d['met']:,} 天** 了" if d.get('met') else '今年从哪儿登船？'
    els.append(panel('first', '足迹', title, dates))
    times = [md(f"最早一条　**{d['early']}**\n最晚一条　**{d['late']}**", 'notation')]
    if days > 1:
        times.insert(0, kpis([('平均每天第一条', d['avgFirst'], 'blue'), ('平均每天最后一条', d['avgLast'], 'blue')]))
    if d.get('bandCounts') and total > 1:
        times += [note('各时段的消息数 · 每 4 小时一组'),
                  bars('clock', '时段', ['0–4', '4–8', '8–12', '12–16', '16–20', '20–24'], d['bandCounts'])]
    if (d.get('peakHourDays') or 0) > 1:
        h = int(d['peakHour'][:2])
        times.append(md(f"有 **{d['peakHourDays']} 天**，你在 **{h:02}:00–{h+1:02}:00** 发过消息。"))
    if d.get('weekdays') and days > 1:
        names = ['周' + v for v in '一二三四五六日']
        peak = max(d['weekdays'])
        top = [name for name, count in zip(names, d['weekdays']) if count == peak]
        summary = ('、'.join(top) + f' 并列最多，各 {peak} 天' if len(top) > 1
                   else f'{top[0]}最多，共 {peak} 天')
        times += [md(f"按使用天数看，**{summary}**。", 'notation'),
                  bars('week', '星期', names, d['weekdays'], '天')]
    facts = [name + f" {d[key]} 天" for key, name in [('beforeNine', '09:00 前'), ('twice', '上下午都来'),
             ('daysTen', '至少发 10 条')] if d.get(key)]
    if facts:
        times.append(note(' · '.join(facts)))
    if d.get('peakWeekCount') and days > 7:
        times.append(note(f"发得最多的一周 · {d['peakWeekCount']:,} 条\n{d['peakWeekStart']} — {d['peakWeekEnd']}"))
    title = (f"有 **{d['sameDays']} 天**，你都在 **{d['sameTime']}** 找我"
             if d.get('sameDays', 0) >= 3 else '每天的第一条消息发在几点？')
    if total > 1:
        els.append(panel('clock', '习惯' if days > 1 else '时刻',
                         title if days > 1 else '第一条和最后一条在几点？', times))
    if d['restDays']:
        rows = [md(f"普通周末　**{d['weekendDays']} 天**　{d['weekendMessages']:,} 条消息\n"
                   f"节假日　　**{d['holidayDays']} 天**　{d['holidayMessages']:,} 条消息")]
        rest, holiday = d.get('restPeak'), d.get('holidayPeak')
        if rest:
            rows.append(rest_highlight(rest, '发消息最多的休息日' if d['restDays'] > 1 else '当天消息'))
        if holiday and (not rest or rest['date'] != holiday['date']):
            rows.append(rest_highlight(holiday, '发消息最多的节假日' if d['holidayDays'] > 1 else '节假日消息'))
        if d.get('holidayNames'):
            rows.insert(1, md('用过 PRISM 的假期　**' + '、'.join(d['holidayNames']) + '**', 'notation'))
        rows.append(holiday_reply(images))
        els.append(panel('rest', '假日', f"**{d['restDays']} 个休息日**，你发来 **{d['restMessages']:,} 条**", rows, 'turquoise'))
    crew = []
    # Older profiles counted a single minute. Do not relabel those figures.
    if d.get('others') and d.get('windowSeconds') == 600:
        first_message = d['milestone'] == 1
        when = d['yearFirst'] if first_message else d['moment']
        source = d.get('momentPort')
        port = '从' + source if source else ''
        number = '第一条' if first_message else f"第 {d['milestone']:,} 条"
        crew.append(md(f"**{when}**\n你{port}发来今年 **{number}** 消息。\n这一时刻前后各 10 分钟，还有 **{d['others']:,} 位同事** 给 PRISM 发了消息，每人只算一次。"))
    if d.get('busiestPeople'):
        crew.append(md(f"发消息人数最多的一天\n**{d.get('busiestDay') or ''}　{d['busiestPeople']:,} 人**"))
    if d.get('busiestHourPeople'):
        crew.append(md(f"发消息人数最多的一小时\n**{d['busiestHour']}–{int(d['busiestHour'][11:13])+1:02}:00　{d['busiestHourPeople']:,} 人**"))
    if d.get('joinedAfter') is not None:
        crew.append(note(f"你首次登船后，又有 {d['joinedAfter']:,} 人第一次用 PRISM。"
                         if d['joinedAfter'] else '截至统计日，还没有人比你更晚登船。'))
    if crew:
        if d.get('busiestPeople'):
            title = f"最热闹的一天，**{d['busiestPeople']:,} 人** 发来消息"
        elif d.get('others') and d.get('windowSeconds') == 600:
            title = '你发消息时，还有多少人也在用 PRISM？'
        else:
            title = '有多少人比你晚认识 PRISM？'
        els.append(panel('people', '同行', title, crew, 'turquoise'))
    recap = [md(f"**{d['peakDay']}**　这天发得最多，共 **{d['peakCount']:,} 条**。")]
    if d['burstCount'] >= 3:
        interval = '这段时间' if d['burstEnd'] == '24:00' else '这半小时'
        recap.append(md(f"**{d['burstStart']}–{d['burstEnd']}**\n{interval}，你发来了 **{d['burstCount']:,} 条**。"))
    title = '你发消息最多的那天'
    if d.get('maxima'):
        mine = [total, days, weeks, d['peakCount']]
        units = ['条', '天', '周', '条']
        names = ['消息总数', '使用天数', '连续使用周数', '单日最多消息']
        records = d.get('records') or [{} for _ in mine]
        if len(d['maxima']) != len(mine) or len(records) != len(mine):
            raise ValueError('公司纪录应包含消息总数、使用天数、连续周数和单日最多消息数。')
        # One pair of lines per record keeps values aligned even on narrow screens.
        for name, value, best, unit, record in zip(names, mine, d['maxima'], units, records):
            diff = best - value
            if diff < 0:
                raise ValueError('公司最高值不应小于个人值。')
            personal = f"**{name}**　{emphasis(f'{value:,} {unit}')}"
            if record.get('percent') is not None:
                personal += f"　超过 {record['percent']:.1f}% 的用户"
            comparison = f"公司最高 {best:,} {unit} · " + (f"还差 {diff:,} {unit}" if diff else "已达公司纪录")
            if (record.get('tiedFirst') or 0) > 1:
                comparison += f" · {record['tiedFirst']:,} 人并列第一"
            recap.append(md(f"{personal}\n<font color='grey'>{comparison}</font>", 'notation'))
        gap = d['maxima'][2] - weeks
        title = (f'还差 **{gap} 周** 追平公司连续使用纪录' if gap else
                 f'连续使用 **{weeks} 周**，你保持着公司纪录')
        if d.get('companySize'):
            recap.append(note(f"{d['companySize']:,} 人参与比较"))
    if d.get('maxima') or total > 1:
        els.append(panel('record', '4 项纪录' if d.get('maxima') else '纪录', title, recap, 'orange'))
    text = d.get('webText') or {}
    text_total = d.get('textTotal', d.get('chat', 0))
    if 0 < text.get('coverage', 0) <= text_total:
        scope = '网页与飞书' if 'textTotal' in d else '网页 Chat'
        els.extend(writing(text, text_total, scope))
    elif set(text) == {'letter'} and text['letter']:
        els.append(letter_panel(text['letter']))
    els.append(voices(images, d.get('rsiFeedbackCount')))
    els.append(note(f"{d['start']} — {d['end']}{subtitle}", 'center', margin='2px 0px 0px 0px'))
    obj = dict(schema='2.0', config=dict(update_multi=True, enable_forward=False,
                                        summary=dict(content=TITLE + subtitle)),
               body=dict(direction='vertical', padding='0px 12px 9px 12px', vertical_spacing='5px', elements=els))
    budget(obj)
    return obj


def topic_rows(items):
    """Keep labels and counts together, even when a long topic needs a full row."""
    def lines(rows, separator):
        return '\n'.join(f"{title}{separator}{emphasis(f'{count:,} 条')}" for title, count in rows)

    if len(items) < 4 or any(len(title) + len(f'{count:,}') > 8 for title, count in items):
        return md(lines(items, '　'))
    split = (len(items) + 1) // 2
    return grid(col(md(lines(items[:split], ' '))), col(md(lines(items[split:], ' '))), spacing='10px')


def label_key(label):
    return ''.join(label.split()).casefold()


def expressions(w, plural, single=None, *, exclude=()):
    """Use the ranked list when present, or the single entry in older reports."""
    rows = w.get(plural)
    if rows is None:
        return [w[single]] if single and w.get(single) else []
    picked, seen = [], set(exclude)
    for label, count in rows:
        key = label_key(label)
        if plural == 'annualWords' and not 2 <= len(key) <= 12:
            continue
        if key and key not in seen:
            seen.add(key)
            picked.append([label, count])
            if len(picked) == 3:
                break
    return picked


def word_rows(items):
    """Give longer labels a whole line instead of squeezing them into thirds."""
    if len(items) > 1 and all(len(word) <= 4 and hits < 1000 for word, hits in items):
        return [md('**常用词**'),
                grid(*(col(md(emphasis(word), align='center'), note(f'{hits:,} 条消息', 'center'))
                       for word, hits in items))]
    lines = [f'{word}　{emphasis(f"{hits:,} 条消息")}' for word, hits in items]
    return [md('**常用词**\n' + '\n'.join(lines))]


def letter_panel(body):
    return panel('letter', '来信', '船长留给你的一封信',
                 [md(body), note('—— PRISM 船长', 'right')], 'red')


def writing(w, text_total, scope):
    result = []
    partial = w['coverage'] < text_total
    subjects = w.get('topics', [])[:10]
    labels = [label_key(name) for name, _ in subjects]
    phrases = expressions(w, 'phrases', 'phrase')
    sayings = {label_key(text) for text, _ in phrases}
    starter = label_key(w['starter'][0]) if w.get('starter') else ''
    # Presentation only. All measurements stay in the profile and web appendix.
    used = sayings | {starter}
    covered = labels + list(used)
    # SQL still carries information inside a longer request like “请给 SQL”.
    frequent = expressions(w, 'annualWords', exclude=covered)
    chars = []
    if 'annualWords' not in w:
        chars = [(char, hits) for char, hits in expressions(w, 'annualChars', 'annualChar')
                 if not any(char.casefold() in text for text in used)]
    seen = {label_key(word) for word, _ in frequent}
    terms = []
    for word, days in w.get('terms', [])[:3]:
        key = label_key(word)
        if key not in seen and not any(key in label for label in covered):
            terms.append(f'{word} · {days} 天')
            seen.add(key)
    topics = []
    if subjects:
        topics.append(md('**各话题的消息数**' if partial else f'**{scope} · 各话题的消息数**'))
        topics.append(topic_rows(subjects))
    if terms:
        topics.append(note('关键词出现天数\n' + '　'.join(terms)))
    if w.get('topicChange'):
        topics.append(md(w['topicChange']))
    if topics:
        if not subjects and not partial:
            topics.append(note(f'统计范围为{scope}。'))
        if subjects or w.get('topicChange'):
            heading = '这些消息里，你常聊什么？' if partial else '这一年，你常聊什么？'
        else:
            heading = '这些消息里，你常提到哪些词？' if partial else '你常提到哪些词？'
        result.append(panel('topics', '话题', heading, topics))
    words = []
    if phrases:
        term, hits = phrases[0]
        length = {2: '两', 3: '三', 4: '四', 5: '五', 6: '六', 7: '七', 8: '八'}.get(len(term))
        prompt = f'哪{length}个字' if length and re.fullmatch(r'[一-鿿]+', term) else '哪句话'
        heading = f'{prompt}出现在 **{hits:,} 条消息** 里？'
        words.append(md(emphasis('「'+term+'」', 'red'), 'heading-2', 'center'))
        for text, count in phrases[1:]:
            words.append(grid(col(md(f'「{text}」'), weight=2),
                              col(md(f'**{count:,} 条消息**', align='right'))))
    elif frequent:
        heading = '你最常用哪些词？' if len(frequent) > 1 else '你最常用哪个词？'
    elif chars:
        heading = '你常写哪些字？' if len(chars) > 1 else '你常写哪个字？'
    elif starter:
        heading = '你习惯怎么开头？'
    elif w.get('characters'):
        heading = '这些消息有多少字？'
    else:
        heading = '你说过几次谢谢？'
    if frequent:
        words.extend(word_rows(frequent))
    elif chars:
        words.append(grid(*(col(md(f'**{char}**  {hits:,} 次', align='center'))
                            for char, hits in chars)))
    if w.get('characters'):
        words.append(kpis([('已分析的消息' if partial else f'{scope} 输入', f"{w['characters']:,} 字", 'blue'),
                           ('最长一条', f"{w['longest']:,} 字", 'blue')], 'heading-3')
                     if w.get('longest') else md(f"共 **{w['characters']:,} 字**。"))
    if starter and starter not in sayings:
        words.append(md(f"你有 **{w['starter'][1]:,} 条** 消息以「{w['starter'][0]}」开头。"))
    if w.get('thanks'):
        words.append(note(f"有 {w['thanks']:,} 条消息，只有「谢谢」。"))
    if words:
        if not partial and not (w.get('characters') and w.get('longest')):
            words.append(note(f'统计范围为{scope}。'))
        result.append(panel('words', '口头禅' if phrases else '书写习惯', heading, words, 'orange'))
    if w.get('letter') or w.get('oneLine'):
        result.append(letter_panel(w.get('letter') or w['oneLine']))
    if partial:
        for section in result:
            section['elements'].insert(0, note(f"{scope} 共 {text_total:,} 条，仅 {w['coverage']:,} 条可分析。"))
    return result


def local_preview(card):
    """Keep approved product entries intact; replace the private report locally."""
    allowed = {'entry_' + k: (action, url) for k, (_, action, url) in PORTS.items()}

    def local(value):
        if isinstance(value, list):
            return [local(item) for item in value]
        if not isinstance(value, dict):
            return value
        if value.get('tag') == 'button':
            title = value['text']['content']
            actions = value['behaviors']
            if len(actions) != 1 or actions[0].get('type') != 'open_url':
                raise ValueError('卡片按钮应只包含一个打开链接的动作。')
            url = actions[0]['default_url']
            if title == '查看完整版' and 'element_id' not in value:
                if url != URL_PLACEHOLDER:
                    validate_url(url)
                url = 'full.html'
            elif allowed.get(value.get('element_id')) != (title, url):
                raise ValueError('卡片入口与预设链接不匹配。')
            return dict(value, behaviors=[dict(type='open_url', default_url=url)])
        if value.get('type') == 'open_url':
            raise ValueError('卡片互动不能直接打开链接。')
        return {k: local(v) for k, v in value.items()}
    return local(card)


def build(data, url, banner_path, out_dir, img_key=None, comic_keys=None):
    """Return the native card. Offline previews open the adjacent full.html."""
    card = make_card(data, url, img_key, comic_keys)
    root = Path(out_dir)
    image = Path(banner_path).read_bytes()
    if image.startswith(b'\xff\xd8\xff'):
        mime = 'jpeg'
    elif image.startswith(b'\x89PNG\r\n\x1a\n'):
        mime = 'png'
    elif image.startswith(b'RIFF') and image[8:12] == b'WEBP':
        mime = 'webp'
    else:
        raise ValueError("请提供 PNG、JPEG 或 WebP 横幅。")
    uri = f'data:image/{mime};base64,' + base64.b64encode(image).decode('ascii')
    images = {img_key or IMG_PLACEHOLDER: uri}
    for name, key in (comic_keys or PLACEHOLDERS).items():
        content = (HERE/'images'/(name+'.jpg')).read_bytes()
        images[key] = 'data:image/jpeg;base64,' + base64.b64encode(content).decode('ascii')
    text = dumps(card)
    raw = dumps(local_preview(card)).replace('<', r'\u003c').replace('>', r'\u003e')
    preview = (HERE/'preview.html').read_text(encoding='utf-8').replace(
        '@sample@', '模拟数据' if data.get('demo') else '个人预览').replace(
        '@images@', dumps(images)).replace('@entries@', dumps(entry_links(data))).replace('@card@', raw)
    root.mkdir(parents=True, exist_ok=True)
    (root/'card.json').write_text(text + '\n', encoding='utf-8')
    (root/'card.html').write_text(preview, encoding='utf-8')
    return card


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--banner', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--url')
    parser.add_argument('--img-key')
    parser.add_argument('--comic-keys', type=Path)
    args = parser.parse_args()
    card = build(json.loads(args.data.read_text(encoding='utf-8-sig')), args.url,
                 args.banner, args.out, args.img_key,
                 json.loads(args.comic_keys.read_text(encoding='utf-8-sig')) if args.comic_keys else None)
    print("检查通过，消息大小估算 %d 字节，标签 %d 个，图表 %d 张。" % budget(card))
    if not args.url or not args.img_key or not args.comic_keys:
        print('预览模板，包含未替换的图片键或链接。')
