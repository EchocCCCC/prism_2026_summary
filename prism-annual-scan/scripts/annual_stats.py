"""按自然日统计已去重的用户消息。"""
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from itertools import groupby
from scan_io import read_json

CLIENTS = {
    'web_chat': '网页端', 'web_coworks': '网页端', 'web': '网页端',
    'lark_private': '飞书端', 'lark_group': '飞书端', 'lark': '飞书端',
    'desktop': '桌面端',
}
STEPS = (10, 50, 100, 500, 1000, 2000, 5000, 10000)


def read(path):
    return read_json(path)


def dateof(row):
    return date.fromisoformat(row['ts'][:10])


def week(day):
    return day - timedelta(days=day.weekday())


def best(counts):
    return max(sorted(counts), key=counts.get)


def run(keys, step=1):
    days = sorted(set(keys))
    groups = groupby(enumerate(days), lambda i: i[1].toordinal() - step*i[0])
    longest = max(([d for _, d in group] for _, group in groups), key=len)
    return len(longest), longest[0], longest[-1]


def weekly_run(days):
    """同一周有消息的日期只记一次。返回连续周数和首末两周的周一。"""
    return run(map(week, days), 7)


def avg(times):
    """每天等权，按秒平均后四舍五入到分钟，封顶 23:59。"""
    n = len(times)
    seconds = sum(t.hour*3600 + t.minute*60 + t.second for t in times)
    minutes = min(1439, (seconds + 30*n) // (60*n))
    return f'{minutes//60:02}:{minutes%60:02}'


def calendar_totals(by_day, counts, cal):
    holidays = {date.fromisoformat(k): v for k, v in cal['holidays'].items()}
    work = set(map(date.fromisoformat, cal['makeup']))
    if set(holidays) & work:
        raise ValueError('同一天不能既标放假又标补班。')
    if any(d.year != cal['year'] for d in set(counts) | set(holidays) | work):
        raise ValueError('请核对日历年份。')
    weekends = {k for k in counts if k.weekday() >= 5}
    fest = set(holidays) & set(counts)
    regular = weekends - fest - work

    def pair(days):
        return [len(days), sum(counts[d] for d in days)]

    def peak(days):
        if not days:
            return None
        day = min(days, key=lambda d: (-counts[d], d))
        first, last = by_day[day][0], by_day[day][-1]
        return dict(date=day.strftime('%Y.%m.%d'), kind=holidays.get(day, '普通周末'),
                    count=counts[day], first=first.strftime('%H:%M'), last=last.strftime('%H:%M'),
                    minutes=(last.hour-first.hour)*60 + last.minute-first.minute)

    return dict(holiday=pair(fest), regular=pair(regular), rest=pair(regular | fest),
                restPeak=peak(regular | fest), holidayPeak=peak(fest),
                weekends=len(set(map(week, weekends))),
                names=dict(Counter(holidays[d] for d in sorted(fest))))


def aggregate(records, person, cal, start='2026-01-01', end='2026-12-22'):
    begin, cut = date.fromisoformat(start), date.fromisoformat(end)
    allrows = sorted((x for x in records if x['user'] == person and x['ts'][:10] <= end),
                     key=lambda x: (x['ts'], x['id']))
    rows = [x for x in allrows if x['ts'][:10] >= start]
    if not rows:
        return None
    by_day = defaultdict(list)
    for x in rows:
        by_day[dateof(x)].append(datetime.fromisoformat(x['ts']))
    dates = list(by_day)
    first_per_day = {d: ts[0].strftime('%Y.%m.%d %H:%M') for d, ts in by_day.items()}
    counts = Counter({d: len(v) for d, v in by_day.items()})
    month, weekly, hours, wday, minutes = (Counter() for _ in range(5))
    hour_counts = [0]*24
    burst = (0, None, None)
    for d, ts in by_day.items():
        month[d.month] += len(ts)
        weekly[week(d)] += len(ts)
        wday[d.weekday()] += 1
        hours.update({t.hour for t in ts})
        minutes.update({t.strftime('%H:%M') for t in ts})
        # 同一天内查找 [首条, 首条+30 分钟)，合并多个入口。
        left = 0
        for right, t in enumerate(ts):
            hour_counts[t.hour] += 1
            while (t-ts[left]).total_seconds() >= 1800:
                left += 1
            if right-left+1 > burst[0]:
                midnight = datetime.combine(d + timedelta(days=1), datetime.min.time())
                burst = (right-left+1, ts[left], min(ts[left]+timedelta(minutes=30), midnight))
    latest = max(rows, key=lambda x: x['ts'][11:])
    first = min(rows, key=lambda x: x['ts'][11:])
    top_week = best(weekly)
    n = len(rows)
    level = max((k for k in STEPS if k <= n), default=1)
    reach = rows[level-1]
    tie = {CLIENTS[x['client']] for x in rows if x['ts'] == reach['ts']}
    gap = max((((b-a).days-1, a, b) for a, b in zip(dates, dates[1:])),
              key=lambda v:v[0], default=None)
    labels = Counter(CLIENTS[x['client']] for x in rows)
    first100 = (dateof(rows[99])-dates[0]).days+1 if n >= 200 else 0
    last100 = (dates[-1]-dateof(rows[-100])).days+1 if n >= 200 else 0
    return dict(
        start=begin, end=cut, yearFirst=rows[0], first=allrows[0], total=n,
        gap=gap, returnTime=first_per_day[gap[2]] if gap else None,
        labels=labels, days=len(dates), first100=first100, last100=last100,
        milestone=level, nth=reach, tied=len(tie)>1,
        early=first, late=latest, avgFirst=avg([v[0] for v in by_day.values()]),
        avgLast=avg([v[-1] for v in by_day.values()]),
        dailyRun=run(dates), weeklyRun=weekly_run(dates), most=best(counts), count=counts[best(counts)],
        peakHour=(best(hours),hours[best(hours)]),
        sameTime=(best(minutes),minutes[best(minutes)]), burst=burst,
        beforeNine=sum(v[0].hour<9 for v in by_day.values()),
        daysTen=sum(v>=10 for v in counts.values()), months=len(month), month=(best(month),month[best(month)]),
        twice=sum(any(6<=t.hour<12 for t in v) and any(12<=t.hour<18 for t in v) for v in by_day.values()),
        peakWeek=(max(begin,top_week),min(cut,top_week+timedelta(days=6)),weekly[top_week]),
        calendar=calendar_totals(by_day,counts,cal), chat=sum(x['client']=='web_chat' and not x.get('is_regeneration') for x in rows),
        hourCounts=hour_counts, bandCounts=[sum(hour_counts[i:i+4]) for i in range(0,24,4)],
        monthCounts=[month[i] for i in range(1,13)], weekdayDays=[wday[i] for i in range(7)]
    )
