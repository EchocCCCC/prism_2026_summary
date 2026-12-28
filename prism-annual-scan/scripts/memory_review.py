"""Bounded, resumable review packets for the in-house agent. Never calls a model."""
import json
import re
import secrets

from memory_store import clean_vocab, compact, digest, get, put, require_loaded
from open_candidates import informative_topic, valid_phrase, valid_topic
from project_memory import observed,protect


def phase(db):
    if get(db,'import') or not get(db,'end'):
        return 'sync'
    pending = db.execute('SELECT phase FROM units WHERE phase IS NOT NULL ORDER BY phase DESC LIMIT 1').fetchone()
    if pending and pending[0]=='sample':
        return 'sample'
    if get(db,'scope')!='company':
        return 'expand' if pending else 'done'
    new_groups = db.execute('SELECT 1 FROM vocab WHERE source IS NULL LIMIT 1').fetchone()
    if new_groups and (not pending or not get(db,'sample_aligned')):
        return 'align'
    return 'expand' if pending else 'done'


def status(db):
    job=get(db,'import')
    if job:
        return dict(phase='sync',offset=job['offset'],counts=job['counts'])
    query=lambda q: db.execute(q).fetchone()[0]
    packets=get(db,'packet')
    company=get(db,'scope')=='company'
    stage=packets['body']['phase'] if packets else phase(db)
    # Internal completeness check before minimum headcount and display limits.
    groups=None
    if company and stage=='done':
        groups=dict(topic=0,phrase=0)
        groups.update(db.execute('SELECT kind,count(DISTINCT target) FROM vocab GROUP BY kind'))
    by_source=dict(db.execute("SELECT coalesce(source,'pending'),count(*) FROM units GROUP BY source"))
    return dict(phase=stage,companyGroups=groups,scope='company' if company else 'personal',end=get(db,'end'),lastSync=get(db,'last'),
                observations=query('SELECT count(*) FROM evidence'),
                filtered=query('SELECT count(*) FROM evidence WHERE unit IS NULL'),
                projectEvidence=query("SELECT count(*) FROM links WHERE kind='project'"),
                actionEvidence=query("SELECT count(*) FROM links WHERE kind='verbs' AND raw!=''"),
                distinctInputs=sum(by_source.values()),personal=by_source,
                sampleLeft=query("SELECT count(*) FROM units WHERE phase='sample'"),
                companyLeft=query("SELECT count(*) FROM vocab WHERE source IS NULL") if company else 0,
                companyLabels=query("SELECT count(*) FROM vocab") if company else 0,
                pendingBatch=packets['body']['batch'] if packets else None,
                packets=get(db,'packets',0),estimatedTokens=get(db,'spent',0),budget=get(db,'budget'))


def _free(db):
    require_loaded(db)
    if get(db,'packet'):
        raise ValueError('有待处理的复核包，请先 apply 或 cancel。')


def _personal(db,unit,choice,source):
    from discover_names import validate_projects
    from wording import Projects,review_picks
    if not isinstance(choice,list) or len(choice) not in (2,3):
        raise ValueError('个人决定需为 [话题或 null, 原句列表]，可选第三项用词提名。')
    topic,sayings=choice[:2]
    if len(choice)==3 and not isinstance(choice[2],dict):
        raise ValueError('第三项应为动作、对象、常用词和项目提名。')
    fields=dict(choice[2]) if len(choice)==3 else {}
    projects=validate_projects(fields.pop('projects',[]),unit['hint'])
    picks=list(review_picks(fields,unit['hint']))
    if 'verbs' in fields and not fields['verbs']:
        picks.append(('verbs',''))  # explicit negative decision suppresses local guesses
    picks.extend(('project',compact(entry)) for entry in projects)
    if topic is not None and not valid_topic(topic):
        raise ValueError('话题需为安全的 2 至 12 字短标签。')
    # Drop only the weak topic. This decision can still contain valid verbs, terms
    # or quotations, and the remaining entries in the packet need no new review.
    if not informative_topic(topic):
        topic=None
    if (not isinstance(sayings,list) or len(sayings)>3 or
        not all(unit['can_quote'] and valid_phrase(s) and s in unit['hint'] for s in sayings)
        or len(set(sayings))!=len(sayings)):
        raise ValueError('口头禅需为本条线索中的连续原话，最多三句，禁止改写或重复。')
    uid=unit['id']
    db.execute('UPDATE units SET topic=?,phrases=?,source=?,phase=NULL WHERE id=?',
               (topic,compact(sayings),source,uid))
    # 私人词汇只供本地计数，和公司分组分开。回溯/撤回时沿用同一证据的清理逻辑。
    for kind,word in picks:
        db.execute('INSERT INTO links VALUES(?,?,?)',(kind,word,uid))
    private=Projects(projects) if projects else None
    for kind,labels in [('topic',[topic] if topic else []),('phrase',sayings)]:
        for label in labels:
            db.execute('INSERT INTO links VALUES(?,?,?)',(kind,label,uid))
            if (private and private.hits(label)) or (kind=='topic' and '项目' in unit['hint'] and not projects):
                continue
            db.execute('INSERT OR IGNORE INTO vocab(kind,raw) VALUES(?,?)',(kind,label))


def _align(db,key,label,source):
    kind,raw=key
    if label is not None:
        if kind=='topic' and not valid_topic(label):
            raise ValueError('公司话题须为安全的通用短标签。')
        if kind=='topic' and (not informative_topic(raw) or not informative_topic(label)):
            label=None
        if kind=='phrase':
            if (not valid_phrase(label) or not re.search('[一-鿿]',label) or not db.execute(
                    "SELECT 1 FROM vocab WHERE kind='phrase' AND raw=?",(label,)).fetchone()):
                raise ValueError('公司口头禅代表句需来自已有的真实候选，且包含中文。')
    db.execute('UPDATE vocab SET target=?,source=? WHERE kind=? AND raw=?',(label,source,kind,raw))


def reconcile(db):
    """A rejected or renamed raw label cannot remain the representative of another row.
    Flattening would guess intent. Reopen just those edges for explicit review.
    """
    db.execute("""UPDATE vocab AS v SET source=NULL,target=NULL
                  WHERE v.source IS NOT NULL AND v.target IS NOT NULL AND v.raw!=v.target
                  AND EXISTS (SELECT 1 FROM vocab r WHERE r.kind=v.kind AND r.raw=v.target
                              AND r.source IS NOT NULL AND r.target IS NOT r.raw)""")


def _history(db,owner):
    rows=db.execute("""SELECT l.kind,l.raw,sum(u.n) n FROM units u JOIN links l ON u.id=l.unit
                      WHERE u.owner=? AND u.source IS NOT NULL AND l.kind IN ('topic','phrase')
                      GROUP BY l.kind,l.raw
                      ORDER BY n DESC,l.raw LIMIT 8""",(owner,))
    return [[a,b,n] for a,b,n in rows if a!="topic" or informative_topic(b)]


def lookup(db,kind,match,limit=8):
    """Bounded internal concordance for resolving aliases that fell outside the packet."""
    require_loaded(db)
    if get(db,'scope')!='company':
        raise ValueError('个人库没有公司分组。')
    if not match.strip() or len(match)>12 or not 1<=limit<=20:
        raise ValueError('请用 1 至 12 字查询，最多返回 20 个标签。')
    rows=db.execute("""SELECT raw,target,source FROM vocab WHERE kind=?
                       AND (instr(lower(raw),lower(?))>0 OR instr(lower(target),lower(?))>0)
                       ORDER BY (source='review') DESC,raw LIMIT ?""",(kind,match,match,limit+1))
    hits=[dict(raw=row[0],group=row[1] if row[2] else None,source=row[2] or 'pending')
          for row in rows]
    return dict(matches=hits[:limit],more=len(hits)>limit)


def _public(db,stage):
    # Personal review may reuse topic names but never another person's quotations.
    if get(db,'scope')!='company':
        return []
    return [[k,t] for k,t in db.execute("""SELECT kind,target FROM vocab
               WHERE source='review' AND target IS NOT NULL AND (kind='topic' OR ?='align')
               GROUP BY kind,target ORDER BY count(*) DESC,kind,target LIMIT 12""",(stage,))
            if k!='topic' or informative_topic(t)]


def _options(db,stage,limit):
    if stage=='align':
        for k,s in db.execute('SELECT kind,raw FROM vocab WHERE source IS NULL ORDER BY kind,raw LIMIT ?',(limit,)):
            people=db.execute('''SELECT count(DISTINCT u.owner) FROM links l JOIN units u ON u.id=l.unit
                                 WHERE l.kind=? AND l.raw=?''',(k,s)).fetchone()[0]
            yield [k,s],dict(kind=k,label=s,people=people),None
    else:
        for u in db.execute('SELECT * FROM units WHERE phase=? ORDER BY owner,id LIMIT ?',(stage,limit)):
            suggestion=json.loads(u['proposal'])
            if not informative_topic(suggestion[0]):
                suggestion[0]=None
            yield u['id'],dict(hint=u['hint'],n=u['n'],suggest=suggestion,
                               quote=bool(u['can_quote'])),u['owner']


def estimate(packet):
    # Conservative budgeting proxy: one unit per input UTF-8 byte plus room for decisions.
    allowance=64 if packet.get('phase')=='align' else 160
    return len(compact(packet).encode('utf-8'))+allowance*len(packet['items'])+96


def next_packet(db, *, limit=32, packet_budget=6000, budget=None):
    require_loaded(db)
    if not 1<=limit<=500 or packet_budget<1 or (budget is not None and budget<0):
        raise ValueError('条目数须为 1 至 500，预算须为非负值。')
    existing=get(db,'packet')
    if existing:
        return existing['body']
    if budget is not None:
        put(db,'budget',budget)
    stage=phase(db)
    if stage=='done':
        return dict(phase='done')
    if stage=='expand':
        put(db,'sample_aligned',True)
    remaining=get(db,'budget')
    if remaining is not None:
        remaining=max(0,remaining-get(db,'spent',0))
    cap=packet_budget if remaining is None else min(remaining,packet_budget)
    body=dict(batch=secrets.token_hex(12),phase=stage,company=_public(db,stage),items=[])
    keys=[]
    owners={}
    for key,item,owner in _options(db,stage,limit):
        item['id']=str(len(keys)+1)
        if owner:
            item['person']=owners.setdefault(owner,len(owners)+1)
            if not any(i.get('person')==item['person'] for i in body['items']):
                personal_projects=observed(db,owner,limit=5)
                if personal_projects:
                    item['priorProjects']=personal_projects
                history=_history(db,owner)
                if history:
                    item['prior']=history
        body['items'].append(item)
        if not keys:
            while estimate(body)>cap and body['company']:
                body['company'].pop()
            if estimate(body)>cap:
                item.pop('prior',None)
            if estimate(body)>cap:
                item.pop('priorProjects',None)
        if estimate(body)>cap:
            needed=estimate(body)
            body['items'].pop()
            if not keys:
                return dict(phase='budget',minPacket=needed,remaining=remaining)
            break
        keys.append(key)
    if not keys:
        raise ValueError('复核队列与断点不一致。')
    put(db,'packet',dict(keys=keys,body=body))
    put(db,'spent',get(db,'spent',0)+estimate(body))
    put(db,'packets',get(db,'packets',0)+1)
    return body


def apply(db,answer):
    require_loaded(db)
    if (not isinstance(answer,dict) or set(answer)!={'batch','decisions'} or
        not isinstance(answer['batch'],str) or not isinstance(answer['decisions'],dict)):
        raise ValueError('决定文件只接受 batch 和 decisions。')
    batch=answer['batch']
    stamp=digest(answer)
    receipt=db.execute('SELECT digest FROM receipts WHERE batch=?',(batch,)).fetchone()
    if receipt:
        if receipt[0]==stamp:
            return False
        raise ValueError('已完成的复核包不能换一份决定重复提交。')
    saved=get(db,'packet')
    if not saved or saved['body']['batch']!=batch:
        raise ValueError('批次不符，请读取当前复核包。')
    body=saved['body']
    choices=answer['decisions']
    if set(choices)!={i['id'] for i in body['items']}:
        raise ValueError('请逐项决定，不能漏项或添加编号。')
    owners=set()
    for item,key in zip(body['items'],saved['keys']):
        value=choices[item['id']]
        if body['phase']=='align':
            _align(db,key,value,'review')
        else:
            unit=db.execute('SELECT * FROM units WHERE id=?',(key,)).fetchone()
            _personal(db,unit,value,'review')
            owners.add(unit['owner'])
    protect(db,owners)
    if body['phase']=='align':
        reconcile(db)
    db.execute('INSERT INTO receipts VALUES(?,?)',(batch,stamp))
    put(db,'packet',None)
    return True


def local(db,scope):
    """Explicit cost/recall trade-off. Never replace a completed review."""
    _free(db)
    if scope in ('known','personal','all'):
        if scope=='known' and phase(db)!='expand':
            raise ValueError('仅在个人扩展阶段复用已复核的建议。')
        if scope=='known':
            put(db,'sample_aligned',True)
        query="SELECT * FROM units WHERE source IS NULL ORDER BY id"
        owners=set()
        for u in db.execute(query):
            proposal=json.loads(u['proposal'])
            if scope=='known':
                # Reuse an exact approved decision for this person only.
                if len(proposal)>2 or '项目' in u['hint'] or proposal==[None,[]] or not db.execute("""SELECT 1 FROM units
                        WHERE owner=? AND source='review' AND topic IS ? AND phrases=? LIMIT 1""",
                        (u['owner'],proposal[0],compact(proposal[1]))).fetchone():
                    continue
            _personal(db,u,proposal,'local')
            owners.add(u['owner'])
        protect(db,owners)
    if scope in ('company','all') and get(db,'scope')=='company':
        pending=list(db.execute('SELECT kind,raw FROM vocab WHERE source IS NULL'))
        for kind,raw in pending:
            target=raw if kind=='topic' or re.search('[一-鿿]',raw) else None
            _align(db,(kind,raw),target,'local')
        reconcile(db)


def revisit(db,scope,kind,label,user=None,only_local=False):
    """Queue a specific split/merge/false positive, not all historical messages."""
    _free(db)
    if not label.strip() or label.strip()!=label:
        raise ValueError('须指定有效的回溯范围。')
    if user is not None and (not user or user.strip()!=user):
        raise ValueError('请检查回溯的用户代号。')
    if scope=='company':
        if get(db,'scope')!='company':
            raise ValueError('个人库没有公司分组。')
        if user is not None:
            raise ValueError('公司标签不接受个人筛选。')
        cond=" AND source='local'" if only_local else ''
        result=db.execute("""UPDATE vocab SET source=NULL WHERE kind=? AND source IS NOT NULL
                            AND (raw=? OR target=?)"""+cond,(kind,label,label))
    else:
        if kind=='hint':
            where='instr(hint,?)>0'
            args=[label]
        else:
            where='id IN (SELECT unit FROM links WHERE kind IN (?,?) AND raw=?)'
            args=[kind,'private_'+kind,label]
        if user:
            where+=' AND owner=?'
            args.append(digest('owner',user))
        if only_local:
            where+=" AND source='local'"
        result=db.execute("UPDATE units SET phase='expand',source=NULL WHERE source IS NOT NULL AND "+where,args)
        db.execute('DELETE FROM links WHERE unit IN (SELECT id FROM units WHERE source IS NULL)')
        clean_vocab(db)
    return result.rowcount
