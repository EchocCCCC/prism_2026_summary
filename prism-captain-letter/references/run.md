# 公司内网批量写信

两项技能并排放置，以下命令从共同父目录执行。脚本使用 Python 3.9+ 标准库和支持硬链接的本地工作目录。写作与独立评审由获准的内网智能体或模型服务完成。Python 脚本只负责材料、校验、进度和交付，不向模型发请求。

## 从扫数交接

使用 `prism-annual-scan` 最终个人资料或成功批次的清单。新资料的 `webText.coverage` 对照 `textTotal` 核实，含网页 Chat、Coworks 和飞书 Pi 的本人输入，桌面仅计使用量。旧资料无 `textTotal` 时只核对原网页 Chat 范围。若需补齐分月变化，见[变化判定与复算](../../prism-annual-scan/references/letter.md#变化判定与复算)。沿用旧资料可以直接写，禁止反推变化。来源、计数、补录或口径改变后用新状态文件。

```sh
L=prism-captain-letter/scripts/letters.py
S=private/run01.sqlite3
python3 -B "$L" --state "$S" prepare --manifest work/final/manifest.json
python3 -B "$L" --state "$S" status
python3 -B "$L" --state "$S" next --limit 1
```

单人将 `--manifest …` 替换成 `--profile work/person/profile.json`。每个状态文件使用一个调度器。`next` 与 `review` 默认取一人，最多 50 人，重复读取不认领任务。每次请求只处理一人，调度器保留和绑定编号。不要将真实数据写入命令行或业务日志。提交用标准输入，或用 `--drafts` 指向受控的私有文件。

## 写作与盲审

1. 读 `status`。`pending` 是未完成总数，等于待写 `writing` 加待审 `reviewing`。先处理待审。`next` 为空时仍可能有待审项。
2. 将 `next` 的 `scope`、`facts`、可选退稿原因 `revise` 交给写作者。写作要求取自技能的「每个人先写 3–5 封」和 [voice.md](voice.md)。只返回候选数组。调度器补上 `id` 后提交 `propose`。同一个人的 3–5 封可在一次请求中写完。
3. `review` 给出已打乱的候选，每封只附该稿引用的事实。另起无写作历史的会话或独立子智能体。系统指令用 [reviewer.md](reviewer.md) 和下节「评审返回格式」。输入只传当前人的 `scope` 和 `options`。不提供原始资料、作者排序、旧稿或写作过程。写作、评审模型均不要授予工具、网络或文件权限。
4. 调度器绑定本轮 `id`、`round` 后提交 `decide`。评审只能选现有原稿、退回或明确跳过。原句摘录用于核实选中的稿件，选稿依据和落选稿不写入成品。程序检查结构和证据，无法自行判断温度、全部因果关系或两次请求是否独立。请在任务平台隔离上下文。
5. 若选中的信与已经定稿的其他信雷同，提交会被拒绝。让同一评审在本组复选或退回重写，不提供他人的信。每批写入都是整组通过才保存。重试时用同一载荷，服务中断用原文件继续。预算不足时保留断点。

```sh
python3 -B "$L" --state "$S" propose --drafts private/candidates.json
python3 -B "$L" --state "$S" review --limit 1
python3 -B "$L" --state "$S" decide --drafts private/decision.json
python3 -B "$L" --state "$S" status
```

## 评审返回格式

每次只评一个人。`scope` 为 `full` 时可引用已核实的个人话题和短句，`partial` 时需点明只看到部分记录，`none` 只写使用数据。`trendTopic`、`trendPhrase` 的 `early` 是 1–3 月消息条数，`late` 是 10 月至截止日的条数。`up` 和 `down` 指增多、减少。`new` 只说明本年度这些记录中 10 月起才出现，`quiet` 只说明这段没再出现。`change` 仅支持首要话题变更。每稿只核对自己的 `facts`，不得从其他候选借证据。

只返回一个 JSON 对象，三种操作选一项。选择时填 `choice` 原编号、`value` 和 `highlight`。`value` 取 `warm`（温暖）、`useful`（可操作的帮助）或 `personal`（个人意味）。`highlight` 原样摘录入选稿中最能说明价值的连续 4–32 个字符，不跨行，不选纯数字。不要输出内部推理。下列为格式示例。

```json
{"choice":"实际候选编号","value":"useful","highlight":"把改动前后并排列给你看"}
```

全组退回用 `{"revise":"weak"}`，原因可取 `weak`（空泛或无意义的对比）、`tone`（生硬、冒犯或宣传）、`similar`（角度雷同）、`facts`（证据不足）。复写时换切入点，退回后的旧轮次失效。确实不宜写或反复退稿仍不足时用 `{"skip":true}` 保留原稿。

## 调度器提交示例

这里的编号和内容都是模拟数据。真实编号取自命令结果，不让模型猜编号。`propose` 接收以下形状。

```json
[{"id":"a12424d35713b624","candidates":[
  {"use":["phrase1"],"letter":"你说「只列差异」。\n好，下回把改动前后并排列给你看，没改的那几页就不来占位置了。"},
  {"use":["topic1"],"letter":"写周报这件事，我也试了一回。\n写到下周计划的时候，我只写了一行。争取让你少改两遍。"},
  {"use":["weeks"],"letter":"连着 14 周，每周都收到了你的消息。\n要是每周折一只纸船，这会儿咱俩已经有支小船队了。"}
]}]
```

`decide` 接收下面的数组。退回与保留同样由调度器绑定 `id` 和 `round`。

```json
[{"id":"a12424d35713b624","round":"本轮编号","choice":"实际候选编号","value":"useful","highlight":"把改动前后并排列给你看"}]
```

## 另存成品

```sh
python3 -B "$L" --state "$S" finish --out work/with-letters
```

未完成时禁止出报。脚本核对原资料、清单和映射，按原路径另存，仅修改个人副本的 `webText.letter`。单人使用新 `profile.json`，全员按新 `manifest.json` 定位。用配套项目的 `make.py --profile` 生成网页与飞书预览，不回灌 `--extra`，不发送。进度文件、映射与评审材料只留在受控目录。

旧版单稿状态可继续用 `apply` 完成，无法补做盲审。`prepare --legacy-single` 仅供测试或显式复现旧接口。正式批次用默认流程，新批次禁止直接 `apply` 写入。
