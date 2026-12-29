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
    a.add_argument('--rsi', type=Path, help='可选的同期 RSI 个人反馈条数，JSON 数组或 JSONL')
    txt = a.add_mutually_exclusive_group()
    txt.add_argument('--extra', type=Path, help='同一人的正文扫描中间结果')
    txt.add_argument('--texts', '--web', dest='web', type=Path, help='网页 Chat、Coworks 和飞书的用户正文，JSON 数组或 JSONL')
    a.add_argument('--lexicon', type=Path, help='正文补充词表')
    a.add_argument('--review', type=Path, help='正文候选的审核结果')
    a.add_argument('--review-out', type=Path, help='另存复核候选文件')
    p.add_argument('--out', type=Path, default=Path('out'), help='当前工作目录下的 out 或指定目录')
    p.add_argument('--url', help='本人的完整版 HTTPS 地址，不带 #')
    p.add_argument('--img-key', help='上传 web/banner.jpg 后取得的飞书图片键')
    p.add_argument('--comic-keys',type=Path,help='含 holiday、models、token 三个飞书图片键的 JSON')
    p.add_argument('--production', action='store_true', help='要求非模拟数据、HTTPS 网址及图片键。只生成文件。')
    p.add_argument('--voyage', action='store_true', help='在常规版外另生成七站游岛版 voyage.html')
    args = p.parse_args()
    if args.events is None and (args.company or args.full_history or args.include_web_regenerations or
            any(getattr(args,k) is not None for k in ('user','end','threshold','calendar','extra','web','rsi'))):
        p.error('个人扫数参数只能与 --events 一起使用。')
    if args.events and not (args.user or '').strip():
        p.error('--events 需要同时指定 --user。')
    if (args.review or args.review_out or args.lexicon) and not args.web:
        p.error('正文复核和补充词表需要 --texts。')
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


def output_names(a):
    return FILES + (('voyage.html',) if a.voyage else ())


def check_paths(a):
    from scan_io import reject_aliases
    if a.out.is_symlink():
        raise ValueError('输出目录不能是符号链接。')
    inputs = [a.events, a.web, a.rsi, a.calendar, a.extra, a.comic_keys, a.lexicon, a.review]
    dest = a.out.resolve()
    # 仅保留显式使用目标目录中 profile.json 原地重建的兼容行为。
    if a.profile and a.profile.resolve() != dest/'profile.json':
        inputs.append(a.profile)
    protected = (ROOT/'card', ROOT/'web', SCRIPTS.parent, ROOT/'prism-captain-letter')
    outputs = [dest/f for f in output_names(a)]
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
        return scan.read_profile(a.profile), None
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
    data = scan.make_data(events=a.events, user=a.user, extra=extra, end=end, rsi=a.rsi,
                          threshold=5 if a.threshold is None else a.threshold,
                          company=a.company, full_history=a.full_history, calendar=a.calendar,
                          include_web_regenerations=a.include_web_regenerations)
    # 即使直接传入演示事件或随包正文，也保留预览标记。
    if any((SCRIPTS/'fixtures') in v.resolve().parents for v in (a.events,a.web,a.extra) if v):
        data['demo'] = True
    return data, review


def verify_profile(data):
    """与批量复用清单时执行相同的资料校验。"""
    from scan import verify_profile as verify
    verify(data)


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
        if a.voyage:
            build_web(data,stage,islands=True)
        if review is not None:
            write_obj(a.review_out,review)
        a.out.mkdir(mode=0o700,parents=True,exist_ok=True)
        for name in output_names(a):
            (stage/name).chmod(0o600)
            (stage/name).replace(a.out/name)
    print(('模拟数据' if data['demo'] else '个人年报') + '已生成。')
    total = data.get('textTotal', data['chat'])
    label = '网页与飞书' if 'textTotal' in data else '网页 Chat'
    print(f"{label}正文覆盖 {data['webText'].get('coverage',0)}/{total} 条。")
    if a.web and total and not data['webText'].get('coverage'):
        print('未匹配到有效正文，请检查 user、role、client、日期和正文。')
    print('输出目录', a.out)
    print(' '.join(output_names(a)))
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
