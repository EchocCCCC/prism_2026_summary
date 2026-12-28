"""仅供内网个人复核。项目关系以同一条有效线索为证，撤回与归并由记忆库处理。"""
import re
from unicodedata import normalize

from open_candidates import HINT_LIMIT, _ACTION, _INTRO, _REPORTED, _private, extract
from text_scan import NEGATIVE, PASTE, SKIP
from wording import GENERIC, Projects

# 这里只识别句法，不预置项目清单。项目二字可进入私人线索，其他过滤照旧。
_UNSURE = re.compile(r'不是|不叫|不等于|不代表|不同于|无关|并非|误称|误写|误把|假如|假设|举例|'
                     r'可能|也许|疑似|暂称|拟称|似乎|或许|[《》]|'
                     r'转述|原文|化名|脱敏|虚构|示范|人员|经理|代号保密')
_ANAPHORA = re.compile(r'^(?:本|此|该|这个|那个|这些|那些|各个|两个|一个|所有|多个|其他|另一个|'
                       r'某个|当前|相关|我们|你们|他们|今天|明天|昨天|正在|以下|上述|上面|下面|之前|'
                       r'刚才|最新|这份|同一|同一个|全部|整个|新的|旧的|有关|未命名|匿名|样例|示例|'
                       r'请|帮我|给我|麻烦|需要|关于|针对|为了|自己|如何|怎么|用来|开始)')
_PREFIX = re.compile(r'^(?:关于|针对|有关|把|将|为|给|对|向|跟进|汇总|查看|复核|复现|调试|跟踪|'
                     r'更新|助推|归档|记录|推进|核实|确认|请看|支持|回顾|比较|同步|执行|重跑|定位|对齐|'
                     r'导出|评估|标定|适配|修订|维护|校验|校对|复盘|讲讲|解释下|本次|今天|继续|再|先)+')
_GENERIC = GENERIC | {'简称','缩写','代称','别名','又名','英文名','代号','全称','名称','信息','管理',
                      '测试','分析','规划','计划','会议','技术','沟通','开发','立项','跟进','进度',
                      '数据处理','结果','平台','系统','模块','版本','一期','二期','三期','方案','总线','后续','新建','使用','支持','执行','文件名'}
_NAME = r'[A-Za-z0-9一-鿿][A-Za-z0-9一-鿿-]{1,27}'
_LABEL = r'(?:简称|缩写|代称|别名|又称|又名|简写|也叫|别称|亦称|英文名|代号|缩略名)'
_EQ = rf'(?:后续|下文|以下)?{_LABEL}\s*(?:是|为|叫|作|[:])?\s*'
# 正向和反向等价关系。并列、比较和同时提到两个名称不构成等价证据。
_SHORT = r'(?:[A-Za-z][A-Za-z0-9-]{1,11}|[一-鿿]{2,12})'
_DIRECT = re.compile(rf'(?P<left>{_NAME}?)\s*(?:项目)?\s*[,:(]?\s*{_EQ}(?P<right>{_SHORT})(?![a-zA-Z0-9_-])')
_REVERSE = re.compile(rf'(?P<right>{_NAME}?)\s*(?:是|为)\s*(?P<left>{_NAME}?)\s*(?:项目)?\s*的\s*{_LABEL}')
_FULL = re.compile(rf'(?P<right>{_NAME}?)\s*[,:(]?\s*全称\s*(?:是|为|:)?\s*(?P<left>{_NAME})')
_PARENS = re.compile(rf'(?P<left>{_NAME}?)\s*(?P<proj>项目)?\s*\(\s*(?P<right>{_NAME}?)\s*(?P<rev>项目)?\s*\)')
_FOLLOW = re.compile(rf'\s*\)?\s*[,、]?\s*{_EQ}(?P<alias>{_SHORT})(?![a-zA-Z0-9_-])')
_STANDALONE = re.compile(rf'(?P<name>{_NAME}?)\s*项目')


def _context(s):
    """过滤完整输入后才截短，不能只检查开头几十个字。"""
    return not (PASTE.search(s) or SKIP.search(s) or _REPORTED.search(s) or NEGATIVE.search(s)
                or _UNSURE.search(s) or _private(re.sub(r'项目|[()]', ' ', s))
                or any(_private(_clean(m['name'])) for m in _STANDALONE.finditer(s))
                or any(_private(t.strip()) for t in re.split(r'项目|[(),]|' + _LABEL, s) if t.strip()))


def _norm(s):
    if not isinstance(s, str):
        raise ValueError('项目名和别名均须使用原句中的名称。')
    return normalize('NFKC',s).strip().removesuffix('项目').strip()


def _clean(s):
    """本地只给出很短的候选。无法可靠断词时交给内网智能体。"""
    s = _norm(s)
    s = _ACTION.sub('',_INTRO.sub('',_PREFIX.sub('',_INTRO.sub('',s))))
    return _norm(s)


def _eligible(name):
    return (2 <= len(name) <= 12 and name not in _GENERIC and not _ANAPHORA.match(name)
            and not re.fullmatch(r'(?:v|rev|ver|phase|r|p)[0-9]+',name,re.I)
            and not re.search(r'项目|[和与及的或]|简称|别名|缩写|全称|用于|不是|[吗呢吧]$', name))


def _pairs(text):
    if re.search(rf'(?:请问|是否|能否|到底).{{0,15}}{_LABEL}|{_LABEL}[^,。]{{0,16}}(?:吗|[?])',text):
        return
    if re.search(r'的(?:简称|缩写)(?:吗|[?])|是不是|全称[^,。]{0,16}(?:吗|[?])',text):
        return
    for rule in (_DIRECT, _REVERSE, _FULL, _PARENS):
        for found in rule.finditer(text):
            a, b = found['left'], found['right']
            if rule is _PARENS:
                # 括号也常写状态、版本或日期，只有明确的「名称（缩写）」作本地建议。
                if found['rev']:
                    a,b = b,a
                if not re.fullmatch(r'[A-Z][A-Z0-9]+(?:-[a-zA-Z0-9]+)*',b):
                    continue
                if b in {'TODO','WIP','OK','DONE','BETA','TBD','PPT','PDF','TXT','CSV','DOC','XLS','CAN','LIN','USB'}:
                    continue
            yield _norm(a),_norm(b)
            # 「星舟（XZ），又称星舰」与「星舟项目简称XZ，别名星舰」。
            offset = found.end()
            for _ in range(2):
                other = _FOLLOW.match(text,offset)
                if not other:
                    break
                yield _norm(a),_norm(other['alias'])
                offset = other.end()


def _literal(name,text):
    # 英文缩写不可从更长的型号/代号中截取。
    pat = (r'(?<![A-Za-z0-9_-])' if name[0].isascii() else '') + re.escape(name)
    if name[-1].isascii():
        pat += r'(?![A-Za-z0-9_-])'
    return re.search(pat,text,re.I)


def validate_projects(entries,hint):
    """验证模型在本人当前线索中提出的名称及别名。拒绝编造、跨句拼接和公开字段。"""
    if not isinstance(entries,list) or len(entries)>3:
        raise ValueError('每条线索最多提名三个项目。')
    if not entries:
        return []
    text = normalize('NFKC',hint)
    if not _context(text):
        raise ValueError('此线索不支持提名项目。')
    pairs = list(_pairs(text))
    result = []
    for entry in entries:
        if not isinstance(entry,dict) or set(entry)-{'name','aliases'}:
            raise ValueError('个人项目只接受名称和别名。')
        name = _norm(entry.get('name'))
        aliases = entry.get('aliases',[])
        if not isinstance(aliases,list) or len(aliases)>3:
            raise ValueError('每个项目在一条线索中最多提名三个别名。')
        aliases = [_norm(v) for v in aliases]
        seen = set()
        for word in [name,*aliases]:
            if not _eligible(word) or word.casefold() in seen or not _literal(word,text):
                raise ValueError('项目名称或别名缺少本条独立证据，或存在重复。')
            seen.add(word.casefold())
        for alias in aliases:
            # 复核可自行切分左侧任务前缀，不限定为本地已知的动词。
            if not any(a.casefold().endswith(name.casefold()) and _literal(name,a)
                       and b.casefold()==alias.casefold() for a,b in pairs):
                raise ValueError('合并别名需要明确的同义证据，不能仅凭共现。')
        result.append(dict(name=name,aliases=aliases))
    Projects(result)
    return result


def _proposals(hint):
    text = normalize('NFKC',hint)
    names = {}
    for name,alias in _pairs(text):
        name = _clean(name)
        if name.casefold()!=alias.casefold() and _eligible(name) and _eligible(alias):
            names.setdefault(name,set()).add(alias)
    for match in _STANDALONE.finditer(text):
        name = _clean(match['name'].lstrip('和及与'))
        if _eligible(name) and all(name not in aliases for aliases in names.values()):
            names.setdefault(name,set())
    if not names:
        return []
    try:
        return validate_projects([dict(name=k,aliases=sorted(v)) for k,v in names.items()],hint)
    except ValueError:
        # 单条内存在歧义时不自动选一个映射。交给复核环节保留独立名称。
        return []


def extract_for_review(row):
    """保留原有普通线索规则。项目线索只供个人发现，不产生直接的公司话题或引语。"""
    raw = row.get('text')
    if not isinstance(raw,str) or len(raw)>300:
        return extract(row)
    text = normalize('NFKC',raw)
    explicit = '项目' in text
    if not explicit and not re.search(rf'{_LABEL}|全称|\(',text):
        return extract(row)
    # 复用同一套本人消息、长度、角色、粘贴与敏感字段过滤。
    candidate = extract(dict(row,text=raw.replace('项目','事项'))) if explicit else extract(row)
    if not candidate['hint'] or not _context(text):
        return dict(hint='',topic=None,phrases=[],can_quote=False) if explicit else candidate
    hint = ' '.join(raw.split())[:HINT_LIMIT].rstrip()
    projects = _proposals(hint)
    if not projects and not explicit:
        return candidate
    result = dict(hint=hint,topic=None,phrases=[],can_quote=False)
    if projects:
        result['projects'] = projects
    return result
