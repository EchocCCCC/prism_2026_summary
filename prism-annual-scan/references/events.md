# 三端消息与个人年报

从技能根目录运行，使用 Python 3.9 或更新版本。先用模拟数据检查输出，随后换成授权导出。以下命令每次只生成一人的报告。[批量执行](batch.md)支持按用户排序的全员导出。

```sh
python3 -B scripts/scan.py --demo --output demo.json
python3 -B scripts/scan.py --events events.jsonl --user u01 --output report.json
python3 -B scripts/scan.py --events all.jsonl --user u01 --company --full-history --extra u01_extra.json --calendar company.json --end 2026-12-22 --output report.json
```

`scan.py --demo` 的个人指标由模拟消息计算，合计 628 条、92 天、最长连续 14 周。网页 Chat 186 条，网页 Coworks 60 条，飞书 217 条（私聊 145 条、群聊 72 条），桌面 165 条。公司、语言习惯、署名回信和 12 条 RSI 反馈取自另行构造的模拟汇总。模拟正文覆盖 463/463 条，正式运行不会继承这些值。随包 `web.json` 则只有 16 条正文，见[小样本试跑](text.md#试跑)。

## 元数据

接受 UTF-8 JSON 数组，或每行一个对象的 JSONL。可用 `scripts/fixtures/events.json` 检查格式。必填字段示例如下。

```json
{"user":"u01","id":"web-813","ts":"2026-01-05 12:00:00","client":"web_chat"}
```

| 字段 | 取值约定 |
|---|---|
| user | 三端先归并，再替换为一致的非空用户代号。勿用邮箱或员工姓名做文件名。 |
| id | 字符串，使用原始发送的稳定消息 ID。同一 `user + client + id` 仅计一次，原始发送时间与重生成标记须一致。不同入口独立发送的同号消息分别保留。同一次发送被多处镜像时，上游先统一到原始入口。 |
| ts | 北京时间 YYYY-MM-DD HH:MM:SS，无时区换算，统计区间为 2026.01.01 至 --end，含首尾两天。 |
| client | `web_chat`、`web_coworks`、`lark_private`、`lark_group`、`desktop`。无法区分飞书私聊与群聊时用 `lark`。旧 `web` 只算网页总量，无法区分入口时不要假设为 Chat。 |

- 一条用户主动发送计一条，追问计入。排除测试、共用、机器人账号及系统通知、自动续跑、纯控制命令、工具调用、重试和重新生成。无角色和标记的行视为上游已清洗过的用户消息。
- 可选字段 `role` 若存在须为 user。布尔标记 is_auto、is_retry、is_regeneration、is_control、is_tool、is_system、is_bot、is_test、is_shared、is_anonymous 任一为 true 时默认跳过。所有标记包括 triggered 和 is_paste 只接受 JSON 布尔值或整数 0、1。字符串和 null 会报错。没有标记时请直接省略对应字段。仅在导出中恰有 text 字段时辅助识别 /new 等命令，不依赖正文。
- 飞书只保留实际触发 PRISM 的用户消息，按发送者归属。可传布尔值 triggered 或整数 total_turns，false 或非正轮次不计。桌面匿名行跳过，不补量。三端会话定义不同，报告不推算会话数或最长会话。
- [语言与话题分析](text.md#换用公司导出)可用网页 Chat、网页 Coworks Pi、飞书 Pi（私聊和群聊）的用户原话。正文和元数据须使用相同的归并代号、入口、原消息 ID、发送时间及统计范围。`--extra` 接正文脚本生成的内部汇总文件，必须包含 user、end、webProof、webText，并逐条核对归属。旧版缺少核对信息时须用同一批正文重新提取。`webProof` 和 `webText` 沿用历史字段名，涵盖所有可分析入口。最终报告仅保留已审核的 webText 汇总，删除代号、原始 ID、校验值和原文。不要将任意原文粘贴进 letter 等展示字段。

## RSI 反馈条数

「用户年度心声」可显示 RSI 自动收集的个人反馈条数。此项独立于 PRISM 三端消息和公司统计，未提供时仍可生成报告。

1. 在内网按反馈首次收集时间筛选，使用北京时间 2026.01.01 00:00 至截止日次日 00:00，左含右不含。只保留 RSI 自动收集的有效反馈，去掉测试和共用账号。
2. 将反馈所属用户映射为与三端一致的 `user`。按归并代号和稳定的反馈 ID 去重，重复导出、同步重试和同一条反馈的状态变更只算一次。随后逐人汇总。年报的助力点击、留言、PRISM 消息条数均不加入此值。
3. 仅输出三列。每人一行 UTF-8 JSONL 或使用 JSON 数组，不限顺序。保留 `end` 与本次年报的截止日一致。反馈 ID、姓名、正文、截图、附件和账号映射都留在源系统。

```jsonl
{"user":"u01","end":"2026-12-22","rsiFeedbackCount":12}
{"user":"u02","end":"2026-12-22","rsiFeedbackCount":0}
```

示例中 u01 显示 12 条，u02 已确认有覆盖且没有记录，显示 0 条。未开通、无法关联或覆盖情况不明的 u03 直接省略整行，报告隐藏这项，不用 0 代替。重复代号、日期不符、多余字段、负数、字符串、布尔值或 null 都会报错。脚本只把对应用户的数值写进 `profile.json`。

```sh
python3 -B scripts/scan.py --events events.jsonl --user u01 --rsi rsi.jsonl --output report.json
```

抽检有记录、明确为零和无数据的样本。批量处理与旧批次补录见[服务器运行指南](batch.md#rsi-反馈条数)。

## 网页手动重新生成

默认以主动发送的消息为准，排除重新生成。早期口径如需包含手动重新生成，在 `scan.py`、`batch.py` 或交接包的 `make.py --events` 后附加 `--include-web-regenerations`。仅在上游能识别手动动作时启用。网页每次手动重生成使用独立的 job_id 作为 id、标记 `is_regeneration=true`，自动重试仍标记 `is_retry=true` 或 `is_auto=true`。在同一归并用户和入口内，重复 job_id 只计一次。时间或重生成标记冲突时停止。

该选项影响总量、网页次数、各使用时刻和公司纪录。`chat`、`previousChat` 仍只统计可对应原始输入的网页 Chat 消息。`textTotal` 同样排除重生成。正文导出不重复放入重生成的原问题，避免口头禅和话题虚高。飞书、桌面端不补算重生成。

## 数据范围开关

| 开关 | 使用条件与影响 |
|---|---|
| --full-history | 仅在本人从最早记录起的历史完整时启用。补充初见、相识天数和去年同期网页总数。与 --company 同用时须有全员完整历史，另可统计早于、同日及晚于本人加入的人数。未启用时上述字段为 null。 |
| --company | 仅在同一文件覆盖公司同期可比较人群时启用。加入公司纪录和共同记忆。脚本两次读取同一份导出，期间保持文件不变。仅个人导出不能代表全公司。 |
| --threshold | 公司汇总、具体日期、具体整点小时及里程碑前后各 10 分钟的窗口分别检查去重人数，默认至少 5 人。各项不足时独立隐藏。 |
| --calendar | 选填，格式见 `scripts/calendar_2026.json`，holidays 逐日列出假期名称，makeup 列出补班日期。不能同时标为两类。按公司实际日历覆盖默认样本。 |

## 读数约定

- `total = web + lark + desktop`。days 按自然日取并集。只有至少 200 条才对比首尾 100 条用时，跨度含首尾两天。
- `textTotal` 为本期 `web_chat`、`web_coworks`、`lark_private`、`lark_group`、`lark` 的有效原始发送条数之和，来自元数据。`desktop` 和旧 `web` 不计入。即使缺少部分会话正文，也保留这些入口的应有条数。`webText.coverage` 为实际对齐的有效正文条数，可能高于 `chat`，不得高于 `textTotal`。无正文时按 0 核对，不虚构字段。分母为 0 时不计算百分比。只有旧资料缺少 `textTotal` 时才沿用 `chat`。
- `firstByPort` 固定包含 web、desktop、lark 三个键，各取该端最早有效消息，显示为 YYYY.MM.DD HH:mm。没有记录的端为 null，可提示用户打开或下载。开启 `--full-history` 时取历史首次，某端今年为零也可能有历史首次。未开启时仅取期内首次，此时 `first` 为 null，不能断言用户从未使用该端。
- 去年同期取 2025.01.01 至去年与当期截止日相同的月日，含首尾两天。`previousWeb` 和 `web` 均包含 web_chat、web_coworks、web，网页手动重生成开关两年一致。`previousChat` 和 `chat` 仅用于网页 Chat 专项。未提供完整历史时两个去年字段都为 null。
- `weeks` 为最长连续使用周数。按周一至周日划分自然周，三端合计至少一条消息就算使用过该周。没有消息的整周会中断连续记录，并列取最早一段。`weekStart` 和 `weekEnd` 给出首周周一和末周周日，跨统计边界时截到统计期起止日。原有 `run`、`runStart`、`runEnd` 仍按连续自然日计算，仅用于兼容旧数据。
- milestone 取已达到的最高一档，候选为 10、50、100、500、1000、2000、5000、10000 条，不足 10 条回到首条。同秒按 ID 稳定排序，同秒多端时省略该里程碑的入口。`moment` 只显示到分钟。
- 「这一时刻」按原始秒级时间向前、向后各取 600 秒，含两端，允许跨日，超出当期的消息不计。窗口内所有三端消息按归并后的发送者去重，含本人达到 `--threshold` 后，`others` 才返回扣除本人的人数，否则为 null。默认门槛 5 人时最少可显示 4 位同事。即使不足 10 条，仍按今年第一条计算。`windowSeconds=600` 表示单侧秒数，旧版资料缺少该字段，须从元数据重扫。
- avgFirst、avgLast 取每个使用日首末消息的日内秒数分别平均，再四舍五入至分钟。当天仅一条时首末相同。early、late 比较全年日内时刻。这些值无法证明在线时长或工时。
- peakHour、sameTime 和 weekdays 按有消息的不同日期数统计。weekdays 按周一至周日保留 7 个数，最多天数相同的星期并列。hourCounts、bandCounts 统计各小时和每四小时的消息条数。beforeNine 为 09:00 前发过消息的天数，twice 为 06:00 至 12:00、12:00 至 18:00 两段均有消息的天数，区间左闭右开。burstCount 为同一天内最密集的 30 分钟，起点是一条真实消息，终点不含，跨午夜时截止 24:00。
- weekends 表示有记录的不同自然周末数，包含补班和假期内周末。weekendDays / weekendMessages 只含普通周末，holidayDays / holidayMessages 含整段假期。两组无重叠，相加得到休息日总数。补班按工作日计。`holidayNames` 按实际使用日期排序，相同节假日名称只出现一次。
- `restPeak` 是休息日中发消息最多的一天，`holidayPeak` 只在放假日期里取最多的一天。并列取最早，没有记录则为 null。两者日期相同只显示一次。每项含 date（YYYY.MM.DD）、kind（普通周末或假期名称）、count（条）、first 和 last（HH:mm）、minutes（两个显示时刻之差，单位为分钟）。一天仅一条时显示发送时刻。同一分钟有多条时可写「都在 HH:mm 这一分钟」。跨度不代表持续工作时长。
- records 按消息总数、使用天数、最长连续使用周数、单日最多消息数排列。每项给出 value 个人值、max 公司最高、participants 参与人数、tiedFirst 达到最高值人数、gap 距纪录差值、percent 严格低于本人的人数占比。分母为同期有主动消息的去重用户，含本人。同值不算超过，百分比向下保留一位小数。`records[2]` 的 value、max、gap 和 `maxima[2]` 统一以周为单位。升级后请重新运行扫描，旧版个人汇总无法还原休息日首末消息。
- busiestDay 和 busiestHour 分别按参与人数最多的日期及整点小时取值。历史比较另用截至截止日的所有使用者为分母，sameDay 含本人，earlyPercent 仅计首次日期严格晚于本人的人。
