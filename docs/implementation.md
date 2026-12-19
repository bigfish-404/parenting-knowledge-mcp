# 实施计划与验收

## 当前事实

本次交付为设计、固定上游 skill、育儿扩展契约、合成样例和验证工具。尚未进行真实 GPT-6.3 全书蒸馏；尚未实现可调用 MCP；没有保存孩子档案。第一本 EPUB 已存在本地并被 Git 忽略。

## 分阶段交付

| 阶段 | 必须交付 | 验收与退出条件 |
|---|---|---|
| P0 设计基线 | 设计书、ADR、固定 skill、契约和验证 | 上游原文件摘要一致，IR/sidecar 正反例通过，issue 记录完整 |
| P1 全书原料与定位 | EPUB parser、manifest、批次计划、CLI | spine/目录与正文覆盖一致；嵌套节、缺失锚点、图表、重复导入和原料变更有测试 |
| P2 GPT-6.3 pilot | API adapter、原版 IR、sidecar、复核记录 | 实际 returned_model/usage 有记录；截断/拒绝/失败不入库；逐字段证据核查；人工或模型复核性质如实记录 |
| P3 全书 Claim | 全部批次 IR、claim 正本、归并/冲突清单 | eligible 小节全部有提取结果或明确失败原因；只有全部完成才报全书完成；复核覆盖另报 |
| P4 检索与 MCP | SQLite builder、只读查询、stdio server | 官方 SDK 客户端 initialize、list_tools 和真实 call_tool 通过；错误参数、空库、缺证据、过期 cursor、中文检索通过 |
| P5 家庭问题回放 | 脱敏问题集、条件匹配、回答引用与缺口 | 错年龄、旧医学建议、冲突和无法回答案例均按契约处理 |

每一阶段新开实施 issue，写清依赖、方案选择、验收和下一步。P2 需要用户在本机配置可调用 `gpt-6.3-astra` 的凭据；不把密钥贴入 issue 或聊天。首批调用量、全书估计和实际费用写脱敏运行报告。

## 本次检查命令

```bash
.venv/bin/python scripts/validate_contracts.py
PATH="$PWD/.venv/bin:$PATH" .venv/bin/python vendor/knowledge-distillation/scripts/run_basic_evals.py
.venv/bin/python -m unittest discover -s tests -v
```

检查失败时不提交“验证完成”的声明。可引用 issue 中的实测结果，但不能把离线契约检查称为实际模型或 MCP 验证。

## 后续模块建议

```text
src/parenting_kb/
  domain/          claim、evidence、scope、review、release 状态规则
  application/     ingest、distill、review、publish、query 用例
  ports/           模型、来源、知识库、查询接口
  adapters/
    epub/          EPUB 解析与稳定定位
    models/        GPT-6.3 Responses API
    files/         IR、sidecar、Markdown 正本
    sqlite/        投影构建与只读查询
    mcp/           工具参数、响应与 stdio 入口
  cli.py           构建与维护命令
```

同一领域逻辑不在 CLI、MCP 和索引器各写一遍。模型适配器只返回候选数据，不直接写正式卡片或推进 reviewed 状态。
