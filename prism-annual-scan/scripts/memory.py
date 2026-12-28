"""本地迭代提取。导入、抽样、语义复核、增量和回溯均可在不同进程中运行。"""
import argparse
import os
from pathlib import Path
import sqlite3

from memory_store import compact, connect, get, ingest, put
from memory_review import apply, estimate, local, lookup, next_packet, revisit, status
from scan_io import read_json, write_json, reject_aliases


def parser():
    p=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    p.add_argument('--state',required=True,type=Path,help='本年报专用的私有工作目录')
    commands=p.add_subparsers(dest='command',required=True)
    sync=commands.add_parser('sync',help='导入完整快照，或显式追加差量')
    sync.add_argument('--web','--texts',required=True,type=Path,help='网页 Chat、网页 Coworks 和飞书 Pi 的本人消息')
    sync.add_argument('--end')
    sync.add_argument('--user',help='只导入该归并代号，并将状态目录锁定在此人范围')
    sync.add_argument('--delta',action='store_true')
    sync.add_argument('--sample',type=int,default=96,help='初始跨人、跨月抽样上限')
    sync.add_argument('--chunk-size',type=int,default=2000)
    sync.add_argument('--max-chunks',type=int,help='本次最多读取的块数')
    sync.add_argument('--restart-import',action='store_true',help='从头装载当前文件，放弃未完成的暂存批')
    commands.add_parser('status',help='查看断点、证据数和复核预算')
    packet=commands.add_parser('next',help='取一包候选，不调用模型')
    packet.add_argument('--out',type=Path,required=True)
    packet.add_argument('--limit',default=32,type=int)
    packet.add_argument('--packet-budget',type=int,default=6000)
    packet.add_argument('--budget',type=int,help='设置该库累计复核估算上限')
    take=commands.add_parser('apply',help='原子提交当前包决定，可幂等重试')
    take.add_argument('--in',dest='answer',type=Path,required=True)
    cancel=commands.add_parser('cancel',help='撤销指定包，候选仍待处理，预算不退')
    cancel.add_argument('--batch',required=True)
    use=commands.add_parser('local',help='明确采用未复核的本地建议')
    use.add_argument('--scope',required=True,choices=['known','personal','company','all'])
    search=commands.add_parser('lookup',help='按短词查公司标签和分组，不返回消息或个人标识')
    search.add_argument('--kind',required=True,choices=['topic','phrase'])
    search.add_argument('--match',required=True)
    search.add_argument('--limit',default=8,type=int)
    edit=commands.add_parser('revisit',help='对指定历史证据重新分类或调整全员聚类')
    edit.add_argument('--scope',required=True,choices=['personal','company'])
    edit.add_argument('--kind',required=True,choices=['topic','phrase','hint'])
    edit.add_argument('--label',required=True)
    edit.add_argument('--user')
    edit.add_argument('--only-local',action='store_true')
    return p


def execute(a):
    task=a.command
    if task=='next':
        reject_aliases([a.state],[a.out])
        if a.out.exists():
            raise ValueError('请为复核包提供新的私有文件名，以免覆盖旧文件。')
    if task=='sync' and a.state.resolve() in a.web.resolve().parents:
        raise ValueError('输入文件应位于状态目录之外。')
    with connect(a.state,create=task=='sync') as db:
        if task=='sync':
            ingest(db,a.web,end=a.end,delta=a.delta,sample=a.sample,chunk_size=a.chunk_size,
                   max_chunks=a.max_chunks,restart=a.restart_import,user=a.user)
            return status(db)
        with db:
            db.execute('BEGIN IMMEDIATE')
            if task=='next':
                body=next_packet(db,limit=a.limit,packet_budget=a.packet_budget,budget=a.budget)
                if 'items' not in body:
                    return body
            elif task=='apply':
                return dict(applied=apply(db,read_json(a.answer)))
            elif task=='local':
                local(db,a.scope)
            elif task=='cancel':
                if (get(db,'packet') or {}).get('body',{}).get('batch')!=a.batch:
                    raise ValueError('待处理包编号不符。')
                put(db,'packet',None)
            elif task=='lookup':
                return lookup(db,a.kind,a.match,a.limit)
            elif task=='revisit':
                if a.scope=='company' and a.kind=='hint':
                    raise ValueError('公司只能按话题或口头禅回溯。')
                return dict(queued=revisit(db,a.scope,a.kind,a.label,a.user,a.only_local))
        if task=='next':
            # Commit the packet first. A failed write can be repeated at no extra budget.
            write_json(a.out,body,compact=True)
            return dict(phase=body['phase'],batch=body['batch'],items=len(body['items']),
                        estimatedTokens=estimate(body),spent=get(db,'spent'))
        return status(db)


if __name__=='__main__':
    os.umask(0o077)
    cli=parser()
    try:
        print(compact(execute(cli.parse_args())))
    except (OSError,ValueError,sqlite3.Error) as exc:
        cli.error(str(exc))
