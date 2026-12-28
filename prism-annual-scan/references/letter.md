# 扫数后交给船长写信

`$prism-annual-scan` 负责统计和默认文案。要给网页「船长来信」与飞书来信折叠区写同一封个性化短笺，在最后一次复核、计数和补录完成后，直接接续同层的 `$prism-captain-letter`。只要求取数时就停在统计结果。两项技能均可单独触发。

## 给内部智能体的任务

> 使用 $prism-captain-letter，把刚才生成的最终资料作为输入。只取每个人的写信材料，按本人一个小细节写一封短信。逐句核实，检查同批雷同，另存副本。材料少就写短些，写不妥就保留原稿。不要发信。

## 如何交接

- 一人传扫描器的 `--output` 所得个人文件。全员只传成功批次的 `manifest.json` 路径。写信技能在本地按清单逐一取材。模型只处理自己的那一份摘要。不要打开原始消息、反馈正文和复核库，不将个人资料交给外部服务。
- 写信流程在 `profile.json` 生成之后执行。以 `webText.coverage` 对照 `textTotal` 判断网页 Chat、Coworks 和飞书的合计覆盖，旧资料缺少 `textTotal` 时才用 `chat`。只有部分正文时避免外推全年，没有正文时可写统计短笺。最终副本只改 `webText.letter`，没有正文的副本只在空对象中增加这一项。绝不补造 `coverage` 或话题。`oneLine` 和数字不变。
- 执行步骤见同层的 `prism-captain-letter/SKILL.md` 和 `prism-captain-letter/references/run.md`。正式执行时选用配套版本的两项技能与年报渲染器。仅运行扫数脚本时继续生成原有默认文案，既有报告仍可用。
- 批量完成后用新清单定位对应的新副本。单人使用新目录中的 `profile.json`。需要生成预览时，从年报项目根目录运行 `python3 -B make.py --profile work/with-letters/profile.json --out preview/person`。网页用 `full.html#letter` 打开来信，飞书用 `card.html` 展开来信。禁止将新副本当作 `--extra` 回灌。
