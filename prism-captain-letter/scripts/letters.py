#!/usr/bin/env python3
"""PRISM 船长来信。由获准的内部智能体写作，本地准备材料、核对并另存。"""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

HERE = Path(__file__).resolve().parents[1]
SCAN = HERE.parent/'prism-annual-scan'/'scripts'
if not (SCAN/'scan.py').is_file():
    raise SystemExit('请将 prism-captain-letter 与配套的 prism-annual-scan 放到同一层目录。')
sys.path.insert(0, str(SCAN))
from batch import from_manifest
from scan import read_profile, verify_profile
from scan_io import parse_json, read_json, write_json
from copydesk import brief, check, signatures
import editorial


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(',', ':'))


def digest(obj):
    return hashlib.sha256(encode(obj).encode()).hexdigest()


def source(path, batch):
    if not path.is_file() or path.is_symlink():
        raise ValueError('请指定普通的个人资料或成功批次的清单文件。')
    if batch:
        # Reuse the scanner's checks for ordering, aliases, totals and population.
        config = SimpleNamespace(from_manifest=path, out=None,
                                 phrase_review=None, phrase_review_out=None)
        manifest = read_json(path)
        people, _ = from_manifest(config, None)
        if manifest != read_json(path):
            raise ValueError('读取期间清单发生变化。')
        profiles = {manifest['profiles'][u]: p for u, p in people.items()}
        return manifest, profiles
    profile = read_profile(path)
    verify_profile(profile)
    return None, {'profile.json': profile}


def destinations(path, src, batch):
    if path.exists() or path.is_symlink():
        raise ValueError('请使用全新的状态文件或输出目录。')
    real = path.resolve()
    if (batch and src.parent.resolve() in real.parents) or any(
            root in real.parents for root in (HERE, SCAN.parent)):
        raise ValueError('状态与输出应放在原批次及两个技能目录之外。')


def prepare(a):
    batch = a.manifest is not None
    path = (a.manifest if batch else a.profile).absolute()
    if batch and path.is_dir() and not path.is_symlink():
        path = path/'manifest.json'
    destinations(a.state, path, batch)
    manifest, profiles = source(path, batch)
    a.state.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    with TemporaryDirectory(dir=a.state.parent) as tmp:
        stage = Path(tmp)/'letters.sqlite3'
        with closing(sqlite3.connect(stage)) as db, db:
            db.executescript("""
                CREATE TABLE origin(path TEXT, batch INTEGER, snapshot TEXT);
                CREATE TABLE tasks(id TEXT PRIMARY KEY, rel TEXT UNIQUE, snapshot TEXT,
                    material TEXT, draft TEXT, sig TEXT, opening TEXT, ending TEXT);
                CREATE INDEX sigs ON tasks(sig);
                CREATE INDEX starts ON tasks(opening);
                CREATE INDEX ends ON tasks(ending);
            """)
            if not a.legacy_single:
                editorial.enable(db)
            db.execute('INSERT INTO origin VALUES(?,?,?)', (str(path), batch, digest(manifest)))
            for rel, p in profiles.items():
                db.execute('INSERT INTO tasks(id,rel,snapshot,material) VALUES(?,?,?,?)',
                           (secrets.token_hex(8), rel, digest(p), encode(brief(p))))
        stage.chmod(0o600)
        os.link(stage, a.state)
    return dict(total=len(profiles), pending=len(profiles))


def status(db):
    total, done, written = db.execute(
        'SELECT count(*),count(draft),count(sig) FROM tasks').fetchone()
    result = dict(total=total, written=written, skipped=done-written, pending=total-done)
    if editorial.enabled(db):
        waiting, = db.execute('SELECT count(*) FROM reviews WHERE options IS NOT NULL').fetchone()
        result.update(reviewing=waiting, writing=total-done-waiting)
    return result


def pending(db, limit, review=False):
    if not 1 <= limit <= 50:
        raise ValueError('每次请取 1 至 50 人。')
    if editorial.enabled(db):
        return list((editorial.reading if review else editorial.writing)(db, limit))
    if review:
        raise ValueError('旧进度无盲审队列，请用新状态文件重新准备。')
    rows = db.execute('SELECT id,material FROM tasks WHERE draft IS NULL ORDER BY rowid LIMIT ?', (limit,))
    return [dict(id=i, **parse_json(material)) for i, material in rows]


def apply(db, drafts):
    if not isinstance(drafts, list) or not drafts:
        raise ValueError('请提交非空的 JSON 数组。')
    seen = set()
    for idx, d in enumerate(drafts, 1):
        token = d.get('id') if isinstance(d, dict) else None
        if not isinstance(token, str) or token in seen:
            raise ValueError(f'第 {idx} 封缺少有效编号或编号重复。')
        seen.add(token)
        row = db.execute('SELECT material,draft FROM tasks WHERE id=?', (token,)).fetchone()
        if not row:
            raise ValueError(f'第 {idx} 封的编号不在本批。')
        if row[1] is not None:
            if row[1] == encode(d):
                continue
            raise ValueError(f'第 {idx} 封已处理，不覆盖已确认的信。')
        sig = opening = ending = None
        if set(d) == {'id','skip'} and d['skip'] is True:
            pass
        else:
            material = parse_json(row[0])
            try:
                check(material, d)
            except ValueError as e:
                raise ValueError(f'第 {idx} 封，{e}') from None
            sig, opening, ending = signatures(material, d)
            if db.execute('SELECT 1 FROM tasks WHERE sig=?', (sig,)).fetchone():
                raise ValueError(f'第 {idx} 封与已写信件雷同，换一个切入点。')
            for column, text, part in [('opening', opening, '开头'), ('ending', ending, '结尾')]:
                if len(text) >= 10 and db.execute(
                        f'SELECT count(*) FROM tasks WHERE {column}=?', (text,)).fetchone()[0] >= 2:
                    raise ValueError(f'第 {idx} 封的{part}已反复使用，请重写。')
        db.execute('UPDATE tasks SET draft=?,sig=?,opening=?,ending=? WHERE id=?',
                   (encode(d), sig, opening, ending, token))
    return status(db)


def finish(db, out):
    result = status(db)
    if result['pending']:
        raise ValueError('还有待写或待审的信，请完成写作和评审。')
    path, batch, snapshot = db.execute('SELECT path,batch,snapshot FROM origin').fetchone()
    path = Path(path)
    destinations(out, path, batch)
    manifest, profiles = source(path, batch)
    if digest(manifest) != snapshot or len(profiles) != result['total']:
        raise ValueError('原清单已变化，请按新批次准备材料。')
    out.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp)/'result'
        for token, rel, fingerprint, draft in db.execute('SELECT id,rel,snapshot,draft FROM tasks'):
            p = profiles.get(rel)
            if p is None or digest(p) != fingerprint:
                raise ValueError('个人资料已变化，请重新准备材料。')
            d = parse_json(draft)
            if d.get('id') != token:
                raise ValueError('信件和收件人不匹配。')
            if not d.get('skip'):
                p['webText']['letter'] = check(brief(p), d)
            verify_profile(p)
            write_json(stage/rel, p)
        if manifest is not None:
            write_json(stage/'manifest.json', manifest)
        destinations(out, path, batch)
        stage.rename(out)
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument('--state', type=Path, required=True, help='私有进度文件，单个批次始终使用同一文件')
    commands = cli.add_subparsers(dest='command', required=True)
    setup = commands.add_parser('prepare', help='从个人资料或批次准备材料')
    setup.add_argument('--legacy-single', action='store_true', help='仅用于兼容旧版单稿调用，关闭盲审')
    inputs = setup.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--profile', type=Path)
    inputs.add_argument('--manifest', type=Path)
    commands.add_parser('status', help='只看计数')
    commands.add_parser('next', help='读取未处理材料').add_argument('--limit', type=int, default=1)
    commands.add_parser('review', help='给独立评审取匿名候选').add_argument('--limit', type=int, default=1)
    for name, help_text in [('propose', '提交每人 3 至 5 封候选'), ('decide', '按评审结果选稿或退回'),
                            ('apply', '仅兼容旧版单稿进度')]:
        commands.add_parser(name, help=help_text).add_argument('--drafts', default='-', help='JSON 文件，默认读取标准输入')
    commands.add_parser('finish', help='核对原资料并另存成品').add_argument('--out', type=Path, required=True)
    a = cli.parse_args()
    if a.command == 'prepare':
        return prepare(a)
    if a.state.is_symlink() or not a.state.is_file():
        raise ValueError('请先准备材料或选择已有的私有进度文件。')
    with closing(sqlite3.connect(a.state.resolve().as_uri()+'?mode=rw', uri=True)) as db, db:
        if a.command == 'status':
            return status(db)
        if a.command in ('next', 'review'):
            return pending(db, a.limit, a.command == 'review')
        if a.command in ('propose', 'decide', 'apply'):
            if (a.command == 'apply') == editorial.enabled(db):
                raise ValueError('新批次请按 propose、review、decide 盲审，旧版进度只支持 apply。')
            drafts = parse_json(sys.stdin.read()) if a.drafts == '-' else read_json(a.drafts)
            db.execute('BEGIN IMMEDIATE')
            if a.command == 'apply':
                return apply(db, drafts)
            if a.command == 'propose':
                editorial.propose(db, drafts)
            else:
                editorial.decide(db, drafts, apply)
            return status(db)
        return finish(db, a.out)


if __name__ == '__main__':
    os.umask(0o077)
    try:
        print(encode(main()))
    except (ValueError, OSError, sqlite3.Error) as exc:
        sys.exit(str(exc))
    except (KeyError, TypeError, AttributeError, IndexError):
        sys.exit('请核对个人资料版本、批次、进度文件和信件格式。')
