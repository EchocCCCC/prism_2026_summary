"""从按 user 升序排列的全员导出流式生成独立的 PRISM 个人资料。"""
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter
from datetime import datetime
from itertools import groupby
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unicodedata import normalize

from annual_stats import best
from memory_render import Company, personal_extra
from message_flags import text_enabled
from open_candidates import informative_topic
from phrase_clusters import PhraseClusters
from scan import (COMPANY_WORD_LIMIT, DEFAULT_END, ROOT, START, WINDOW_SECONDS, company_fields,
                  company_label, filter_events, profile_from_rows, read_profile, read_rsi_counts, settings,
                  verify_company_language, verify_profile)
from scan_io import read_json, reject_aliases, write_json
from text_scan import make_extra, read_rows, vocabulary


def grouped(path, source, *, texts=False):
    """The merge never needs more than one user's rows from either file."""
    def checked():
        previous = ''
        for i, row in enumerate(read_rows(path), 1):
            if not isinstance(row,dict):
                raise ValueError(f'{source}第 {i} 条不是消息对象。')
            if texts and not text_enabled(row, i):
                continue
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


def company_language(profiles, threshold, phrases):
    """按人计票。话题来自个人摘要，口头禅只来自通过审核的聚类结果。"""
    counts, people = Counter(), 0
    for p in profiles.values():
        text = p['webText']
        if not text.get('coverage'):
            continue
        people += 1
        labels = {normalize('NFKC',name).strip() for name,n in text.get('topics',[]) if n>0}
        counts.update(label for label in labels if company_label('topics',label) and informative_topic(label))
    if people < threshold:
        return None
    topics = [[name,n] for name,n in counts.items() if n>=threshold]
    if not topics and not phrases:
        return None
    def ranked(words):
        return sorted(words,key=lambda pair:(-pair[1],pair[0]))[:COMPANY_WORD_LIMIT]
    language = dict(people=people,threshold=threshold,topics=ranked(topics),phrases=ranked(phrases))
    verify_company_language(language,len(profiles))
    return language


def compile_profiles(a, clusters, *, reader=None, company=None):
    cal = settings(a.calendar, a.end, a.threshold)
    lex = read_json(a.lexicon) if a.lexicon else None
    vocabulary(lex)
    if (lex or {}).get('projects') and reader is None:
        raise ValueError('含项目展示名的公司统计请使用 --memory，避免把个人名称直接发布到公司榜。')
    sample = any(ROOT/'fixtures' in p.resolve().parents for p in (a.events,a.web) if p)
    profiles, first = {}, []
    days, hours, changes, centers = Counter(), Counter(), Counter(), {}
    web_groups = grouped(a.web, '网页与飞书正文', texts=True) if a.web else iter(())
    web_user, texts = next(web_groups,(None,None))
    unmatched = '有正文找不到同期元数据，请核对用户代号、消息范围与排序。'
    for user, group in grouped(a.events, '三端元数据'):
        if web_user is not None and web_user < user:
            raise ValueError(unmatched)
        rows = list(filter_events(group,user,a.end,a.full_history,a.include_web_regenerations))
        extra = None
        if web_user == user:
            if reader is not None:
                extra = personal_extra(reader, texts, user, a.end, lexicon=lex, company=company)
            else:
                extra = make_extra(texts,user,a.end,lexicon=lex,phrase_sink=clusters.add)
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


def from_manifest(a, clusters):
    """仅复用本工具的完整批次。原清单和个人资料均保持只读。"""
    source = a.from_manifest
    path = source/'manifest.json' if source.is_dir() else source
    if source.is_symlink() or path.is_symlink() or not path.is_file():
        raise ValueError('请提供原批次目录或普通清单文件。')
    folder = path.resolve().parent
    for output in (a.out, a.phrase_review_out):
        if output and (output.resolve() == folder or folder in output.resolve().parents):
            raise ValueError('新批次和复核文件需保存在原批次目录之外。')
    manifest = read_json(path)
    # A personal summary cannot recover all company votes retained by a memory run.
    memory_source = isinstance(manifest, dict) and manifest.get('languageSource') == 'memory'
    if memory_source:
        if a.phrase_review or a.phrase_review_out:
            raise ValueError('记忆版的公司标签请在原记忆库复核，不能从个人前三句重建。')
        clusters = None
        manifest.pop('languageSource')
        a.company_projects=manifest.pop('companyProjects',False)
        if type(a.company_projects) is not bool:
            raise ValueError('公司项目展示范围无效。')
    flags = ('demo','fullHistory','includeWebRegenerations')
    combined = isinstance(manifest, dict) and 'textTotal' in manifest
    totals = ('webChat','webCoverage','textTotal') if combined else ('webChat','webCoverage')
    if (not isinstance(manifest,dict)
            or set(manifest) != {*flags,*totals,'end','threshold','profiles'}
            or any(type(manifest[k]) is not bool for k in flags)
            or any(type(manifest[k]) is not int or manifest[k]<0 for k in totals)
            or not isinstance(manifest['profiles'],dict) or not manifest['profiles']):
        raise ValueError('请提供 batch.py 生成的完整清单。')
    a.end, a.threshold = manifest['end'], manifest['threshold']
    a.full_history = manifest['fullHistory']
    a.include_web_regenerations = manifest['includeWebRegenerations']
    settings(None,a.end,a.threshold)
    entries = manifest['profiles']
    size = len(entries) if len(entries)>=a.threshold else None
    profiles, seen = {}, set()
    for index,(user,relative) in enumerate(sorted(entries.items()),1):
        if not user or user.strip()!=user or relative!=f'{index:06d}/profile.json':
            raise ValueError('清单中的用户或编号路径不符合原批次顺序。')
        file = folder/relative
        if file.parent.is_symlink() or file.is_symlink() or not file.is_file():
            raise ValueError('清单中的资料文件缺失或使用了符号链接。')
        info = file.stat()
        identity = (info.st_dev,info.st_ino)
        if identity in seen:
            raise ValueError('清单重复引用了同一份资料。')
        seen.add(identity)
        profile = read_profile(file)
        verify_profile(profile)
        if (profile['start']!=START.replace('-','.') or profile['end']!=a.end.replace('-','.')
                or profile['demo']!=manifest['demo'] or (profile['first'] is not None)!=a.full_history
                or ('textTotal' in profile) != combined
                or profile['companySize']!=size or type(profile['chat']) is not int
                or not 0<=profile['chat']<=profile['web']<=profile['total']):
            raise ValueError('个人资料的统计期、口径或人数与清单不符。')
        # 单独补录 RSI 不能用个人前三句覆盖原来基于全部消息的公司词云。
        if clusters is not None:
            profile.pop('companyLanguage',None)
            text = profile['webText']
            phrases = text.get('phrases',[]) or ([text['phrase']] if 'phrase' in text else [])
            clusters.add(user,{label for label,_ in phrases})
        else:
            language = profile.get('companyLanguage')
            if index == 1:
                saved_language = language
            if language != saved_language or (language and language['threshold'] != a.threshold):
                raise ValueError('旧批次中的公司词云或展示门槛不一致，请核对原批次。')
        profiles[user] = profile
    if ((combined and sum(p['textTotal'] for p in profiles.values()) != manifest['textTotal'])
            or sum(p['chat'] for p in profiles.values())!=manifest['webChat']
            or sum(p['webText'].get('coverage',0) for p in profiles.values())!=manifest['webCoverage']):
        raise ValueError('清单与个人资料的消息条数或正文覆盖数不符。')
    return profiles, memory_source


def publish(a):
    if a.out.is_symlink() or a.out.exists():
        raise ValueError('输出目录已存在，请为本次运行指定新目录。')
    if a.phrase_review_out:
        review = a.phrase_review_out
        reject_aliases([a.events,a.web,a.rsi,a.lexicon,a.calendar,a.from_manifest],[review])
        if (review.exists() or review.resolve()==a.out.resolve()
                or a.out.resolve() in review.resolve().parents or review.resolve() in a.out.resolve().parents):
            raise ValueError('请在批次目录外指定新的口头禅复核文件。')
    rsi_only = a.from_manifest and a.rsi and not (a.phrase_review or a.phrase_review_out)
    clusters = None
    language = None
    memory_source = bool(a.memory)
    if a.memory:
        from memory_store import Reader
        if a.memory.resolve() in a.out.resolve().parents or a.out.resolve() in a.memory.resolve().parents:
            raise ValueError('个人报告输出目录和记忆库需分别存放。')
        company = Company()
        with Reader(a.memory, a.end, company_projects=getattr(a,'company_projects',False)) as reader:
            profiles = compile_profiles(a, None, reader=reader, company=company)
            reader.finish()
        language = company.finish(a.threshold)
    else:
        clusters = PhraseClusters() if a.web or (a.from_manifest and not rsi_only) else None
        if a.from_manifest:
            profiles, memory_source = from_manifest(a,clusters)
        else:
            profiles = compile_profiles(a,clusters)
    if a.rsi:
        # 每份输入代表完整快照。未覆盖的人不能显示旧数值，也不能补零。
        counts = read_rsi_counts(a.rsi,a.end)
        sample = ROOT/'fixtures' in a.rsi.resolve().parents
        matched = 0
        for user,profile in profiles.items():
            if sample:
                profile['demo'] = True
            if user in counts:
                profile['rsiFeedbackCount'] = counts[user]
                matched += 1
            else:
                profile.pop('rsiFeedbackCount',None)
    if clusters is not None and not memory_source:
        phrases = clusters.finish(a.threshold,review=a.phrase_review,review_out=a.phrase_review_out)
        language = company_language(profiles,a.threshold,phrases)
    if language:
        for profile in profiles.values():
            profile['companyLanguage'] = language
    a.out.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    chat = sum(p['chat'] for p in profiles.values())
    combined = all('textTotal' in p for p in profiles.values())
    total = sum(p['textTotal'] for p in profiles.values()) if combined else chat
    covered = sum(p['webText'].get('coverage',0) for p in profiles.values())
    with TemporaryDirectory(prefix='.prism-',dir=a.out.parent) as temp:
        folder = Path(temp)/'results'
        manifest = dict(demo=next(iter(profiles.values()))['demo'],end=a.end,fullHistory=a.full_history,
                        threshold=a.threshold,includeWebRegenerations=a.include_web_regenerations,
                        webChat=chat,webCoverage=covered,profiles={})
        if combined:
            manifest['textTotal'] = total
        if memory_source:
            manifest['languageSource'] = 'memory'
            if getattr(a,'company_projects',False):
                manifest['companyProjects']=True
        for i,(user,profile) in enumerate(profiles.items(),1):
            name = f'{i:06d}/profile.json'
            write_json(folder/name,profile)
            manifest['profiles'][user] = name
        write_json(folder/'manifest.json',manifest)
        if a.out.exists() or a.out.is_symlink():
            raise ValueError('本次输出目录被占用，请指定新目录。')
        folder.rename(a.out)
    label = '网页与飞书' if combined else '网页 Chat'
    print(f"已生成 {len(profiles)} 人的统计汇总，{label}正文覆盖 {covered}/{total} 条。")
    if a.rsi:
        print(f'RSI 覆盖 {matched}/{len(profiles)} 人，另有 {len(counts)-matched} 人不在本次年报名单内。')
    if a.from_manifest and memory_source:
        print('已保留原记忆版的公司词云。更新话题或口头禅请使用当前全量导出和 --memory。')
    elif a.from_manifest and not rsi_only:
        print('已复用原批次个人摘要。口头禅仅统计个人摘要中保留的说法，人数可能少于完整正文扫描。')
    if len(profiles) < a.threshold:
        print('当前人数未达到公司展示门槛，已省略同期纪录。')
    if a.web and total and not covered:
        print('未匹配到有效正文，请检查 user、role、client、日期和正文。')


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--events', type=Path, help='按 user 升序的元数据 JSONL')
    source.add_argument('--from-manifest', type=Path, help='原批次目录或 manifest.json，沿用原口径汇总词云')
    review = parser.add_mutually_exclusive_group()
    review.add_argument('--phrase-review',type=Path,help='采用已审核的全员口头禅分组')
    review.add_argument('--phrase-review-out',type=Path,help='将待复核的口头禅候选写入独立新文件')
    parser.add_argument('--include-web-regenerations',action='store_true',help='计入网页手动重新生成')
    parser.add_argument('--company', action='store_true', required=True, help='确认使用同期全员导出')
    parser.add_argument('--texts','--web',dest='web',type=Path,help='按 user 升序的网页 Chat、Coworks 与飞书用户正文 JSONL')
    parser.add_argument('--company-projects',action='store_true',help='仅当本批获准全员展示复核发现的项目名时启用。默认只在本人范围归并。')
    parser.add_argument('--memory',type=Path,help='从已完成的记忆库重建个人及公司话题和口头禅，需提供同一批次的 --events 和 --texts')
    parser.add_argument('--rsi',type=Path,help='可选的同期 RSI 个人反馈条数，单独补录到旧批次时保留公司词云')
    parser.add_argument('--lexicon', type=Path,help='已审核的本地扩展词表')
    parser.add_argument('--calendar',type=Path,help='公司放假及补班日历')
    parser.add_argument('--end',help=f'统计截止日期，默认 {DEFAULT_END}')
    parser.add_argument('--threshold',type=int,help='公司汇总的最低展示人数，默认 5')
    parser.add_argument('--full-history',action='store_true',help='确认包含全员完整历史')
    parser.add_argument('--out',type=Path,required=True,help='本次运行的新目录')
    a = parser.parse_args()
    if a.company_projects and not a.memory:
        parser.error('--company-projects 仅支持完整的 --memory 迭代出报。')
    if a.memory and (a.from_manifest or not a.web or a.phrase_review or a.phrase_review_out):
        parser.error('--memory 需同时提供 --events 和 --texts，不能与 --from-manifest 或旧版口头禅复核混用。')
    if a.from_manifest:
        if (a.web or a.lexicon or a.calendar or a.full_history or a.include_web_regenerations
                or a.end is not None or a.threshold is not None):
            parser.error('--from-manifest 沿用原批次统计口径，不能混用其他数据源或统计参数。')
    else:
        a.end = DEFAULT_END if a.end is None else a.end
        a.threshold = 5 if a.threshold is None else a.threshold
        if (a.phrase_review or a.phrase_review_out) and not a.web:
            parser.error('口头禅复核需要 --texts 或 --from-manifest。')
    if a.lexicon and not a.web:
        parser.error('--lexicon 需要 --texts。')
    try:
        publish(a)
    except sqlite3.Error:
        parser.error('无法读取记忆库，请检查文件是否完整、是否被其他进程占用，或重新同步到新目录。')
    except (OSError,ValueError) as e:
        parser.error(str(e))
    except (TypeError,AttributeError,KeyError,IndexError):
        parser.error('请检查导出文件、日历和词表格式。')


if __name__ == '__main__':
    main()
