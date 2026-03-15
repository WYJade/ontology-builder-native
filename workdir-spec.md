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
  docs/
  outputs/
  neo4j/
```

初始化时先创建以上骨架。

以下文件属于后续执行产物，只有在对应阶段实际发生时才创建或更新：

- `ontology-work/docs/top-ontology.md`
- `ontology-work/outputs/top-ontology.json`
- `ontology-work/outputs/business-ontology.json`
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
- current_stage:
- next_step:


## Top Ontology
- generation_status: `not_generated` / `generated`
- confirmation_status: `not_started` / `pending_confirmation` / `confirmed`
- file_path:
- confirmation_doc_path: `ontology-work/docs/top-ontology.md`

## Materials
- 本节用于记录当前任务相关的原材料信息。
- 具体记录哪些内容，不预设固定字段，由大模型根据当前任务自主决定。
- 但应保证后续能够回答清楚：当前有哪些材料、材料位于哪里、哪些材料已经被使用或确认。


## Business Ontology
- generation_status: `not_generated` / `generated`
- confirmation_status: `not_started` / `pending_confirmation` / `confirmed`
- confirmation_mode: `neo4j` / `json`

## Neo4j
- availability_status: `unknown` / `available` / `unavailable`
- connection_record_status: `not_recorded` / `recorded`

```


关键要求：

1. 用户每次确认一个关键输入项后，就立即覆盖更新这个文件，不要等到整轮对话结束。
2. 顶层本体或业务本体进入待确认、导入 Neo4j、导回工作目录、完成确认时，都要立即更新这个文件。

### 2. `ontology-work/docs/top-ontology.md`

用于记录顶层本体的人类可读说明。

建议包含：

- 顶层本体的设计目标
- 顶层类清单，设定的业务本体的属性
- 关系范畴
- Mermaid 关系图
- 当前版本说明
- 当前确认状态
- 如果通过 Neo4j 调整过，记录最近一次导回工作目录的摘要

### 3. `ontology-work/outputs/top-ontology.json`

用于保存当前顶层本体 JSON 产物。

这是顶层本体的正式结构化产物。

关键要求：

1. 初次生成草案后就要写入此文件。
2. 在适用预制模板的场景下，可参考 `templates/top-ontology/ai-dev-top-ontology-template.json` 作为顶层本体 JSON 的结构起点。
3. 该文件是正式结构化产物，不作为用户确认入口；用户确认顶层本体时应查看 `ontology-work/docs/top-ontology.md`。
4. 顶层本体正式产物不导入 Neo4j。

### 4. `ontology-work/outputs/business-ontology.json`

用于保存当前业务本体 JSON 产物。

默认要求：

1. 采用可直接导入 Neo4j 的 JSON 格式。
2. 在 `json` 模式下生成业务本体时，可参考 `templates/business-ontology/business-ontology-json-template.json` 作为 JSON 结构起点。
3. 该模板只用于提供业务本体 JSON 的结构参考，不替代顶层本体约束，也不替代校验流程。
4. 如果用户本地没有可用 Neo4j，则它仍然作为业务本体的主要确认和交付文件。
5. 生成业务本体前，必须已经明确当前业务流程 / 业务场景。
6. 如果用户在 Neo4j 中完成了业务本体调整，必须把调整后的结果重新导出并覆盖这个文件。

### 5. `ontology-work/neo4j/connection.md`

用于记录 Neo4j 相关信息。

建议包括：

- 访问地址
- 用户名
- 密码
- 当前推荐的确认查询
- 当前容器或本地环境说明
- 当前导入对象是哪个业务流程的业务本体
- 最近一次导入 / 导出时间或轮次

## 每轮对话的最低更新要求

每轮对话结束后，不要求保留完整聊天记录，但至少要更新以下内容：

1. `ontology-work/state/state.md`

其中，`state/state.md` 记录当前最新状态。

---

## 会话恢复最低要求

新 session 开始时，至少执行以下恢复动作：

1. 读取 `ontology-work/state/state.md`
2. 恢复目标、行业、流程差异、资料清单、当前阶段和下一步建议
3. 恢复原材料目录、原材料检查状态和最近一次阻断原因
4. 恢复本地 Neo4j 可用性、最近一次连接信息和当前确认方式
5. 恢复顶层本体是否待确认 / 已确认
6. 恢复当前业务流程以及业务本体是否待确认 / 已确认
8. 如果信息已经齐全且前置检查已通过，则直接继续，不重复做 onboarding
9. 如果顶层本体仍待确认，则优先恢复到顶层本体确认阶段
10. 如果业务本体仍待确认，则优先恢复到当前业务流程的确认阶段
11. 如果缺少任一关键项，则仅补问缺失项，不重新盘问全部内容

---

## 使用原则

1. 文件要少而稳定，不要为每轮对话创建太多零碎文件。
2. 记录核心内容，不追求事无巨细。
3. 所有正式产物都应回到 `ontology-work/outputs/`。
4. 所有运行状态都应回到 `ontology-work/state/state.md`。
5. 如果在 Neo4j 中完成了调整，最终状态必须回写到 `ontology-work/outputs/*.json`。
