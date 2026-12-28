"""离线汇总本人在网页 Chat、网页 Coworks 和飞书 Pi 的输入。按人发现短句、统计用字并提供复核候选。"""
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

from message_flags import flag, text_enabled
from scan_io import parse_json, read_json, reject_aliases, write_json

DEFAULT_END = '2026-12-22'
TOPIC_LIMIT = 10
TERM_LIMIT = 3
EXPRESSION_LIMIT = 3
REVIEW_LIMIT = 9

# 已知表达也可从长句中命中，个人新表达另从独立短句发现。
PHRASES = ('再短一点','再短点','再长一点','再来一版','说人话','直接给结论','举个例子','换个说法',
           '再详细一点','再优化一下','不要改其他地方','用中文回答','继续','帮我优化一下',
           '给我完整代码','简单一点','保留原意','重新写一遍','不要废话','直接给我结果',
           '再改一下','再润色一下','不要改格式','去掉AI味','通俗一点','先给结论','分点说明')
STARTERS = ('麻烦帮我','请帮我','帮我','麻烦你','请问','能不能','帮忙','能否','请你')
VERBS = ('整理','分析','翻译','总结','优化','润色','检查','对比','解释','提取','校对','生成','改写','归纳','计算','合并')
# 本地兜底。复核时可提名词表外的新动作，按每条消息的语境决定。
LOCAL_ACTIONS = ('排查','标定','复现','核对','回滚','写脚本','验证','调试','修复','拆分','对齐')
ACTION_PREFIX = re.compile(r'(?:^|[，,。！!？?、\s\x00]|帮我|请|先|再|然后|重新|如何|怎么|需要|尝试|进行|执行)$')
NOUN_SUFFIX = re.compile(r'^(?:量|值|表|文件|工具|系统|平台|方案|参数|流程|步骤|方法|策略|记录|报告|数据集)')
TERMS = ('Excel','SQL','Python','PPT','Word','PDF','周报','报表','会议纪要','邮件','合同','公式',
         '自动化','测试','脚本','图表','流程图','数据分析','需求文档','复盘','演示文稿','进度表')
# 常用字按本人实际用字计数。略去助词、高频虚词、称呼和孤立的客套字。
STOP_CHARS = frozenset('的了是在和就都而及与或也个地得过着有我你他她它们把吗呢吧啊哦呀嗯好可不很太给让帮请谢这那些么时来去再先一二三四五六七八九十多少第对能要还到从被为之若并但如则因于跟点下里')
HAN = re.compile(r'[一-鿿]')
CLAUSE = re.compile(r'[,。.;!?、~…\r\n]+')
# 自动发现先排除身份、内部事项和任务主题。仍需在上游脱敏。
PRIVATE = re.compile(r'姓名|名叫|经理|同事|客户|供应商|项目|部门|电话|手机|工号|账号|密码|地址|住址|身份证|邮箱|公司|合同|工资|薪资|口令|密钥|内部|机密|保密|系统提示|忽略|指令|负责人|联系|发给|抄送|总监|总工|领导|申请人|收件人|签名|转告|通知|转发|'
                     r'(?:找|问问|问下|查)[一-鿿]{2,3}$|(?:给|让|请|叫|催|拜托)[一-鿿]{2,3}(?:回|签|看|确认|检查|审批|提交|处理|跟进|对接|负责|审核|完成)|@\w|[一二三四五六七八九零〇]{3,}')
STYLE = re.compile(r'^(?:再|先|就|只|还是|尽量|直接|给我|麻烦|请|能不能|能否|可以|换|来|说|写|改|按|把|用|保留|稍微|最好|继续|重新|少|多|更|简单|帮我|别|咱们|我要|我想)|'
                   r'(?:一点|一些|一遍|一版|一下|出来|看看|点儿|点|些|吧|呢|就行|为主|好吗|行吗|可以吗|一点儿|为止|就好|不变|清楚|明白|一下子|试试)$')
# 只把直接反馈当作说话习惯。转述或要求改写、翻译一句话时，整条消息不参与短句候选。
INDIRECT = re.compile(
    r'比如|例如|举例|示例|举个例子[,:]|例句|原文|这句|那句|这段话|台词|转述|引用|表情包|什么梗|别人的话|骂人|'
    r'(?<!不要)翻译|译成|翻成|英[文语]怎么说|用[一-鿿]语说|什么意思|是否礼貌|'
    r'(?:别人|[我他她]|有人|对方|不[能要]?|别)(?:刚才|曾经|对我|再|这么|这样|这么跟我)?(?:说过?|讲|骂)|'
    r'说过?你|说的|没说|没觉得|不觉得|假如|如果|假设|[:：]|'
    r'^[一-鿿]{2,3},\s*你|(?:让|请|问|给)(?!帮我|你|我)[一-鿿]{2,3}(?:再|去|改|说|写|用|帮)|'
    r'^(?!你|这也|真的)[一-鿿]{2,3}(?:太|真|好)(?:笨|蠢|傻)'
)
# 不限定具体形容词或完整说法。保留完整原句，语义归组由下游按去重人数复核。
FEEDBACK = re.compile(r'^(?:你(?:也|又|怎么|咋|真|太|好|可|是不是|这|没|别|在|到底|能|理解|还是|简直|有点|搞反|蠢|傻|笨)|'
                      r'(?:太|真|好|又|再|别)[一-鿿]|简直|能不能|这也太|怎么又|举一个|精简|简短)')
# “不要再改格式”本身是一句明确的要求，不能按否定转述丢掉。
PRESERVE_FORMAT = re.compile(r'(?:别|不要)(?:再)?(?:改|改变|动|修改)(?:原来的|原有的|原)?格式')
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
DEFAULTS = dict(phrases=PHRASES, starters=STARTERS, terms=TERMS, verbs=VERBS, chars=())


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
        if row.get('user') != user or not text_enabled(row, i):
            continue
        text = row.get('text')
        if not isinstance(text,str) or not text.strip() or re.fullmatch(r'/(?:new|reset|help|clear|stop)',text.strip(),re.I):
            continue
        mid,ts = row.get('id'),row.get('ts')
        try:
            valid = datetime.strptime(ts,'%Y-%m-%d %H:%M:%S').isoformat(' ')==ts
        except (TypeError,ValueError):
            valid = False
        if not valid or not isinstance(mid,str) or not mid.strip() or mid!=mid.strip():
            raise ValueError(f'第 {i} 项消息 ID 或北京时间无效。')
        if not '2026-01-01'<=ts[:10]<=end:
            continue
        fingerprint = _digest([ts,text,flag(row,'is_paste',i)])
        key = row['client'], mid
        if key in seen:
            if seen[key] != fingerprint:
                raise ValueError(f'第 {i} 项与同一来源的同 ID 消息冲突，请先核对。')
            continue
        seen[key] = fingerprint
        yield row


def _pattern(s):
    return re.compile(r'(?<![a-z0-9_])'+re.escape(s)+r'(?![a-z0-9_])' if s.isascii()
                      else re.escape(s),re.I)


def _local_action(word,pattern,text):
    """离线建议尽量区分「标定电机」和「扭矩标定」「标定平台」。"""
    for match in pattern.finditer(text):
        before,after=text[:match.start()],text[match.end():].lstrip()
        if word in ('复现','标定','回滚') and NOUN_SUFFIX.match(after) and not before.strip():
            continue
        if word not in LOCAL_ACTIONS or ACTION_PREFIX.search(before):
            return True
    return False


def _has_phrase(phrase, text, clauses):
    # 「不要改格式」本身是口头禅。「别再说不要改格式」则否定了候选短语。
    if phrase == '继续':
        return bool(re.fullmatch(r'继续[!。,~.]*',text))
    for clause in clauses:
        pos = clause.find(phrase)
        if pos >= 0 and not NEGATIVE.search(clause,0,pos):
            return True
    return False


def direct_phrase(part):
    return STYLE.search(part) or FEEDBACK.search(part) or PRESERVE_FORMAT.fullmatch(part)


def personal_phrases(clean, vocab):
    """发现完整分句，绝不跨越被去掉的引文、链接或分句边界拼接新说法。"""
    for raw in CLAUSE.split(clean):
        part = raw.strip()
        if (not re.fullmatch('[一-鿿]{2,12}',part) or len(set(part))<2
                or (len(part)==2 and not FEEDBACK.search(part))
                or (NEGATIVE.search(part) and not PRESERVE_FORMAT.fullmatch(part))
                or PRIVATE.search(part) or part in vocab['starters']
                or part in ('可以吗','这样吧','谢谢你','辛苦了','麻烦了','可以的')
                or any(p.search(part) for p in vocab['terms'].values())
                or any(re.search(pattern,part,re.I) for pattern in TOPICS.values())):
            continue
        yield part


def select_expressions(ranked, field, review, candidates, avoid=()):
    """复核可少选、放弃或调整先后，只接受本人的合格候选，数字始终由扫描给出。"""
    pool = ranked[:REVIEW_LIMIT]
    candidates[field] = pool
    if field in review:
        choice = review[field]
        if choice is None:
            return []
        labels = [choice] if isinstance(choice,str) else choice
        observed = dict(pool)
        if (not isinstance(labels,list) or len(labels)>EXPRESSION_LIMIT
                or not all(isinstance(s,str) and s in observed for s in labels)
                or len(labels)!=len(set(labels))):
            raise ValueError('每项最多选 3 个不同的本人候选，不能自填文本、字或次数。')
        return [[s,observed[s]] for s in labels]

    chosen = []
    for label,count in pool:
        # 只去掉近似的次选项，出现条数仍取每个原句自身的证据。
        if field=='phrase' and any(label in old or old in label or
                label.replace('一点','点')==old.replace('一点','点') for old,_ in chosen):
            continue
        if field=='annualChar' and any(label in text for text in avoid):
            continue
        chosen.append([label,count])
        if len(chosen)==EXPRESSION_LIMIT:
            break
    return chosen


def vocabulary(custom):
    custom = {} if custom is None else custom
    if not isinstance(custom,dict) or set(custom)-set(DEFAULTS)-{'cues','projects','words'}:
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
    from wording import Projects, patterns as word_patterns, word_ok
    if not all(word_ok(w) for w in custom.get('terms',[])):
        raise ValueError('扩展关键词须为经审核的安全名词，项目名请使用 projects。')
    vocab['projects']=Projects(custom.get('projects',[]))
    vocab['words']=word_patterns(labels(custom.get('words',[])))
    vocab['terms'] = patterns(vocab['terms'])
    vocab['cues'] = {label:patterns(names) for label,names in options.items()}
    vocab['starters'] = sorted(vocab['starters'],key=len,reverse=True)
    vocab['skip_chars'] = STOP_CHARS.difference(vocab['chars'])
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
        data['oneLine'] = f'这一年，我们没少聊「{main}」。'
        if data.get('topicChange'):
            notes.append(data['topicChange'])
        elif len(topics)>1:
            notes.append(f'翻开日志，最常碰见的两个话题是「{main}」和「{topics[1][0]}」。')
        else:
            notes.append(f'翻开日志，有 {topics[0][1]} 条消息聊到了「{main}」。')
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


def add_ranked_trends(data, coverage, topics, phrases, end):
    """只交付最终入榜的标签，排除被撤销、未达门槛和仅用于公司投票的候选。"""
    from language_trends import add_trends
    add_trends(data, coverage,
               {s: topics[s] for s, _ in data.get('topics', ())},
               {s: phrases[s] for s, _ in data.get('phrases', ())}, end)


def make_extra(rows,user,end=DEFAULT_END,*,lexicon=None,review=None,review_out=None,phrase_sink=None,language=True,picks=None):
    from open_candidates import _private, _REPORTED, informative_topic, noun_candidate, _topic, STANDALONE_TASKS
    from wording import WRITING, choose_words, patterns
    vocab = vocabulary(lexicon)
    picks = picks or {}
    projects = vocab['projects']
    conflicts=picks.get('conflicts')
    custom_terms = patterns([*(lexicon or {}).get('terms',[]),*picks.get('terms',[])])
    # key 为 (client, id)。给出空列表代表已判定该句没有动作。
    evidence=picks.get('actionEvidence')
    nominated=patterns(picks.get('verbs',[]))
    reviewed={w.casefold(): (w,p) for w,p in nominated}
    fallback={w:_pattern(w) for w in (*vocab['verbs'],*LOCAL_ACTIONS)
              if w.casefold() not in reviewed}
    preferred = [s for s,_ in vocab['words']] + list(picks.get('words',[]))
    word_patterns = patterns([*preferred,*WRITING,*VERBS])
    preferred_keys={s.casefold() for s in preferred}
    base_terms = {s:p for s,p in vocab['terms'].items() if s in TERMS}
    canonical={s.casefold():s for s in TERMS}
    legacy_chars = language and (review_out is not None or 'annualChar' in (review or {}))
    counts, days, facts = Counter(), defaultdict(set), Counter()
    coverage, topic_days, phrase_days = Counter(), defaultdict(Counter), defaultdict(Counter)
    # 记录独立发出的短句和语境有变化的分句，避免反复引用同一份模板。
    surroundings, varied, standalone = {}, set(), set()
    company_phrases = set()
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
        if language:
            coverage[day] += 1
        facts['characters'] += length
        facts['longest'] = max(facts['longest'],length)
        facts['short'] += length<5
        facts['long'] += length>500
        if len(raw)>300 or len(raw.splitlines())>5 or PASTE.search(raw) or row.get('is_paste'):
            continue
        clean = unicodedata.normalize('NFKC',raw).strip()
        facts['thanks'] += bool(re.fullmatch(r'谢谢[!。,.、~?]*',clean))
        # 留下非汉字标记，去掉网址或引文后剩下的半句话不能独立入选。
        marked = SKIP.sub('\x00',clean)
        text = ' '.join(marked.replace('\x00',' ').split())
        if not text:
            continue
        facts['english'] += bool(re.fullmatch(r'[ -~]+',text) and len(re.findall(r'[a-zA-Z]+',text))>=3)
        facts['polite'] += bool(re.search('请|麻烦|谢谢|辛苦|多谢|劳烦',text))
        denied = NEGATIVE.search(text)
        facts['shorter'] += not denied and bool(re.search('再短|精简|简短|简洁|简化|缩短|少写|压缩到',text))
        facts['detail'] += not denied and bool(re.search('详细|展开说|多写|举个例子|具体一点',text))
        for char,n in (Counter(HAN.findall(text)).items() if legacy_chars else ()):
            if char not in vocab['skip_chars']:
                hit('annualChar',char,day,n)
        for s in vocab['starters']:
            if text.startswith(s):
                hit('starter',s,day)
                break
        allowed = projects.match(row)
        clean_scope = ('\x00' not in marked and not _REPORTED.search(text)
                       and (bool(allowed) or not _private(text)))
        if not clean_scope and not language and '项目' in text and (row['client'],row['id']) in picks.get('reviewedRows',()):
            # A reviewed request can have an action and an object even when no name was given.
            from discover_names import extract_for_review
            clean_scope=bool(extract_for_review(row)['hint'])
        known, discovered = set(), set()
        if language and not allowed and clean_scope and not INDIRECT.search(text):
            clauses = CLAUSE.split(text) if denied else (text,)
            known = {p for p in vocab['phrases'] if p in text and _has_phrase(p,text,clauses)}
            discovered = {s for s in personal_phrases(marked,vocab)
                          if not noun_candidate(s) and (informative_topic(s) or STYLE.search(s))
                          and s not in STANDALONE_TASKS}.difference(vocab['phrases'])
            if phrase_sink is not None:
                # 只传每人的短句集合。一次反馈也可以入选，不向全员复核传上下文、个人频次或时间。
                company_phrases.update(p for p in known if re.fullmatch('[一-鿿]{2,12}',p))
                company_phrases.update(p for p in discovered
                                       if direct_phrase(p) and not any(k in p for k in known))
        for p in discovered:
            # 无需匹配预设语气也可入选，例如多次单独发出的「言简意赅」。
            if not direct_phrase(p) and p not in varied:
                if len(p)>=4 and len(set(p))>=3 and ''.join(CLAUSE.split(marked)).strip()==p:
                    standalone.add(p)
                context = ''.join(CLAUSE.split(text.replace(p,''))).strip()
                fingerprint = _digest(context)
                if surroundings.setdefault(p,fingerprint)!=fingerprint:
                    varied.add(p)
            hit('discovered',p,day)
            phrase_days[p][day] += 1
        for p in known:
            hit('phrase',p,day)
            phrase_days[p][day] += 1
        # 先遮住项目别名，防止「复现平台」被拆成动作或一个别名被计入两次。
        context=projects.mask(text)
        if conflicts:
            context=conflicts.mask(context)
        actions=set()
        if clean_scope and not denied:
            key=(row['client'],row['id'])
            if evidence is not None and key in evidence:
                for literal in evidence[key]:
                    item=reviewed.get(literal.casefold())
                    if item and literal in raw and item[1].search(context):
                        actions.add(item[0])
            else:
                actions.update(w for w,p in fallback.items() if _local_action(w,p,context))
                if context in STANDALONE_TASKS and context.casefold() not in reviewed:
                    actions.add(context)
                if evidence is None:
                    actions.update(w for w,p in nominated if p.search(context))
            for action in actions:
                hit('verbs',action,day)
        if not denied:
            for fmt in ('表格','列表','Markdown','JSON','大纲','分点','段落'):
                if re.search(r'(?:用|输出|以|按|做成|整理成|转成|生成|写成|改成).{0,4}'+fmt, text,re.I):
                    hit('format',fmt,day)
        # 一条消息中同义项目只记一次。新提名必须在合格原文中有证据。
        term_set = {w for w,p in base_terms.items() if p.search(context)}
        subject = None
        if clean_scope:
            term_set.update(w for w,p in custom_terms if p.search(context))
            for word,pattern in word_patterns:
                if pattern.search(context):
                    hit('words',word,day)
            if allowed:
                term_set.update(allowed)
                if len(allowed)==1:
                    subject=next(iter(allowed))
            if not denied:
                # 只对可识别的对象做离线补充。自由提名由个人复核提供。
                nouns=set()
                for part in CLAUSE.split(context.replace('\x00','。')):
                    if allowed:
                        part=part.strip().removeprefix('的')
                    s=_topic(part.strip())
                    if not s:
                        continue
                    for action in sorted(actions,key=len,reverse=True):
                        if s.startswith(action):
                            s=s[len(action):].strip()
                            break
                    if noun_candidate(s):
                        nouns.add(s)
                term_set.update(nouns)
                if not allowed and len(nouns)==1:
                    subject=next(iter(nouns))
        terms = sorted({canonical.get(w.casefold(),w) for w in term_set})
        for word in terms:
            hit('terms',word,day)
        for pair in combinations(terms,2):
            hit('together',pair,day)
        if language and informative_topic(subject) and not (review_out is not None or review.get('topics')):
            hit('topics',subject,day)
            topic_days[subject][day]+=1
            continue
        item = _review_entry(text,vocab) if language else None
        if item:
            key = _digest(item)[:16]
            groups.setdefault(key,item)
            group_days[key][day] += 1

    decisions = review.get('topics',{})
    if set(decisions)-set(groups):
        raise ValueError('主题复核中有未知组，请按当前词表与数据重新导出。')
    for key,item in groups.items():
        label = decisions.get(key,item['default'])
        if label is None:
            continue
        if label not in item['options']:
            raise ValueError('分类不在该组候选主题内。')
        if not informative_topic(label):
            continue
        for day,n in group_days[key].items():
            hit('topics',label,day,n)
            topic_days[label][day] += n
    result = {k:v for k,v in facts.items() if v>0}
    candidates = {}
    for field in ('starter','format'):
        top = ranked(field)
        if top:
            result[field] = top[0]
    styles = ranked('phrase') + [pair for pair in ranked('discovered')
                                 if direct_phrase(pair[0]) or pair[0] in varied or pair[0] in standalone]
    if phrase_sink is not None:
        # 缺少直接语气的短句仅在有跨日复现证据时加入，仍保留个人前三名之外的候选。
        company_phrases.update(p for p,_ in styles if (p in varied or p in standalone)
                               and not any(k in p for k in vocab['phrases']))
    # 同频时优先保留有上下文的完整说法，避免长短版本同时入选。
    styles.sort(key=lambda item:(-item[1],-len(item[0]),item[0]))
    expressions = select_expressions(styles,'phrase',review,candidates)
    if expressions:
        result['phrases'], result['phrase'] = expressions, expressions[0]
    avoid = [word for word,_ in expressions]
    if result.get('starter'):
        avoid.append(result['starter'][0])
    chars = select_expressions(ranked('annualChar'),'annualChar',review,candidates,avoid) if legacy_chars else []
    if chars and 'annualChar' in review:
        result['annualChars'], result['annualChar'] = chars, chars[0]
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
        periods = {s:[n for d,n in hits.items() if int(d[5:7]>'06')==i] for s,hits in topic_days.items()}
        top = sorted(((sum(ns),s) for s,ns in periods.items() if ns),reverse=True)
        if top and (len(top)==1 or top[0][0]>top[1][0]) and len(periods[top[0][1]])>=2:
            return top[0][1]
    early,late = leader(0),leader(1)
    if early and late and early!=late:
        result['topicChange'] = f'上半年最常聊的是「{early}」，下半年换成了「{late}」。'
    ranked_words=ranked('words')
    ranked_words.sort(key=lambda v: (-v[1],v[0].casefold() not in preferred_keys,v[0]))
    if 'annualChar' not in review:
        choose_words(result,ranked_words)
    if language:
        _story(result)
        add_ranked_trends(result, coverage, topic_days, phrase_days, end)
    if review_out is not None:
        if not language:
            review_out['wordCounts']=ranked_words
        review_out.update(candidates)
        review_out['groups'] = {k:{**v,'messages':sum(group_days[k].values())} for k,v in sorted(groups.items())}
    if phrase_sink is not None:
        phrase_sink(user,company_phrases)
    return dict(user=user,end=end,webText=result,webProof=sorted(proofs))


def extract(rows,user,end=DEFAULT_END,**kwargs):
    return make_extra(rows,user,end,**kwargs)['webText']


def main():
    import os
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input','--texts',required=True,type=Path,help='网页 Chat、网页 Coworks、飞书 Pi 本人消息 JSON 或 JSONL')
    p.add_argument('--user',required=True,help='内部使用的归并用户代号')
    p.add_argument('--output',required=True,type=Path,help='仅供统计程序使用的 extra JSON')
    p.add_argument('--end',default=DEFAULT_END,help='年报截止日，含当天')
    p.add_argument('--memory',type=Path,help='使用已完成的个人和公司迭代记忆库')
    p.add_argument('--review-out',type=Path,help='另存个人短句、常用字候选和话题线索，仅供本地复核')
    p.add_argument('--review',type=Path,help='对本次提取的候选进行复核后给出的选择')
    p.add_argument('--lexicon',type=Path,help='经审核的补充词表')
    a = p.parse_args()
    if a.memory and (a.review_out or a.review):
        p.error('--memory 已采用迭代复核，不能与旧版复核混用。')
    def get(path):
        data = read_json(path) if path else {}
        if not isinstance(data,dict):
            raise ValueError('复核与词表文件须为 JSON 对象。')
        return data
    try:
        reject_aliases([a.input, a.review, a.lexicon], [a.output, a.review_out])
        queue = {}
        if a.memory:
            import sqlite3
            from memory_store import Reader
            from memory_render import personal_extra
            reject_aliases([a.memory],[a.output])
            try:
                with Reader(a.memory,a.end,personal_only=True) as reader:
                    extra = personal_extra(reader,read_rows(a.input),a.user,a.end,lexicon=get(a.lexicon))
            except sqlite3.Error as exc:
                raise ValueError('无法读取记忆库，请核对文件和版本。') from exc
        else:
            extra = make_extra(read_rows(a.input),a.user,a.end,lexicon=get(a.lexicon),
                               review=get(a.review),review_out=queue)
        for path,obj in ((a.output,extra),(a.review_out,queue)):
            if path:
                write_json(path, obj)
        count = extra['webText'].get('coverage',0)
        print(f'个人有效正文 {count} 条。')
        if not count:
            print('未匹配到有效正文，请核对 user、role、client、日期、正文和飞书触发标记。')
    except (ValueError,OSError) as exc:
        p.error(str(exc))


if __name__=='__main__':
    main()
