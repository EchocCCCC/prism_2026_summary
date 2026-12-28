"""公司年度口头禅。先合并同义说法的用户集合，再应用人数门槛。"""
import re
import unicodedata
from collections import defaultdict
from hashlib import sha256

from scan_io import read_json, write_json
from text_scan import PHRASES, PRIVATE

# Exact clause matches only. A correction, a request for clarification and a
# complaint about the assistant are different intents even if all sound annoyed.
RULES = (
    ('你太蠢了', r'你(?:也太|真是太|真|太|怎么这么|咋这么|怎么那么|也真|好|怎么这么的|是不是)(?:蠢|笨|傻)(?:了吧|了|啊|呀|吧|吗)?'),
    ('你又理解错了', r'你(?:又|还是|好像)?(?:理解错了|理解反了|搞反了|没理解我的意思|没懂我的意思)'),
    ('再短一点', r'(?:请|帮我)?(?:再|更)?(?:短|精简|简短)(?:一)?(?:点儿?|些)(?:吧|好吗)?'),
    ('直接给结论', r'(?:请)?(?:直接|先)(?:给我|给|说|讲)(?:结论|结果)(?:吧|就好)?'),
    ('说人话', r'(?:请|麻烦|能不能)?说人话(?:吧|好吗|行吗)?'),
    ('举个例子', r'(?:请|再|能不能)?举(?:一?个)?例子(?:吧|看看)?'),
    ('别改格式', r'(?:别|不要|别再|不要再)(?:改|改变|动|修改)(?:原来的|原有的|原)?格式'),
    ('换个说法', r'(?:请|再)?换(?:一)?(?:个|种)说法(?:吧)?'),
)
PATTERNS = [(label,re.compile(pattern)) for label,pattern in RULES]
STANDARD = {s for s in PHRASES if re.fullmatch('[一-鿿]{2,12}',s)} | {s for s,_ in RULES}


def suggested(text):
    for label,pattern in PATTERNS:
        if pattern.fullmatch(text):
            return label
    return text if text in STANDARD else None


class PhraseClusters:
    """Membership is held locally. Neither review files nor reports contain user sets."""
    def __init__(self):
        self.members = defaultdict(set)

    def add(self,user,phrases):
        for raw in phrases:
            text = unicodedata.normalize('NFKC',raw).strip()
            if re.fullmatch('[一-鿿]{2,12}',text) and not PRIVATE.search(text):
                self.members[text].add(user)

    def finish(self,threshold,review=None,review_out=None):
        if review and review_out:
            raise ValueError('导出和应用口头禅复核请分两次运行。')
        chosen = {text:suggested(text) for text in self.members}
        if review or review_out:
            # A review is valid only for this exact vocabulary, counts and defaults.
            items = [{'id':f'p{i}', 'text':s, 'people':len(self.members[s]), 'suggested':chosen[s]}
                     for i,s in enumerate(sorted(chosen,key=lambda s:(-len(self.members[s]),s)),1)]
            batch = sha256(repr((threshold,items)).encode()).hexdigest()
            if review_out:
                write_json(review_out,dict(batch=batch,threshold=threshold,items=items))
            else:
                self._apply(read_json(review),batch,items,chosen)
        groups = defaultdict(set)
        for text,label in chosen.items():
            if label:
                groups[label].update(self.members[text])
        results = [[k,len(v)] for k,v in groups.items() if len(v)>=threshold]
        return sorted(results,key=lambda pair:(-pair[1],pair[0]))[:10]

    @staticmethod
    def _apply(review,batch,items,chosen):
        if (not isinstance(review,dict) or set(review)!={'batch','groups'} or
                review['batch']!=batch or not isinstance(review['groups'],list)):
            raise ValueError('请核对公司口头禅复核格式及候选批次。')
        lookup = {v['id']:v['text'] for v in items}
        seen = set()
        for group in review['groups']:
            if not isinstance(group,dict) or set(group)!={'label','members'}:
                raise ValueError('复核组只接受 label 和 members。')
            keys,label = group['members'],group['label']
            if (not isinstance(keys,list) or not keys or
                    not all(isinstance(k,str) and k in lookup for k in keys) or
                    len(set(keys))!=len(keys) or seen.intersection(keys)):
                raise ValueError('每个口头禅候选编号最多分入一组，不能添加未知编号。')
            seen.update(keys)
            forms = {lookup[k] for k in keys}
            # The reviewer may only select an observed expression or a proposed
            # canonical form for this group. No generated quotes or supplied counts.
            if label is not None and (not isinstance(label,str) or
                    label not in forms.union(chosen[t] for t in forms)):
                raise ValueError('代表说法须来自本组候选或本组建议，放弃时填 null。')
            for text in forms:
                chosen[text] = label
