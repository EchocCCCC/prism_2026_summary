"""One person's minimal writing material, factual checks and repetition signals."""
import re
import unicodedata

from open_candidates import valid_phrase, valid_topic

_CLOCK = r'(?:[01]\d|2[0-3]):[0-5]\d'
_UNSAFE = re.compile(
    r'[<>\x00-\x09\x0b-\x1f\x7f\[\]{}*|\x60@\\#_]|://|www\.|\d{7}|'
    r'\b[a-z0-9-]+\.(?:com|cn|net|org|io|ai)\b|手机号|身份证|工号|邮箱|密码|验证码|员工编号', re.I)
_CLICHE = re.compile(
    r'感谢(?:你|您)?(?:的)?(?:一路|一直|这一路|一年来的)?(?:相伴|陪伴|同行)|'
    r'每一次(?:的)?(?:提问|对话|交流|互动)|见证(?:了)?你(?:的)?成长|'
    r'乘风破浪|星辰大海|扬帆起航|奔赴更好|未来可期|不负热爱|赋能|携手共|'
    r'亲爱的(?:用户|同事|伙伴)|作为(?:一个|一名)?(?:AI|人工智能)|PRISM\s*船长', re.I)
_SCOPE = re.compile(r'这几页|这几(?:条|段|次|封)|这部分|这些(?:消息|对话|记录)|翻到的|看到的')
_NUMBER = re.compile(r'\d{1,2}:\d{2}|\d+\s*(?:天|周|条|次|年|月|日|小时|分钟)?')
_LANGUAGE = ('topic', 'term', 'phrase', 'change')


def brief(p):
    """Never pass through identities, previous prose, company data or free text."""
    text = p['webText']
    n = text.get('coverage', 0)
    total = p.get('textTotal', p['chat'])
    counts = ('chat','web','desktop','lark','total','days','weeks','restDays','sameDays')
    if (any(type(p[k]) is not int or p[k] < 0 for k in counts) or
            not 0 <= n <= total <= p['web'] + p['lark'] or
            p['web'] + p['desktop'] + p['lark'] != p['total'] or
            not 1 <= p['weeks'] <= p['days'] <= p['total'] or
            not 0 <= p['restDays'] <= p['days']):
        raise ValueError('请核对扫数结果的条数、周数、天数和覆盖范围。')
    scope = 'none' if not n else 'full' if n == total else 'partial'
    facts = {
        'total': f"共发来 {p['total']} 条消息",
        'days': f"有 {p['days']} 天发过消息",
    }
    if p['weeks'] > 1:
        facts['weeks'] = f"最长连续 {p['weeks']} 周都有消息"
    if p['first'] and type(p['met']) is int and p['met'] > 1:
        facts['met'] = f"相识 {p['met']} 天"
    if p['restDays']:
        facts['rest'] = f"有消息的休息日共 {p['restDays']} 天"
    for key, label in [('early', '最早'), ('late', '最晚')]:
        clock = p[key][-5:]
        if p['total'] > 1 and re.fullmatch(_CLOCK, clock):
            facts[key] = f'按钟点{label}一条消息在 {clock}'
    if p['sameDays'] > 1 and re.fullmatch(_CLOCK, p['sameTime']):
        facts['same'] = f"有 {p['sameDays']} 天在 {p['sameTime']} 发过消息"
    if n:
        phrases = text.get('phrases') or ([text['phrase']] if text.get('phrase') else [])
        for key, pairs, valid, min_hits in (
                ('topic', text.get('topics', ()), valid_topic, 2),
                ('term', text.get('terms', ()), valid_topic, 2),
                ('phrase', phrases, valid_phrase, 3)):
            choices = [s for s, count in pairs if min_hits <= count <= n and valid(s)]
            for i, s in enumerate(choices[:3], 1):
                facts[key + str(i)] = s
        if scope == 'full':
            # Only accept structured change statements. Pass no free-form summaries.
            change = text.get('topicChange', '')
            m = re.fullmatch(r'上半年最常聊的是「(.+?)」，下半年换成了「(.+?)」。', change)
            if not m:
                m = re.fullmatch(r'年初常聊(.+?)，下半年又聊起了 *(.+?)。', change)
            if m and m[1] != m[2] and all(map(valid_topic, m.groups())):
                facts['change'] = change
    return dict(scope=scope, facts=facts)


def numbers(s):
    return {re.sub(r'\s', '', value) for value in _NUMBER.findall(s)}


def check(material, draft):
    if set(draft) != {'id', 'use', 'letter'}:
        raise ValueError('只提交 id、use、letter，或提交 id 和 skip。')
    keys, body = draft['use'], draft['letter']
    facts = material['facts']
    if (not isinstance(keys, list) or not 1 <= len(keys) <= 2
            or any(not isinstance(k, str) or k not in facts for k in keys)
            or len(set(keys)) != len(keys)):
        raise ValueError('use 应列出这份材料中的一到两个不同事实键。')
    if not isinstance(body, str) or not 16 <= len(body) <= 140:
        raise ValueError('信身需在 16 至 140 字内。')
    parts = body.split('\n')
    if not 2 <= len(parts) <= 4 or any(not s.strip() or s.strip() != s for s in parts):
        raise ValueError('写 2 至 4 段，段间只换行一次，去除首尾空白。')
    if (_UNSAFE.search(unicodedata.normalize('NFKC', body))
            or any(unicodedata.category(c) in ('Cf','Cs','Zl','Zp') for c in body)):
        raise ValueError('移除敏感信息、格式标记、链接和不可见字符。')
    if _CLICHE.search(body) or re.search(r'^写给你|^——|^落款', body, re.M):
        raise ValueError('删掉通用祝词、称呼或落款，直接回对方那件事。')
    sayings = [facts[k] for k in keys if k.startswith('phrase')]
    quotes = re.findall('「([^「」\n]+)」', body)
    if (len(sayings) > 1 or quotes != sayings or body.count('「') != len(quotes)
            or body.count('」') != len(quotes) or re.search('[“”"『』‘’]', body)):
        raise ValueError('仅可用「」逐字引用 use 中的一句本人口头禅。')
    nonquote = re.sub('「[^」]+」', '', body)
    if 'change' not in keys and re.search('上半年|下半年|年初|年末最常|后来改成|后来换成', nonquote):
        raise ValueError('没有选用可靠的话题变化证据，请删去先后推断。')
    if any(k.startswith(_LANGUAGE) for k in keys) and material['scope'] == 'partial':
        if not _SCOPE.search(nonquote) or re.search('这一年|全年|今年最|年度最|总是|一直都', nonquote):
            raise ValueError('部分正文需写明“这几页”等范围，勿外推全年。')
    if re.search('加班|熬夜|通宵|绩效|升职|晋升|你(?:肯定|一定|总是)|帮你省了|你辛苦了', nonquote):
        raise ValueError('只描述消息本身，别猜工时、成果和感受。')
    selected = [facts[k] for k in keys]
    if numbers(body) - numbers('，'.join(selected)):
        raise ValueError('请核对数字、单位和时刻，只用选中事实中提供的写法。')
    if 'change' in keys:
        change = facts['change']
        topics = re.findall(r'「([^」]+)」', change)
        if not topics:
            topics = re.fullmatch(r'年初常聊(.+?)，下半年又聊起了 *(.+?)。', change).groups()
        if not re.search(re.escape(topics[0]) + r'[\s\S]+?' + re.escape(topics[1]), nonquote):
            raise ValueError('请按原顺序写出两个话题，或另选细节。')
    elif not any((facts[k] in body if k.startswith(_LANGUAGE)
                  else numbers(facts[k]) & numbers(body)) for k in keys):
        raise ValueError('请落到具体细节，保留一个原词或带单位的数字。')
    return body


def signatures(material, draft):
    """Detect reused copy with only the numbers, phrases or subject changed."""
    def normal(s):
        s = re.sub(r'「[^」]+」|\d+', '〇', s)
        for k in draft['use']:
            if k.startswith(('term', 'topic')):
                s = s.replace(material['facts'][k], '〇')
        return re.sub(r'[\W_]+', '', s.casefold())

    body = draft['letter']
    lines = body.split('\n')
    return normal(body), normal(lines[0]), normal(lines[-1])
