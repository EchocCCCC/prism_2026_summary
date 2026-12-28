"""Private, resumable per-message ledger. No model, network or report output here."""
from contextlib import contextmanager
from datetime import date
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3

from message_flags import TEXT_CLIENTS, text_enabled
from open_candidates import extract
from scan_io import parse_json
from text_scan import DEFAULT_END, messages, read_rows

VERSION = 'prism-2026-memory-2'
DB = 'memory.sqlite3'
SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS evidence(mid TEXT PRIMARY KEY,owner TEXT,day TEXT,fp TEXT,unit TEXT);
CREATE INDEX IF NOT EXISTS by_owner ON evidence(owner);
CREATE INDEX IF NOT EXISTS by_unit ON evidence(unit);
CREATE TABLE IF NOT EXISTS incoming(mid TEXT PRIMARY KEY,owner TEXT,day TEXT,fp TEXT,unit TEXT);
CREATE TABLE IF NOT EXISTS units(
 id TEXT PRIMARY KEY, owner TEXT, hint TEXT, can_quote INTEGER, proposal TEXT, topic TEXT, phrases TEXT,
 n INTEGER DEFAULT 0, month TEXT, phase TEXT, source TEXT);
CREATE INDEX IF NOT EXISTS by_phase ON units(phase,owner,id);
CREATE INDEX IF NOT EXISTS by_person ON units(owner,source,n);
CREATE TABLE IF NOT EXISTS links(kind TEXT,raw TEXT,unit TEXT,PRIMARY KEY(kind,raw,unit));
CREATE INDEX IF NOT EXISTS by_link ON links(unit);
CREATE TABLE IF NOT EXISTS vocab(kind TEXT,raw TEXT,target TEXT,source TEXT,
 PRIMARY KEY(kind,raw));
CREATE INDEX IF NOT EXISTS map_queue ON vocab(source,kind,raw);
CREATE TABLE IF NOT EXISTS receipts(batch TEXT PRIMARY KEY,digest TEXT);
"""


def compact(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(',',':'))


def digest(*x):
    return sha256(compact(x).encode()).hexdigest()


def get(db, key, default=None):
    item = db.execute('SELECT v FROM meta WHERE k=?',(key,)).fetchone()
    return json.loads(item[0]) if item else default


def put(db, key, value):
    db.execute('INSERT OR REPLACE INTO meta VALUES(?,?)',(key,compact(value)))


@contextmanager
def connect(folder, create=False, readonly=False):
    folder = Path(folder)
    path = folder / DB
    if folder.is_symlink() or path.is_symlink():
        raise ValueError('请使用独立的本地状态目录。')
    if not path.is_file():
        if not create:
            raise ValueError('未找到状态库，请先 sync。')
        if folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
            raise ValueError('请为首次扫描选择空的私有目录。')
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    db = sqlite3.connect(path.resolve().as_uri()+('?mode=ro' if readonly else '?mode=rw'),
                         uri=True,timeout=10)
    db.row_factory = sqlite3.Row
    try:
        if create:
            db.executescript(SCHEMA)
        if get(db,'version') != VERSION:
            if create and not get(db,'version'):
                with db:
                    put(db,'version',VERSION)
            else:
                raise ValueError('状态版本不兼容，请使用匹配的扫描器或另建目录。')
        yield db
    finally:
        db.close()


def fingerprint(row):
    return digest(row['ts'], row['text'], bool(row.get('is_paste')))


def identity(row):
    # Preserve existing web_chat mids. Different clients can reuse the same upstream ID.
    return digest(row['client'],row['user'],row['id'])


def _stage(db,row,end,delta):
    if not isinstance(row,dict):
        raise ValueError('正文行须为 JSON 对象。')
    user, mid = row.get('user'), row.get('id')
    if row.get('client') not in TEXT_CLIENTS or ('deleted' not in row and row.get('role')!='user'):
        return 'skipped'
    if not isinstance(user,str) or not user or user.strip()!=user:
        if 'deleted' not in row and not text_enabled(row, 1):
            return 'skipped'
        raise ValueError('缺少有效归并代号。')
    if 'deleted' in row:
        if (not delta or row.get('deleted') is not True or set(row)!={'user','client','id','deleted'}
                or not isinstance(mid,str) or not mid or mid.strip()!=mid):
            raise ValueError('撤回请在增量中传入 user、client、id 和 deleted=true。')
        entry = None
    else:
        entry = next(messages([row],user,end),None)
        if entry is None:
            # In a delta an excluded bot reply may share a job ID with its user.
            # Only explicit tombstones can withdraw an observation.
            return 'skipped'
    key = identity(row)
    owner = digest('owner',user)
    fp = fingerprint(entry) if entry else None
    old = db.execute('SELECT fp FROM incoming WHERE mid=?',(key,)).fetchone()
    if old:
        if old['fp']!=fp:
            raise ValueError('同批同一用户、同来源的同 ID 消息有冲突。')
        return 'duplicates'
    old = db.execute('SELECT fp,unit FROM evidence WHERE mid=?',(key,)).fetchone()
    day, unit = None, None
    if not entry:
        action = 'deletions'
    else:
        day = entry['ts'][:10]
        if old and old['fp']==fp:
            action, unit = 'unchanged', old['unit']
        else:
            action = 'changed' if old else 'added'
            # Same person + same complete wording only. Truncated clues never form a cache key.
            unit = digest(owner,entry['text'],bool(entry.get('is_paste')))
            if not db.execute('SELECT 1 FROM units WHERE id=?',(unit,)).fetchone():
                hint = extract(entry)
                if hint['hint']:
                    db.execute("""INSERT INTO units(id,owner,hint,can_quote,proposal,phrases,phase)
                                  VALUES(?,?,?,?,?,'[]','expand')""",
                               (unit,owner,hint['hint'],hint.get('can_quote',True),compact([hint['topic'],hint['phrases']])))
                else:
                    unit = None
    db.execute('INSERT INTO incoming VALUES(?,?,?,?,?)',(key,owner,day,fp,unit))
    return action


def _seed(db, sample):
    """Cycle people first, rotate active months within a person, stable across file order."""
    db.execute("""WITH monthly AS (
      SELECT id,owner,month,row_number() OVER(
        PARTITION BY owner,month ORDER BY n DESC,id) AS m
      FROM units WHERE phase='expand'
    ), ranked AS (
      SELECT id,row_number() OVER(PARTITION BY owner ORDER BY m,id) AS turn FROM monthly
    ) UPDATE units SET phase='sample' WHERE id IN
      (SELECT id FROM ranked ORDER BY turn,id LIMIT ?)""",(sample,))


def _publish(db,job):
    # A partial update only needs the old and new units for changed message IDs.
    if not job['delta']:
        db.execute("""INSERT INTO incoming(mid) SELECT mid FROM evidence
                      WHERE mid NOT IN (SELECT mid FROM incoming)""")
    db.execute("""CREATE TEMP TABLE changed AS
                  SELECT i.*,e.unit AS previous FROM incoming i LEFT JOIN evidence e USING(mid)
                  WHERE i.fp IS NOT e.fp""")
    db.execute("""CREATE TEMP TABLE touched AS SELECT previous AS id FROM changed
                  WHERE previous IS NOT NULL UNION SELECT unit FROM changed WHERE unit IS NOT NULL""")
    db.execute('DELETE FROM evidence WHERE mid IN (SELECT mid FROM changed WHERE fp IS NULL)')
    db.execute("""INSERT OR REPLACE INTO evidence SELECT mid,owner,day,fp,unit
                  FROM changed WHERE fp IS NOT NULL""")
    db.execute('DELETE FROM incoming')
    db.execute("""UPDATE units SET (n,month)=(SELECT count(*),min(substr(day,1,7))
                  FROM evidence WHERE unit=units.id) WHERE id IN (SELECT id FROM touched)""")
    db.execute("""DELETE FROM links WHERE unit IN
                  (SELECT id FROM units WHERE id IN (SELECT id FROM touched) AND n=0)""")
    db.execute('DELETE FROM units WHERE id IN (SELECT id FROM touched) AND n=0')
    db.execute('DROP TABLE touched')
    db.execute('DROP TABLE changed')
    clean_vocab(db)
    if not get(db,'seeded',False) and db.execute('SELECT 1 FROM units LIMIT 1').fetchone():
        if job['sample']:
            _seed(db,job['sample'])
        put(db,'seeded',True)
    put(db,'end',job['end'])
    put(db,'import',None)
    put(db,'last',job['counts'])


def clean_vocab(db):
    db.execute("""DELETE FROM vocab WHERE NOT EXISTS
               (SELECT 1 FROM links WHERE kind=vocab.kind AND raw=vocab.raw)""")
    # A quotation used to represent a cluster must still have at least one live source.
    db.execute("""UPDATE vocab SET target=NULL,source=NULL WHERE kind='phrase' AND target IS NOT NULL
                  AND target NOT IN (SELECT raw FROM vocab WHERE kind='phrase')""")


def _signature(path):
    h = sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1048576),b''):
            h.update(chunk)
    return h.hexdigest()


def _rows(path,offset):
    if path.suffix.lower()=='.json':
        # Small JSON arrays are supported. Use JSONL for byte-offset resumes.
        for i,row in enumerate(read_rows(path),1):
            if i>offset:
                yield i,row
    else:
        with path.open('rb') as stream:
            stream.seek(offset)
            while True:
                line=stream.readline()
                if not line:
                    break
                if line.strip():
                    yield stream.tell(),parse_json(line.decode('utf-8-sig'))


def ingest(db, path, *, end=None, delta=False, sample=96, chunk_size=2000,
           max_chunks=None, restart=False, user=None):
    """Never expose a partially loaded snapshot. Commit only complete chunks and offsets."""
    path=Path(path)
    if user is not None and (not user or user.strip()!=user):
        raise ValueError('请指定有效的个人代号。')
    scope=digest('owner',user) if user else 'company'
    if get(db,'scope',scope)!=scope:
        raise ValueError('当前库与指定的用户范围不一致，请使用原命令或另建目录。')
    end = end or get(db,'end',DEFAULT_END)
    if not end.startswith('2026-') or date.fromisoformat(end).isoformat()!=end:
        raise ValueError('截止日需为 2026 年的 YYYY-MM-DD。')
    if delta and end<get(db,'end',end):
        raise ValueError('缩短截止日请改用完整快照。')
    if chunk_size<1 or sample<0 or (max_chunks is not None and max_chunks<1):
        raise ValueError('分块和暂停参数不正确。')
    source = path.stat()
    # Never resume an unfinished Chat-only import halfway through a mixed input.
    args = dict(end=end,delta=delta,sample=sample,scope=scope,clients=list(TEXT_CLIENTS),signature=_signature(path),
                array=path.suffix.lower()=='.json')
    with db:
        db.execute('BEGIN IMMEDIATE')
        if get(db,'scope',scope)!=scope:
            raise ValueError('用户范围不一致。')
        put(db,'scope',scope)
        if get(db,'packet'):
            raise ValueError('请先提交或取消待处理的复核包。')
        job=get(db,'import')
        if job and not restart and any(job.get(k)!=v for k,v in args.items()):
            raise ValueError('断点与文件或参数不符。用原文件续扫，或修正输入后加 --restart-import。')
        if not job or restart:
            if restart:
                db.execute('DELETE FROM units WHERE n=0')
            db.execute('DELETE FROM incoming')
            job=dict(**args,offset=0,counts={})
            put(db,'import',job)
        expected=job.copy()
    from itertools import islice
    rows=_rows(path,job['offset'])
    commits=0
    while True:
        with db:
            db.execute('BEGIN IMMEDIATE')
            if get(db,'import') != expected:
                raise ValueError('另一进程已推进断点，请重新运行。')
            count=0
            for offset,row in islice(rows,chunk_size):
                if user and isinstance(row,dict) and row.get('user')!=user:
                    key='outOfScope'
                else:
                    key=_stage(db,row,end,delta)
                job['counts'][key]=job['counts'].get(key,0)+1
                job['offset']=offset
                count+=1
            if count<chunk_size:
                now=path.stat()
                if (source.st_size,source.st_mtime_ns,source.st_ino)!=(now.st_size,now.st_mtime_ns,now.st_ino):
                    raise ValueError('扫描期间输入发生变化，请重新导入。')
                _publish(db,job)
                return
            put(db,'import',job)
            expected=job.copy()
        commits+=1
        if max_chunks is not None and commits>=max_chunks:
            return


def require_loaded(db):
    if get(db,'import') or not get(db,'end'):
        raise ValueError('导入尚未完成，请先用原命令续扫。')


class Reader:
    """Read one consistent snapshot; reject stale, partial or mismatched source material."""
    def __init__(self,folder,end,*,personal_only=False):
        self.personal_only=personal_only
        self.folder,self.end=folder,end
        self.total=0

    def __enter__(self):
        self.connection=connect(self.folder,readonly=True)
        self.db=self.connection.__enter__()
        try:
            self.db.execute('BEGIN')
            require_loaded(self.db)
            if not self.personal_only and get(self.db,'scope')!='company':
                raise ValueError('单人记忆库不能用于全员汇总。')
            if self.end!=get(self.db,'end'):
                raise ValueError('截止日与记忆库不符。')
            if ((not self.personal_only and get(self.db,'packet')) or
                    self.db.execute('SELECT 1 FROM units WHERE source IS NULL LIMIT 1').fetchone() or
                    (not self.personal_only and self.db.execute('SELECT 1 FROM vocab WHERE source IS NULL LIMIT 1').fetchone())):
                raise ValueError('还有待处理的个人或公司候选，请先完成复核或明确采用本地建议。')
            self.size=self.db.execute('SELECT count(*) FROM evidence').fetchone()[0]
            return self
        except BaseException:
            self.connection.__exit__(None,None,None)
            raise

    def __exit__(self,*args):
        self.connection.__exit__(*args)

    def picks(self,user):
        if get(self.db,'scope') not in ('company',digest('owner',user)):
            raise ValueError('单人记忆库与用户代号不符。')
        result={'terms':[], 'words':[]}
        for k,s in self.db.execute("""SELECT DISTINCT l.kind,l.raw FROM units u JOIN links l ON u.id=l.unit
                  WHERE u.owner=? AND u.source='review' AND l.kind IN ('terms','words')
                  ORDER BY l.kind,l.raw""",(digest('owner',user),)):
            result[k].append(s)
        return result

    def for_user(self,user,rows,*,projects=None):
        if get(self.db,'scope') not in ('company',digest('owner',user)):
            raise ValueError('单人记忆库与用户代号不符。')
        expected={identity(r):r for r in rows}
        result=self.db.execute("""SELECT e.mid,e.fp,e.day,u.topic,u.phrases,u.source AS personal_source,v.source AS group_source,
                   v.target AS company_topic FROM evidence e
                   LEFT JOIN units u ON u.id=e.unit
                   LEFT JOIN vocab v ON v.kind='topic' AND v.raw=u.topic
                   WHERE e.owner=?""",(digest('owner',user),))
        size=0
        aliases={}
        for row in result:
            original=expected.get(row['mid'])
            if not original or fingerprint(original)!=row['fp']:
                raise ValueError('本人消息正文与缓存有差异，请先同步对应快照或增量。')
            size+=1
            phrases=json.loads(row['phrases'] or '[]')
            for p in phrases:
                if p not in aliases:
                    aliases[p]=self.db.execute(
                        "SELECT target FROM vocab WHERE kind='phrase' AND raw=?",(p,)).fetchone()[0]
            decision=(row['topic'],phrases,row['company_topic'],sorted({aliases[p] for p in phrases if aliases[p]}))
            if projects:
                decision=projects.resolve(original,*decision,
                    personal_reject=row['personal_source']=='review' and row['topic'] is None,
                    group_reject=row['group_source']=='review' and row['company_topic'] is None)
            yield (row['day'],*decision)
        if size!=len(expected):
            raise ValueError('当前用户有未入库的消息，请先同步。')
        self.total+=size

    def finish(self):
        if self.total!=self.size:
            raise ValueError('全量导出中的用户范围与记忆库不符。')
