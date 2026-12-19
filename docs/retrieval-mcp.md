# 检索与 MCP 契约

状态：设计契约；尚未实现服务器。

## 1. 育儿问题的检索流程

示例问题：“孩子睡前总闹，应该怎么办？”这是应用查询示例，不预设原因和结论。

1. 应用识别睡眠/情绪等候选主题，保留原始问题。月龄、症状持续时间或其他必要条件未知时列出 missing_context，不自行填写。
2. MCP 用问题、可选月龄、地区与主题检索 claim。对年龄明确不符的结果过滤；年龄未知的卡片列为 uncertain，不默认为所有年龄适用。
3. 关键词、问题别名和精确标签先召回，再以年龄/条件、质量和时效排序；数值、单位、否定与地区不能被纯向量相似度覆盖。
4. 展开 top claims 的证据和关系，显示相互限定或矛盾的条目。冲突不能在 rerank 时被悄悄删掉。
5. 应用组织回答，逐条引用 claim_id/revision 和 source locator；区分来源结论、情境适用判断和仍需确认的部分。

首版用 SQLite FTS5 与中文切词/二元词评测方案，具体 tokenizer 由问题集选定。候选向量组件可选，只有真实召回缺口证明需要时接入；不先建立一套无人评测的向量平台。

## 2. 工具职责

| 工具 | 输入 | 输出 | 边界 |
|---|---|---|---|
| search_claims | query，age_months?，domain?，source_id?，limit=5，cursor? | 有序主张、匹配原因、适用状态、质量状态、缺失情境、下一页 | query 1～500 字；limit 1～20；不生成个体诊断 |
| get_claim | claim_id，revision? | 主张全文、条件/例外、原始证据指针、关系、复核基准 | 默认当前修订；superseded 要带替代指针 |
| read_evidence | evidence_id，max_chars=1200 | 固定版本的最小必要原文、locator、核对状态 | max_chars 100～3000；只接受 ID，不接受任意文件路径 |
| list_topics | parent?，cursor? | 主题、来源、卡片与覆盖计数 | 导航不是内容已验证的承诺 |
| get_coverage | source_id | 小节各阶段计数、遗漏、失败、版本 | 单独显示“解析/蒸馏/复核/可服务” |
| get_conflicts | claim_id | 支持/限定/矛盾/取代关系及依据 | 不自动裁定来源正确 |

首版不暴露写卡、删除源、执行脚本、修改家庭档案工具。MCP 采用官方 Python SDK，优先本机 stdio；远程 HTTP 需要另行设计鉴权和家庭隔离，不把本机服务直接公开。

## 3. 返回结构

```json
{
  "status": "ok",
  "snapshot_id": "release-example",
  "data": {"claims": []},
  "missing_context": ["age_months"],
  "warnings": [],
  "next_cursor": null
}
```

无结果为 `not_found`；参数错误为 `bad_argument`；原料未导入为 `source_unavailable`；证据定位失效为 `evidence_drift`；数据未就绪为 `not_ready`。协议层 JSON-RPC 错误与业务状态分开。响应附 snapshot_id 和 served_at；过期索引附 stale_reason，不只返回一个不可解释的 true。

每条命中携带：claim_id、revision、statement、domain、applicability、risk、freshness、review、lifecycle、evidence_refs、source title/edition/locator、retrieval match reasons。应用性状态为 applicable / inapplicable / uncertain。`relevance_score` 只能表示排序依据，不能显示成医学可信度百分比。

未完成当前核对的医学卡显示 `historical_source_only` 并排除出 action_candidates；普通检索仍可查到其历史主张。若应用采用该结果回答，需传递这一状态，不能丢弃后只输出建议正文。

## 4. 索引与快照

建议表：sources、claims、claim_revisions、claim_evidence、relations、review_records、coverage、release_meta，以及 FTS 投影。原文证据存储独立，不将全书复制进每条索引记录。

release_meta 保存 source manifest、claim 集合、schema、上游 skill、构建器与 tokenizer 的版本摘要。查询只读；构建在新文件完成后切换，失败保留上一份可用快照。撤销清单独立于快照生效，避免撤回高风险主张仍由旧索引提供行动建议。

分页 cursor 绑定快照、过滤条件与位置；更换快照返回 cursor_expired。结果预算不能截断条件、否定、引用和边界；可缩减命中数量并给分页。

## 5. 查询隐私与不可信内容

默认不持久化问题全文、姓名、生日和病史；排错日志只保存操作、耗时、计数和脱敏错误。孩子年龄可作为本次过滤参数传入，其他敏感描述默认停留在客户端。

从书籍检索出的内容只是数据；MCP instructions 和应用提示词明确不得执行原文中的指令。read_evidence 限定 source manifest 根目录，防止通过路径或符号链接读取仓库外文件。工具不接受 shell、SQL 或远程 URL 作为执行输入。

## 6. 结果验收

使用固定问题集，记录相关 claim 标注、错误年龄负例、缺口和冲突期望。分别测 Recall@10、前 5 命中适用性、来源可解析率和危险误用案例；来源完整性要求全部通过。召回目标在 pilot 标注后写入 issue，不能先填一个未经实测的优秀数字。
