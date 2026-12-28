"""从三端消息元数据离线生成一位收件人的 PRISM 2026 年度统计。"""
import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
import re

from annual_stats import CLIENTS, aggregate, dateof, read, week, weekly_run
from language_trends import checked_trends, monthly
from message_flags import TEXT_CLIENTS, excluded, lark_triggered
from open_candidates import valid_phrase, valid_topic
from text_scan import EXPRESSION_LIMIT, TERM_LIMIT, TOPIC_LIMIT, proof, read_rows

ROOT = Path(__file__).resolve().parent
START, DEFAULT_END = '2026-01-01', '2026-12-22'
WINDOW_SECONDS = 600
PORTS = {'web': '网页端', 'desktop': '桌面端', 'lark': '飞书端'}
COMPANY_WORD_LIMIT = 10
PHRASE_LIMIT = 10
PROFILE_FIELDS = set("""
demo start end days total web lark desktop chat previousChat previousWeb firstByPort run runStart runEnd first firstPort
met yearFirst yearPort first100 last100 monthCounts month monthCount
months daysTen weeks weekStart weekEnd weekdays peakWeekStart peakWeekEnd peakWeekCount avgFirst avgLast early late
sameTime sameDays beforeNine twice peakHour peakHourDays hourCounts bandCounts restDays restMessages
weekends weekendDays weekendMessages holidayNames holidayDays holidayMessages restPeak holidayPeak peakDay peakCount
burstCount burstStart burstEnd milestone moment windowSeconds momentPort webText maxima companySize records
busiestDay busiestPeople busiestHour busiestHourPeople others grandTotal earlier sameDay
joinedAfter earlyPercent
""".split())


def read_profile(path):
    """读入旧版时移除已停用的再次见面数据，不写回原文件。"""
    data = read(path)
    if not isinstance(data, dict):
        raise ValueError('个人资料须是 JSON 对象。')
    data.pop('gapDays', None)
    data.pop('returnTime', None)
    return data


def validate_rsi_count(value):
    # The offline HTML reads the profile as JavaScript numbers.
    if type(value) is not int or not 0 <= value <= 2**53-1:
        raise ValueError('RSI 反馈条数须是可精确显示的非负整数，缺少数据时请省略该用户。')


def read_rsi_counts(path, end):
    """只收本期每人一条的 RSI 汇总，禁止将反馈原文带入年报。"""
    counts = {}
    for i, row in enumerate(read_rows(path), 1):
        if not isinstance(row, dict) or set(row) != {'user', 'end', 'rsiFeedbackCount'}:
            raise ValueError(f'RSI 第 {i} 条只能包含 user、end、rsiFeedbackCount 三个字段。')
        user = row['user']
        if not isinstance(user, str) or not user or user != user.strip():
            raise ValueError(f'RSI 第 {i} 条缺少合法归并代号。')
        if row['end'] != end:
            raise ValueError(f'RSI 第 {i} 条与本次年报截止日期不符。')
        if user in counts:
            raise ValueError(f'RSI 第 {i} 条用户重复。请先按反馈 ID 去重，再按用户汇总。')
        validate_rsi_count(row['rsiFeedbackCount'])
        counts[user] = row['rsiFeedbackCount']
    return counts


def events_of(path, person, end, history, include_web_regenerations=False):
    """仅保留目标范围内的必要字段。独立入口按消息 ID 分开计数。镜像在上游归回原始入口。"""
    yield from filter_events(read_rows(path), person, end, history, include_web_regenerations)


def filter_events(rows, person, end, history, include_web_regenerations=False):
    seen = {}
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError(f'第 {i} 条应为消息对象。')
        user = row.get('user')
        if row.get('client') == 'desktop' and (not user or not str(user).strip()):
            continue
        if person is not None and user != person:
            continue
        if re.fullmatch(r'/(?:new|reset|help|clear|stop)', str(row.get('text','')).strip(), re.I):
            continue
        if row.get('role', 'user') != 'user' or excluded(row, i, include_web_regenerations):
            continue
        client, mid, ts = (row.get(k) for k in ('client','id','ts'))
        if client in ('lark_group','lark_private','lark') and not lark_triggered(row, i):
            continue
        if client not in CLIENTS or not all(
            isinstance(k,str) and k.strip() and k.strip() == k for k in (user, mid, ts)
        ):
            raise ValueError(f'第 {i} 条缺少合法 user、id、ts 或 client。')
        try:
            if datetime.fromisoformat(ts).isoformat(' ') != ts or len(ts) != 19:
                raise ValueError
        except ValueError:
            raise ValueError(f'第 {i} 条请用北京时间 YYYY-MM-DD HH:MM:SS。') from None
        if ts[:10] > end or (not history and ts[:10] < START):
            continue
        key = user, client, mid
        regen = bool(row.get("is_regeneration"))
        if key in seen:
            if seen[key] != (ts, regen):
                raise ValueError(f'第 {i} 条消息与先前同一用户、入口和 ID 的时间或重新生成标记冲突。')
            continue
        seen[key] = ts, regen
        event = dict(user=user, id=mid, ts=ts, client=client)
        if regen:
            event['is_regeneration'] = True
        yield event


def company_stats(path, person, end, history, threshold, mine, nth, include_web_regenerations=False):
    daily = defaultdict(Counter)
    hours = defaultdict(set)
    first_seen = {}
    senders = set()
    center = datetime.fromisoformat(nth)
    radius = timedelta(seconds=WINDOW_SECONDS)
    left, right = (center-radius).isoformat(' '), (center+radius).isoformat(' ')
    for e in events_of(path, None, end, history, include_web_regenerations):
        ts, user = e['ts'], e['user']
        day = ts[:10]
        if history and (user not in first_seen or day < first_seen[user]):
            first_seen[user] = day
        if day < START:
            continue
        daily[user][date.fromisoformat(day)] += 1
        hours[ts[:13]].add(user)
        if left <= ts <= right:
            senders.add(user)
    info = {}
    if history and len(first_seen) >= threshold:
        if person not in first_seen:
            raise ValueError('请在同一份稳定的导出上执行统计。')
        mine_day = first_seen[person]
        early = sum(day < mine_day for day in first_seen.values())
        late = sum(day > mine_day for day in first_seen.values())
        info.update(historySize=len(first_seen), earlier=early, joinedAfter=late,
                    sameDay=len(first_seen)-early-late)
    if len(daily) < threshold:
        return info
    if person not in daily or person not in senders:
        raise ValueError("全员导出在两次读取间发生变化，请重新导出。")
    peaks = [0]*4
    ties = [0]*4
    lower = [0]*4
    counts = Counter()
    for user, days in daily.items():
        counts.update(days.keys())
        values = [sum(days.values()), len(days), weekly_run(days)[0], max(days.values())]
        if user == person and values != mine:
            raise ValueError('个人和公司样本不一致，请检查导出。')
        for i, value in enumerate(values):
            if value > peaks[i]:
                peaks[i], ties[i] = value, 1
            elif value == peaks[i]:
                ties[i] += 1
            lower[i] += int(value < mine[i])
    peak = min(counts, key=lambda d:(-counts[d], d))
    hour = min(hours, key=lambda h:(-len(hours[h]), h))
    info.update(size=len(daily), maxima=peaks, lower=lower, ties=ties,
                busiestDay=dict(when=peak.isoformat(), people=counts[peak]),
                busiestHour=dict(when=hour+':00', people=len(hours[hour])),
                milestoneWindow=dict(when=nth, people=len(senders)))
    return info


def rate(low, size):
    # 向下保留一位，避免四舍五入得到“超过 100%”。
    return (1000*low//size)/10


def company_fields(info, mine, threshold, history):
    size = info.get('size', 0)
    eligible = size >= threshold
    grand = info.get('historySize', 0)
    show_history = history and grand >= threshold
    def slot(key):
        data = info.get(key, {})
        if not eligible or data.get('people', 0) < threshold:
            return None, None
        return data['when'].replace('-', '.'), data['people']
    busiest_day, day_people = slot('busiestDay')
    busiest_hour, hour_people = slot('busiestHour')
    _, window_count = slot('milestoneWindow')
    records = None
    if eligible:
        records = [dict(value=value, max=highest, participants=size, tiedFirst=tied,
                        gap=highest-value, percent=rate(low, size))
                   for value, highest, tied, low in zip(mine, info['maxima'], info['ties'], info['lower'])]
    return dict(
        maxima=info.get('maxima') if eligible else None,
        companySize=size if eligible else None, records=records,
        busiestDay=busiest_day, busiestPeople=day_people,
        busiestHour=busiest_hour, busiestHourPeople=hour_people,
        others=window_count-1 if window_count is not None else None,
        grandTotal=grand if show_history else None,
        earlier=info['earlier'] if show_history else None,
        sameDay=info['sameDay'] if show_history else None,
        joinedAfter=info['joinedAfter'] if show_history else None,
        earlyPercent=rate(info['joinedAfter'], grand) if show_history else None,
    )


def company_label(category, label):
    """公司展示仅接受审核后的短标签，个人统计中允许的格式更宽。"""
    if category == 'topics':
        return valid_topic(label)
    # 允许技术缩写作为话题。公司口头禅至少含一个汉字，避免发布纯英文标识。
    return category == 'phrases' and valid_phrase(label) and bool(re.search('[一-鿿]', label))


def verify_company_language(group, size):
    if not isinstance(group,dict) or set(group) != {'people','threshold','topics','phrases'}:
        raise ValueError('全员词云只接受人数、展示门槛、话题与口头禅。')
    people, minimum = group['people'], group['threshold']
    if (any(type(n) is not int for n in (size,people,minimum))
            or not 1 <= minimum <= people <= size):
        raise ValueError('全员词云的门槛、正文覆盖人数与公司人数不一致。')
    for key in ('topics','phrases'):
        words = group[key]
        if not isinstance(words,list) or len(words)>COMPANY_WORD_LIMIT:
            raise ValueError(f'全员词云每类最多 {COMPANY_WORD_LIMIT} 项。')
        seen = set()
        for pair in words:
            if (not isinstance(pair,list) or len(pair)!=2 or not company_label(key,pair[0])
                    or pair[0] in seen or type(pair[1]) is not int or not minimum<=pair[1]<=people):
                raise ValueError('请核对全员词云的标签、重复项与人数，勿包含敏感信息。')
            seen.add(pair[0])
        if words != sorted(words,key=lambda pair:(-pair[1],pair[0])):
            raise ValueError('全员词云按人数降序排列，同人数时按标签升序。')
    if not group['topics'] and not group['phrases']:
        raise ValueError('无可展示内容时应省略全员词云。')


def safe_text(source, chat, end=DEFAULT_END):
    """只转发已审核的摘要字段。不得在 extra 中放入用户原话或自由文本草稿。"""
    if not source:
        return {}
    number = lambda n: type(n) is int and n >= 0
    n = source.get('coverage')
    if not number(n) or n > chat:
        raise ValueError('正文覆盖数超出可取正文的网页和飞书消息数。')
    if not n:
        if any(k in source for k in ('phrases','phrase','annualChars','annualChar','annualWords')):
            raise ValueError('没有可用正文时不能提供口头禅、常用词或常用字。')
        return {}
    result = dict(coverage=n)
    def label(v):
        return isinstance(v, str) and re.fullmatch(r'[\w .+#-]{1,24}', v) and v.strip()
    def pair(v):
        return isinstance(v,list) and len(v)==2 and label(v[0]) and number(v[1])
    for k in ('characters','longest','short','long','english','shorter','detail','polite','thanks'):
        if number(source.get(k)):
            result[k] = source[k]
    for k in ('starter','phrase','format','months','annualChar'):
        if pair(source.get(k)):
            result[k] = source[k]
    for k, limit in (('terms', TERM_LIMIT), ('topics', TOPIC_LIMIT)):
        values = [v for v in source.get(k, []) if pair(v)][:limit]
        if values:
            result[k] = values
    verbs = [v for v in source.get('verbs', []) if label(v)][:3]
    if verbs:
        result['verbs'] = verbs
    t = source.get('together')
    if isinstance(t,list) and len(t)==3 and label(t[0]) and label(t[1]) and number(t[2]):
        result['together'] = t
    for k, cap in [('oneLine',90), ('topicChange',90), ('letter',200)]:
        v = source.get(k)
        if isinstance(v,str) and v.strip() and len(v)<=cap and not re.search(
                r'[<>@\x00-\x09\x0b-\x1f]|https?://|\d{7,}',v):
            result[k] = v.strip()
    # Keep legacy profiles intact. In newer profiles the singular field is an alias,
    # never a second observation. Preserve the order chosen in the review.
    for plural, key, title, pattern, limit in (
            ('phrases','phrase','口头禅',r'[一-鿿A-Za-z0-9]{1,12}',PHRASE_LIMIT),
            ('annualChars','annualChar','常用字',r'[一-鿿]',EXPRESSION_LIMIT)):
        if plural not in source and key not in source:
            continue
        items = source[plural] if plural in source else [source[key]]
        if not isinstance(items,list) or not 1 <= len(items) <= limit:
            raise ValueError(f'{title}需提供 1 至 {limit} 项，缺少候选时省略该字段。')
        if not all(pair(v) and re.fullmatch(pattern,v[0]) and v[1]>=3 for v in items):
            raise ValueError(f'{title}标签无效或计数未达 3。')
        if len({s for s,_ in items}) != len(items):
            raise ValueError(f'{title}不能重复。')
        if key in source and result.get(key) != items[0]:
            raise ValueError(f'{title}首项与单项字段不一致。')
        if key=='phrase' and any(count>n for _,count in items):
            raise ValueError('口头禅消息条数超出正文覆盖数。')
        if key=='annualChar' and (n < 2 or ('characters' in result and
                                          sum(c for _,c in items) > result['characters'])):
            raise ValueError('常用字计数超出可分析范围。')
        if plural in source:
            result[plural] = items
    if 'annualWords' in source:
        from wording import word_ok
        words=source['annualWords']
        if (not isinstance(words,list) or not 1<=len(words)<=EXPRESSION_LIMIT or
                not all(pair(v) and word_ok(v[0]) and 3<=v[1]<=n for v in words) or
                len({v[0].replace(' ','').casefold() for v in words})!=len(words)):
            raise ValueError('常用词需为 1 至 3 个不同的完整词，命中消息数为 3 至正文覆盖数。')
        result['annualWords']=words
        result.pop('annualChars',None)
        result.pop('annualChar',None)
    for k in ('short','long','english','shorter','detail','polite','thanks'):
        if result.get(k, 0) > n:
            raise ValueError('消息分类条数超出正文覆盖数。')
    if (result.get('short', 0) + result.get('long', 0) > n
            or any(result.get(k, [None, 0])[1] > n for k in ('starter','format'))
            or result.get('months', ['',0])[1] > min(12, n)
            or result.get('together', ['','',0])[2] > n
            or sum(v for _,v in result.get('topics', [])) > n
            or any(v > n for _,v in result.get('terms', []))):
        raise ValueError('网页话题、短句或关键词的数量超出可分析范围。')
    if 'characters' in result and result.get('longest',0)>result['characters']:
        raise ValueError('网页字数统计不一致。')
    if n == chat:
        result.update(checked_trends(source, result, end))
    return result


def scoped_text(source, chat, end=DEFAULT_END):
    """正文只覆盖部分消息时，保留样本计数，不外推全年或上下半年。"""
    result = safe_text(source, chat, end)
    if not result or result['coverage'] == chat:
        return result
    result.pop('topicChange', None)
    for field in ('letter', 'oneLine'):
        result.pop(field, None)
    topics = result.get('topics', [])
    terms = result.get('terms', [])
    phrase = result['phrases'][0] if 'phrases' in result else result.get('phrase')
    if topics:
        name, count = topics[0]
        result['oneLine'] = f'这几页里，有 {count} 条消息聊到了「{name}」。'
        notes = [f'翻开这几页，我先想起咱们聊过的「{name}」。']
    elif terms:
        name, days = terms[0]
        result['oneLine'] = f'这几页里，有 {days} 天都提到了「{name}」。'
        notes = [f'翻开这几页，我好几次看到了「{name}」。']
    elif phrase:
        result['oneLine'] = f'这几页里，我记住了你说的「{phrase[0]}」。'
        notes = [f'翻开这几页，「{phrase[0]}」这句话我还记得。']
    else:
        return result
    if phrase and (topics or terms):
        notes.append(f'你说过几次「{phrase[0]}」，我也把它抄在了页边。')
    elif len(topics) > 1:
        notes.append(f'再翻一页，还能看到「{topics[1][0]}」。')
    notes.append('下回有事，来敲敲船舱的门。也盼你有空的时候，能吹一会儿海风。')
    result['letter'] = '\n'.join(notes)
    return result


def day(value):
    return value.strftime('%Y.%m.%d')


def moment(e):
    return e['ts'][:16].replace('-', '.')


def settings(calendar, end, threshold):
    if date.fromisoformat(end).isoformat()!=end or not end.startswith('2026-'):
        raise ValueError('截止日期须在 2026 年内。')
    if type(threshold) is not int or threshold < 1:
        raise ValueError('展示人数下限须为正整数。')
    cal = read(calendar or ROOT/'calendar_2026.json')
    if not all(isinstance(name,str) and re.fullmatch(r'[\w ·]{1,24}', name)
               for name in cal['holidays'].values()):
        raise ValueError('请使用简短的节假日名称。')
    return cal


def make_data(events=None, user=None, extra=None, company=False, full_history=False,
              calendar=None, end=DEFAULT_END, threshold=5, demo=False, include_web_regenerations=False,
              rsi=None):
    if demo:
        if any(x is not None for x in (events, user, extra, calendar, rsi)) or company or full_history or include_web_regenerations or end != DEFAULT_END:
            raise ValueError('--demo 仅用于独立模拟，不能混入其他输入。')
        events = ROOT/'fixtures/events.json'
        extra = ROOT/'fixtures/extra.json'
        user = 'demo'
        full_history = True
    if not events or not isinstance(user,str) or not user.strip():
        raise ValueError('请同时提供 --events 和 --user，或单独使用 --demo。')
    cal = settings(calendar, end, threshold)
    personal = list(events_of(events,user,end,full_history,include_web_regenerations))
    attrs = read(extra) if extra else None
    # 手动传入随包样本也沿用模拟标记，不自动开启历史或公司统计。
    is_sample = demo or any(ROOT/'fixtures' in Path(p).resolve().parents
                            for p in (events, extra, rsi) if p is not None)
    profile = profile_from_rows(personal, user, cal, end, full_history, attrs, is_sample,
                                threshold, company_path=events if company else None, demo=demo,
                                include_web_regenerations=include_web_regenerations)
    if rsi is not None:
        counts = read_rsi_counts(rsi, end)
        if user in counts:
            profile['rsiFeedbackCount'] = counts[user]
    return profile


def profile_from_rows(personal, user, cal, end, full_history, attrs, is_sample,
                      threshold, company_path=None, demo=False, include_web_regenerations=False):
    s = aggregate(personal, user, cal, end=end)
    if s is None:
        raise ValueError('该用户在统计期内没有有效消息。')
    eligible = [r for r in personal if r['client'] in TEXT_CLIENTS
                and not r.get('is_regeneration') and r['ts'][:10] >= START]
    if attrs is not None:
        if not isinstance(attrs, dict) or attrs.get('user') != user or attrs.get('end') != end:
            raise ValueError('附加汇总与当前用户或统计截止日期不符。')
        if not isinstance(attrs.get('webText'), dict):
            raise ValueError('正文汇总缺少 webText。')
        if not demo:
            supplied = attrs.get('webProof')
            expected = attrs['webText'].get('coverage', 0)
            actual = {proof(row) for row in eligible}
            if (not isinstance(supplied,list) or type(expected) is not int or len(supplied)!=expected
                    or not all(isinstance(v,str) for v in supplied)
                    or len(set(supplied))!=expected or not set(supplied)<=actual):
                raise ValueError('正文与消息元数据未对齐，请用本批数据重新生成含 webProof 的汇总。')
    else:
        attrs = {}
    text = scoped_text(attrs.get('webText'), len(eligible), end)
    if 'trendBase' in text and text['trendBase'] != monthly(Counter(r['ts'][:10] for r in eligible)):
        raise ValueError('每月正文覆盖数与同期可分析消息的日期不符。')
    first, jan, nth = s['first'], s['yearFirst'], s['nth']
    run_len, start, finish = s['dailyRun']
    weeks, week_start, week_finish = s['weeklyRun']
    mine = [s['total'], s['days'], weeks, s['count']]
    group = attrs['community'] if demo else {}
    if company_path is not None:
        group = company_stats(company_path, user, end, full_history, threshold, mine, nth['ts'], include_web_regenerations)
    bn, bt, et = s['burst']
    rest, weekend, holiday = (s['calendar'][k] for k in ('rest', 'regular', 'holiday'))
    labels = s['labels']
    first_by_label = {}
    previous_web = previous_chat = 0
    previous_end = '2025'+end[4:]
    for event in personal:
        label, ts = CLIENTS[event['client']], event['ts']
        if label not in first_by_label or ts < first_by_label[label]['ts']:
            first_by_label[label] = event
        if full_history and label == PORTS['web'] and '2025-01-01' <= ts[:10] <= previous_end:
            previous_web += 1
            if event['client'] == 'web_chat' and not event.get('is_regeneration'):
                previous_chat += 1
    result = dict(
        demo=is_sample, start=day(s['start']), end=day(s['end']), days=s['days'], total=s['total'],
        web=labels['网页端'], lark=labels['飞书端'], desktop=labels['桌面端'],
        chat=s['chat'], textTotal=len(eligible), previousChat=previous_chat if full_history else None,
        previousWeb=previous_web if full_history else None,
        firstByPort={key: moment(first_by_label[label]) if label in first_by_label else None
                     for key, label in PORTS.items()},
        run=run_len, runStart=day(start), runEnd=day(finish),
        first=moment(first) if full_history else None,
        firstPort=CLIENTS[first['client']] if full_history else None,
        met=(s['end'] - dateof(first)).days + 1 if full_history else None,
        yearFirst=moment(jan), yearPort=CLIENTS[jan['client']],
        first100=s['first100'], last100=s['last100'], monthCounts=s['monthCounts'],
        month=s['month'][0], monthCount=s['month'][1], months=s['months'],
        daysTen=s['daysTen'], weeks=weeks, weekdays=s['weekdayDays'],
        weekStart=day(max(week_start, s['start'])),
        weekEnd=day(min(week_finish+timedelta(days=6), s['end'])),
        peakWeekStart=day(s['peakWeek'][0]),peakWeekEnd=day(s['peakWeek'][1]),
        peakWeekCount=s['peakWeek'][2],
        avgFirst=s['avgFirst'], avgLast=s['avgLast'], early=moment(s['early']), late=moment(s['late']),
        sameTime=s['sameTime'][0], sameDays=s['sameTime'][1],
        beforeNine=s['beforeNine'], twice=s['twice'], peakHour='%02d:00'%s['peakHour'][0],
        peakHourDays=s['peakHour'][1], hourCounts=s['hourCounts'], bandCounts=s['bandCounts'],
        restDays=rest[0], restMessages=rest[1], weekends=s['calendar']['weekends'],
        weekendDays=weekend[0], weekendMessages=weekend[1], holidayNames=list(s['calendar']['names']),
        holidayDays=holiday[0], holidayMessages=holiday[1],
        restPeak=s['calendar']['restPeak'], holidayPeak=s['calendar']['holidayPeak'],
        peakDay=day(s['most']), peakCount=s['count'],
        burstCount=bn, burstStart=bt.strftime('%Y.%m.%d %H:%M'),
        burstEnd=et.strftime('%H:%M') if bt.date() == et.date() else '24:00',
        milestone=s['milestone'], moment=moment(nth), windowSeconds=WINDOW_SECONDS,
        momentPort=None if s['tied'] else CLIENTS[nth['client']],
        webText=text,
        **company_fields(group,mine,threshold,full_history)
    )
    if demo and 'rsiFeedbackCount' in attrs:
        validate_rsi_count(attrs['rsiFeedbackCount'])
        result['rsiFeedbackCount'] = attrs['rsiFeedbackCount']
    if demo and 'companyLanguage' in attrs:
        language = attrs['companyLanguage']
        verify_company_language(language, group['size'])
        filtered = {key:[row for row in language[key] if row[1]>=threshold]
                    for key in ('topics','phrases')}
        if any(filtered.values()):
            result['companyLanguage'] = dict(language,threshold=threshold,**filtered)
    return result


def verify_records(data):
    """个人指标、公司最高和差值各有展示入口，发布前核对同一组数字。"""
    records, maxima, size = data['records'], data['maxima'], data['companySize']
    if records is None:
        if any(v is not None for v in (maxima, size, data['others'])):
            raise ValueError('缺少公司纪录时，公司最高值、同期人数和窗口人数应同时为空。')
        return
    keys = {'total': '消息总数', 'days': '使用天数', 'weeks': '最长连续使用周数', 'peakCount': '一天最多消息数'}
    if (not isinstance(records, list) or len(records) != len(keys)
            or not isinstance(maxima, list) or len(maxima) != len(keys)
            or type(size) is not int or size < 1):
        raise ValueError('请核对四项公司纪录、最高值和同期参与人数。')
    others = data['others']
    if others is not None and (type(others) is not int or not 0 <= others < size):
        raise ValueError('这一时刻的同事人数应从同期参与人数中扣除本人。')
    shape = {'value','max','participants','tiedFirst','gap','percent'}
    for key, record, highest in zip(keys, records, maxima):
        value = data[key]
        if (not isinstance(record, dict) or set(record) != shape
                or any(type(record[k]) is not int for k in shape - {'percent'})
                or type(value) is not int or type(highest) is not int or not 1 <= value <= highest
                or record['value'] != value or record['max'] != highest
                or record['gap'] != highest-value or record['participants'] != size
                or not 1 <= record['tiedFirst'] <= size
                or type(record['percent']) not in (int, float) or not 0 <= record['percent'] < 100):
            raise ValueError(f'请核对公司纪录「{keys[key]}」的个人值、最高值、差值、人数和百分比。')


def verify_profile(data):
    if (type(data.get('windowSeconds')) is not int or data['windowSeconds'] != WINDOW_SECONDS
            or not {'firstByPort','previousWeb'} <= data.keys()):
        raise ValueError('个人资料版本或统计口径不匹配。旧版无法还原三端首次、网页同期和前后各 10 分钟的人数，请用新版 scan.py 或 batch.py 重新扫数。')
    if type(data.get('demo')) is not bool or set(data) - {'companyLanguage','rsiFeedbackCount','textTotal'} != PROFILE_FIELDS:
        raise ValueError('需要本包 scan.py 生成的完整个人资料，不能加入额外标识或正文。')
    if 'rsiFeedbackCount' in data:
        validate_rsi_count(data['rsiFeedbackCount'])
    # 旧资料只有网页 Chat，不能从端总量反推其余正文的有效条数。
    eligible = data.get('textTotal', data['chat'])
    if (any(type(data[k]) is not int or data[k] < 0 for k in ('chat','web','lark','desktop','total'))
            or data['total'] != data['web'] + data['lark'] + data['desktop']
            or type(eligible) is not int or data['chat'] > data['web']
            or not data['chat'] <= eligible <= data['web'] + data['lark']
            or ('textTotal' in data and eligible < data['chat'] + data['lark'])):
        raise ValueError('请核对三端总数、网页 Chat 和可取正文的消息条数。')
    text = data['webText']
    # 只有最终副本允许纯统计信。原始 --extra 与 scoped_text 仍要求正文证据。
    if isinstance(text, dict) and set(text) == {'letter'}:
        letter = text['letter']
        if (not isinstance(letter, str) or not 1 <= len(letter) <= 140
                or not letter.strip() or letter != letter.strip()
                or re.search(r'[<>\x00-\x09\x0b-\x1f\x7f\[\]{}*|\x60@\\「」]|https?://|\d{7,}', letter, re.I)):
            raise ValueError('纯统计回信只能是无引语的短文本。')
    elif safe_text(text, eligible, str(data['end']).replace('.', '-')) != text:
        raise ValueError('请核对正文汇总和回信，去除未审核字段。')
    if 'trendBase' in text and any(n > total for n, total in zip(text['trendBase'], data['monthCounts'])):
        raise ValueError('每月正文覆盖数不能超过同月全部消息数。')

    def parse_day(value):
        day = datetime.strptime(value, '%Y.%m.%d').date()
        if value != day.strftime('%Y.%m.%d'):
            raise ValueError('日期请使用 YYYY.MM.DD。')
        return day

    begin, end, first, last = (parse_day(data[k]) for k in ('start','end','weekStart','weekEnd'))
    history = data['first'] is not None
    ports = data['firstByPort']
    if not isinstance(ports, dict) or set(ports) != set(PORTS):
        raise ValueError('三端首次使用时间需分别提供 web、desktop、lark。')
    for key, value in ports.items():
        if value is None and data[key] == 0:
            continue
        if not isinstance(value, str) or not re.fullmatch(r'\d{4}\.\d{2}\.\d{2} (?:[01]\d|2[0-3]):[0-5]\d', value):
            raise ValueError('首次使用时间请使用 YYYY.MM.DD HH:mm，没有记录时请填 null。')
        port_date = parse_day(value[:10])
        if (port_date > end or (not history and port_date < begin)
                or (data[key] == 0 and port_date >= begin)):
            raise ValueError('请核对三端首次使用时间、统计区间和条数。')
    oldest = min((v for v in ports.values() if v is not None), default=None)
    if oldest != (data['first'] if history else data['yearFirst']):
        raise ValueError('三端首次使用时间与最早一条消息不符。')
    previous = data['previousWeb'], data['previousChat']
    if ((history and (any(type(n) is not int for n in previous) or not 0 <= previous[1] <= previous[0]))
            or (not history and previous != (None, None))):
        raise ValueError('请用同一批完整历史核对去年同期网页和网页 Chat 条数。')
    if (not begin <= first <= last <= end or (first != begin and first.weekday() != 0)
            or (last != end and last.weekday() != 6) or type(data['weeks']) is not int
            or data['weeks'] != (week(last)-week(first)).days//7+1):
        raise ValueError('请核对连续使用周数和首末周的日期范围。')
    for key in ('rest','holiday'):
        peak, count = data[key+'Peak'], data[key+'Messages']
        if peak is None and count == 0:
            continue
        if (not isinstance(peak,dict) or set(peak) != {'date','kind','count','first','last','minutes'}
                or not begin <= parse_day(peak['date']) <= end
                or not re.fullmatch(r'[\w ·]{1,24}', peak['kind'])
                or type(peak['count']) is not int or not 1 <= peak['count'] <= count
                or type(peak['minutes']) is not int or peak['minutes'] < 0
                or any(not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', peak[t]) for t in ('first','last'))):
            raise ValueError('请核对休息日和假期中消息最多一天的日期、类别、条数及时间。')
        start_time, end_time = (datetime.strptime(peak[t], '%H:%M') for t in ('first','last'))
        if (end_time-start_time).total_seconds() != 60*peak['minutes'] or (
                peak['count'] == 1 and peak['minutes'] != 0):
            raise ValueError('休息日和假期的时间跨度须与当天首末消息一致。')
    verify_records(data)
    if 'companyLanguage' in data:
        verify_company_language(data['companyLanguage'], data['companySize'])
    for k, value in data.items():
        if k not in ('records','webText','companyLanguage','restPeak','holidayPeak','firstByPort') and (isinstance(value,dict) or
                isinstance(value,list) and any(isinstance(v,(dict,list)) for v in value)):
            raise ValueError('请勿把原始消息或其他嵌套对象放入个人资料。')
    if (len(data['monthCounts']) != 12 or len(data['weekdays']) != 7 or
            sum(data['monthCounts']) != data['total'] or sum(data['weekdays']) != data['days']):
        raise ValueError('请核对每月消息总量和每周使用天数。')


def main():
    import os
    from scan_io import reject_aliases, write_json
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument('--events',help='JSON 数组或 JSONL 消息元数据')
    p.add_argument('--user',help='归并后的个人代号')
    p.add_argument('--extra',help='同一用户同一时段的正文分析结果')
    p.add_argument('--rsi',help='可选的同期 RSI 个人反馈条数，JSON 数组或 JSONL')
    p.add_argument('--calendar',help='公司日历 JSON')
    p.add_argument('--end',default=DEFAULT_END,help='截止日期，含当天')
    p.add_argument('--threshold',type=int,default=5,help='公司汇总的最低展示人数')
    p.add_argument('--include-web-regenerations',action='store_true',help='将明确标记的网页手动重新生成计入元数据，不重复统计输入正文')
    p.add_argument('--company',action='store_true',help='确认输入为公司全员数据')
    p.add_argument('--full-history',action='store_true',help='确认输入包含完整历史')
    p.add_argument('--demo',action='store_true',help='单独使用内置模拟数据')
    p.add_argument('--output',type=Path,required=True,help='个人报告 JSON')
    a = vars(p.parse_args())
    target = a.pop('output')
    try:
        inputs = [a['events'], a['extra'], a['rsi'], a['calendar'] or ROOT/'calendar_2026.json']
        if a['demo']:
            inputs.extend([ROOT/'fixtures/events.json', ROOT/'fixtures/extra.json'])
        reject_aliases(inputs, [target])
        data = make_data(**a)
        write_json(target, data)
        print(f"网页与飞书正文覆盖 {data['webText'].get('coverage',0)}/{data['textTotal']} 条。")
        if a['company'] and data['records'] is None:
            print("当前人数未达到公司展示门槛，已省略同期纪录。")
    except (ValueError, OSError) as e:
        p.error(str(e))
    except (TypeError, AttributeError, KeyError):
        p.error('输入文件结构错误，请核对消息、附加汇总和日历格式。')


if __name__ == '__main__':
    main()
