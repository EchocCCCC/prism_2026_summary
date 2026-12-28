"""Resolve only live, evidenced project forms. No prebuilt dictionary or saved counters."""
from collections import defaultdict
import json
from unicodedata import normalize

from wording import Projects


def key(s):
    return normalize('NFKC',s).strip().removesuffix('项目').strip().casefold()


def names(entries):
    for item in entries:
        yield item['name']
        yield from item.get('aliases',[])


def observed(db, owner, limit=None):
    """Return a person's declarations, never somebody else's suggestions."""
    sql = """SELECT l.raw FROM units u JOIN links l ON u.id=l.unit
             WHERE u.owner=? AND u.source IS NOT NULL AND l.kind='project' AND u.n>0
             GROUP BY l.raw ORDER BY sum(u.n) DESC,l.raw"""
    args = (owner,)
    if limit is not None:
        sql += ' LIMIT ?'
        args += (limit,)
    return [json.loads(row[0]) for row in db.execute(sql,args)]


def merge(entries, overrides=()):
    """Rebuild the alias graph from current evidence. Do not union ambiguous components.

    A reference to an abbreviation alone is a provisional name. A later explicit
    expansion may supersede it. Conflicts, cycles and their dependants stay apart.
    Local overrides win only for the forms they actually specify.
    """
    explicit=Projects(list(overrides))
    forms={}
    edges=defaultdict(set)
    for entry in entries:
        head=key(entry['name'])
        for s in names([entry]):
            k=key(s)
            forms[k]=min(forms.get(k,s),s)
            if head!=k:
                edges[k].add(head)
    canonical={s:key(name) for s,name in explicit.names.items()}
    for name in explicit.public:
        forms[key(name)]=name
    # Walk each branch once. Multiple conflicting definitions are never a bridge.
    for start in sorted(forms):
        current,path=start,set()
        while current not in canonical:
            targets=edges.get(current,())
            if not targets:
                canonical[current]=current
                break
            if current in path or len(targets)!=1:
                canonical[current]=None
                break
            path.add(current)
            current=next(iter(targets))
        for node in path:
            canonical[node]=canonical[current]
    groups={key(item['name']):dict(item,aliases=list(item.get('aliases',[]))) for item in overrides}
    conflicts=set()
    for k in sorted(forms):
        root=canonical[k]
        if root is None:
            conflicts.add(forms[k])
            continue
        group=groups.setdefault(root,dict(name=forms[root],aliases=[]))
        if k!=root and k not in explicit.names:
            group['aliases'].append(forms[k])
    return list(groups.values()),conflicts


def public_index(db):
    """Only reviewed declarations may contribute to an explicitly enabled company layer.

    A cross-person conflict also blocks a local suggestion from being used as a company alias.
    An alias is applied only for people who identified that form as a project themselves.
    """
    entries=[json.loads(raw) for raw, in db.execute("""
        SELECT DISTINCT l.raw FROM links l JOIN units u ON l.unit=u.id
        WHERE l.kind='project' AND u.source='review' AND u.n>0""")]
    merged,conflicts=merge(entries)
    return Projects(merged).names,{key(s) for s in conflicts}


def person_lexicon(reader,user,lexicon,picks):
    """Manual names, when supplied, are scoped overrides. Never mutate shared configuration."""
    entries=picks.get('projects',[])
    if not entries:
        return lexicon, set()
    overrides=(lexicon or {}).get('projects',[])
    merged,conflicts=merge(entries,overrides)
    if getattr(reader,'public_projects',None):
        catalog,blocked=reader.public_projects
        reviewed=picks['reviewedProjects']
        pinned={key(s) for s in names(overrides)}
        for group in merged:
            variants={key(s) for s in names([group])}
            if variants & (pinned|blocked) or key(group['name']) not in reviewed:
                continue
            targets={catalog[k] for k in variants & reviewed if k in catalog}
            if len(targets)==1 and key(next(iter(targets))) not in pinned:
                group['company']=targets.pop()
    return dict(lexicon or {},projects=merged),conflicts

class ProtectedForms:
    """A disputed short form can survive in a pre-existing label without its full name."""
    def __init__(self,forms):
        from text_scan import _pattern
        self.patterns=[_pattern(s) for s in forms]

    def hits(self,s):
        return bool(s) and any(p.search(s) for p in self.patterns)

    def mask(self,text):
        for pattern in self.patterns:
            text=pattern.sub(chr(0),text)
        return text


def protect(db,owners):
    """A later identification must also remove earlier private labels from public queues."""
    from memory_store import clean_vocab
    changed=False
    for owner in owners:
        entries=observed(db,owner)
        if not entries:
            continue
        private=ProtectedForms(set(names(entries)))
        labels=db.execute("""SELECT l.kind,l.raw,l.unit,v.target FROM units u JOIN links l ON u.id=l.unit
                    LEFT JOIN vocab v ON v.kind=l.kind AND v.raw=l.raw
                    WHERE u.owner=? AND l.kind IN ('topic','phrase')""",(owner,)).fetchall()
        for kind,raw,uid,target in labels:
            if private.hits(raw):
                db.execute('UPDATE links SET kind=? WHERE unit=? AND kind=? AND raw=?',
                           ('private_'+kind,uid,kind,raw))
                changed=True
            elif private.hits(target):
                db.execute('UPDATE vocab SET target=NULL,source=NULL WHERE kind=? AND raw=?',(kind,raw))
    if changed:
        clean_vocab(db)
