"""开放式初筛。按句法找动作的对象和独立表达，不依赖年度分类或短句词表。

仅用于已脱敏的内部数据。线索仍可能含原话，正则过滤无法识别所有专名。
"""
import re
import unicodedata

from message_flags import flag, text_enabled
from text_scan import CLAUSE, INDIRECT, NEGATIVE, PASTE, PRIVATE, SKIP, STYLE


HINT_LIMIT = 80
_WORD = re.compile(r'[一-鿿A-Za-z0-9]+')
_SENSITIVE = re.compile(
    r'员工|编号|我的名字|我叫|联系人|收件|账户|验证码|手机号|身份证|客户|部门|住在|名字叫|'
    r'(?<![a-z])(?:uid|id|user(?:name)?|passw(?:or)?d|token|secret|api[ _-]?key|bearer)(?![a-z])|'
    r'\d{4}|[a-z0-9]{17}|[a-z0-9]\.[a-z]|[/\\@#_<>={}\[\]"`]|'
    r'[“”‘’「」『』]|[\x00-\x08\x0b\x0c\x0e-\x1f\u200b-\u200f\u202a-\u202e\ufeff]', re.I)
_NAME = re.compile(
    r'(?:^|叫|找|问|查|请|让|给|和|替|催|向|是|帮|跟|告诉|提醒|关于|联系|安排|一下|谢谢|[ ,。!?])'
    r'(?!谢谢(?:你|您|啦|哈|了|啊)?(?=$|[ ,。.!?])|周(?:报|末|期|会|边|刊|年|计划|[一二三四五六日]))'
    r'[李王张刘陈杨黄赵周吴徐孙马朱胡郭何林罗郑谢宋唐韩冯董萧曹袁邓许傅曾彭肖吕蒋蔡潘田杜魏薛]'
    r'(?:[一-鿿]{1,2}(?:$|[ ,。!?]|的|说|看|确认|审批|负责|写|发|同学|老师|你好|帮|请|反馈|处理)|工|总|先生|女士)|'
    r'[A-Z][a-z]+ [A-Z][a-z]+|(?:找|联系|给|提醒|告诉|交给)\s*[a-zA-Z]{2,}')
_REPORTED = re.compile(r'代入|扮演|假装|测试(?:样本|素材)|比如|例如|举例[:：]|示例|例句|转述|引用|台词|'
                       r'(?:有人|别人|对方|他|她)(?:觉得|认为|表示|说|讲|骂)|'
                       r'^(?:改写|润色).*(?:你|我|他|她)')
_TRANSLATION = re.compile(r'翻译|译成|翻成|英[文语]怎么说|用[一-鿿]语说')
_DENIAL = re.compile(r'(?:别(?:再)?|不(?:要|用|需要)?|无需|不是让)(?:帮我|给我|替我|让我|你)')


def _private(s):
    joined = ''.join(s.split())
    # 旧规则把「查」后 2 至 3 个汉字都当作人名。复合动词另按姓名特征检查。
    subject = re.sub(r'(?<=[排检核复调抽])查', '·', joined)
    return (PRIVATE.search(subject) or _SENSITIVE.search(s) or _SENSITIVE.search(joined)
            or _NAME.search(s) or _NAME.search(joined))


def _valid(s):
    return (isinstance(s, str) and 2 <= len(s) <= 12 and len(set(s.replace(' ', '').casefold())) > 1
            and not s.replace(' ', '').isdigit() and not _private(s))


def valid_topic(s):
    return _valid(s) and all(_WORD.fullmatch(part) for part in s.split(' '))


def valid_phrase(s):
    return _valid(s) and bool(_WORD.fullmatch(s))


# 此处只提供对象建议。动作由独立的 verbs 证据保留，与对象共同参与复核。
_INTRO = re.compile(r'^(?:请问|请你|请|麻烦你|麻烦|能不能|能否|可以|帮忙|帮我|给我|我想|我需要|我要|如何|怎么|怎样|能|再)+')
_VERB = (r'(?:分析|处理|制作|生成|排查|诊断|学习|了解|解读|设计|起草|准备|编写|撰写|调整|重绘|'
         r'绘制|解决|解释|介绍|整理|梳理|核对|检查|修复|总结|研究|规划|提取|开发|编制|制定|'
         r'对比|查询|看看|修改|优化|实现|验证|计算|测试)')
_ACTION = re.compile(r'^(?:' + _VERB + r'|写|做|画|查|改|看)'
                     r'(?:一下|下|[一两这那][份套封篇段]|一个|个|一些|些|关于|有关)*')
_OBJECT = re.compile(_VERB + r'$')
_TAIL = re.compile(r'怎么|如何|怎样|为什么|是什么|的(?:原因|方法|步骤|流程)|有什么|有哪些|(?:吗|呢|吧)$')
_LATIN = re.compile(r'^(?:[a-zA-Z][a-zA-Z0-9]+|[0-9][A-Z])(?:\s*[一-鿿]+)?$')
_REFERENT = re.compile(r'^(?:这个|那个|一下|一下子|这些|那些|这份|这段|上面|下面|以上|以下|你|我|他|她)')
# 可独立成题的对象。其余名词交给开放复核，不以任务动词为硬条件。
_NOUN = re.compile(r'(?:电池|电机|传感器|控制器|电控|标定|标定量|总线|报文|试验台|测试台|台架|芯片|电路|'
                   r'架构|算法|模型|故障码|故障诊断|试验|测试|平台|模块|工具链|协议|规范|数据库|接口|仿真|工装|'
                   r'控制|热管理|质量体系|流程图|测试用例|测试报告|技术方案|需求文档|仪表盘|数据集|知识库)$')
_QUERY = re.compile(r'为什么|什么|哪些|如何|怎么做|怎么办|能否提供|哪里|哪个|谁能')


# 这里只拦截明显空泛的整条标签。模型从实际语境判断信息量，词性与长度不能
# 替代语义判断。valid_topic 也校验动作、用词及项目名，不能把此判断并入其中。
_GENERAL_ACTION = (r'(?:排查|检查|查看|核对|分析|处理|优化|调整|解决|跟进|确认|修改|改进|'
                   r'完善|整理|梳理|研究|了解|查询|查找|排除|定位|修复|验证|测试|总结|诊断|生成|'
                   r'看看|帮忙|协助|咨询|讨论|说明|解释|压缩|操作|进行|继续)')
_UNSPECIFIED = (r'(?:(?:这|那)(?:个|些|一)?|上述|相关|具体|一般|常见|其他|各种|一些|多个)?'
                r'(?:问题|故障|异常|错误|原因|情况|内容|事项|东西|事情|任务|工作|需求|信息|事宜)')
_EMPTY_TOPIC = re.compile(
    rf'(?:请|请你|帮我|麻烦|继续|再|一下|进一步|有关|关于|进行)*'
    rf'(?:{_GENERAL_ACTION}(?:(?:和|与|并|及)?{_GENERAL_ACTION})?(?:一下|下)?(?:{_UNSPECIFIED})?'
    rf'|{_UNSPECIFIED}(?:的?{_GENERAL_ACTION})?|这个|那个|这些|那些|数据|其他|其它|杂项|日常)'
    rf'(?:一下|相关|方面|等)?')
# 仅用于离线发现「没有宾语也能成题」的任务。复核可以自由提出其他词。
STANDALONE_TASKS = frozenset('翻译 对账 去重 脱敏 刷写 焊接 标定 仿真 建模 调参 回滚 降噪 去毛刺'.split())


def informative_topic(s):
    """Reject empty labels without matching substrings inside e.g. CAN 总线故障."""
    compact=''.join(s.split()) if isinstance(s,str) else ''
    return bool(compact) and not _EMPTY_TOPIC.fullmatch(compact)


def noun_candidate(part):
    return (valid_topic(part) and not _REFERENT.match(part) and not STYLE.search(part)
            and not _QUERY.search(part) and bool(_NOUN.search(part)))


def _topic(part, *, task=False):
    if NEGATIVE.search(part):
        return None
    core = _INTRO.sub('', part).strip()
    if core in STANDALONE_TASKS:
        return core
    body, action = _ACTION.subn('', core)
    stem = _TAIL.split(body.strip(), 1)[0].strip()
    technical = _LATIN.fullmatch(stem)
    if not action and not technical and stem == core and not _OBJECT.search(core) and not noun_candidate(stem):
        return None
    if technical:
        stem = re.sub(r'(?<=[a-zA-Z0-9])(?=[一-鿿])', ' ', stem)
    if valid_topic(stem) and informative_topic(stem) and not _REFERENT.match(stem):
        # 同样是报文，生成、解析和校验是不同的讨论。对象提取仍只返回对象。
        if task and action and core.startswith(('生成','编写','绘制','设计')) and technical and valid_topic(core):
            return core
        return stem
    return None


def _expression(part, standalone):
    """只用语气和结构提议表达，复现次数和去重在外层判断。"""
    if not valid_phrase(part) or _QUERY.search(part):
        return False
    core = _INTRO.sub('', part)
    if not core:
        return False
    remainder, task = _ACTION.subn('', core)
    if task and (remainder or not STYLE.search(part)):
        return False
    return bool(standalone or STYLE.search(part) or part.startswith(('你', '我', '这', '太')))


def extract(row):
    """输入已按用户、来源、消息 ID 筛重。只保留短线索和建议，绝不复制元数据。"""
    empty = dict(hint='', topic=None, phrases=[], can_quote=False)
    raw = row.get('text')
    # 单独预览原词时可只给 text。真实导入须先经 messages 校验用户、来源和角色。
    source = dict(row, role='user', client='web_chat') if 'client' not in row and 'role' not in row else row
    if (not isinstance(raw, str) or len(raw) > 300 or len(raw.splitlines()) > 5
            or not text_enabled(source, 1) or flag(row, 'is_paste', 1)):
        return empty
    text = unicodedata.normalize('NFKC', raw).strip()
    if not text or PASTE.search(text) or not _WORD.search(text):
        return empty
    translation = _TRANSLATION.search(SKIP.sub(' ', text))
    if translation and (SKIP.search(text) or _REPORTED.search(text) or ':' in text):
        # 即使翻译材料含姓名、引文等，也可只留下原句中的动作。
        if NEGATIVE.search(text):
            return empty
        text = translation.group()
    if _private(text) or SKIP.search(text) or _REPORTED.search(text):
        return empty
    can_quote = not (translation or INDIRECT.search(text) or _DENIAL.search(text))
    text = ' '.join(text.split())
    # 引用时只接受原始字形和连续子串。统一标点和空白仅用于分析。
    hint = ' '.join(raw.split()) if can_quote else text
    hint = hint[:HINT_LIMIT].rstrip()
    comparable = unicodedata.normalize('NFKC', hint)
    parts = [part.strip() for part in CLAUSE.split(text) if part.strip()]
    topics, phrases = set(), []
    for part in parts:
        if part not in comparable:
            continue
        topic = _topic(part, task=True)
        if topic:
            topics.add(topic)
        elif (can_quote and part in raw and part in hint and part not in phrases
              and (informative_topic(part) or STYLE.search(part))
              and _expression(part, len(parts) == 1)):
            phrases.append(part)
    if translation and not topics and translation.group() in hint:
        topics.add(translation.group())
    topic = next(iter(topics)) if len(topics) == 1 and not NEGATIVE.search(text) else None
    return dict(hint=hint, topic=topic, phrases=phrases[:3], can_quote=can_quote)
