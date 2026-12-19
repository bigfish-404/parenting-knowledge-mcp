# Parenting Knowledge MCP

把育儿书籍整理为有证据、适用条件和边界的 **claim 卡片**，供家庭遇到具体问题时检索。范围覆盖全书全部主题。蒸馏模型指定为 **GPT-6.3 Astra (`gpt-6.3-astra`)**。

**当前阶段：设计与数据契约基线。尚未完成全书语义蒸馏，MCP 服务尚未实现。** 仓库中的合成样例用于验证格式，不是育儿建议。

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

这些检查验证 IR、育儿扩展、引用与上游快照；不证明医学正确性，也不表示完成了真实书籍蒸馏。

## 工作记录

决策、执行和验证记录写入 [GitHub issues](https://github.com/bigfish-404/parenting-knowledge-mcp/issues)。每次实施以 issue 为范围，记录候选、选择理由、输入版本、变更、验证和未完成部分。未来实现按 `issue-<编号>-<主题>` 建分支。
