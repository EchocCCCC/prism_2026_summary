"""本人用词按消息重计。项目别名只在本地匹配，不进入公共词表。"""
import re
from unicodedata import normalize

from open_candidates import _private, _REPORTED, valid_topic
from text_scan import NEGATIVE, PASTE, SKIP, _pattern

# 只作离线补充。智能体可以提名本人输入中出现的其他完整词。
WRITING = ('精简','简洁','完整','具体','详细','直接','清晰','保留','对齐','核对','复现','兼容',
           '复用','排查','拆分','合并','验证','修复','校验','回归','梳理','标注','推导','分步')
FILLERS = {'帮我','麻烦','这个','那个','请问','一下','一些','一个','可以','好的','谢谢','请你','能否','需要','是不是','为什么','怎么','如何'}
GENERIC = {'数据分析','分析数据','写脚本','编写脚本','写代码','写周报','脚本','数据','汇总数据','报告','整理表格','写邮件','生成报告','周报'}


def word_ok(s):
    return valid_topic(s) and s not in FILLERS


def _key(s):
    return normalize('NFKC',s).casefold().replace(' ','')


class Projects:
    """Normalize aliases for this person, keeping company labels separate."""
    def __init__(self, entries):
        self.public, self.names = {}, {}
        if not isinstance(entries,list):
            raise ValueError('projects 需为项目展示名列表。')
        for item in entries:
            if not isinstance(item,dict) or set(item)-{'name','aliases','company'}:
                raise ValueError('项目只接受 name、aliases 和 company。')
            name, aliases, group = item.get('name'),item.get('aliases',[]),item.get('company')
            if (not word_ok(name) or name in self.public or not isinstance(aliases,list)
                    or (group is not None and not word_ok(group))):
                raise ValueError('请核对获准项目名和公司展示名，缺少公司授权时省略 company。')
            self.public[name]=group
            for alias in [name,*aliases]:
                if not isinstance(alias,str) or not re.fullmatch(r'[一-鿿A-Za-z0-9][一-鿿A-Za-z0-9 _-]{1,29}',alias):
                    raise ValueError('项目别名需为 2 至 30 字的明确名称。')
                base=alias.removesuffix('项目')
                if (not word_ok(base.replace('-','').replace('_','')) or base in GENERIC
                        or self.names.setdefault(base.casefold(),name)!=name):
                    raise ValueError('项目别名冲突或含敏感内容，请先在上游归一到安全展示名。')
        def option(s):
            return (r'(?<![a-z0-9_-])' if s[0].isascii() else '')+re.escape(s)+(
                    r'(?![a-z0-9_-])' if s[-1].isascii() else '')
        self.pattern=(re.compile('('+'|'.join(option(s) for s in sorted(self.names,key=len,reverse=True))
                                 +r')(?:\s*项目)?',re.I) if self.names else None)
        for name,group in self.public.items():
            if group and any(self.public[k]!=group for k in self.hits(group)):
                raise ValueError('公司展示名包含未获相同授权的项目名。')

    def hits(self,text):
        return ({self.names[m[1].casefold()] for m in self.pattern.finditer(text)}
                if self.pattern and text else set())

    def match(self,row):
        if not self.pattern or row.get('is_paste'):
            return set()
        text=normalize('NFKC',row['text'])
        if (len(text)>300 or len(text.splitlines())>5 or PASTE.search(text) or SKIP.search(text)
                or _REPORTED.search(text) or NEGATIVE.search(text)):
            return set()
        found=self.hits(text)
        if found and not _private(self.pattern.sub('事项',text)):
            return found
        return set()

    def mask(self,text):
        """项目名中的「测试」「回滚」等字样不能算成额外的名词或动作。"""
        return self.pattern.sub('\x00',text) if self.pattern else text

    def resolve(self,row,topic,phrases,group,forms,*,personal_reject=False,group_reject=False,reviewed=False):
        """复合话题只归一项目名。仅未复核的泛分类可由项目名补位。"""
        found=self.match(row)
        explicit=self.hits(topic)
        restricted=bool(explicit or self.hits(group))
        if len(found)==1 and not personal_reject and (not topic or (not reviewed and topic in GENERIC) or explicit==found):
            name=next(iter(found))
            label=self.pattern.sub(name,topic) if explicit else name
            if ' ' not in name:
                label=re.sub(r'(?<=[一-鿿]) +(?=[一-鿿])','',label)
            if not reviewed and label in (name+'平台',name+'数据'):
                label=name
            topic=label if valid_topic(label) else name
            group=None if group_reject else self.public[name]
        elif restricted:
            if explicit:
                topic=None
            group=None
        if found or restricted:
            forms=[]
        return topic,[s for s in phrases if not self.hits(s)],group,[s for s in forms if not self.hits(s)]


def review_picks(picks, hint):
    """Agent proposes terms. The script verifies the literal evidence and counts it."""
    if not isinstance(picks,dict) or set(picks)-{'terms','verbs','words'}:
        raise ValueError('可选的用词提名只接受 terms、verbs 和 words。')
    seen=set()
    for field,labels in picks.items():
        if not isinstance(labels,list) or len(labels)>3:
            raise ValueError('每条线索每类最多提名 3 个用词。')
        for word in labels:
            # 动作是独立维度。同一词如「复现」也可以体现个人措辞习惯。
            if (not word_ok(word) or word not in hint or not _pattern(word).search(hint)
                    or (field=='verbs',_key(word)) in seen):
                raise ValueError('关键词、动作和常用词须为本人线索中不重复的完整词。')
            seen.add((field=='verbs',_key(word)))
            yield field,word


def patterns(values):
    out={}
    for s in values:
        if not word_ok(s):
            raise ValueError('请用经过脱敏的 2 至 12 字完整词。')
        out.setdefault(_key(s),(s,_pattern(s)))
    return tuple(out.values())


def choose_words(data,ranked):
    # 不把同一个词在关键词、主话题、口头禅或开场里反复展示。
    used={_key(s) for field in ('terms','topics','phrases') for s,_ in data.get(field,())}
    if data.get('starter'):
        used.add(_key(data['starter'][0]))
    result=[]
    for s,n in ranked:
        key=_key(s)
        if key in used:
            continue
        used.add(key)
        result.append([s,n])
        if len(result)==3:
            break
    if result:
        data['annualWords']=result
    else:
        data.pop('annualWords',None)
