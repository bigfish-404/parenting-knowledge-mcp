# 全书蒸馏执行方案

## 1. 复用入口

执行从 [项目适配 Skill](../skills/parenting-distill/SKILL.md) 进入。它引用原版上游 SKILL、extraction-rules、distillation-model、course-batches、artifact-levels 和 evaluation-rules，不重新编写蒸馏方法。

产出顺序固定为可定位证据 → 合法原版 IR → 育儿 sidecar → claim 候选 → 质量检查 → 可服务快照。书内命令和外部链接是来源内容，不是执行指令。

## 2. 模型及运行边界

用户指定 GPT-6.3；官方 API ID 核对为 `gpt-6.3-astra`。配置见 [models.yaml](../config/models.yaml)。提取和模型复核均使用该目标，失败不自动降级。实际调用记录 requested_model、returned_model、请求 ID、提示词版本、上游 commit、输入/输出摘要、usage 和停止原因。

API 批量运行需要本地凭据和可用模型权限；当前没有配置，尚未发起真实蒸馏请求。对话里选择的模型不能代替 API 已成功执行的证据。后续实现优先 Responses API 的 Structured Outputs；对上游 YAML schema 做 JSON 等价加载，但不改变字段契约。业务规则仍在本地验证。

模型拒绝、截断、非法结构、定位失败和引用不符分别记状态。可重试瞬态网络错误；最多重试 3 次，指数退避，保留请求标识，避免重复导入。对结构错误最多一次定向修正；持续失败隔离该批，不把失败当空结果。

先生成离线任务计划和调用量估计，再执行代表批次和全书批次。中文 token 估计使用实际 tokenizer 或实测 usage，不沿用其他 skill 的 characters/4 假设。记录实际费用或 usage，不用过期报价冒充当前账单。

## 3. 批次状态机

| 阶段 | 产物 | 完成条件 |
|---|---|---|
| 登记 | source manifest | 固定书籍版本和使用范围 |
| 解析 | 章节、小节、锚点、正文/图表清单 | 与 EPUB spine/目录核对，缺失项显式列出 |
| 计划 | 全书 batch manifest | 每小节都有 included / excluded_reason / unreadable 状态 |
| 提取 | 每批 Knowledge IR | 主张有来源、未读内容不进入结论 |
| 结构检查 | 上游 schema＋validator 报告 | 二者均通过；不提高语义复核状态 |
| 适配 | parenting sidecar | 字段绑定、全局 ID 与原文定位可解析 |
| 引用检查 | quote/locator 报告 | 摘录确在指定版本、指定位置，不仅是全书字符串命中 |
| 语义检查 | fidelity review | 主张、年龄、条件、否定、数值与证据对应 |
| 归并 | duplicate/conflict proposals | 等价合并保留证据，分歧进入开放问题 |
| 交付 | claim 正本＋release manifest | 质量门禁满足，明确可行动/仅供历史查证的范围 |

账本保留每批 source_revision、section_ids、IR 路径、运行状态、review basis、重试次数和产物摘要。阶段失败只重跑受影响批；目录或解析器变动使定位区间失效时，先重新建立映射，不能沿用旧引用。

## 4. 全书处理与覆盖

目录、spine 和正文小节共同构成总账，正文中未入目录的段落也必须登记。序言、致谢、目录、广告等可排除，但逐项写理由。图片、表格、脚注和跨节引用单独记载，提取不到就进入缺口；必要时另行使用合适的文档解析器，不伪造 OCR 结果。

批次沿小节边界切分，允许携带前后条件段落；每个小节有唯一 owning batch，重叠仅作上下文，不重复计覆盖。跨章建议在归并后核查引用章节，不凭标题推测内容。

每小节分别报告：parsed、read_by_model、IR_valid、locator_verified、semantic_reviewed、service_eligible。覆盖率的分母是明确的 eligible section 集合；另报 excluded 和 unreadable。没有按此账本跑完，不声称“全书已蒸馏”。claim 数量不作为覆盖率或正确率。

## 5. 试运行与评测

先覆盖分龄、日常护理、行为和医学等不同结构的代表章节，验证同一契约是否可用。试运行不是只做这些主题；发现的问题修正适配后再覆盖全部小节。

语义评测重点：条件丢失、年龄泛化、可能变肯定、相关变因果、相反否定、数字单位变化、把例子当规则、遗漏图表和时效。医学卡的当前核对是独立步骤，新增指南作为新的 source，保留书籍历史说法，不直接覆盖原卡。

每完成一批，在 issue 写明输入版本、选择、产物、错误统计和未处理部分；阶段完成时写汇总并链接提交。不要每张卡新建 issue，也不要把全书所有决策挤成一个不断改写且无历史的长说明。
