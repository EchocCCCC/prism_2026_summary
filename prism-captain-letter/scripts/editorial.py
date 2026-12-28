"""Private draft queue. Writing and blind selection happen in separate model contexts."""
from difflib import SequenceMatcher
import json
import secrets

from copydesk import check, signatures
from scan_io import parse_json


def enable(db):
    db.execute("""CREATE TABLE reviews(
        id TEXT PRIMARY KEY REFERENCES tasks(id), round TEXT UNIQUE NOT NULL,
        options TEXT, verdict TEXT, revise TEXT)""")
    db.execute("CREATE INDEX inbox ON reviews(id) WHERE options IS NOT NULL")


def enabled(db):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='reviews'").fetchone() is not None


def writing(db, limit):
    rows = db.execute("""SELECT t.id, material, revise FROM tasks t LEFT JOIN reviews r ON r.id=t.id
            WHERE draft IS NULL AND r.options IS NULL ORDER BY t.rowid LIMIT ?""", (limit,))
    for token, raw, note in rows:
        job = dict(id=token, **parse_json(raw))
        if note:
            job['revise'] = note
        yield job


def reading(db, limit):
    rows = db.execute("""SELECT t.id, round, material, options FROM reviews r JOIN tasks t ON r.id=t.id
            WHERE r.options IS NOT NULL AND draft IS NULL ORDER BY r.rowid LIMIT ?""", (limit,))
    for token, current, raw, packed in rows:
        material = parse_json(raw)
        options = [dict(choice=choice, letter=d['letter'],
                        facts={k: material['facts'][k] for k in d['use']})
                   for choice, d in sorted(parse_json(packed).items())]
        yield dict(id=token, round=current, scope=material['scope'], options=options)


def _jobs(db, data):
    if not isinstance(data, list) or not data:
        raise ValueError('请提交非空的 JSON 数组。')
    seen = set()
    for index, item in enumerate(data, 1):
        token = item.get('id') if isinstance(item, dict) else None
        if not isinstance(token, str) or token in seen:
            raise ValueError(f'第 {index} 人缺少有效编号或重复提交。')
        seen.add(token)
        row = db.execute("""SELECT material, draft, round, options, verdict
                            FROM tasks t LEFT JOIN reviews r ON r.id=t.id WHERE t.id=?""", (token,)).fetchone()
        if row is None:
            raise ValueError(f'第 {index} 人不在本批。')
        yield index, item, row


def propose(db, data):
    for index, item, (raw, final, _, prior, _) in _jobs(db, data):
        token, candidates = item['id'], item.get('candidates')
        if (set(item) != {'id', 'candidates'} or not isinstance(candidates, list)
                or not 3 <= len(candidates) <= 5):
            raise ValueError(f'第 {index} 人需提交 3 至 5 封候选信。')
        if final:
            raise ValueError(f'第 {index} 人已经定稿。')
        if prior:
            if list(parse_json(prior).values()) == candidates:
                continue
            raise ValueError(f'第 {index} 人已有待审稿，不能覆盖。')
        material = parse_json(raw)
        seen, changes = [], 0
        for pos, candidate in enumerate(candidates, 1):
            if not isinstance(candidate, dict) or set(candidate) != {'letter', 'use'}:
                raise ValueError('每封候选信只需 use 和 letter。')
            draft = dict(id=token, **candidate)
            try:
                check(material, draft)
            except ValueError as exc:
                raise ValueError(f'第 {index} 人第 {pos} 封，{exc}') from None
            changes += bool({'change', 'trendTopic', 'trendPhrase'}.intersection(draft['use']))
            sig = signatures(material, draft)[0]
            if any(SequenceMatcher(None, old, sig, autojunk=False).ratio() >= .82 for old in seen):
                raise ValueError(f'第 {index} 人第 {pos} 封与其他候选雷同，请换个角度。')
            seen.append(sig)
        if changes > 1:
            raise ValueError('同一人最多一封候选可以用变化，其他信请直接回应本人。')
        # Random choice identifiers conceal submission order. The private order
        # is kept for idempotent retries. reading() sorts these opaque IDs.
        options = {secrets.token_hex(8): c for c in candidates}
        db.execute("""INSERT OR REPLACE INTO reviews(id, round, options) VALUES(?,?,?)""",
                   (token, secrets.token_hex(8), json.dumps(options, ensure_ascii=False)))


def decide(db, data, save):
    for index, item, (_, _, current, raw, prior) in _jobs(db, data):
        token = item['id']
        if not current or current != item.get('round'):
            raise ValueError(f'第 {index} 人没有这轮评审，请重新取待审稿。')
        if prior and parse_json(prior) == item:
            continue
        if not raw:
            raise ValueError(f'第 {index} 人这轮已经评过。')
        fields = set(item) - {'id', 'round'}
        note = None
        if fields == {'revise'} and item['revise'] in ('weak', 'tone', 'similar', 'facts'):
            note = item['revise']
        elif fields == {'skip'} and item['skip'] is True:
            save(db, [dict(id=token, skip=True)])
        elif fields == {'choice', 'value', 'highlight'}:
            options = parse_json(raw)
            choice, line = item['choice'], item['highlight']
            if not isinstance(choice, str) or choice not in options:
                raise ValueError(f'第 {index} 人只能选本轮自己的候选信。')
            selected = options[choice]
            if (item['value'] not in ('warm', 'useful', 'personal') or not isinstance(line, str)
                    or not 4 <= len(line.strip()) <= 32 or line.strip() != line
                    or '\n' in line or line not in selected['letter']):
                raise ValueError('请选择打动人的理由，并从该信摘出连续 4 至 32 字作为依据。')
            save(db, [dict(id=token, **selected)])
        else:
            raise ValueError('请按评审格式选一封、退回重写或明确保留原稿。')
        db.execute('UPDATE reviews SET options=NULL, verdict=?, revise=? WHERE id=?',
                   (json.dumps(item, ensure_ascii=False), note, token))
