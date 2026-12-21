# 书中主张与现行医学资料

[核对记录](../knowledge/medical/reviews.json)按 claim ID 索引，与书证卡分开。检索时优先看风险、适用地区、年龄和条件，再看原书与外部来源的具体差异。美国儿科学会原书以美国为背景，优先查美国政府部门、AAP 和专科学会，也纳入 WHO 或英国机构的相关资料。疫苗程序、急救电话和就诊路径须按所在地核实。

## 如何读结果

- `consistent` 表示本轮模型判断有直接支持。仍须回看原文和适用条件。
- `partial` 表示仅支持部分内容，或查到科普、摘要等有限证据。注意理由中列出的例外与分歧。
- `conflict` 表示查到明确差异。请先看核对理由与现行依据，勿照搬书中指令。
- `unresolved` 表示未找到足以判断的对应资料。没有查到支持也不能据此判为错误。

`checked_at` 是本轮执行的 UTC 日期，`sources[].date` 是模型从页面识别的日期或未标注。网页日期可能是复审时间。来源包括临床指南、官方公众教育页面及监管信息，权威机构的家长问答也可能只概括了正式建议。模型核对不代表临床审核，不保证检索穷尽所有更新。核对覆盖全部卡片，日常经验和书中统计往往没有对应的临床指南。

例如复查热性惊厥时，可从 [AAP 家长资料](https://www.healthychildren.org/English/health-issues/conditions/fever/Pages/Febrile-Seizures.aspx) 核对呼救时间。复查异物梗阻时，应分清婴儿和儿童，并查看 [AHA 儿科基础生命支持指南](https://cpr.heart.org/en/resuscitation-science/cpr-and-ecc-guidelines/pediatric-basic-life-support) 对不同意识状态的区分。

## 生成与审计

在有权使用联网检索和 GPT‑6.3 Astra 的 Codex CLI 环境执行。联网任务只接收改写的主张，不传整书、图片或家庭记录。

```sh
python3 scripts/medical.py --report
python3 scripts/medical.py --workers 5
python3 scripts/verify_medical.py
python3 scripts/verify_medical.py --publish
.venv/bin/python scripts/build_db.py
PYTHONPATH=. .venv/bin/python tests/test_mcp.py
```

按章节和小节标题分组，每批最多 42 条。可用 `--only 23 27` 限制章节。每批按提示词和输入摘要留在本机 `local/medical/`。中断后重跑会跳过已有相同主张的结果。要按新日期重新查证，请先将整个缓存目录归档到本机其他位置。

发布时逐条比对当前主张 SHA-256 和该批次检索日志。按 `review_batch` 可在本机找到同名的 .events 文件。过滤未列入认可范围的站点及日志中未找到的网址，移除登录或推广参数，保留症状等页面选择参数。`opened` 表示日志记录了页面视图，`search_result` 仅表示看到搜索结果。前者不保证读取了全文或突破付费限制。只有搜索结果时降为部分支持或待核实。没有可信链接时标待核实。任何卡片缺记录都会阻止全量发布。修改书中主张后，过期核对不能随新卡入库。

首轮后可运行 `python3 scripts/recheck_medical.py --risks urgent medical --workers 5` 补查证据不足的急救和医疗条目。每批最多 12 张，补充小节标题和卡片问题。完成后再执行核验发布、建库与测试。两轮任务各自保留独立日志，按相同卡片 ID 和主张摘要取最近一轮。

## 2026 年 12 月 21 日发布记录

全量初查后，按当时的核验结果对 332 条急救或医疗项补查。最终 2,862 张卡的记录引用 1,144 个不同网址。引用出现 3,925 次，其中 2,782 次有页面打开记录，1,143 次只有搜索结果。来源和卡片是多对多关系。

| 核对结果 | 张数 |
|---|---:|
| 直接支持 | 147 |
| 部分支持或证据有限 | 2,417 |
| 明确分歧 | 138 |
| 未核实 | 160 |

未核实项包括 3 条急救、31 条医疗、126 条日常。每条均保留风险和证据限制。对于未核实的记录，医学检索不展示模型推断。上述统计反映模型证据核对，不能解读为医学正确率。

## 298 张卡的逐条修订

[修订记录](../knowledge/medical/revisions.json) 以 f0eaf14 的 [初次核对](../knowledge/medical/reviews.json) 为基线，沿用 claim ID。原书卡片和初次核对均不改写。索引以修订记录为准，仍可按同一 ID 追溯原书。

| 初次判断 | 直接支持原主张 | 仅部分支持 | 与原书分歧 | 未核实 |
|---|---:|---:|---:|---:|
| 分歧 138 条 | 2 | 22 | 114 | 0 |
| 未核实 160 条 | 64 | 87 | 6 | 3 |

这里的状态描述原书与外部依据的关系。114 条保留分歧的卡均已有独立修正表述。全库合并后，213 条直接支持，2,526 条仅部分支持，120 条存在分歧，3 条未核实。最后 3 条为原书的两项编写说明和一则睡眠个案，不提供现行医学结论。

修订引用 430 个不同网址。每条记录保留核对日期、批次、主张摘要、首次和最新判断、修正表述、差异理由及来源定位。正式指南与医院公众资料、原始研究、教育机构材料分列来源类型。地方要求不自动适用于其他地区，观察性研究不能单独证明因果。资料年份不等于核对日期。结果由模型整理，未经临床专家审核。

### 复现与验收

使用已有修订记录只需重新建库。重新生成需要可联网的 Codex CLI，按急救、医疗、日常排序，最多 5 路并行，每批最多 8 条。

```sh
python3 scripts/revise.py --report
python3 scripts/revise.py --workers 5
python3 scripts/publish_revisions.py
python3 scripts/publish_revisions.py --publish
.venv/bin/python scripts/build_db.py
PYTHONPATH=. .venv/bin/python tests/test_mcp.py
```

每批日志在本机 `local/revisions/`，以输入摘要命名。脚本仅接受在本批日志中有页面视图的引用，去掉推广参数，保留实际文档版本或 DOI。来源缺失、摘要错配或旧分歧卡没有修正表述会阻止发布。新来源须核实后再纳入。以往返回缺一个数组闭括号时只恢复该字符并复查行号。代码中针对本次资料的裁定包括排除产品营销页和非独立书籍转载，收窄单项研究和旧教育资料的结论。新版本重查应复核这些裁定。修改修订文件后须重建索引。
