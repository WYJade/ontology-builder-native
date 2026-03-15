# ontology-builder-native 工作目录与产物规范

## 目标

`ontology-builder-native` 运行时，必须把长期建模工作沉淀在当前工作目录中。

这里的重点不是记录所有细枝末节，而是保证下面四件事始终成立：

1. 当前做到哪一步是清楚的。
2. 当前产出了什么是清楚的。
3. 当前结果是否已经被用户确认是清楚的。
4. 每轮新增和修改的核心操作是可追溯的。

---

## 当前工作目录的基础结构

在当前工作目录中，默认维护以下工作区骨架：

```text
./ontology-work/
  state/
    state.md
    change-summary.json
  docs/
  outputs/
  cypher/
  neo4j/
```

初始化时先创建以上骨架。

以下文件属于后续执行产物，只有在对应阶段实际发生时才创建或更新：

- `ontology-work/docs/top-ontology.md`
- `ontology-work/outputs/top-ontology.json`
- `ontology-work/outputs/business-ontology.json`
- `ontology-work/cypher/cypher-log.md`
- `ontology-work/neo4j/connection.md`

---

## 核心文件说明

### 1. `ontology-work/state/state.md`

用于记录当前最关键的工作状态。

采用 Markdown 格式维护，推荐直接使用下面模板并持续覆盖更新：

```md
# State


## Confirmed Context
- goal_and_usage_scenario:


## Top Ontology
- generation_status: `not_generated` / `generated`
- confirmation_status: `not_started` / `pending_confirmation` / `confirmed`
- file_path:
- confirmation_doc_path: `ontology-work/docs/top-ontology.md`

## Materials
- materials_list:
- materials_location:
- materials_check_status: `not_checked` / `ready` / `missing`


## Business Ontology
- generation_status: `not_generated` / `generated`
- confirmation_status: `not_started` / `pending_confirmation` / `confirmed`
- confirmation_mode: `neo4j` / `json`
- file_path:

## Neo4j
- availability_status: `unknown` / `available` / `unavailable`
- connection_record_status: `not_recorded` / `recorded`

```


关键要求：

1. 用户每次确认一个关键输入项后，就立即覆盖更新这个文件，不要等到整轮对话结束。
2. 顶层本体或业务本体进入待确认、导入 Neo4j、导回工作目录、完成确认时，都要立即更新这个文件。

### 2. `ontology-work/state/change-summary.json`

用于记录“本次”操作对工作目录数据造成的核心变化，不记录长期日志。

建议记录：

- `stage`
- `target`
- `added`
- `updated`
- `removed`
- `blocked_reason`
- `next_recommended_step`
- `updated_at`

要求：

1. 每轮对正式产物、状态或图数据有增删改时，都要覆盖更新这个文件。
2. 只记录本次变化，不累积历史轮次。
3. 当前状态总览仍以 `ontology-work/state/state.md` 为准；这个文件只补充“本次改了什么”。

### 3. `ontology-work/docs/top-ontology.md`

用于记录顶层本体的人类可读说明。

建议包含：

- 顶层本体的设计目标
- 顶层类清单，设定的业务本体的属性
- 关系范畴
- Mermaid 关系图
- 当前版本说明
- 当前确认状态
- 如果通过 Neo4j 调整过，记录最近一次导回工作目录的摘要

### 4. `ontology-work/outputs/top-ontology.json`

用于保存当前顶层本体 JSON 产物。

这是顶层本体的正式结构化产物。

关键要求：

1. 初次生成草案后就要写入此文件。
2. 如果用户在 Neo4j 中完成了顶层本体调整，必须把调整后的结果重新导出并覆盖这个文件。
3. 该文件是正式结构化产物，不作为用户确认入口；用户确认顶层本体时应查看 `ontology-work/docs/top-ontology.md`。

### 5. `ontology-work/outputs/business-ontology.json`

用于保存当前业务本体 JSON 产物。

默认要求：

1. 采用可直接导入 Neo4j 的 JSON 格式。
2. 如果用户本地没有可用 Neo4j，则它仍然作为业务本体的主要确认和交付文件。
3. 生成业务本体前，必须已经明确当前业务流程 / 业务场景。
4. 如果用户在 Neo4j 中完成了业务本体调整，必须把调整后的结果重新导出并覆盖这个文件。

### 6. `ontology-work/cypher/cypher-log.md`

用于留存每次新增或修改使用的 Cypher。

每条记录至少包含：

- 时间或轮次
- 对应阶段（顶层本体 / 业务本体）
- 对应业务流程 / 业务场景（如适用）
- 用途说明
- Cypher 语句本身

重点是保证“哪次操作用了什么语句”可以回看。

除了业务本体扫描产生的 Cypher 之外，还应记录：

- 顶层本体导入 Neo4j 的 Cypher
- 顶层本体调整 Cypher
- 业务本体导入 Neo4j 的 Cypher
- 业务本体调整和导出相关的操作摘要

### 7. `ontology-work/neo4j/connection.md`

用于记录 Neo4j 相关信息。

建议包括：

- 访问地址
- 用户名
- 密码
- 当前推荐的确认查询
- 当前容器或本地环境说明
- 当前导入对象是顶层本体还是哪个业务流程的业务本体
- 最近一次导入 / 导出时间或轮次

---

## 场景产物规范

### Onboarding 场景

Onboarding 初始化时至少更新：

1. `ontology-work/state/state.md`
2. `ontology-work/state/change-summary.json`

核心记录内容：

- 当前目标
- 当前行业 / 领域
- 实际业务流程摘要
- 与标准行业流程的差异摘要
- 已有材料清单及其来源 / 位置
- 如果暂无材料，是否已经要求用户补充原材料目录
- 本地 Neo4j 是否可用
- 顶层本体 / 业务本体双层说明已完成
- 顶层本体和业务本体都需要确认闭环的说明是否已完成
- 当前建议从哪个方向进入下一步

要求：

1. 目标一旦确认，立即写入文件。
2. 行业一旦确认，立即写入文件。
3. 流程差异一旦确认，立即写入文件。
4. 材料清单一旦补充，立即写入文件。
5. Neo4j 可用性一旦确认，立即写入文件。
6. 如果还没有任何材料，则要把“待用户提供原材料目录”的状态立即写入文件。

### 顶层本体场景

构建顶层本体时，至少更新：

1. `ontology-work/docs/top-ontology.md`
2. `ontology-work/outputs/top-ontology.json`
3. `ontology-work/state/state.md`

如果使用 AI 辅助开发内置模板，默认从以下文件加载：

- `templates/top-ontology/ai-dev-top-ontology-template.json`

顶层本体生成后的确认闭环要求：

1. 草案生成后立即写入 `ontology-work/outputs/top-ontology.json`。
2. 立即把顶层本体状态更新为“待确认”。
3. 立即生成 `ontology-work/docs/top-ontology.md`，并将其作为用户确认顶层本体的统一入口。
4. 如果本地有可用 Neo4j，则导入 Neo4j 并额外更新：
   - `ontology-work/neo4j/connection.md`
   - `ontology-work/cypher/cypher-log.md`
5. 如果用户在 Neo4j 中完成调整，必须把调整后的结果导回 `ontology-work/outputs/top-ontology.json`，并同步更新：
   - `ontology-work/docs/top-ontology.md`
   - `ontology-work/state/state.md`
6. 无论是否有 Neo4j，都必须明确告诉用户通过 `ontology-work/docs/top-ontology.md` 进行确认。
7. 顶层本体确认前，不允许进入业务本体。

### 业务本体场景

构建业务本体时，至少更新：

1. `ontology-work/outputs/business-ontology.json`
2. `ontology-work/cypher/cypher-log.md`
3. `ontology-work/state/state.md`
4. `ontology-work/state/change-summary.json`

如果本轮已经导入 Neo4j，还要更新：

5. `ontology-work/neo4j/connection.md`

业务本体 JSON 默认参考以下模板起步：

- `templates/business-ontology/neo4j-business-ontology-template.json`

如果用户在业务本体阶段继续补充材料、修正流程差异或切换当前业务流程，也要同步更新：

- `ontology-work/state/state.md`
- `ontology-work/state/change-summary.json`

进入业务本体前必须先做前置检查：

1. 顶层本体必须已经确认。
2. 必须先明确当前业务流程 / 业务场景。
3. 如果已有数据库、代码、文档、APIFOX、样例数据等任一原材料，可继续。
4. 如果没有任何原材料，则必须先要求用户提供原材料目录。
5. 在用户提供原材料目录前，不允许继续生成 `ontology-work/outputs/business-ontology.json`。
6. 如果没有业务流程名称，也不允许继续生成 `ontology-work/outputs/business-ontology.json`。
7. 这类阻断状态都要写入 `ontology-work/state/state.md` 与 `ontology-work/state/change-summary.json`。

业务本体生成后的确认闭环要求：

1. 草案生成后立即写入 `ontology-work/outputs/business-ontology.json`。
2. 立即把当前业务流程的业务本体状态更新为“待确认”。
3. 如果本地有可用 Neo4j，则导入 Neo4j 并更新：
   - `ontology-work/neo4j/connection.md`
   - `ontology-work/cypher/cypher-log.md`
4. 如果用户在 Neo4j 中完成调整，必须把调整后的结果导回 `ontology-work/outputs/business-ontology.json`，并同步更新状态文件和变更摘要文件。
5. 如果没有 Neo4j，则必须明确告诉用户 `ontology-work/outputs/business-ontology.json` 的路径并等待确认。
6. 当前业务流程确认前，不允许直接切换到下一个业务流程。

---

## 每轮对话的最低更新要求

每轮对话结束后，不要求保留完整聊天记录，但至少要更新以下内容：

1. `ontology-work/state/state.md`
2. `ontology-work/state/change-summary.json`（如果本轮有增删改或阻断变化）

其中：

- `state/state.md` 记录当前最新状态
- `change-summary.json` 记录本次新增、修改、删除、阻断和下一步建议

---

## 会话恢复最低要求

新 session 开始时，至少执行以下恢复动作：

1. 读取 `ontology-work/state/state.md`
2. 如有需要，读取 `ontology-work/state/change-summary.json` 查看最近一次变更
3. 恢复目标、行业、流程差异、资料清单、当前阶段和下一步建议
4. 恢复原材料目录、原材料检查状态和最近一次阻断原因
5. 恢复本地 Neo4j 可用性、最近一次连接信息和当前确认方式
6. 恢复顶层本体是否待确认 / 已确认
7. 恢复当前业务流程以及业务本体是否待确认 / 已确认
8. 如果信息已经齐全且前置检查已通过，则直接继续，不重复做 onboarding
9. 如果顶层本体仍待确认，则优先恢复到顶层本体确认阶段
10. 如果业务本体仍待确认，则优先恢复到当前业务流程的确认阶段
11. 如果缺少任一关键项，则仅补问缺失项，不重新盘问全部内容

---

## 使用原则

1. 文件要少而稳定，不要为每轮对话创建太多零碎文件。
2. 记录核心内容，不追求事无巨细。
3. 所有正式产物都应回到 `ontology-work/outputs/`。
4. 所有 Cypher 都应回到 `ontology-work/cypher/cypher-log.md`。
5. 所有运行状态都应回到 `ontology-work/state/state.md`。
6. 如果在 Neo4j 中完成了调整，最终状态必须回写到 `ontology-work/outputs/*.json`。
