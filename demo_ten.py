"""Build only two anonymous, synthetic 10-message previews, in out/."""
from datetime import datetime, timedelta
from pathlib import Path
from random import Random
import json
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
HERE = ROOT / "out"
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT),str(ROOT/'prism-annual-scan'/'scripts')]
import scan
import make
import text_scan
from web.build import build

items = [
 ('09-24 10:26:21', 'web_chat', '帮我整理一下这份 Excel，去掉重复行。'),
 ('09-24 10:31:28', 'web_chat', '日期那列改成年月日。'),
 ('10-06 14:05:22', 'web_chat', '把这几行英文翻译成中文。'),
 ('11-12 09:15:12', 'web_chat', '帮我把两份 Excel 合并到一起。'),
 ('11-12 09:18:02', 'web_chat', '谢谢！'),
 ('11-19 13:46:00', 'web_chat', '帮我核对一下 Excel 里的数量。'),
 ('11-19 14:03:14', 'web_chat', '按数量从多到少排一下。'),
 ('11-28 10:58:18', 'desktop', ''),
 ('11-28 11:20:22', 'web_chat', '这周的进展怎么写得更简短？'),
 ('12-03 15:27:18', 'lark_private', ''),
]
who = 'synthetic-only'
me = [dict(user=who,id=str(i),client=client,ts='2026-'+stamp,role='user')
      for i,(stamp,client,_) in enumerate(items,1)]
chat = [dict(row,text=item[2]) for row,item in zip(me,items) if item[1]=='web_chat']
center = datetime.fromisoformat(me[-1]['ts'])

def colleagues(small):
    rng = Random(412)
    offsets = [-600,-470,-310,-95,-21,20,146,480,600] if not small else [-600,20,600]
    for n in range(1,128):
        client = rng.choice(['web_chat','web_chat','web_coworks','lark_private','desktop'])
        start = datetime(2026,1,5) + timedelta(days=rng.randrange(316))
        sessions = rng.randrange(2,45) if n%4 else 2
        timestamps = []
        for i in range(sessions):
            ts = start + timedelta(days=i*7+rng.randrange(5),hours=rng.choice([9,10,11,13,14,15,16,17]),minutes=rng.randrange(50))
            if ts.date()>datetime(2026,12,22).date():
                break
            if ts.date()==center.date():
                continue
            timestamps += [ts+timedelta(seconds=j*137) for j in range(rng.randrange(1,9))]
        if n<=len(offsets):
            timestamps.append(center+timedelta(seconds=offsets[n-1]))
        if n==2:
            timestamps.extend([center-timedelta(seconds=60), center+timedelta(seconds=24)])
        # Outside both window edges, but in the same hour.
        if 10<=n<=21:
            timestamps.append(center+timedelta(seconds=[-601,601][n%2]+((n//2-5)*53)*(1 if n%2 else -1)))
        if 22<=n<=45:
            timestamps.append(center-timedelta(minutes=90+n*4))
        for i,stamp in enumerate(timestamps):
            yield dict(user=f'cohort-{n}',id=str(i),client=client,ts=stamp.isoformat(' '))

def generate(small):
    target=HERE/('ten-private' if small else 'ten')
    target.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target) as temp:
        events=Path(temp)/'events.json'
        events.write_text(json.dumps(me+list(colleagues(small))),encoding='utf8')
        extra=Path(temp)/'extra.json'
        extra.write_text(json.dumps(text_scan.make_extra(chat,who),ensure_ascii=False),encoding='utf8')
        p=scan.make_data(events=events,user=who,extra=extra,company=True,full_history=True)
    p['demo']=True
    assert p['milestone']==p['total']==10 and p['momentPort']=='飞书端'
    assert p['others']==(None if small else 9)
    assert p['webText'].get('starter') and 'phrase' not in p['webText']
    assert who not in json.dumps(p) and 'cohort-' not in json.dumps(p)
    make.verify_profile(p)
    (target/'profile.json').write_text(json.dumps(p,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    build(p,target)
    print(f"模拟年报已生成 {target/'full.html'}")

if __name__=='__main__':
    generate(False)
    generate(True)
