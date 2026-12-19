# 项目分层设计书

状态：设计基线 v0.1。日期：2026-12-19（Asia/Tokyo）。决策记录：[issue #1](https://github.com/bigfish-404/parenting-knowledge-mcp/issues/1)。

## 1. 产品目标

家庭遇到一个育儿问题时，能够找到相关的、可回到原文核对的知识主张，并看到适用年龄、条件、例外、可采取的行动和证据缺口。第一本来源是用户本地的《美国儿科学会育儿百科（第七版）》EPUB。处理范围为全书全部主题，不按尚未提供的孩子年龄裁掉内容。

核心对象是 claim。章节用来定位和记录覆盖率；主题用来组织检索；场景用来组合已有 claim。一本书的说法首先表示“该版本来源提出了这个主张”，其真实性、时效性和对具体孩子的适用性分别判断。

优先用户路径：描述问题 → 补充必要情境 → 检索主张 → 查看条件与分歧 → 回看依据 → 形成有边界的回答。个人观察与回答记录不自动升级为知识主张。

## 2. 设计来源

采用现有 `knowledge-distillation` 的 source → Knowledge IR → artifact 流程，保持上游 IR v0.1 不变。育儿专属字段存放在独立 sidecar。该 skill 的 level_1～level_4 表示产物能力等级；下文 L0/L1/L2 表示阅读展示深度；两套编号不得互相替代。

JERPBusiness 提供展示分层、claim 定位和派生索引的参考。它以代码解释企业系统行为的证据规则，不直接用于判定医学主张的现实正确性。详见 [ADR-0001](decisions/0001-reuse-existing-distillation.md)。

## 3. 系统边界

采用单仓库、模块化单体和离线构建。先用本地文件＋SQLite；确认真实查询效果后才增加向量检索。初期不需要微服务、消息总线和图数据库。下表模块是实施边界，不表示已经实现。

| 层 | 唯一职责 | 输入 | 输出 | 禁止承担 |
|---|---|---|---|---|
| Source | 登记版本、格式和使用范围 | EPUB、以后可接 PDF | source manifest、版本摘要 | 写育儿结论 |
| Evidence | 解析、分节、定位、摘录核对 | 固定版本原文 | 可定位证据、完整目录、解析异常 | 判断书中结论正确 |
| Distillation | 按上游规则提炼语义 | 分批原文和定位符 | 原版 Knowledge IR | 写 MCP 返回、家庭诊断 |
| Knowledge | 保存 claim 正本及育儿适配 | 验证后 IR、sidecar | claim 卡片、映射、修订记录 | 保存孩子个人档案 |
| Quality | 分开核验引用、语义和时效 | IR、claim、证据、复核记录 | 问题列表、冲突、发布资格 | 用字符串命中冒充语义核验 |
| Retrieval | 构建投影、排序、过滤 | 固定可服务快照 | SQLite、可选向量索引 | 改写 claim 正本 |
| MCP | 提供稳定只读协议 | 查询参数 | 有出处和状态的结果 | 蒸馏、改卡片、持久化个人情况 |
| Application | 结合情境组织答复 | MCP 结果、临时问题情境 | 适用说明、缺口、行动参考 | 无来源补写成书中观点 |

依赖向内：MCP → 应用查询服务 → domain/repository 接口。解析器、模型 API、SQLite 属于适配器。domain 不依赖 MCP SDK、模型 SDK 或具体数据库。蒸馏构建进程与查询进程分开运行。

## 4. 仓库与数据布局

```text
README.md
docs/                           设计、契约、ADR、实施与验收
skills/parenting-distill/        上游流程的项目适配入口
vendor/knowledge-distillation/   固定版本、未修改的上游核心资源
vendor/upstream-lock.json        版本、许可和逐文件摘要
schemas/                        育儿 sidecar schema，独立于上游 IR
config/                         不含秘密的模型、主题、运行配置
examples/synthetic/             明示合成的 IR 与 sidecar
scripts/                        现有契约检查；后续构建命令
tests/                          契约边界测试
knowledge/claims/<domain>/       后续：一条 claim 一份 Markdown 正本
knowledge/relations/             后续：支持、限定、矛盾、取代关系
knowledge/scenarios/             后续：问题场景与 claim ID 组合
src/parenting_kb/                后续：domain/application/adapters
local/                          本地私有数据，不提交
  sources/                      EPUB 与 source manifest
  evidence/                     解析正文、定位、最小摘录
  ir/                           原版 Knowledge IR 与育儿 sidecar
  runs/                         批次账本、请求元数据和复核记录
  family/                       选择保存时的家庭档案和观察
generated/                      可重建索引、视图、发布快照，不提交
```

标注“后续”的目录在实际有产物时建立，避免用空目录冒充模块完成。现有 EPUB 暂时保留原位置并被 `.gitignore` 排除；正式导入时登记来源。

Git 保存设计、原版上游资源、schema、脚本和后续改写后的 claim。引用的原文摘录仅存本地 evidence。claim 可通过逻辑 source ID、版本与 locator 找回本地证据；更换机器需单独导入有权使用的原料，不能只克隆仓库就假定证据可用。

## 5. 知识与证据身份

Source ID 表示具体书籍版本；同书新版使用不同 ID。登记标题、作者、出版社/ISBN（有则读取）、语言、版次、文件摘要、导入时间和访问边界。不能从文件修改时间推断出版日期。

Evidence ID 指向固定 source revision、EPUB 内文件、锚点和节内区间。规范化规则及解析器版本必须固定；核验从这些位置读出真实文本。摘要用于完整性核对，不用于判断含义相同。含图片/表格但未抽出的章节标记缺口；不能按成功解析的正文比例声称全书无遗漏。

上游的 PR-01 等 ID 只在单份 IR 内唯一。知识库全局 ID 为不随移动目录变化的 claim ID；sidecar 保存 `IR ID + item kind + local item ID` 的映射。重新蒸馏产生新候选，显式沿用/替代已有 ID，不用自然语言文本哈希当永久身份。

## 6. 展示与个人情境隔离

- L0：全库主题、年龄段、来源和覆盖状态导航，无新增事实。
- L1：问题/场景页，摘要的每个判断都指向 L2 claim ID。
- L2：单条 claim，含来源映射、适用条件、行动和边界。

孩子月龄、早产情况、喂养方式、过敏和家庭偏好只存在应用情境；不反写公共 claim。当前孩子年龄未知，不预设。保存家庭情境必须由用户提出；查询默认临时使用。支持 later overlay 但不修改知识正本：例如“对本次问题不适用”的判断属于 answer record。

## 7. 状态与变更

分别记录解析覆盖、语义蒸馏、引用核验、语义复核、时效检查、可服务快照。不得用一个 `done` 掩盖这些维度。上游 `status.maturity` 保持其原始定义；结构检查只能使 draft 合格，不能自动推进到 reviewed。

claim 变更增加 revision；旧修订保留在 Git。来源新版、证据变动、范围或数值调整都触发受影响卡片和回答评测重跑。语义复核绑定具体卡片与证据摘要；模型自查记录为 model_self_check，不能称为人工或独立复核。

发布构建在临时目录完成，所有门禁通过后原子切换快照指针。MCP 固定读取一个只读 snapshot，响应携带 snapshot_id。旧索引可继续提供带 stale 状态的普通检索；被撤回或失效的高风险卡片立即通过单独撤销清单过滤，不能因旧快照继续作为行动依据。

## 8. 交付顺序

1. 固定 skill 与契约基线，保留决策 issue。
2. 全书解析和批次账本；核对目录、正文和图表覆盖。
3. 选择代表性章节做 GPT-6.3 小批试运行，修正适配与评测；全书范围不因此缩小。
4. 按全部章节续跑蒸馏，引用核对、语义复核与归并分开记账。
5. 构建只读检索与 MCP，用真实家庭问题评测。
6. 根据实测召回缺口决定向量检索和跨书扩展。

各阶段产物及可执行验收见 [实施与验收](implementation.md)。
