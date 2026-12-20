---
name: parenting-distill
description: 将用户有权处理的育儿书籍蒸馏为有出处、年龄条件和例外的 claim 卡片，复用固定版本 Knowledge Distillation IR 与验证器。用于导入、分批蒸馏、复核或更新育儿知识库；不用于直接诊断个体儿童。
---

# Parenting Distill

这是现有书籍蒸馏 Skill 的项目适配层。仓库根目录是本文件向上三级。上游固定版本和完整性记录在 `vendor/upstream-lock.json`，原文件保持不变。

## 执行入口

先读仓库根的 `vendor/knowledge-distillation/SKILL.md` 以及其要求的 extraction-rules、distillation-model、artifact-levels、course-batches、evaluation-rules。用它的源资料边界、原子主张、证据、分批与成熟度门禁；原版 schema 与 validator 必须同时通过。

项目覆盖全书全部主题；本次用户如果明确只处理一批，就只执行该批并如实报覆盖。按目录和正文建立全书 manifest，未读、图表缺失和失败小节分别记录。

产物是可检索知识卡片，默认以 level_1/card 渲染；只有源材料确实支持完整步骤时保留 framework。接 MCP 本身不构成生成 level_4 育儿 Agent Skill 的理由。当前不做图片课程卡、社交发布或营销，因而不进入上游 course-card 图文故事生产路线。

## 育儿适配

读取根目录的 `docs/claim-contract.md`、`docs/distillation.md` 和 `schemas/parenting-sidecar.schema.json`。保持上游 IR v0.1 不变，育儿扩展写独立 sidecar；原版 IR 加 sidecar 验证后才能渲染 claim。模型按 `config/models.yaml` 使用 GPT-6.3，真实执行必须记录模型与版本，失败不自动降级。

将年龄、人群、条件、例外、行动、数值和否定与各自 evidence 绑定。原文未给范围就标 unknown；推断继续用上游 inference 类型并记录推导，不伪装直接引文。没有行动依据时留空。

医学时效核查与“原书确有此说”分开；旧版药物、急救和就医阈值未经当前核对不进入个体行动建议。未知或分歧进入 open_questions，不能为生成漂亮卡片抹平。

## 交付与记录

在当前实施 issue 写选择理由、批次范围、上游与原料版本、产物、检查结果和未完成部分。逐批续跑，不将解析成功报成蒸馏成功，不将模型自查报成人工或临床验证。

原料、摘录和家庭档案存忽略的 local/；改写 claim 正本可进入私有 Git。按 docs/runbook.md 使用已登录的 Codex CLI 运行 GPT-6.3。用 scripts/progress.py 查看批次断点，完成后用 scripts/coverage.py 对账。
