"""Compare two active parts of the report year using reviewed, per-message hits."""
from open_candidates import valid_phrase, valid_topic


KINDS = (('topicTrends', 'topics', valid_topic), ('phraseTrends', 'phrases', valid_phrase))


def monthly(days):
    counts = [0] * 12
    for day, count in days.items():
        counts[int(day[5:7]) - 1] += count
    return counts


def direction(hits, base, end):
    """The two windows must agree in volume and share, not just in rank."""
    if not '2026-12-15' <= end <= '2026-12-31':
        return None
    first, last = base[:3], base[9:]
    if any(sum(part) < 12 or sum(bool(n) for n in part) < 2 for part in (first, last)):
        return None
    early, late = hits[:3], hits[9:]
    growing = sum(early) < sum(late)
    high, low, high_base, low_base = ((late, early, sum(last), sum(first)) if growing
                                       else (early, late, sum(first), sum(last)))
    if sum(high) < 5 or sum(high) - sum(low) < 4 or sum(bool(n) for n in high) < 2:
        return None
    # Compare without rounding. Require both double the share and a two-point gap.
    a, b = sum(high) * low_base, sum(low) * high_base
    if a < 2 * b or 50 * (a - b) < high_base * low_base:
        return None
    if growing:
        return 'up' if any(hits[:9]) else 'new'
    return 'down' if any(late) else 'quiet'


def strength(hits, base):
    """All candidates for one person share the same denominator."""
    early, late = sum(hits[:3]), sum(hits[9:])
    return abs(early * sum(base[9:]) - late * sum(base[:3])), abs(early - late)


def add_trends(data, coverage, topics, phrases, end):
    base = monthly(coverage)
    for (field, _, valid), counts in zip(KINDS, (topics, phrases)):
        found = []
        for label, days in counts.items():
            hits = monthly(days)
            change = direction(hits, base, end)
            if change and valid(label):
                found.append(dict(label=label, monthly=hits, direction=change))
        if found:
            data['trendBase'] = base
            data[field] = sorted(found, key=lambda item: strength(item['monthly'], base), reverse=True)


def _series(value):
    return (isinstance(value, list) and len(value) == 12
            and all(type(n) is int and n >= 0 for n in value))


def checked_trends(source, clean, end):
    """Recalculate claims at the boundary between private scans and letter writing."""
    if not any(k in source for k in ('trendBase', 'topicTrends', 'phraseTrends')):
        return {}
    base = source.get('trendBase')
    if not _series(base) or sum(base) != clean['coverage']:
        raise ValueError('变化统计的每月正文数与总覆盖数不符。')
    result = {}
    for field, ranking, valid in KINDS:
        if field not in source:
            continue
        values = source[field]
        totals = dict(clean.get(ranking, ()))
        if not isinstance(values, list) or not 1 <= len(values) <= len(totals):
            raise ValueError('变化统计须对应本人入榜的话题或口头禅。')
        remaining = base[:]
        for item in values:
            if not isinstance(item, dict) or set(item) != {'label', 'monthly', 'direction'}:
                raise ValueError('变化统计只能含标签、分月条数和方向。')
            label, hits = item['label'], item['monthly']
            if (not valid(label) or not _series(hits) or totals.pop(label, None) != sum(hits)
                    or any(n > limit for n, limit in zip(hits, remaining))):
                raise ValueError('变化统计与本人年度标签、次数或每月覆盖数不符。')
            expected = direction(hits, base, end)
            if not expected or item['direction'] != expected:
                raise ValueError('变化方向或强度缺少有效依据。')
            if ranking == 'topics':  # one topic per message, phrases may overlap
                remaining = [limit - n for n, limit in zip(hits, remaining)]
        result[field] = sorted(values, key=lambda item: strength(item['monthly'], base), reverse=True)
    if not result:
        raise ValueError('没有可用的变化时应省略分月正文数。')
    result['trendBase'] = base
    return result
