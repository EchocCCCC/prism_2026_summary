# 一次生成网页和飞书卡片

解压后进入含 `make.py` 的目录。需要 Python 3.9 或更新版本，只用标准库。先用演示命令试读。

```sh
python3 -B make.py --demo
```

打开 `out/card.html`，点各行标题展开或收起，再点「查看完整版」进入 `out/full.html`。两个 HTML 放在同一目录。演示数据由模拟消息、模拟公司汇总和虚构的网页和飞书正文分析结果组成。

每次明确选择 `--demo`、`--events` 或 `--profile` 其中一项。默认输出到当前工作目录的 `out/`。用 `--out` 为不同收件人分别指定目录。重新生成会覆盖该目录的以下四个同名文件，保留其他文件。

| 文件 | 用途 |
| --- | --- |
| profile.json | 该人的统计汇总，供网页和飞书卡片共用 |
| full.html | 自带插画、脚本和音乐的完整版，可独立阅读 |
| card.html | 浏览器中的飞书折叠卡片预览，跳转至旁边的 full.html |
| card.json | 飞书原生卡片 JSON，正式生成时写入对应的 HTTPS 地址与图片键 |

## 另外生成游岛版

在生成命令上加 `--voyage` 会在同一目录额外写入或覆盖 `voyage.html`。原有的 `full.html` 继续保留。两个版本都可单独打开。飞书卡片的本地预览仍指向 `full.html`，正式卡片则使用传入的 `--url`。

```sh
python3 -B make.py --demo --voyage
python3 -B make.py --profile out/profile.json --voyage --out out/replay
```

再次生成时若省略 `--voyage`，旧的 `voyage.html` 不会更新。请按人分目录生成和核对。详见[七站分镜](web/islands/插画与分镜.md)。

## 服务器批量运行

如果只生成统计资料，可以单独解压 `prism-annual-scan.zip`。进入 `prism-annual-scan` 目录，按[批量执行与核对](prism-annual-scan/references/batch.md)先做离线演练。全员两份 JSONL 按 user 字符串升序排列，脚本会分别读取一遍，集中计算公司纪录。每人只输出一份统计资料。核对当批清单后，再回到本包根目录按需渲染。

## 使用导出的消息

已含 `firstByPort`、`previousWeb` 和 `windowSeconds=600` 的上一版个人资料可以继续使用。更早的资料无法用同一分钟的人数还原前后各 10 分钟内的去重人数，请重新导出或复用逐条元数据，运行新版 `scan.py`、`batch.py` 或 `make.py --events`。已核对的正文汇总仍可用 `--extra` 复用。

```sh
python3 -B make.py --events events.jsonl --user u01 --out work/u01
```

消息格式见[三端消息与个人年报](prism-annual-scan/references/events.md)。用户代号须与已归并的消息一致。默认区间为 2026.01.01 至 2026.12.22，日期按北京时间。仅有三端元数据时，自动省略语言分析。

- 默认不计重新生成。若沿用早期网页 job_id 口径，先确认手动重新生成与自动重试标记，再在使用 `--events` 时加 `--include-web-regenerations`，正文不会重复计数。
- 有全公司同期数据时加 `--company`。有完整历史时加 `--full-history`。两项同时使用需要全员完整历史。
- 用 `--end 2026-12-22` 调整截止日，`--calendar company.json` 采用公司日历，`--threshold 5` 调整公司时段和比较人群的最低展示人数。
- 有[归一化的正文](prism-annual-scan/references/text.md)时，加 `--texts texts.jsonl`，也兼容旧参数 `--web`。若已有正文脚本生成的汇总，改用 `--extra extra.json`。文件由本地脚本处理，不会自动调用外部模型。

## 用户年度心声中的 RSI 反馈数

按 [RSI 取数口径](prism-annual-scan/references/events.md#rsi-反馈条数)准备可选的 `rsi.jsonl`。同一归并代号下，按反馈 ID 去重后仅导出本期 RSI 自动收集的条数。每位有数据的人一行，如 `{"user":"u01","end":"2026-12-22","rsiFeedbackCount":12}`。未覆盖者省略整行，确认零条时填 0。年报中的助力点击和新增留言单独收集。演示版的 12 条为模拟数据。

```sh
python3 -B make.py --events events.jsonl --user u01 --rsi rsi.jsonl --out work/u01-rsi
```

全员首次运行时可在 `batch.py --events` 后加相同的 `--rsi` 参数。已有完整批次时，先按[原清单补数](prism-annual-scan/references/batch.md#rsi-反馈条数)，再用新批次渲染。单独的 `profile.json` 已去掉代号，因此 `make.py --profile` 直接使用其中的计数，不接受外部 `--rsi`。

```sh
python3 -B prism-annual-scan/scripts/batch.py --company --from-manifest work/run-01/manifest.json --rsi rsi.jsonl --out work/with-rsi
python3 -B make.py --profile work/with-rsi/000001/profile.json --out preview/000001
```

## 年度话题、口头禅和常用词

在公司先按[执行指南](prism-annual-scan/references/handoff.md)核对数据源和口径。参考脚本的操作见[迭代扫描](prism-annual-scan/references/memory.md)。在技能目录内完成抽样、复核和增量同步。随后在项目根目录执行以下命令。使用当前完整的事件和正文文件，按清单选择个人编号。状态库只交给取数脚本，渲染时只传最后的个人资料。

```sh
python3 -B prism-annual-scan/scripts/batch.py --company --events input/events.jsonl --texts input/texts.jsonl --memory work/memory --out work/final-01
python3 -B make.py --profile work/final-01/000001/profile.json --out preview/000001
```

个人抽样后先试归组，扩展个人时继续发现新话题和原话，最后按个人展示门槛和排名截断前的完整证据重算公司人数，每人每组只计一次。个人与公司的完整候选均留在内网。网页四类榜单各取前 10，个人口头禅在主画面和飞书上只展示前 3。增量或重新分组后，用当前完整数据重新生成，避免从摘要反推。下方直接给 `make.py` 传 `--web` 及旧版 `--phrase-review` 的示例用于复现旧流程。

年度话题最多 10 个，每个至少 2 条消息且跨 2 天。每条消息最多归入一个话题。关键词按出现天数取前 3 个。

个人口头禅按本人合并后的有效消息原话统计，迭代版最多 10 句，旧版仍最多 3 句。网页优先显示前 3 句，超过 3 句时可点「查看前 N 句」查看排行。每句至少命中 3 条消息。常用词从本人输入中选最多 3 个完整词，每词至少出现在 3 条不同消息中。两类都须跨至少 2 天，不足时不补。候选和报告可能包含原话，先脱敏并在内网处理。

旧版 `--profile` 和 `--extra` 可继续使用。要获取新增结果，用新版脚本和当前三路正文重新生成，保留原先的用户、日期、公司范围和词表，按新候选重新复核。

```sh
python3 -B make.py --events events.jsonl --user u01 --web web.jsonl --out work/u01-v2
```

网页和飞书卡片在正文中省略和话题重叠的关键词。口头禅、常用开场和常用词也会去重。个人汇总文件 profile.json 保留各项计数。

内网智能体同时提取动作和对象，逐批学习项目名、缩写和别名。无需手工提供词表。使用旧库或需指定公司展示范围时，参见[项目名的使用范围](prism-annual-scan/references/handoff.md#项目名的使用范围)与[已跑批次的修正步骤](prism-annual-scan/references/memory.md#已有结果怎样修正)。

## 旧版公司词云与口头禅聚类

单人 `make.py --events … --company` 只做公司纪录等元数据对照。生成全员词云请从项目根目录运行以下命令。`--events` 与 `--web` 均须按归并代号升序排列。

```sh
python3 -B prism-annual-scan/scripts/batch.py --company --events events.jsonl --web web.jsonl --out work/draft --phrase-review-out work/candidates.json
python3 -B prism-annual-scan/scripts/batch.py --company --events events.jsonl --web web.jsonl --out work/final --phrase-review work/decisions.json
python3 -B make.py --profile work/final/000001/profile.json --out preview/000001
```

第一步会直接生成规则版。需要语义复核时，在获准的内部环境用[公司口头禅聚类步骤](prism-annual-scan/references/phrase-clusters.md)对候选分组，得到 `work/decisions.json`，再运行第二步。第三步只使用最终清单里的个人资料，示例编号按实际文件替换。复核候选含短句原文，须与可发放的报告分开。

已完成全员统计时，两轮可将 `--events events.jsonl --web web.jsonl` 换成 `--from-manifest work/old/manifest.json`。复用旧批次只能统计当时保存下来的口头禅，无法补出未入选个人前三的说法。完整正文扫描还可统计不同人各自只说了一次的相近表达。

## 合并三路正文

网页普通 Chat 读取用户文本。网页 Coworks、飞书私聊与群聊读取 Pi 会话中本人当次发送的内容。桌面端暂时没有正文。使用[内网字段对照](prism-annual-scan/references/text.md)先确认实际发送者、入口和原消息 ID，移除系统拼接、他人引用与历史重放。三个文件都按 `user` 升序，已合并的扁平文件可以直接传给 `--texts`。

```sh
python3 -B prism-annual-scan/scripts/prepare_texts.py --chat input/chat.jsonl --coworks input/coworks.jsonl --lark input/lark.jsonl --out work/texts.jsonl
python3 -B make.py --events input/events.jsonl --user u01 --texts work/texts.jsonl --out preview/u01
```

新资料按 `webText.coverage / textTotal` 计算覆盖率。模拟年报里，网页 Chat 186 条、Coworks 60 条、飞书 217 条，合计 463 条。桌面端 165 条只进入三端使用统计。旧资料如果没有 `textTotal` 就沿用 `chat` 作为旧分母。要计入 Pi 内容请从同一批元数据和三路正文重新扫数。

## 船长来信如何生成

### 用独立技能写信

完成最终扫数后，使用 [船长来信](prism-captain-letter/SKILL.md)。两项技能文件夹应并排放置。可以直接交给获准的内部智能体，脚本本身不访问模型。单人用该人的资料，批量用最终清单。两者只选一条准备命令，状态文件放在原批次之外。

```sh
python3 -B prism-captain-letter/scripts/letters.py --state private/person.sqlite3 prepare --profile work/u01/profile.json
python3 -B prism-captain-letter/scripts/letters.py --state private/team.sqlite3 prepare --manifest work/final/manifest.json
```

让智能体以同一状态文件执行 [取材、写作、核对和另存](prism-captain-letter/references/run.md)。每人写 3–5 封不同角度的候选，最多一封使用变化。按 `next → propose → review → decide → finish` 执行。独立评审另开无写作历史的上下文，只核对匿名候选及其事实，选一封或退回重写。仅运行准备命令不会生成 AI 文案。新目录使用与原件相同的身份映射，网页与飞书只读取本人的 `webText.letter`。没有正文时，纯统计信也用这一字段，保留原有覆盖口径。需要使用本包新版校验器和卡片构建器。

```sh
python3 -B make.py --profile work/with-letters/profile.json --out preview/person
```

批次示例路径改为 `work/with-letters/000001/profile.json`，编号以新清单为准。预览打开 `full.html#letter` 和 `card.html` 的来信折叠区。

### 未调用写信技能时

迭代版按核实过的话题、口头禅、频次和上下半年变化生成回信。旧规则版的写法见下。

演示版的信取自模拟汇总。使用 `--events` 和 `--web` 时，本地脚本会从本人的网页和飞书输入中统计话题、关键词与常说短句。默认写信无需模型，卡片和网页版共用 `profile.json` 里的 `webText.letter`。

- 先选一件值得写的事。上下半年的第一话题各自明确且发生变化时写变化，否则取常见话题。没有话题时可用关键词或口头禅。
- 有跨至少两天、出现在至少三条消息里的候选口头禅时，可在信中引用。遇到「再短一点」等表达会用短句回应。结尾按主要话题选一句祝福。
- 只有部分有效正文时，脚本只描述已分析的几页。没有足够线索时，飞书卡片省略来信。若汇总仅有 `webText.oneLine`，两端都使用该句。两者均缺时，网页版按使用天数写一段简短致谢。

## 可选的 AI 复核和回信

```sh
python3 -B make.py --events events.jsonl --user u01 --web web.jsonl --review-out private/u01/review.json --out work/u01
python3 -B make.py --events events.jsonl --user u01 --web web.jsonl --review private/u01/decisions.json --out work/u01
```

第一行生成规则版和候选文件。在授权环境里让智能体按[扫数技能](prism-annual-scan/SKILL.md)查看候选并生成 decisions.json，再执行第二行。`phrase` 可按顺序选 0 至 3 个原样标签。省略时自动选择，`[]` 表示放弃该类。不要填写旧复核字段 `annualChar`，显式填写会切回单字模式。两次使用相同的输入、日期和其他选项。如有审核过的补充词表，两次都加 `--lexicon vocabulary.json`。中间汇总运行结束后自动清理，显式请求的复核文件保留在指定路径。

想让船长的语气更贴近本人时，按[回信编辑](prism-annual-scan/references/letter.md)另存一份经过核对的个人汇总，然后重新渲染。保留数据范围和模拟标记。

```sh
python3 -B make.py --profile private/u01/checked.json --out reviewed/u01
```

## 准备飞书消息

将 `web/banner.jpg` 和 `card/images/` 里三张 JPG 上传到发信应用。保留横幅键，将三张漫画的键分别填入 `card/comic_keys.example.json` 的副本 `comic_keys.json`。为该人准备登录后校验归属的 HTTPS 页面，部署对应的 `full.html`。请勿将原始导出、复核文件、profile.json 或整个输出目录对外发布。

```sh
python3 -B make.py --profile reviewed/u01/profile.json --production \
  --url "$REPORT_URL" --img-key "$FEISHU_BANNER_KEY" --comic-keys comic_keys.json --out production/u01
```

生产参数也可追加在使用 `--events` 的命令上。`--production` 检查模拟标记、占位值及网址和图片键的格式。它无法验证图片所有权、登录权限或页面是否已上线。未提供地址或图片键时，普通预览的 card.json 保留占位值。浏览器中的 card.html 用本地相对链接打开完整版。足迹中的缺端提示使用[指定的三个入口](card/飞书接入.md)。

构建过程不会自动上传、部署或发送消息。请先参照[飞书接入](card/飞书接入.md)使用测试账号检查卡片、完整版跳转及访问权限。
