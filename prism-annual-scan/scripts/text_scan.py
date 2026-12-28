"""离线汇总指定用户的网页 Chat 输入。只在限定的词表内提供匿名分组供复核。"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, date
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import re
import sys
import unicodedata

from message_flags import excluded, flag
from scan_io import parse_json, read_json, reject_aliases, write_json

DEFAULT_END = '2026-12-22'
TOPIC_LIMIT = 10
TERM_LIMIT = 3

# 只有已确认可公开展示的短语、线索和标签进入汇总及复核表。
PHRASES = ('再短一点','再短点','再长一点','再来一版','说人话','直接给结论','举个例子','换个说法',
           '再详细一点','再优化一下','不要改其他地方','用中文回答','继续','帮我优化一下',
           '给我完整代码','简单一点','保留原意','重新写一遍','不要废话','直接给我结果',
           '再改一下','再润色一下','不要改格式','去掉AI味','通俗一点','先给结论','分点说明')
STARTERS = ('麻烦帮我','请帮我','帮我','麻烦你','请问','能不能','帮忙','能否','请你')
VERBS = ('整理','分析','翻译','总结','优化','润色','检查','对比','解释','提取','校对','生成','改写','归纳','计算','合并')
TERMS = ('Excel','SQL','Python','PPT','Word','PDF','周报','报表','会议纪要','邮件','合同','公式',
         '自动化','测试','脚本','图表','流程图','数据分析','需求文档','复盘','演示文稿','进度表')
CHARS = '改写查算画读调做看找列排核拆填讲译转删补修测合选审比传导'
# 优先单义规则。额外线索仅用于提出候选，需在复核步骤明确选择。
TOPICS = {
    '写周报': r'(?:写|改|优化|整理|更新|生成|润色|汇总).{0,12}周报|周报.{0,8}(?:润色|修改|优化)',
    '整理表格': r'(?:整理|合并|拆分|去重|核对|统计|汇总).{0,10}(?:excel|表格|报表)|(?:excel|表格|报表).{0,10}(?:整理|合并|拆分|去重|核对|汇总)',
    '排查代码问题': r'(?:代码|脚本|python|sql).{0,16}(?:报错|错误|异常|跑不通|bug)|(?:排查|调试|修复).{0,10}(?:代码|脚本|python|sql)',
    '翻译': r'翻译|译成|翻成(?:中|英|德|日)文|中译英|英译中',
    '写邮件': r'(?:写|拟|回|润色|改).{0,10}邮件|邮件.{0,10}(?:润色|改写)',
    '整理会议纪要': r'(?:写|整理|提炼|生成|总结).{0,10}会议纪要',
    '数据分析':r'(?:分析|可视化).{0,8}(?:数据|趋势)|数据.{0,6}(?:分析|可视化)',
    '做演示文稿': r'(?:做|写|生成|改|优化|美化).{0,10}(?:PPT|演示文稿)',
    '写脚本': r'(?:写|生成|编写|开发).{0,12}(?:脚本|程序)|用\s*Python.{0,8}实现',
    '润色文案': r'(?:润色|改写|优化).{0,8}(?:文案|文章|说明|文字)',
    '编写公式': r'(?:帮我|写|给|编|求).{0,8}公式|公式.{0,5}(?:写|改)',
}
CUES = {
    '整理表格':('Excel','表格','报表','行列','重复行','重复项','两列','行数据','单元格','透视表'),
    '排查代码问题':('报错','调试','跑不通','堆栈','修复','bug'),
    '写脚本':('Python','脚本','程序','代码','自动化'),
    '数据分析':('数据','趋势','图表','分析','统计'),
    '翻译':('译文','英文版','中文版','英语怎么说','换成英文'),
    '写周报':('周报','每周汇报','本周工作','下周计划'),
    '写邮件':('邮件','收件人','回信'),
    '整理会议纪要':('会议纪要','会上讨论','会议记录'),
    '做演示文稿':('演示文稿','PPT','幻灯片'),
    '润色文案':('文案','润色','改写','文字'),
    '编写公式':('公式','函数'),
}
ACTIONS = ('去重','删掉','去掉','重复','合并','汇总','拆分','列出','筛选','分组','总结','提炼','整理',
           '编写','撰写','修改','运行','报错','优化','自动','抓取','格式化','写一份','改成','转换','译成','核对')
SKIP = re.compile(r'```.*?(?:```|$)|~~~.*?(?:~~~|$)|<blockquote\b.*?(?:</blockquote>|$)|'
                  r'(?m:^\s*>[^\n]*)|`[^`]*`|「[^」]*」|“[^”]*”|"[^"]*"|‘[^’]*’|'
                  r"『[^』]*』|(?<![a-z0-9])'[^'\n]+'(?![a-z0-9])|"
                  r'https?://\S+|\S+@\S+', re.I | re.S)
PASTE = re.compile(r'(?im)^\s*(?:from:|to:|cc:|发件人[:：]|收件人[:：]|主题[:：]|主旨[:：]|'
                   r'原始邮件|转发邮件|def\s+\w+\(|import\s+\w+|select\b.*\bfrom\b|'
                   r'(?:const|let|var)\s+\w+\s*=|(?:[\w.]+)?Exception:|traceback\b|<html|[{[]\s*["{])')
NEGATIVE = re.compile(r'不要|不用|无需|别再|别帮|不希望|不是让|(?:并)?不是要|(?:并)?不想|'
                      r'不需要|不必|禁止|不许|并非|不再|忽略(?:上面|以上|之前|所有)')
DEFAULTS = dict(phrases=PHRASES, starters=STARTERS, terms=TERMS, verbs=VERBS, chars=tuple(CHARS))


def _digest(data):
    return sha256(json.dumps(data,ensure_ascii=False,separators=(',',':'),sort_keys=True).encode('utf-8')).hexdigest()


def proof(row):
    """仅用于比对输入导出范围，不把消息原文带进摘要。"""
    return _digest([row[k] for k in ('user','id','client','ts')])


def read_rows(path):
    path = Path(path)
    with path.open(encoding='utf-8-sig') as f:
        first = next((line for line in f if line.strip()), '')
        if first.lstrip().startswith('['):
            rows = parse_json(first + f.read())
            if not isinstance(rows,list):
                raise ValueError('消息数组格式错误。')
            yield from rows
        elif first:
            yield parse_json(first)
            for line in f:
                if line.strip():
                    yield parse_json(line)


def messages(rows,user,end=DEFAULT_END):
    if not isinstance(user,str) or not user.strip() or user!=user.strip():
        raise ValueError('请使用非空的归并用户代号。')
    if not isinstance(end,str) or not end.startswith('2026-') or date.fromisoformat(end).isoformat()!=end:
        raise ValueError('请使用 YYYY-MM-DD 格式的 2026 年日期。')
    seen = {}
    for i,row in enumerate(rows,1):
        if not isinstance(row,dict):
            raise ValueError(f'第 {i} 项应为消息对象。')
        if (row.get('user')!=user or row.get('client')!='web_chat' or
                row.get('role')!='user' or excluded(row, i)):
            continue
        text = row.get('text')
        if not isinstance(text,str) or not text.strip() or re.fullmatch(r'/(?:new|reset|help|clear|stop)',text.strip(),re.I):
            continue
        key,ts = row.get('id'),row.get('ts')
        try:
            valid = datetime.strptime(ts,'%Y-%m-%d %H:%M:%S').isoformat(' ')==ts
        except (TypeError,ValueError):
            valid = False
        if not valid or not isinstance(key,str) or not key.strip() or key!=key.strip():
            raise ValueError(f'第 {i} 项消息 ID 或北京时间无效。')
        if not '2026-01-01'<=ts[:10]<=end:
            continue
        fingerprint = _digest([ts,text,flag(row,'is_paste',i)])
        if key in seen:
            if seen[key] != fingerprint:
                raise ValueError(f'第 {i} 项与已有的同 ID 消息冲突，请先核对。')
            continue
        seen[key] = fingerprint
        yield row


def _pattern(s):
    return re.compile(r'(?<![a-z0-9_])'+re.escape(s)+r'(?![a-z0-9_])' if s.isascii()
                      else re.escape(s),re.I)


def _has_phrase(phrase, text, clauses):
    # 「不要改格式」本身是口头禅。「别再说不要改格式」则否定了候选短语。
    if phrase == '继续':
        return bool(re.fullmatch(r'继续[!。,~.]*',text))
    for clause in clauses:
        pos = clause.find(phrase)
        if pos >= 0 and not NEGATIVE.search(clause,0,pos):
            return True
    return False


def vocabulary(custom):
    custom = {} if custom is None else custom
    if not isinstance(custom,dict) or set(custom)-set(DEFAULTS)-{'cues'}:
        raise ValueError('请核对词表字段。')
    def labels(values):
        if not isinstance(values,list) or not all(isinstance(k,str) and re.fullmatch(r'[\u4e00-\u9fffA-Za-z0-9]{1,12}',k) for k in values):
            raise ValueError('扩展词限 1 至 12 个汉字、英文字母或数字。')
        return values
    vocab = {k:tuple(dict.fromkeys(v+tuple(labels(custom.get(k,[]))))) for k,v in DEFAULTS.items()}
    if not all(re.fullmatch('[一-鿿]',s) for s in vocab['chars']):
        raise ValueError('年度字词表需使用单个汉字。')
    cues = custom.get('cues',{})
    if not isinstance(cues,dict) or not all(re.fullmatch('[一-鿿]{2,10}',k) for k in cues):
        raise ValueError('主题标签应为 2 至 10 个汉字。')
    options = {k:list(v) for k,v in CUES.items()}
    for k,v in cues.items():
        options.setdefault(k,[]).extend(labels(v))
    def patterns(names):
        # 关键词与线索忽略大小写。扩展词表重复写入的 Excel 和 EXCEL 属于同一个词。
        words = {}
        for word in names:
            words.setdefault(word.casefold(),word)
        return {w:_pattern(w) for w in words.values()}
    vocab['terms'] = patterns(vocab['terms'])
    vocab['cues'] = {label:patterns(names) for label,names in options.items()}
    vocab['starters'] = sorted(vocab['starters'],key=len,reverse=True)
    return vocab

def _review_entry(text, vocab):
    """只把词表线索分组，不让输入中的命令或专名进入 AI 上下文。"""
    if NEGATIVE.search(text):
        return None
    rule = [k for k,pattern in TOPICS.items() if re.search(pattern,text,re.I)]
    if len(rule)>1:
        return None
    cues = set()
    options = set(rule)
    for label,patterns in vocab['cues'].items():
        matches = {cue for cue,pattern in patterns.items() if pattern.search(text)}
        if matches:
            options.add(label)
            cues.update(matches)
    if not options:
        return None
    cues.update(a for a in ACTIONS if a in text)
    return dict(clues=sorted(cues), options=sorted(options), default=rule[0] if rule else None)


def _story(data):
    topics = data.get('topics',[])
    phrase = data.get('phrase')
    terms = data.get('terms',[])
    notes = []
    if topics:
        main = topics[0][0]
        data['oneLine'] = f'这一年，你常来找我{main}。'
        if data.get('topicChange'):
            notes.append(data['topicChange'])
        elif len(topics)>1:
            notes.append(f'说起这一年，我先想起的是两件事。陪你{main}，也陪你{topics[1][0]}。')
        else:
            notes.append(f'翻开日志，有 {topics[0][1]} 条消息，我们聊的都是怎么{main}。')
    elif terms:
        notes.append(f'翻过这本日志，光是「{terms[0][0]}」就出现在 {terms[0][1]} 个不同的日子里。')
        data['oneLine'] = notes[0]
    if phrase:
        if phrase[0] in ('再短一点','再短点','简单一点','直接给结论','直接给我结果','先给结论','不要废话'):
            notes.append(f'记得你说过「{phrase[0]}」。这封信我也写短一点。')
        else:
            notes.append(f'我在页边抄下了你常说的一句「{phrase[0]}」。')
        data.setdefault('oneLine',f'今年，我记住了你的「{phrase[0]}」。')
    if notes:
        closing = {
            '整理表格':'希望明年的表格少一列，留给自己的时间多一点。',
            '写周报':'希望下一份周报能早点写完，赶上一趟不着急的回家路。',
            '排查代码问题':'愿明年的第一段代码，第一次运行就通过。',
            '写脚本':'愿你写下的脚本能替你省点事，省下的时间也能留给自己。',
            '做演示文稿':'希望下次，第一版就能定稿。',
        }
        notes.append(closing.get(topics[0][0] if topics else '', '谢谢你带我一起出海。愿明年有更多时间，留给你自己。'))
        data['letter'] = '\n'.join(notes)


def make_extra(rows,user,end=DEFAULT_END,*,lexicon=None,review=None,review_out=None):
    vocab = vocabulary(lexicon)
    counts, days, facts = Counter(), defaultdict(set), Counter()
    proofs, groups, group_days = [], {}, defaultdict(Counter)
    review = {} if review is None else review
    if not isinstance(review,dict) or set(review)-{'topics','annualChar','phrase'} or not isinstance(review.get('topics',{}),dict):
        raise ValueError('复核只接收 topics 映射、annualChar 和 phrase 选项。')

    def hit(field,label,d,n=1):
        counts[field,label] += n
        days[field,label].add(d)

    def ranked(field,minimum=3,by_day=False):
        pairs = [[label,len(dates) if by_day else counts[category,label]]
                 for (category,label),dates in days.items() if category==field
                 and len(dates)>=2 and counts[category,label]>=minimum]
        return sorted(pairs,key=lambda pair:(-pair[1],pair[0]))

    for row in messages(rows,user,end):
        day,raw = row['ts'][:10],row['text']
        proofs.append(proof(row))
        length = len(re.sub(r'\s','',raw))
        facts['coverage'] += 1
        facts['characters'] += length
        facts['longest'] = max(facts['longest'],length)
        facts['short'] += length<5
        facts['long'] += length>500
        if len(raw)>300 or len(raw.splitlines())>5 or PASTE.search(raw) or row.get('is_paste'):
            continue
        clean = unicodedata.normalize('NFKC',raw).strip()
        facts['thanks'] += bool(re.fullmatch(r'谢谢[!。,.、~?]*',clean))
        text = ' '.join(SKIP.sub(' ',clean).split())
        if not text:
            continue
        facts['english'] += bool(re.fullmatch(r'[ -~]+',text) and len(re.findall(r'[a-zA-Z]+',text))>=3)
        facts['polite'] += bool(re.search('请|麻烦|谢谢|辛苦|多谢|劳烦',text))
        denied = NEGATIVE.search(text)
        facts['shorter'] += not denied and bool(re.search('再短|精简|简短|简洁|简化|缩短|少写|压缩到',text))
        facts['detail'] += not denied and bool(re.search('详细|展开说|多写|举个例子|具体一点',text))
        for char in vocab['chars']:
            n = text.count(char)
            if n:
                hit('annualChar',char,day,n)
        for s in vocab['starters']:
            if text.startswith(s):
                hit('starter',s,day)
                break
        clauses = re.split(r'[,。.;!?、]+',text) if denied else (text,)
        for p in vocab['phrases']:
            if p in text and _has_phrase(p,text,clauses):
                hit('phrase',p,day)
        for verb in vocab['verbs']:
            if not denied and verb in text:
                hit('verbs',verb,day)
        if not denied:
            for fmt in ('表格','列表','Markdown','JSON','大纲','分点','段落'):
                if re.search(r'(?:用|输出|以|按|做成|整理成|转成|生成|写成|改成).{0,4}'+fmt, text,re.I):
                    hit('format',fmt,day)
        terms = sorted(w for w,p in vocab['terms'].items() if p.search(text))
        for word in terms:
            hit('terms',word,day)
        for pair in combinations(terms,2):
            hit('together',pair,day)
        item = _review_entry(text,vocab)
        if item:
            key = _digest(item)[:16]
            groups.setdefault(key,item)
            group_days[key][day] += 1

    decisions = review.get('topics',{})
    if set(decisions)-set(groups):
        raise ValueError('主题复核中有未知组，请按当前词表与数据重新导出。')
    periods = [Counter(),Counter()]
    dated = [defaultdict(set),defaultdict(set)]
    for key,item in groups.items():
        label = decisions.get(key,item['default'])
        if label is None:
            continue
        if label not in item['options']:
            raise ValueError('分类不在该组候选主题内。')
        for day,n in group_days[key].items():
            hit('topics',label,day,n)
            half = int(day[5:7]>'06')
            periods[half][label] += n
            dated[half][label].add(day)
    result = {k:v for k,v in facts.items() if v>0}
    candidates = {}
    for field in ('phrase','annualChar','starter','format'):
        top = ranked(field)
        if field in ('annualChar','phrase'):
            candidates[field] = top[:3]
            choice = review.get(field,top[0][0] if top else None)
            if choice is None:
                continue
            top = [pair for pair in top[:3] if pair[0]==choice]
            if not top:
                raise ValueError('复核的字或短语未通过出现次数和天数检查。')
        if top:
            result[field] = top[0]
    terms = ranked('terms',2,True)
    if terms:
        result['terms'] = terms[:TERM_LIMIT]
        spans = sorted(((-len({d[:7] for d in days['terms',t]}),t) for t,_ in terms))
        if spans[0][0]<=-2:
            result['months'] = [spans[0][1],-spans[0][0]]
    pairs = ranked('together',2)
    if pairs:
        result['together'] = [*pairs[0][0],pairs[0][1]]
    verbs = ranked('verbs')
    if verbs:
        result['verbs'] = [w for w,_ in verbs[:3]]
    topics = ranked('topics',2)
    if topics:
        result['topics'] = topics[:TOPIC_LIMIT]
    def leader(i):
        top = periods[i].most_common(2)
        if top and (len(top)==1 or top[0][1]>top[1][1]) and len(dated[i][top[0][0]])>=2:
            return top[0][0]
    early,late = leader(0),leader(1)
    if early and late and early!=late:
        result['topicChange'] = f'上半年最常聊的是「{early}」，下半年换成了「{late}」。'
    _story(result)
    if review_out is not None:
        review_out.update(candidates)
        review_out['groups'] = {k:{**v,'messages':sum(group_days[k].values())} for k,v in sorted(groups.items())}
    return dict(user=user,end=end,webText=result,webProof=sorted(proofs))


def extract(rows,user,end=DEFAULT_END,**kwargs):
    return make_extra(rows,user,end,**kwargs)['webText']


def main():
    import os
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',required=True,type=Path,help='网页 Chat 消息 JSON 或 JSONL')
    p.add_argument('--user',required=True,help='内部使用的归并用户代号')
    p.add_argument('--output',required=True,type=Path,help='仅供统计程序使用的 extra JSON')
    p.add_argument('--end',default=DEFAULT_END,help='年报截止日，含当天')
    p.add_argument('--review-out',type=Path,help='另存封闭词表的匿名复核线索')
    p.add_argument('--review',type=Path,help='对本次提取的候选进行复核后给出的选择')
    p.add_argument('--lexicon',type=Path,help='经审核的补充词表')
    a = p.parse_args()
    def get(path):
        data = read_json(path) if path else {}
        if not isinstance(data,dict):
            raise ValueError('复核与词表文件须为 JSON 对象。')
        return data
    try:
        reject_aliases([a.input, a.review, a.lexicon], [a.output, a.review_out])
        queue = {}
        extra = make_extra(read_rows(a.input),a.user,a.end,lexicon=get(a.lexicon),
                           review=get(a.review),review_out=queue)
        for path,obj in ((a.output,extra),(a.review_out,queue)):
            if path:
                write_json(path, obj)
        count = extra['webText'].get('coverage',0)
        print(f'个人网页 Chat 有效正文 {count} 条。')
        if not count:
            print('未匹配到有效网页正文，请检查 user、role、client、日期和正文。')
    except (ValueError,OSError) as exc:
        p.error(str(exc))


if __name__=='__main__':
    main()
