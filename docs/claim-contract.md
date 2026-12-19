# Claim 卡片契约

状态：v0.1。基于上游 Knowledge IR v0.1，以独立 [sidecar schema](../schemas/parenting-sidecar.schema.json) 扩展。完整合成样例见 [examples/synthetic](../examples/synthetic/)。

## 1. 一张卡的边界

一张卡表达一个可以单独检索、核对、限定或否定的主张。保留原文中的“可能”“通常”“仅当”“不建议”等强度，不把相关性改成因果，不把群体统计改成对某个孩子的确定判断。

一句里有两个可独立失效的建议时拆卡。必要的条件和例外与主张一起返回；不能为了原子性把限制拆走，留下误导性的绝对句。数字、单位、年龄上下界和持续时间作为重点核验字段。

知识卡片不同于抽认背诵卡或社交图片卡。默认没有配图、故事包装和记忆测验。场景页只引用和组合已有 claim。

## 2. 正本、IR、sidecar

每批 IR 保存上游的 source、principle/framework/anti_pattern、evidence、boundary、open_questions 和 artifact。IR 是本批语义提炼记录；带版本的 claim Markdown 是供持续修订的知识正本。sidecar 是二者投影和育儿元数据，不成为另一份并行正本。

候选阶段修改 IR 与 sidecar；首版入库后修改 claim 正本，保留最初 IR 映射并生成新的修订记录。重新蒸馏不得覆盖人工或已复核修改，而是提交候选差异。回写上游 IR 时明确派生版本，不伪称原始模型输出。

每份正本有一个 `claim` fenced JSON 块，保存经合并后的结构对象。标题与可读摘要从块生成；不在摘要添加新结论。暂不实现 Markdown 解析器，先验证 sidecar 与投影规则。

## 3. 字段

| 字段 | 含义与约束 |
|---|---|
| claim_id / revision | 全局身份与修订；移动目录不变；每次实质修改 revision 增加 |
| ir_item | IR metadata.id、条目种类和局部 ID，不能悬空 |
| statement / kind | 单条主张及 recommendation / observation / definition / causal 等种类 |
| domain / questions / tags | 一个主域，多问题入口和标签；不通过目录复制同一卡片 |
| applicability.age | 月龄区间；未知时 min/max 都为 null。原文说适用范围开放时可保留一端 null，但必须有 evidence_refs |
| applicability.conditions / exclusions | 成立条件和不适用人群；每项带证据映射 |
| actions / boundaries | 家长行动和限制；无依据时留空，不补成常识 |
| evidence_bindings | 对应 IR evidence 的精确索引、关系及其支持的字段路径；至少一条 supports 覆盖 /statement |
| risk | routine / medical / urgent；属于路由分类，不是病情判断 |
| freshness | needs_current_check / checked / not_time_sensitive；后两种均需说明，checked 必须指向已登记的新来源与检查记录 |
| review | unreviewed / model_checked / independently_reviewed；复核记录绑定当前卡片和证据版本 |
| lifecycle | candidate / active / superseded / withdrawn；active 不自动等于可服务 |
| open_questions | 未确定年龄、图表缺失、来源分歧和其他缺口 |

任何从原文得来的年龄、条件、行动、阈值、例外都需要字段级 evidence_refs。模型自行推导的内容必须用上游 `evidence.type: inference` 并说明推导。推断卡不能在用户界面显示成书的直接结论。

## 4. 证据强度与复核状态分开

上游 evidence.type 记录来源性质，verification_status 记录核对状态。字符串核对通过只能记录在运行日志的 `locator_check`；它不自动把语义关系设为 source_supported。语义核对通过才能使用 source_supported；这仍不等于 independently_verified，也不代表最新医学指南已确认。

每次模型复核记录 model ID、任务 ID、输入/输出摘要和具体结论。同一任务先写后检查只是 model_self_check；新的隔离任务可记 independent_review_task，但不等于换模型或临床专家。只有真实发生的专业复核才标 clinical_review，且绑定资格说明与审查范围。

## 5. 归并和矛盾

相同主题不等于重复主张。先比较命题、年龄、条件、证据类型、地区、版次和时间。只有等价命题才归并，保留全部出处；明确标记支持、细化、限定、矛盾和取代。

同一本书不同章节不构成独立证据数量。多本书引用同一指南也不能算多个独立研究。未解决冲突保留双方并列展示；新版不能仅因出版更晚就被自动判为更正确。

## 6. 可服务门槛

常规卡片进入默认检索：结构和引用通过、字段级绑定完整、语义核对有记录、生命周期 active、无阻断冲突或撤销；未独立复核需明确标识。

medical/urgent 卡片：可作为“来源历史观点”检索，但只有完成当前权威来源核对并符合适用范围时才进入行动建议集合。此规则是本项目的服务门禁设计，不是自动诊断功能。药物剂量、急救操作和就医阈值不能从书中未经时效核对的片段直接转为个体指令。

无合格卡片时返回证据缺口；不能用模型自由补全伪装成知识库结果。合成样例一律标 `synthetic: true`，不进入真实知识库快照。
