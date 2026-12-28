"""合并已脱敏、已对齐发送者与原始消息 ID 的 Chat 和 Pi 导出。只处理完整快照。"""
import argparse
from collections import Counter
from datetime import date
from heapq import merge
from itertools import groupby
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from message_flags import LARK_CLIENTS, flag, text_enabled
from scan_io import reject_aliases
from text_scan import DEFAULT_END, messages, read_rows


def mapped(path, clients):
    previous = ''
    for i, item in enumerate(read_rows(path), 1):
        if not isinstance(item, dict):
            raise ValueError(f'第 {i} 项应为消息对象。')
        if 'deleted' in item:
            raise ValueError('本命令只接收完整快照，撤回请使用记忆库增量格式。')
        if item.get('client') == 'desktop':
            continue
        if item.get('type', 'message') != 'message':
            continue
        data = item.get('message', item)
        if not isinstance(data, dict):
            raise ValueError(f'第 {i} 项 message 不是对象。')
        if data.get('role') != 'user' or item.get('role', 'user') != 'user':
            continue
        row = dict(item, role='user')
        if row.get('client') not in clients:
            raise ValueError(f'第 {i} 项 client 与输入来源不符，请先完成入口映射。')
        if not text_enabled(row, i):
            continue
        if 'message' in item:
            if 'text' in item or clients == ('web_chat',):
                raise ValueError(f'第 {i} 项请使用唯一的正文格式。')
            content = data.get('content')
            if isinstance(content, list):
                blocks = []
                for part in content:
                    if not isinstance(part, dict) or not isinstance(part.get('type'), str):
                        raise ValueError(f'第 {i} 项的 Pi 内容块类型无效。')
                    if part['type'] == 'text':
                        if not isinstance(part.get('text'), str):
                            raise ValueError(f'第 {i} 项的 Pi 文本块无效。')
                        blocks.append(part['text'])
                content = '\n'.join(blocks)
        else:
            content = row.get('text')
        if not isinstance(content, str):
            raise ValueError(f'第 {i} 项缺少规范文本或 message.content。')
        user = row.get('user')
        if not isinstance(user, str) or not user or user.strip() != user or user < previous:
            raise ValueError(f'第 {i} 项请核对本人归并代号和 user 升序。')
        previous = user
        result = {k: row.get(k) for k in ('user','id','ts','client','role')}
        if flag(row, 'is_paste', i):
            result['is_paste'] = True
        yield dict(result, text=content)


def combine(a):
    sources = [(a.chat, ('web_chat',)), (a.coworks, ('web_coworks',)), (a.lark, LARK_CLIENTS)]
    if not any(path for path, _ in sources):
        raise ValueError('至少提供一个已映射的正文来源。')
    if not a.end.startswith('2026-') or date.fromisoformat(a.end).isoformat() != a.end:
        raise ValueError('请提供 2026 年内的截止日期。')
    reject_aliases([path for path, _ in sources], [a.out])
    if a.out.exists():
        raise ValueError('请为规范正文指定未使用的新文件。')
    streams = [mapped(path, clients) for path, clients in sources if path]
    people = merge(*streams, key=lambda row: row['user'])
    counts = Counter()
    a.out.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    with TemporaryDirectory(dir=a.out.parent) as tmp:
        staged = Path(tmp)/'texts.jsonl'
        with staged.open('x', encoding='utf-8') as dest:
            for user, rows in groupby(people, key=lambda row: row['user']):
                for row in messages(rows, user, a.end):
                    counts[row['client']] += 1
                    dest.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n')
        if not counts:
            raise ValueError('未匹配任何用户正文，请先核对角色、时间和来源映射。')
        staged.chmod(0o600)
        os.link(staged, a.out)
    return dict(sorted(counts.items()))


if __name__ == '__main__':
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument('--chat', type=Path, help='网页普通 Chat')
    p.add_argument('--coworks', type=Path, help='网页 Coworks Pi')
    p.add_argument('--lark', type=Path, help='飞书私聊和群聊 Pi')
    p.add_argument('--end', default=DEFAULT_END)
    p.add_argument('--out', type=Path, required=True)
    try:
        print(json.dumps(combine(p.parse_args())))
    except (OSError, ValueError) as exc:
        p.error(str(exc))
