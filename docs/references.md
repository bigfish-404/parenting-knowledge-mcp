# 参考、复用与许可

检索与核对日期：2026-12-19。GitHub 仓库可能更新，实施依据固定版本。

## 主上游

- [idaibin/knowledge-distillation](https://github.com/idaibin/knowledge-distillation)：MIT，Copyright (c) 2026 Daibin。
- 固定 commit：[9b9090da2ec8ca026d829036b4327c4a03640a3f](https://github.com/idaibin/knowledge-distillation/tree/9b9090da2ec8ca026d829036b4327c4a03640a3f)。
- 保留 [原版许可](../vendor/knowledge-distillation/LICENSE)、SKILL、references、schemas、templates、验证器、基本评测和示例。纳入文件逐字节未修改；不含发行图卡、反馈和 Git 元数据，详见 [lock](../vendor/upstream-lock.json)。
- 上游 card 模板用于确定“问题、主张、例子、边界、行动和来源”的基本组织，项目进一步扩展可检索 claim 元数据。适配内容存项目自己的文件，不编辑 vendor。

## 补充参考

- [noahnan-max/reading-pipeline](https://github.com/noahnan-max/reading-pipeline)：读取 SKILL.md 并核对 GitHub 许可为 MIT；用于方案比较与跨书归并参考，未复制源码。其五层编号不是本项目展示层编号。
- [caelum29/calibre-mcp](https://github.com/caelum29/calibre-mcp/tree/main/skills/calibre-distill)：读取 calibre-distill/SKILL.md，GitHub 许可为 MIT；借鉴目录定位、按需读取和验证意识。未安装、未复制其实现；不依赖 Calibre。
- [JERPBusiness](https://github.com/bigfish-404/JERPBusiness)：用户账号私有仓库，核对 commit `a49689e95cd1902efbba8aad7b8964afe07ac63d`；读取 CLAUDE.md、PLAN.md 分层和证据章节、claims.md、MCP 入口。仅参考组织思路，未复制其源码和内容。

比较结论与范围调整见 [ADR-0001](decisions/0001-reuse-existing-distillation.md)，过程写入 [issue #1](https://github.com/bigfish-404/parenting-knowledge-mcp/issues/1)。

## 实现接口依据

- [GPT-6.3 Astra 模型](https://developers.openai.com/api/docs/models/gpt-6.3-astra)：核对 API ID `gpt-6.3-astra` 及 Responses / Structured Outputs 支持。
- [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs)：结构化输出仍需处理拒绝、截断及业务验证。
- [官方 MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)：后续协议实现依赖；本次不手写 JSON-RPC 协议。本机曾安装 `mcp==1.30.0` 做准备，但没有据此宣称服务器已实现；SDK 大版本在 P4 再明确固定并验证。

## 资料边界

第一本 EPUB 由用户提供，只进行本地资料处理；原书文件、全文和证据摘录不提交 Git。改写卡片及定位符进入私有仓库不表示获得公开传播原书的权利。公开发布是独立动作，需要重新审视来源使用范围；本次没有公开发布、上传书籍或设置公开 MCP。
