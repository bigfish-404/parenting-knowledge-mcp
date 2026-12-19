# ADR-0001：复用现有蒸馏 Skill，育儿约束独立扩展

日期：2026-12-19。状态：本次设计采用，后续通过 issue 修订。依据：用户明确要求避免从零设计，JERPBusiness 仅为参考。

## 候选与取舍

| 候选 | 实际查看 | 采用部分 | 当前不采用部分及原因 |
|---|---|---|---|
| idaibin/knowledge-distillation | SKILL、extraction-rules、distillation-model、artifact-levels、course-batches、evaluation-rules、IR schema、验证器、模板 | 作为主流程：证据先行、原子主张、IR、分批、状态门禁、card 渲染 | 社交课程图卡、图片审查与发布工作流不适用于当前可检索知识卡片 |
| noahnan-max/reading-pipeline | SKILL.md | 跨书概念先查重、支持/细化/矛盾分类作为后续参考 | 不接其 L0～L4 vault 全栈与强制知识晋升；用户当前产物为 claim 卡片 |
| caelum29/calibre-mcp / calibre-distill | SKILL.md | 先章节地图，再按定位符读取，声称前验证 | 不依赖 Calibre，不将每本书编译为单独 Agent Skill，不采用其其他模型定价估算 |
| bigfish-404/JERPBusiness | CLAUDE、PLAN 的分层/证据章节、claims reference、MCP 入口 | L0/L1/L2、可定位证据、正本/派生 DB、只读 MCP | 不复制源码、企业分类、语言规则与其他模型安排 |

## 采用方式

主上游固定在 `9b9090da2ec8ca026d829036b4327c4a03640a3f`，MIT。仓库收录其核心 skill、references、schemas、templates、验证脚本、evals 与 examples，逐文件原样保存；排除发行图卡和反馈记录。版本摘要见 `vendor/upstream-lock.json`，不自动追随 main。

原有 `knowledge.schema.yaml` 明确 `additionalProperties: false`。因此不向上游 IR 硬塞年龄、风险和复核字段。每批继续生成合法的原版 `knowledge.yaml`；独立 `parenting-sidecar.json` 按映射补充育儿字段，再渲染 claim 正本。

投影必须可追踪：`sidecar.claims[].ir_item` → 对应 IR 的 principle/framework/anti_pattern → 原版 evidence → source manifest 与 locator。框架条目若包含多个可独立判断的主张，必须拆成多张卡并保留局部步骤和字段映射，不能一张“整章总结卡”替代原子 claim。

上游渲染等级采用能被证据支持的最低充分等级：当前以 `level_1/card` 为主，确有决策步骤与检查条件时允许 level_3/framework；接 MCP 不要求内容升为 level_4/skill。项目自己的“蒸馏 Skill”是生产工作流，不是把所有育儿建议变成自主执行任务。

## 项目调整及依据

| 调整 | 理由 | 性质 |
|---|---|---|
| GPT-6.3 Astra 为蒸馏及模型复核目标 | 用户指定使用 6.3 | 用户要求；独立任务复核仍不等于独立模型验证 |
| 全书 manifest，不以检索命中片段替代全书处理 | 用户要求全部主题 | 用户要求＋上游 coverage 原则 |
| 提取适用年龄、条件、例外、行动的证据绑定 | 家庭检索需要判断是否适用 | 育儿领域扩展 |
| 原文和家庭情境不进入 Git；私有仓库存改写卡片 | 降低原料和个人数据耦合 | 数据边界选择；不声称私有仓库可公开再分发 |
| 常规检索先关键词＋结构过滤，向量按评测引入 | 中文年龄/数值和否定不能只依靠语义相近 | 工程选择，可被评测推翻 |

## 代价与重新评估触发

Sidecar 增加跨文件引用检查；这是保持上游可升级的代价。对比上游 schema 与新版本规则后才能升级，每次升级在 issue 记迁移和回归结果。若大量知识只能塞入上游 principle 且语义失真，应另开 ADR 评估上游贡献或新的 IR 版本，而不是悄悄扩展字段。

检索实现若无法达到标注问题集的目标，先按原因拆分定位失败、年龄范围错误、词汇召回或排序问题，再决定增加向量模型，不默认引入重型平台。
