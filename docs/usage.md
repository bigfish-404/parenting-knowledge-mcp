# 本地育儿 MCP 使用手册

在仓库根目录执行以下命令。已有项目虚拟环境时略过第一行。构建需要导入器生成的 `local/manifest.json` 和 `local/sections.json`。有卡片时，还会校验原文版本、证据位置与复核标识。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/build_db.py
PYTHONPATH=. .venv/bin/python tests/test_mcp.py
```

只有书籍原文时，最后一行加 `--source-only` 即可单独检查原文通路。测试通过官方客户端启动服务并完成初始化、工具发现和调用，测试结束后会自动关闭服务。全量模式还会抽查最多十张有效卡片的原问题检索和证据回查。结果反映卡片自带问题的可查性，不能用于推断陌生问法的平均准确率。

## 连接客户端

支持本地 stdio 的客户端可以使用下列配置。将两处 `/项目绝对路径` 替换为本机仓库路径。客户端负责按需启动和停止进程。

```json
{
  "mcpServers": {
    "parenting": {
      "command": "/项目绝对路径/.venv/bin/python",
      "args": ["/项目绝对路径/scripts/server.py"]
    }
  }
}
```

服务器不会开放网络端口或调用模型。只有本地使用者持有书籍和索引。接入客户端后，被查询到的内容会返回给客户端。

## 医学和急救问题

优先调用 `search_medical_evidence(query="发烧抽搐", age_months=18)`。该工具返回核对日期、外部资料、比较说明和证据局限，省略原书主张和操作步骤。书中月龄过滤仅帮助定位，仍须确认指南适用人群。核实原链接、发布日期和当地要求后才能引用。冲突时勿按书执行，证据不足时明确告知尚未核实，禁止退回原书推断。处理紧急情况应优先联系当地急救服务。

## 日常育儿查询示例

可以向连接好的客户端说“孩子睡前总闹，请查育儿知识库，先说明适用月龄和例外，再给出处”。家长可以直接提供月龄。客户应用按以下顺序读取结果。

1. `search_claims(query="睡前总闹", age_months=8)` 检索已复核并标为 active 的卡片。月龄只过滤明确不符的范围，未知或需要其他条件时标为 uncertain。需要翻页时使用原参数和 next_cursor。
2. 用 `get_claim(claim_id=...)` 读卡，按 `read_evidence(evidence_id=...)` 核对书内定位短引。若要读完整小节，将卡片的 section_id 传给 read_evidence。长节用 next_offset 继续读取。
3. `get_conflicts(claim_id=...)` 只报告显式登记的关系。空列表表示没有记录，不能据此认定各来源一致。
4. 没有相关卡片时，`search_evidence(query="睡前总闹")` 可查原书，再用返回的 evidence_id 和 offset 阅读上下文。书中观点的适用范围和医学时效须保留。
5. `list_topics()` 返回各主题的有效卡片数。用 `get_coverage(source_id="aap7")` 查看已导入、有草稿及有有效卡片的节数，未取得记录的指标为 null。

## 核对图表与医学资料

用 `search_images(query="安全座椅")` 搜索图中文字、识别描述和小节标题。可传 `section_id` 只看这一节，或把卡片的 `image_ids` 中的一个值传给 `image_id` 精确查图。省略筛选条件可分页浏览图片。每张图附原书文件名、所有引用小节、模型名、识别文字和比对状态。图片与主张在同一小节出现，仅表明位置相近。遇到 `uncertain=true`、`flagged` 或 `pending`，请结合 `notes` 和原图核对。

用 `get_medical_review(claim_id=...)` 查看原书主张、核查说明及资料标题、网址和日期。原卡的 `medical_review` 字段和 `get_conflicts` 也返回这份记录。用 `search_claims(query="发热", medical_status="conflict")` 查存在分歧的卡片。医学核查只描述可查资料与原书主张的关系，所有经核查的卡片仍按历史资料展示，不给个体行动指令。

| medical_review.status | 含义 |
|---|---|
| consistent | 核查资料支持该主张 |
| partial | 部分前提或细节未获支持 |
| conflict | 核查资料和原书有明确分歧 |
| unresolved | 已尝试核查，证据不足 |

整个 `medical_review` 为 null 时表示未收录核查记录。`get_coverage()` 的 `medical_reviews` 按有效卡片统计各核查状态，`image_reviews` 按唯一图片文件统计各比对状态，`image_files` 是原书所引用的唯一图片文件数。

构建优先读取 `knowledge/medical/reviews.json`，该文件不存在时才使用 `local/medical.json`。两者都缺失时核查记录为空。可选图片索引 `local/images/index.json` 须配套 `local/images/files/` 中按摘要保存的原图。存在这些输入时，构建会核对来源版本、图像摘要、小节引用以及主张文本摘要。索引或实际使用的核查文件更新后重新运行构建命令。实书测试会在有附加数据时核对图片与小节关联，并按核查状态各抽一张卡检查返回内容。

## 快照和限制

- SQLite FTS5 按中文相邻双字与少量口语别名召回，BM25 提高问题和主张字段的权重。年龄、条件和风险另行过滤。匹配词和排名只用来说明检索相关性。
- 当前只服务一份来源的当前修订。复核标识和原文位置有结构校验，模型书证核对不等于最新指南核对。医疗、急救或标识需当前核对的卡片保留书中观点并标注 historical_source_only，其 actions 为空，不能直接作为个人建议。
- 重新导入或修改卡片后重跑构建命令。新库在同一目录构建完毕后原子替换，失败保留旧库。原文缺失或内容变化时，服务会返回 source_unavailable 或 evidence_drift。卡片草稿变化需要主动重建。
- 紧急撤下卡片时可在 `local/revoked.json` 写入 claim ID 的 JSON 字符串数组。下一次查询就会过滤这些卡片。按小节查询原书仍能查到历史资料。
- 本地索引位于 `generated/parenting.sqlite`，包含原文与卡片。请勿把该文件或 local 目录随代码一起发布。

## 现行表述与原书追溯

医学检索先看 `search_medical_evidence` 的 `current_statement`，再核实 `sources` 中的机构、地区、日期、来源类型和定位。对已修订的卡，医学检索不再用原书月龄排除结果，适用性标为不确定，须按新证据核对。医学检索省略这些卡的旧主张和包含旧数字的比较文字。没有独立修正时字段为空，不应自行补全。

如需追溯，调用 `get_medical_review(claim_id=...)`。顶层 `statement` 是原书观点，`medical_review.current_statement` 是本次独立表述，`previous_status` 和 `status` 分别记录初次和最新判断，`difference` 说明差异。已有独立表述时，服务将 `reason` 同步为现行表述，兼容只读此字段的旧客户端。未核实项的 `reason` 说明证据缺口。两者对照时不能将历史内容当作现行医疗依据。其他卡仍沿用初次核对格式。筛选和覆盖统计均按最新判断。
