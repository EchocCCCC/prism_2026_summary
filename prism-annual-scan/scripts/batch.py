"""从按 user 升序排列的全员导出流式生成独立的 PRISM 个人资料。"""
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter
from datetime import datetime
from itertools import groupby
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from annual_stats import best
from scan import DEFAULT_END, ROOT, START, WINDOW_SECONDS, company_fields, filter_events, profile_from_rows, settings
from scan_io import read_json, write_json
from text_scan import make_extra, read_rows, vocabulary


def grouped(path, source):
    """The merge never needs more than one user's rows from either file."""
    def checked():
        previous = ''
        for i, row in enumerate(read_rows(path), 1):
            if not isinstance(row,dict):
                raise ValueError(f'{source}第 {i} 条不是消息对象。')
            uid = row.get('user')
            if row.get('client')=='desktop' and (not uid or not str(uid).strip()):
                continue
            if not isinstance(uid,str) or not uid or uid.strip()!=uid:
                raise ValueError(f'{source}第 {i} 条缺少有效归并代号。')
            if uid < previous:
                raise ValueError(f'{source}第 {i} 条未按 user 字符串升序排列。请按归并代号排序。')
            previous = uid
            yield row
    return groupby(checked(), key=lambda row:row['user'])


def metrics(p):
    return [p[k] for k in ('total','days','weeks','peakCount')]


def add_sender(stamps, index, changes):
    """每条消息覆盖中心时刻 [t-600, t+600]。合并同一个人的区间后再累计人数。"""
    start = datetime.fromisoformat(START)
    stop = None
    for i, stamp in enumerate(stamps):
        second = int((datetime.fromisoformat(stamp)-start).total_seconds())
        if i == index:
            target = second
        left = second-WINDOW_SECONDS
        if stop is None or left > stop:
            if stop is not None:
                changes[stop] -= 1
            changes[left] += 1
        stop = second+WINDOW_SECONDS+1
    changes[stop] -= 1
    return target


def audience(centers, changes):
    """只计算实际里程碑时刻的去重人数，整批共用一次扫描。"""
    result, count = {}, 0
    edges = iter(sorted(changes))
    edge = next(edges, None)
    for center in sorted(set(centers)):
        while edge is not None and edge <= center:
            count += changes[edge]
            edge = next(edges, None)
        result[center] = count
    return result


def compile_profiles(a):
    cal = settings(a.calendar, a.end, a.threshold)
    lex = read_json(a.lexicon) if a.lexicon else None
    vocabulary(lex)
    sample = any(ROOT/'fixtures' in p.resolve().parents for p in (a.events,a.web) if p)
    profiles, first = {}, []
    days, hours, changes, centers = Counter(), Counter(), Counter(), {}
    web_groups = grouped(a.web, '网页正文') if a.web else iter(())
    web_user, texts = next(web_groups,(None,None))
    unmatched = '有网页正文找不到同期元数据，请核对用户代号、消息范围与排序。'
    for user, group in grouped(a.events, '三端元数据'):
        if web_user is not None and web_user < user:
            raise ValueError(unmatched)
        rows = list(filter_events(group,user,a.end,a.full_history,a.include_web_regenerations))
        extra = None
        if web_user == user:
            extra = make_extra(texts,user,a.end,lexicon=lex)
            web_user, texts = next(web_groups,(None,None))
        if a.full_history and rows:
            first.append(min(x['ts'][:10] for x in rows))
        stamps = sorted(x['ts'] for x in rows if x['ts'][:10]>=START)
        if not stamps:
            if extra and extra['webProof']:
                raise ValueError(unmatched)
            continue
        days.update({t[:10] for t in stamps})
        hours.update({t[:13] for t in stamps})
        profiles[user] = profile_from_rows(rows,user,cal,a.end,a.full_history,extra,sample,a.threshold)
        centers[user] = add_sender(stamps, profiles[user]['milestone']-1, changes)
    if web_user is not None:
        raise ValueError(unmatched)
    if not profiles:
        raise ValueError('统计期内无有效用户。')
    # Count distinct senders once per slot and rank with strict comparisons.
    first.sort()
    ranks = [sorted(values) for values in zip(*(metrics(p) for p in profiles.values()))]
    day, hour = best(days), best(hours)
    common = dict(size=len(profiles), maxima=[v[-1] for v in ranks],
                  ties=[len(v)-bisect_left(v,v[-1]) for v in ranks],
                  busiestDay=dict(when=day,people=days[day]),
                  busiestHour=dict(when=hour+':00',people=hours[hour]))
    counts = audience(centers.values(), changes)
    for user, p in profiles.items():
        mine = metrics(p)
        info = dict(common, lower=[bisect_left(v,x) for v,x in zip(ranks,mine)],
                    milestoneWindow=dict(when=p['moment'],people=counts[centers[user]]))
        if a.full_history:
            joined = p['first'][:10].replace('.','-')
            lo, hi = bisect_left(first,joined), bisect_right(first,joined)
            info.update(historySize=len(first),earlier=lo,sameDay=hi-lo,joinedAfter=len(first)-hi)
        p.update(company_fields(info,mine,a.threshold,a.full_history))
    return profiles


def publish(a):
    if a.out.is_symlink() or a.out.exists():
        raise ValueError('输出目录已存在，请为本次运行指定新目录。')
    profiles = compile_profiles(a)
    a.out.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    total = sum(p['chat'] for p in profiles.values())
    covered = sum(p['webText'].get('coverage',0) for p in profiles.values())
    with TemporaryDirectory(prefix='.prism-',dir=a.out.parent) as temp:
        folder = Path(temp)/'results'
        manifest = dict(demo=next(iter(profiles.values()))['demo'],end=a.end,fullHistory=a.full_history,
                        threshold=a.threshold,includeWebRegenerations=a.include_web_regenerations,
                        webChat=total,webCoverage=covered,profiles={})
        for i,(user,profile) in enumerate(profiles.items(),1):
            name = f'{i:06d}/profile.json'
            write_json(folder/name,profile)
            manifest['profiles'][user] = name
        write_json(folder/'manifest.json',manifest)
        if a.out.exists() or a.out.is_symlink():
            raise ValueError('本次输出目录被占用，请指定新目录。')
        folder.rename(a.out)
    print(f"已生成 {len(profiles)} 人的统计汇总，网页 Chat 正文覆盖 {covered}/{total} 条。")
    if len(profiles) < a.threshold:
        print('当前人数未达到公司展示门槛，已省略同期纪录。')
    if a.web and total and not covered:
        print('未匹配到有效网页正文，请检查 user、role、client、日期和正文。')


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--events', type=Path, required=True, help='按 user 升序的元数据 JSONL')
    parser.add_argument('--include-web-regenerations',action='store_true',help='计入网页手动重新生成')
    parser.add_argument('--company', action='store_true', required=True, help='确认使用同期全员导出')
    parser.add_argument('--web',type=Path,help='按 user 升序的网页 Chat 正文 JSONL')
    parser.add_argument('--lexicon', type=Path,help='已审核的本地扩展词表')
    parser.add_argument('--calendar',type=Path,help='公司放假及补班日历')
    parser.add_argument('--end',default=DEFAULT_END)
    parser.add_argument('--threshold',type=int,default=5)
    parser.add_argument('--full-history',action='store_true',help='确认包含全员完整历史')
    parser.add_argument('--out',type=Path,required=True,help='本次运行的新目录')
    a = parser.parse_args()
    if a.lexicon and not a.web:
        parser.error('--lexicon 需要 --web。')
    try:
        publish(a)
    except (OSError,ValueError) as e:
        parser.error(str(e))
    except (TypeError,AttributeError,KeyError,IndexError):
        parser.error('请检查导出文件、日历和词表格式。')


if __name__ == '__main__':
    main()
