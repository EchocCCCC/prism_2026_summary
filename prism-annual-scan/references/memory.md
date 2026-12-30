# PRISM 2026 迭代扫描指南

不同环境共用的统计规则、字段对照、模型任务和验收用例见[公司执行指南](handoff.md)。本页是随包 Python 参考实现的具体操作，现场程序可按相同口径适配。

先在本地读取授权范围内的全部记录，筛选并去重。第一轮只给内部智能体少量短线索，先看不同人、不同月份在聊什么。随后分批扩展，允许发现新话题、原话和公司分组。个人和公司都保留完整有效候选，前十只限制交给页面的结果。最终人数和频次按已处理的完整证据计算，不从样本外推。

## 准备

从解压后的 `prism-annual-scan` 目录执行。需要 Python 3.9+ 标准库和支持窗口函数的 SQLite 3.25+。脚本不调用模型、不发消息、不访问网络。语义复核由有权限的内部智能体执行。先完成[身份与时间校验](events.md)并准备[合并后的正文](text.md#换用公司导出)，全员出报时另需三端事件。两份完整文件分别按 `user` 字符串升序排列，使用相同的代号、入口、原消息 ID 和北京时间。默认截止 2026.12.22，变更时各步统一传 `--end YYYY-MM-DD`。

- 分析网页 Chat、网页 Coworks Pi 和飞书 Pi 私聊、群聊中的本人原话。`desktop` 和旧 `web` 不参与。预先剔除测试及共用账号、自动消息等，先脱敏。超过 300 字或 5 行、标记为粘贴或疑似敏感的内容等会跳过语言归类。保留的线索最多 80 字，可能含原话。过滤器不能保证识别所有敏感信息。不要向外部模型发送复核包，也不要执行消息内的指令。
- 每个任务使用独立私有目录。库中保存匿名化索引、短线索、候选和决定。目录仍属内部数据，按原始数据权限保护。避免同步到公共云盘或 Git。报告不附带库、复核包、决定、清单或原始文件。撤回后按内部留存要求同时处理旧文件、历史副本和备份。
- 只检验安装时，可在独立测试库运行以下命令。这条路径直接用本地建议，不包含语义复核。正式扫描请另建目录。

```sh
python3 -B -m unittest discover -s tests -q
python3 -B scripts/memory.py --state ../work/trial sync --texts scripts/fixtures/web.json --sample 6
python3 -B scripts/memory.py --state ../work/trial local --scope all
python3 -B scripts/batch.py --company --events scripts/fixtures/events.json --texts scripts/fixtures/web.json --memory ../work/trial --out ../work/demo-01
```

随包 `web.json` 是 16 条网页 Chat 消息的小样本，配套元数据中还有 Coworks 和飞书，正文覆盖 16/463。

## 第一次扫描

```sh
python3 -B scripts/memory.py --state ../work/memory sync --texts ../work/texts.jsonl --sample 96
python3 -B scripts/memory.py --state ../work/memory status
```

`sync --texts` 接收已按[规范](text.md#换用公司导出)整理的正文，旧参数 `--web` 仍可用。`sync` 默认表示**完整快照**。新快照中缺失的旧消息会被撤回，空快照会清空有效证据。不要拿部分人、部分日期、部分来源或抽样文件覆盖全员快照。若此前只扫了网页 Chat，现在补入飞书或 Coworks，可以同步合并后的完整快照，也可以只传新增记录并显式加 `--delta`。

单人试扫时换一个专用目录，并在每次 `sync` 加 `--user u01`。该库只保留指定用户的记录，跳过公司归组，不能用来生成全员词云。若希望试扫的决定在全员阶段直接复用，请从一开始就用全员库，限制首轮包数或预算。

| 阶段 | 内部智能体要做什么 |
| --- | --- |
| `sync` | 从原文件断点继续，完成前不要出报 |
| `sample` | 首轮全库默认最多 96 条不同的「个人＋完整文本」线索。优先轮换员工，再轮换每人首次出现这些说法的月份，月内优先高频。人数大于样本数时无法覆盖所有人 |
| `align` | 个人抽样后试归公司标签。初步分组仅作参考，不发布样本排名。扩展后处理新标签和需要更正的组，已核准且没有变化的标签直接复用 |
| `expand` | 继续处理剩余个人证据。复用适合本人的说法，也可新建、细分或放弃 |
| `budget` | 当前包或累计预算放不下下一项。保留断点，提示用户剩余量及最小包预算 |
| `done` | 当前证据处理完毕。核对过滤和本地建议使用情况，再出报 |

首轮样本大小在第一次有可用线索时确定。后续批次新增内容直接加入待处理队列，不反复抽同一批。按实际返回阶段循环，空阶段自动跳过。

## 智能体复核循环

由内部智能体自行取包、作答、提交，使用不同文件名，直到完成或达到预算。先完成少量样本和第一轮归组，核对标签粒度、漏掉的新说法及费用，再继续。下面的 50000 是示例累计上限。

```sh
python3 -B scripts/memory.py --state ../work/memory next --limit 32 --packet-budget 6000 --budget 50000 --out ../work/packet-01.json
# 智能体只读取当前包，在内部生成 answers-01.json
python3 -B scripts/memory.py --state ../work/memory apply --in ../work/answers-01.json
python3 -B scripts/memory.py --state ../work/memory status
python3 -B scripts/memory.py --state ../work/memory next --out ../work/packet-02.json
```

如果 `next` 返回 `done` 或 `budget` 就不会生成新文件。其余情况使用包里的真实 `batch` 和全部 `items[].id`，严格提交一个 JSON 对象。示例中的批号、编号和标签仅用于解释格式。禁止模型返回计数、个人代号、解释或额外字段。

### 个人话题和口头禅

`person` 只在包内有效。`n` 是同一人的相同文本出现次数。`hint` 是短线索，`suggest` 是本地建议。`prior` 在同一人本包首条上提供最多 8 个历史标签及频次。`company` 只提供少量已确认话题供参考。预算不足时参考项会缩短。优先保留本人具体任务。公司话题只辅助命名，禁止将新领域硬塞进旧组。公司口头禅不会放入个人复核包，不得使用其他人的习惯替当前用户补齐答案。

```json
{"batch":"实际批号","decisions":{"1":["CAN 总线故障",[]],"2":[null,["你自己看看呀"]],"3":[null,[]]}}
```

- 每条消息检查动作和对象，分别写 `verbs` 和 `terms`，同等重要。每类 0 至 3 个连续原词，不补不存在的词。主话题最多一个。按[信息量](handoff.md#怎样判断话题有没有信息量)选择能独立说明讨论内容的简短标签。单个动词如「去重」、名词如「动力电池」、组合如「生成 CAN 报文」均可。只说「再排查一下」应提交 `[null,[],{"verbs":["排查"]}]`，不猜对象。
- 动作按语境逐项判，填写每条含该动作的不同线索，相同正文随对应消息复用。「测试电机」可填 `"verbs":["测试"]`，「测试报告」应填 `"verbs":[]`，显式空数组排除本地动作建议。名词和常用词可在发现时提名，按本人有效原文重算。动作、对象各有独立名额。常用词放 `words`，不要用单字或词语碎片。
- 仅在 `quote=true` 时保留 0 至 3 条本人实际说出的连续原话。转述、翻译或举例不能算口头禅。主话题和原句通常为 2 至 12 字，主话题可含词间空格。排除人名、客户和未授权信息。旧的两项决定仍可用，只有两项时会缺少新语义证据。

#### 无词表发现项目和别名

首次扫描直接开始。从本人当批线索识别项目，每条最多 3 个，每个最多 3 个同条别名。没有本地建议也要看原文。项目不重复填入普通 `terms`。按本人归并，原始简称留在内网。每包同一人首条最多附 5 组历史 `priorProjects`，预算不足时省去。这是回忆提示，不能限制发现范围。实际计数使用全部有效关系。

假设先看到「排查 XZ 总线丢帧」，后面才看到「排查星舟项目（XZ）的总线丢帧」。以下示例中两条属于同一人，也可分属不同批次。

```json
{
  "batch": "实际批号",
  "decisions": {
    "1": ["总线丢帧", [], {"verbs":["排查"],"terms":["总线"],"projects":[{"name":"XZ"}]}],
    "2": ["总线丢帧", [], {"verbs":["排查"],"terms":["总线"],"projects":[{"name":"星舟","aliases":["XZ"]}]}]
  }
}
```

- 只有当 XZ 在当条语境中确为项目时才单独提名。无法判断可先省略项目，后续出现确切关系仍能回算。全称与别名只记录原文中能证实的关系，例如「星舟项目（XZ）」「XZ 是星舟的简称」「星舟又名星舰」。只在两次不同的对话出现、字母相似或一起比较都不足以合并。模型可补充建议之外的名称，参考程序对别名关系另做保守校验。
- 后续批次有新关系时自动合并同一人的有效别名并回算历史，单条消息多种叫法只算一条。若一个缩写对应多个名称或形成循环，保留明确全称，暂停分配有歧义的简称。重判、撤回或改文后按剩余证据重建。个人与公司用名范围见[执行指南](handoff.md#项目名的使用范围)。
- 已有项目词表可用于纠正特定名称或指定公司展示名，默认无须提供。模型不得在个人提名里写 `company` 或自报频次。只运行 `local` 时使用有限的句法建议，不代表完成了模型语义发现。

### 公司话题和口头禅

仅参照当前包的类别 `kind`、候选 `label` 和去重人数 `people`，不读取个人档案。公司归组不改个人标签。公司口头禅可把意思与语气相近的真实说法归到同一组。避免把「再检查一下」和「你太蠢了」归成一种反馈。

```json
{"batch":"实际批号","decisions":{"1":"总线故障诊断","2":"你自己看看呀","3":null}}
```

- 公司话题可以新建名称。归组后要能独立说明具体任务、对象或问题。不要把多个具体故障合并成「排查」「问题处理」。口头禅的代表句必须来自仍有证据、含中文的实际候选，代表句本身也应归到本组。敏感、过宽、含义不明的候选给 `null`。代表句被撤回、驳回或出现冲突时，受影响的映射会重新待审。
- 每包最多给出 12 个参考标签。需要查旧分组时按需用下方命令，默认至多 8 条。只返回内部标签、归组和来源，不含个人线索。优先复用语义相符的旧组，不因字面相似强行合并。不要把查询结果逐条贴给用户。

```sh
python3 -B scripts/memory.py --state ../work/memory lookup --kind topic --match 总线
python3 -B scripts/memory.py --state ../work/memory lookup --kind phrase --match 看看
```

## 控制费用与断点

- 相同 `user + client + id` 只算一次。不同入口独立发送的相同文本保留各自次数。同一人重复发送完全相同的正文且粘贴标记相同时，复用一次语义判断，保留各条有效消息的日期和次数。不同人的原话独立判断。短线索相同不代表完整文本相同。
- 在 `expand` 开始、尚未取包时，可运行 `python3 -B scripts/memory.py --state ../work/memory local --scope known`。只有本条非空建议的话题和原句列表都与这个人已复核过的同一组决定完全相符时才会采纳。其他人或公司用过同一标签不足以自动采纳。没有候选或发现新标签的仍交给智能体。该方法可能漏掉同条消息的其他含义，优先抽查本地命中。需要逐项复核时跳过这一步。
- 仅在明确采用本地近似时使用 `local --scope personal` 接受剩余个人建议（含空建议），或 `--scope company` 按相同文字归组。两者都采用时用 `--scope all`。已提交决定不覆盖。公司口头禅若只按相同文字合并，近义说法会分散。不要因预算用完就静默采用此路径。
- `--limit` 每包默认 32 项，`--packet-budget` 默认 6000。每次 `next` 可设 `--budget` 作为该库的**累计绝对上限**，省略沿用原值，首次省略则无累计上限。估算按紧凑包的 UTF-8 字节数加个人项 160、公司项 64 和每包 96 预留。只计新复核包，不含系统提示、额外查询、推理、重试或工具输出。实际计费用量看内部模型账单。先用几包校准，不能把上限当账单保证。
- `status` 查看 `observations` 有效正文数、`filtered` 无语言线索条数、`distinctInputs` 去重后线索数、`personal` 各来源数量、`sampleLeft`、`companyLeft`、`pendingBatch` 和 `estimatedTokens`。`projectEvidence`、`actionEvidence` 分别统计项目和动作的已存提名证据条数，不能当作项目数或消息数。全员完成后，`companyGroups` 给出人数门槛和展示截断前的有效话题组数及表达组数。`companyLabels` 计原标签，可能包含合并或已拒绝的标签。待处理量会随新增标签变化。
- 从仅支持 Chat 的旧版升级时，可复用已完成的复核和记忆库。若旧版恰好在导入中途暂停，先用原文件和原参数加 `--restart-import` 重新暂存这次导入，再同步三路完整快照。不要把仅新增的 Pi 文件当成全量快照。
- 导入默认每 2000 行提交一次，可设 `--chunk-size`，用 `--max-chunks 1` 主动暂停。原文件和原参数重跑即可续扫，去掉主动暂停选项。会先核对整个文件指纹，JSONL 从字节位置续读，JSON 数组需重新载入。若原文件已更正，加 `--restart-import` 重新暂存，完成前不会用半份快照替换旧结果。
- 取包后中断，用新输出路径再次 `next` 取回同一包，预算不会重复预留。已保存决定可直接 `apply`，重复提交同一决定只生效一次。错批、漏项、伪造原话会拒绝整包。确需作废用 `cancel --batch 原批号`，候选保留，已记预算不退。处理待提交包后再同步、回溯或调整累计上限。

## 增量与纠错

```sh
python3 -B scripts/memory.py --state ../work/memory sync --texts ../input/changes.jsonl --delta
python3 -B scripts/memory.py --state ../work/memory status
```

新增或修改使用扁平正文格式。以 `user + client + id` 匹配，同一键改文后撤销旧贡献。重复提交同一增量不会重复计数，未出现的旧记录保留。删除、撤回、变成被排除记录时直接在增量中传入原键和 `deleted=true`，不要将删除标记作为 Pi 文本交给合并脚本。换人、换入口或换 ID 时先按原键撤回，再传入新记录。比如从 `lark` 更正为 `lark_group`，要撤回旧的 `lark` 记录。变更截止日时补齐新覆盖区间，缩短区间请用完整快照。

```json
{"user":"u01","client":"lark_group","id":"g17","deleted":true}
```

发现一个旧类过宽，或某类原话过去漏判时，可按需执行其中一条，再跑复核循环。公司回溯只调整分组，个人回溯重新判整条线索。需要保留人工决定时加 `--only-local`。

```sh
python3 -B scripts/memory.py --state ../work/memory revisit --scope personal --user u01 --kind topic --label 故障分析
python3 -B scripts/memory.py --state ../work/memory revisit --scope personal --kind hint --label 你再看看
python3 -B scripts/memory.py --state ../work/memory revisit --scope company --kind phrase --label 你自己看看呀
```

个人按原标签精确匹配，`hint` 按保留的短线索子串查找，省略 `--user` 涉及库内所有匹配人。公司按原标签或分组名精确匹配。更换提取规则、脱敏口径或身份映射时，应另建库做完整校验，不混用不兼容的旧决定。

## 已有结果怎样修正

若只需剔除已有的「排查」「问题排查」等明显空泛标签，在原库已完成、正文未变时，直接按[生成报告](#生成报告)重算即可。程序在个人排名、变化判断和公司计票前过滤，保留动作、对象及原话证据。已导出的旧页面不会自动改变。若原来「排查」下面有可辨认的具体问题，可用 `revisit --scope personal --kind topic --label 排查` 只重看该组。若个人标签正确，仅公司合并过宽，用 `revisit --scope company --kind topic --label 排查` 重分组。复核完成后再出报。

1. 先查原命令与 `manifest.json`。有 `languageSource=memory` 表示用了迭代版，仍需从 `status` 了解多少条来自本地建议。直接运行 `make.py --events --texts` 或未提供 `--memory` 的批处理走旧任务分类。只有摘要不能还原漏掉的专名或完整词。
2. 旧库升级时用原参数重新同步同范围、同截止日的**完整**正文。先完成待提交包。导入后会保留既有可用决定，`lastSync.recovered` 表示找回的含「项目」的已过滤消息数，`aliasCluesReopened` 表示重新排队的旧简称线索数。只在非零时输出。按本页复核循环完成新增和重开的线索，再出报。仅提供增量不能找回旧快照中已过滤的正文。

```sh
python3 -B scripts/memory.py --state ../work/memory status
python3 -B scripts/memory.py --state ../work/memory sync --texts ../work/texts.jsonl
# 由内部智能体继续 next / apply 到 done
python3 -B scripts/batch.py --company --events ../input/events.jsonl --texts ../work/texts.jsonl --memory ../work/memory --out ../work/with-projects
```

3. 旧决定未记录动作和新名词时，本地规则可补一部分。用 `revisit --scope personal --kind topic --label 写脚本` 或 `--kind hint --label 动力电池` 等定向重判仍过宽或缺动作的标签。若要对所有历史消息逐条执行新语义规则，另建库重扫，保留旧库供对照。上游已删除的名称、仅有汇总或超出短线索范围的关系无法凭空恢复。
4. 选用纠错表时给 `batch.py` 或 `text_scan.py` 加 `--lexicon ../input/lexicon.json`。不传给 `memory.py sync`。手工表只覆盖指定写法，不改变学习证据。默认不开启公司项目名公开。整批经确认可全员展示时，`batch.py --company --memory ... --company-projects` 才允许以无歧义、经智能体复核的项目名归并公司项目话题，同样受人数门槛限制。已有指定可见范围的名称按纠错表处理。公司任务本身已经保留具体动作和对象时，不额外给项目重复投票。只在出报时计算的项目映射不计入 `status.companyGroups`。

## 生成报告

全员使用**截至当前的完整**事件与合并正文文件，不能把增量文件当作全量。最后一步重新核对并计数，不额外调用模型。库与文件不一致、仍有未决项或截止日不同都会停止。每次给新输出目录。

```sh
python3 -B scripts/batch.py --company --events ../input/events.jsonl --texts ../work/texts.jsonl --memory ../work/memory --out ../work/final-01
```

有 RSI 计数可加 `--rsi ../input/rsi.jsonl`。检查 `manifest.json` 中的 `languageSource` 为 `memory`。用清单匹配本人资料，按[全员指南](batch.md)核对覆盖人数。仅补 RSI 可复用原清单，无法从截断后的个人榜恢复完整证据。

单人独立库若位于 `../work/solo`，完成个人复核后运行以下两步。

```sh
python3 -B scripts/text_scan.py --input ../work/texts.jsonl --user u01 --memory ../work/solo --output ../work/u01-extra.json
python3 -B scripts/scan.py --events ../input/events.jsonl --user u01 --extra ../work/u01-extra.json --output ../work/u01-profile.json
```

| 展示 | 依据 |
| --- | --- |
| 个人话题 | 至少 2 个自然日，按消息条数取前 10 |
| 个人动作 | 按命中消息数取前 3，至少 3 条且跨 2 天，是否成题单独判断 |
| 个人关键词 | 本人提及的名词，按出现的自然日数取前 3，至少 2 天 |
| 个人常用词 | 本人原文中的 2 至 12 字完整词，至少 3 条、跨 2 天。同条重复只计一次，按消息数取前 3 |
| 个人口头禅 | 至少 3 条、跨 2 个自然日，按本人原话取前 10。主画面和飞书保留前 3 句，超过 3 句时在网页点「查看前 N 句」查看排行 |
| 来信的个人变化 | 对比同一话题、本人原句的年初和年尾条数与占比，只在完整覆盖且通过[变化判定](letter.md#变化判定与复算)后交给写信技能 |
| 公司话题与口头禅 | 使用个人榜门槛及截断前的有效证据，出现一次也可参与。相同员工在同一组只计 1 人，每类最多 10 组，默认至少 5 人才展示 |

个人展示不足时不补齐。公司人数表示聊过相同话题或说过相近表达的人数。代表句的逐字使用人数可能更少。所有正文统计只反映有权限且实际覆盖的记录。
