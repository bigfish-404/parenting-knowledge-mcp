# Parenting Knowledge MCP

把育儿书籍整理为有证据、适用条件和边界的 **claim 卡片**，供家庭遇到具体问题时检索。范围覆盖全书全部主题。蒸馏模型指定为 **GPT-6.3 Astra (`gpt-6.3-astra`)**。

本项目使用本地 EPUB 和已登录的 Codex CLI。先看[导入与蒸馏手册](docs/runbook.md)，再看[MCP 接入手册](docs/usage.md)。[图片识别](docs/images.md)、[退回卡修订](docs/repairs.md)和[医学核对](docs/medical.md)分别维护。早期设计文档保留当时的方案，实际运行采用 CLI，无需另配 API Key。

查看本机进度请运行 `.venv/bin/python scripts/progress.py`。全书复核后运行 `.venv/bin/python scripts/coverage.py` 可核对有卡、未产卡和退回的范围。外部核对与书中观点分开存放，涉及医疗或急救时须核实当地现行指南。

**医学和急救问题先查 `search_medical_evidence`。** 以适用的现行权威医学资料为准。原书仅供追溯。证据不足时不从书中推断处理办法。

## 从这里看

| 文档 | 回答的问题 |
|---|---|
| [项目设计书](docs/architecture.md) | 项目如何分层，各层交接什么，怎么实现和验收 |
| [Claim 卡片规范](docs/claim-contract.md) | 一张卡片写什么，如何引用、修订、复核 |
| [蒸馏执行方案](docs/distillation.md) | 怎样复用现有 skill，怎样分批完成全书 |
| [检索与 MCP 契约](docs/retrieval-mcp.md) | 遇到育儿问题如何查卡片，工具返回什么 |
| [方案选择记录](docs/decisions/0001-reuse-existing-distillation.md) | 为什么选这套 skill，借鉴和调整了什么 |
| [参考与许可](docs/references.md) | GitHub 项目、固定版本、许可和官方模型说明 |
| [实施与验收](docs/implementation.md) | 各阶段完成标准和未完成事项 |
| [项目蒸馏适配 Skill](skills/parenting-distill/SKILL.md) | 后续处理书籍时的执行入口 |

## 分层总览

```mermaid
flowchart LR
  S[原始书籍 local/sources] --> E[定位与证据 local/evidence]
  E --> IR[上游 Knowledge IR local/ir]
  IR --> C[Claim 正本 knowledge/claims]
  C --> Q[引用核验 / 语义复核 / 冲突记录]
  Q --> R[版本化可服务快照]
  R --> I[可重建 SQLite / 搜索索引]
  I --> M[只读 MCP]
  P[本地家庭情境] --> A[问答应用]
  M --> A
```

书籍原文、证据摘录、家庭档案和运行日志保留在忽略的 `local/` 中；结构化改写后的 claim 正本可提交到此私有仓库。孩子的情况不写进公共知识卡片。索引不是知识正本。

## 复用依据

主流程直接复用 [idaibin/knowledge-distillation](https://github.com/idaibin/knowledge-distillation) 的固定版本；核心资源在 [vendor/knowledge-distillation](vendor/knowledge-distillation/)，包括未修改的 schema、验证器、模板和基本评测。固定版本与逐文件摘要见 [upstream-lock.json](vendor/upstream-lock.json)。

JERPBusiness 只参考 L0/L1/L2、claim 证据绑定和生成数据库的思路；不移植企业业务分类和规则。

## 当前可运行的检查

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python scripts/validate_contracts.py
PATH="$PWD/.venv/bin:$PATH" .venv/bin/python vendor/knowledge-distillation/scripts/run_basic_evals.py
.venv/bin/python -m unittest discover -s tests -v
```

这些检查验证 IR、育儿扩展、引用与上游快照；不证明医学正确性，真实书籍检索另用本地 MCP 测试验证。

## 工作记录

决策、执行和验证记录写入 [GitHub issues](https://github.com/bigfish-404/parenting-knowledge-mcp/issues)。每次实施以 issue 为范围，记录候选、选择理由、输入版本、变更、验证和未完成部分。未来实现按 `issue-<编号>-<主题>` 建分支。

## 全书实测结果

第七版 35 章共 660 个纳入处理的小节。47 批抽取出 2,862 张草稿，其中 2,707 张首轮通过，155 张逐条修订后通过。现有 [2,862 张卡](knowledge/claims/)，覆盖 657 节。两段导言和一个资源索引没有独立主张。264 处图片引用对应 263 张图，其中 20 张有不确定项。

本机项目已配置 parenting MCP。其他机器需要相同版本的 EPUB，按运行手册导入后构建索引。使用已提交的卡片和医学核对无需调用模型。原书、证据摘录、图片、识别正文、调用日志和索引只保存在本机。新机器使用图像检索前还需按[图片手册](docs/images.md)生成识别结果。

## 开源与资料使用

本项目原创代码、测试、结构定义和配套技术文档按 [MIT 许可](LICENSE) 开源。上游快照保留[原作者和许可](vendor/knowledge-distillation/LICENSE)。`knowledge/` 下的书籍衍生卡片、核对记录及索引清单不在代码 MIT 授权范围内。公开可读不代表取得原书、插图或所引网页的再发行权。请自行取得所需的合法书籍版本。项目与美国儿科学会及所引机构无隶属关系，未获其医学背书。

仓库的早期设计与 Issue 记载了私有开发阶段。公开范围包括提交历史、改写卡片、核对结果和讨论。MCP 仍为本地服务。请勿在公开 Issue、PR 或日志中提交孩子的姓名、照片、病历、联系方式、整书内容或访问凭据。

## 医学修订版

已对首轮 138 条分歧和 160 条证据不足记录逐条重查。[修订记录](knowledge/medical/revisions.json)与[原书卡片](knowledge/claims/)用同一 ID 关联。295 条给出独立表述，3 条没有足够依据。医学检索读取 `current_statement`，书中观点保留在 `statement`。参见[核对结果和限制](docs/medical.md)。
