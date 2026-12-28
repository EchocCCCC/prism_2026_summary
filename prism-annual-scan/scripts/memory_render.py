"""从当前证据重建年报，计数和人数均不取自模型或上次报告。"""
from collections import Counter, defaultdict

from open_candidates import informative_topic, valid_phrase, valid_topic
from scan import COMPANY_WORD_LIMIT, PHRASE_LIMIT, company_label, verify_company_language
from text_scan import TOPIC_LIMIT, add_ranked_trends, make_extra, messages
from wording import Projects, choose_words


class Company:
    """每人只提交一次当前快照。个人榜之外、只提过一次的表达也能投票。"""

    def __init__(self):
        self.users = set()
        self.topics = Counter()
        self.phrases = Counter()

    def add(self, user, topics, phrases):
        if user in self.users:
            raise ValueError('请按用户汇总，同一个人不能重复计入公司词云。')
        self.users.add(user)
        self.topics.update({s for s in topics if company_label('topics', s) and informative_topic(s)})
        self.phrases.update({s for s in phrases if company_label('phrases', s)})

    def finish(self, threshold):
        if type(threshold) is not int or threshold < 1:
            raise ValueError('展示人数下限须为正整数。')

        def top(counter):
            items = [[s, n] for s, n in counter.items() if n >= threshold]
            return sorted(items, key=lambda item: (-item[1], item[0]))[:COMPANY_WORD_LIMIT]

        topics, phrases = top(self.topics), top(self.phrases)
        if not topics and not phrases:
            return None
        result = dict(people=len(self.users), threshold=threshold, topics=topics, phrases=phrases)
        verify_company_language(result, len(self.users))
        return result


def _leader(topics, half):
    counts = {s: [n for day, n in hits.items() if int(day[5:7] > '06') == half]
              for s, hits in topics.items()}
    top = sorted(((sum(ns), s) for s, ns in counts.items() if ns), reverse=True)
    if top and len(counts[top[0][1]]) >= 2 and (len(top) == 1 or top[0][0] > top[1][0]):
        return top[0][1]


def _story(data):
    """开放标签可以是名词。只写有证据的频次和变化，不推断员工经历。"""
    topics, phrase = data.get('topics'), data.get('phrase')
    lines = []
    if topics:
        name, count = topics[0]
        lines.append(f'翻到「{name}」这一页，数了数，有 {count} 条消息。')
        if data.get('topicChange'):
            lines.append(data['topicChange'])
        elif len(topics) > 1:
            lines.append(f'还有 {topics[1][1]} 条聊到了「{topics[1][0]}」。')
    elif data.get('terms'):
        word, count = data['terms'][0]
        lines.append(f'有 {count} 天，你都提到了「{word}」。')
    if phrase:
        lines.append(f'你在 {phrase[1]} 条消息里说过「{phrase[0]}」。')
    if lines:
        data['oneLine'] = lines[0]
        data['letter'] = '\n'.join(lines)


def personal_extra(reader, rows, user, end, *, lexicon=None, company=None):
    """复用单人使用习惯与对齐凭证。旧词表不参与话题和口头禅的选择。"""
    rows = list(messages(rows, user, end))
    candidates = {}
    from project_memory import person_lexicon
    picks = reader.picks(user,rows) if hasattr(reader,'picks') else {}
    lexicon,conflicts=person_lexicon(reader,user,lexicon,picks)
    if conflicts:
        from project_memory import ProtectedForms
        picks['conflicts']=ProtectedForms(conflicts)
    extra = make_extra(rows, user, end, lexicon=lexicon, language=False, review_out=candidates, picks=picks)
    data = extra['webText']
    topics, phrases = defaultdict(Counter), defaultdict(Counter)
    public_topics, public_phrases = set(), set()
    covered = Counter()
    projects=(lexicon or {}).get('projects')
    options={}
    if projects:
        options['projects']=Projects(projects)
    if conflicts:
        options['conflicts']=picks['conflicts']
    stream=reader.for_user(user,rows,**options)
    for day, topic, sayings, group, forms in stream:
        covered[day] += 1
        if topic is not None:
            if not valid_topic(topic):
                raise ValueError('个人话题标签无效，请检查记忆库。')
            # Older stores may still contain a generic topic or a vague company
            # mapping. Filter before ranking, time comparison and company votes.
            if informative_topic(topic):
                topics[topic][day] += 1
                if informative_topic(group):
                    public_topics.add(group)
        for text in set(sayings):
            if not valid_phrase(text):
                raise ValueError('个人口头禅标签无效，请检查记忆库。')
            phrases[text][day] += 1
        public_phrases.update(forms)
    if covered != Counter(row['ts'][:10] for row in rows):
        raise ValueError('记忆库证据与本人消息的日期或条数不一致。')
    if rows and company is not None:
        company.add(user, public_topics, public_phrases)

    # 先记录全体证据，再单独筛选个人榜。每项至少跨两个不同自然日。
    ranked = [[s, sum(days.values())] for s, days in topics.items() if len(days) >= 2]
    if ranked:
        data['topics'] = sorted(ranked, key=lambda item: (-item[1], item[0]))[:TOPIC_LIMIT]
        early, late = _leader(topics, 0), _leader(topics, 1)
        if early and late and early != late:
            data['topicChange'] = f'上半年最常聊的是「{early}」，下半年换成了「{late}」。'

    ranked = [[s, sum(days.values())] for s, days in phrases.items()
              if len(days) >= 2 and sum(days.values()) >= 3]
    ranked.sort(key=lambda item: (-item[1], -len(item[0]), item[0]))
    if ranked:
        data['phrases'], data['phrase'] = ranked[:PHRASE_LIMIT], ranked[0]

    choose_words(data,candidates['wordCounts'])
    _story(data)
    add_ranked_trends(data, covered, topics, phrases, end)
    return extra
