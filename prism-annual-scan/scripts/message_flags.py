"""元数据与网页、飞书正文共用标记类型与排除规则。"""

LARK_CLIENTS = ('lark', 'lark_private', 'lark_group')
TEXT_CLIENTS = ('web_chat', 'web_coworks', *LARK_CLIENTS)

EXCLUSIONS = (
    'is_auto', 'is_regeneration', 'is_retry', 'is_control', 'is_bot',
    'is_tool', 'is_system', 'is_test', 'is_shared', 'is_anonymous',
)


def flag(row, key, index, default=False):
    value = row.get(key, default)
    if type(value) is bool or (type(value) is int and value in (0, 1)):
        return bool(value)
    raise ValueError(f'第 {index} 条的 {key} 只接受布尔值或整数 0、1。')


def excluded(row, index, include_web_regenerations=False):
    skip = False
    for key in EXCLUSIONS:
        if key in row and flag(row, key, index):
            if (key=='is_regeneration' and include_web_regenerations and
                    row.get('client') in ('web_chat','web_coworks','web')):
                continue
            skip = True
    return skip


def lark_triggered(row, index):
    turns = row.get('total_turns', 1)
    if type(turns) is not int:
        raise ValueError(f'第 {index} 条的 total_turns 须为整数。')
    return flag(row, 'triggered', index, default=True) and turns > 0


def text_enabled(row, index):
    """正文需要明确的本人入站角色，桌面端和来源未细分的 web 仅做元数据统计。"""
    client = row.get('client')
    return (client in TEXT_CLIENTS and row.get('role') == 'user' and not excluded(row, index)
            and (client not in LARK_CLIENTS or lark_triggered(row, index)))
