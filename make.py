#!/usr/bin/env python3
"""离线生成 PRISM 年度航海日志、飞书折叠卡片及个人数据。"""
import argparse
import os
from pathlib import Path
import re
import sys
import tempfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
SCRIPTS = ROOT/'prism-annual-scan'/'scripts'
FILES = ('profile.json', 'full.html', 'card.json', 'card.html')
PROFILE_FIELDS = set("""
demo start end days total web lark desktop chat previousChat previousWeb firstByPort run runStart runEnd first firstPort
met yearFirst yearPort first100 last100 monthCounts gapDays returnTime month monthCount
months daysTen weeks weekStart weekEnd weekdays peakWeekStart peakWeekEnd peakWeekCount avgFirst avgLast early late
sameTime sameDays beforeNine twice peakHour peakHourDays hourCounts bandCounts restDays restMessages
weekends weekendDays weekendMessages holidayNames holidayDays holidayMessages restPeak holidayPeak peakDay peakCount
burstCount burstStart burstEnd milestone moment windowSeconds momentPort webText maxima companySize records
busiestDay busiestPeople busiestHour busiestHourPeople others grandTotal earlier sameDay
joinedAfter earlyPercent
""".split())


def parse():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument('--demo', action='store_true', help='仅用随包模拟数据')
    src.add_argument('--profile', type=Path, help='使用已生成的个人 profile.json')
    src.add_argument('--events', type=Path, help='三端元数据导出，JSON 数组或 JSONL')
    a = p.add_argument_group('仅用于 --events')
    a.add_argument('--user', help='归并后的用户代号')
    a.add_argument('--end', help='2026 年截止日期，默认 2026-12-22，含当天')
    a.add_argument('--include-web-regenerations',action='store_true',help='计入网页手动重新生成')
    a.add_argument('--company', action='store_true', help='确认输入是公司同期全员数据')
    a.add_argument('--full-history', action='store_true', help='确认输入包含完整历史')
    a.add_argument('--threshold', type=int, help='公司汇总最低人数，默认 5')
    a.add_argument('--calendar', type=Path, help='公司日历 JSON')
    txt = a.add_mutually_exclusive_group()
    txt.add_argument('--extra', type=Path, help='同一人的正文扫描中间结果')
    txt.add_argument('--web', type=Path, help='网页 Chat 用户正文，JSON 数组或 JSONL')
    a.add_argument('--lexicon', type=Path, help='网页正文补充词表')
    a.add_argument('--review', type=Path, help='正文候选的审核结果')
    a.add_argument('--review-out', type=Path, help='另存复核候选文件')
    p.add_argument('--out', type=Path, default=Path('out'), help='当前工作目录下的 out 或指定目录')
    p.add_argument('--url', help='本人的完整版 HTTPS 地址，不带 #')
    p.add_argument('--img-key', help='上传 web/banner.jpg 后取得的飞书图片键')
    p.add_argument('--comic-keys',type=Path,help='含 holiday、models、token 三个飞书图片键的 JSON')
    p.add_argument('--production', action='store_true', help='要求非模拟数据、HTTPS 网址及图片键。只生成文件。')
    args = p.parse_args()
    if args.events is None and (args.company or args.full_history or args.include_web_regenerations or
            any(getattr(args,k) is not None for k in ('user','end','threshold','calendar','extra','web'))):
        p.error('个人扫数参数只能与 --events 一起使用。')
    if args.events and not (args.user or '').strip():
        p.error('--events 需要同时指定 --user。')
    if (args.review or args.review_out or args.lexicon) and not args.web:
        p.error('正文复核和补充词表需要 --web。')
    return p, args


def read_obj(path):
    from scan_io import read_json
    data = read_json(path)
    if not isinstance(data, dict):
        raise ValueError('个人资料、复核文件和词表均须是 JSON 对象。')
    return data


def write_obj(path, data):
    from scan_io import write_json
    write_json(path, data)


def check_paths(a):
    from scan_io import reject_aliases
    if a.out.is_symlink():
        raise ValueError('输出目录不能是符号链接。')
    inputs = [a.events, a.web, a.calendar, a.extra, a.comic_keys, a.lexicon, a.review]
    dest = a.out.resolve()
    # 仅保留显式使用目标目录中 profile.json 原地重建的兼容行为。
    if a.profile and a.profile.resolve() != dest/'profile.json':
        inputs.append(a.profile)
    protected = (ROOT/'card', ROOT/'web', SCRIPTS.parent)
    outputs = [dest/f for f in FILES]
    if a.review_out:
        outputs.append(a.review_out)
    reject_aliases(inputs, outputs)
    for f in outputs:
        if any(base in f.resolve().parents for base in protected):
            raise ValueError('请在源码目录之外选择独立的输出位置。')


def scan_data(a, stage):
    import scan
    import text_scan
    if a.profile:
        return read_obj(a.profile), None
    if a.demo:
        return scan.make_data(demo=True), None
    end = a.end or scan.DEFAULT_END
    extra = a.extra
    review = {} if a.review_out else None
    if a.web:
        details = text_scan.make_extra(
            text_scan.read_rows(a.web), a.user, end,
            lexicon=read_obj(a.lexicon) if a.lexicon else None,
            review=read_obj(a.review) if a.review else None, review_out=review)
        extra = stage/'internal.json'
        write_obj(extra,details)
    data = scan.make_data(events=a.events, user=a.user, extra=extra, end=end,
                          threshold=5 if a.threshold is None else a.threshold,
                          company=a.company, full_history=a.full_history, calendar=a.calendar,
                          include_web_regenerations=a.include_web_regenerations)
    # 即使直接传入演示事件或随包网页正文，也保留预览标记。
    if any((SCRIPTS/'fixtures') in v.resolve().parents for v in (a.events,a.web,a.extra) if v):
        data['demo'] = True
    return data, review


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
    import scan
    from datetime import datetime
    from annual_stats import week
    if (type(data.get('windowSeconds')) is not int or data['windowSeconds'] != scan.WINDOW_SECONDS
            or not {'firstByPort','previousWeb'} <= data.keys()):
        raise ValueError('个人资料版本或统计口径不匹配。旧版无法还原三端首次、网页同期和前后各 10 分钟的人数，请用新版 scan.py 或 batch.py 重新扫数。')
    if type(data.get('demo')) is not bool or set(data) != PROFILE_FIELDS:
        raise ValueError('需要本包 scan.py 生成的完整个人资料，不能加入额外标识或正文。')
    if scan.safe_text(data['webText'],data['chat']) != data['webText']:
        raise ValueError('请核对网页 Chat 汇总和回信，去除未审核字段。')

    def parse_day(value):
        day = datetime.strptime(value, '%Y.%m.%d').date()
        if value != day.strftime('%Y.%m.%d'):
            raise ValueError('日期请使用 YYYY.MM.DD。')
        return day

    begin, end, first, last = (parse_day(data[k]) for k in ('start','end','weekStart','weekEnd'))
    history = data['first'] is not None
    ports = data['firstByPort']
    if not isinstance(ports, dict) or set(ports) != set(scan.PORTS):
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
    for k, value in data.items():
        if k not in ('records','webText','restPeak','holidayPeak','firstByPort') and (isinstance(value,dict) or
                isinstance(value,list) and any(isinstance(v,(dict,list)) for v in value)):
            raise ValueError('请勿把原始消息或其他嵌套对象放入个人资料。')
    if (len(data['monthCounts']) != 12 or len(data['weekdays']) != 7 or
            sum(data['monthCounts']) != data['total'] or sum(data['weekdays']) != data['days']):
        raise ValueError('请核对每月消息总量和每周使用天数。')


def generate(a):
    from card.build import build as build_card, validate_url, URL_PLACEHOLDER, IMG_PLACEHOLDER
    from web.build import build as build_web
    check_paths(a)
    if a.production:
        if a.demo or not a.url or not a.img_key or not a.comic_keys:
            raise ValueError('正式生成需要非模拟数据、--url、--img-key 和 --comic-keys。')
        host = urlsplit(validate_url(a.url)).hostname.lower().rstrip('.')
        if a.url == URL_PLACEHOLDER or host.endswith('.invalid'):
            raise ValueError('请提供个人报告的真实 HTTPS 地址。')
        if a.img_key == IMG_PLACEHOLDER or not re.fullmatch(r'img_[A-Za-z0-9_-]{1,180}', a.img_key):
            raise ValueError('请提供发信应用上传横幅后返回的飞书图片键。')
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.prism-', dir=a.out.parent) as folder:
        stage = Path(folder)
        data, review = scan_data(a, stage)
        verify_profile(data)
        if a.production and data['demo']:
            raise ValueError('正式生成不接受模拟资料。')
        existing = a.out/'profile.json'
        if existing.is_file() and read_obj(existing).get('demo') is not data['demo']:
            raise ValueError('模拟资料和个人资料请分别使用不同的 --out。')
        write_obj(stage/'profile.json',data)
        build_card(data, a.url, ROOT/'web'/'banner.jpg', stage, a.img_key,
                   read_obj(a.comic_keys) if a.comic_keys else None)
        build_web(data,stage)
        if review is not None:
            write_obj(a.review_out,review)
        a.out.mkdir(mode=0o700,parents=True,exist_ok=True)
        for name in FILES:
            (stage/name).chmod(0o600)
            (stage/name).replace(a.out/name)
    print(('模拟数据' if data['demo'] else '个人年报') + '已生成。')
    print(f"网页 Chat 正文覆盖 {data['webText'].get('coverage',0)}/{data['chat']} 条。")
    if a.web and data['chat'] and not data['webText'].get('coverage'):
        print('未匹配到有效网页正文，请检查 user、role、client、日期和正文。')
    print('输出目录', a.out)
    print(' '.join(FILES))
    if not a.url or not a.img_key or not a.comic_keys:
        print('card.json 含占位链接或图片键，仅供预览。')
    elif a.production:
        print('已检查链接和图片键格式。未部署或发信。')


if __name__ == '__main__':
    os.umask(0o077)
    sys.dont_write_bytecode = True
    sys.path.insert(0,str(SCRIPTS))
    parser, args = parse()
    try:
        generate(args)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    except (IndexError, TypeError, AttributeError, KeyError):
        parser.error('输入文件结构有误，请核对个人数据、事件文件和正文摘要。')
