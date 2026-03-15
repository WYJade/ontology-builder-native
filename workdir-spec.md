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
```

初始化时先创建以上骨架。

以下文件属于后续执行产物，只有在对应阶段实际发生时才创建或更新：

- `ontology-work/docs/top-ontology-review.html`
- `ontology-work/outputs/top-ontology.json`
- `ontology-work/outputs/business-ontology.json`

---

## 核心文件说明

### 1. `ontology-work/state/state.md`

用于记录当前最关键的工作状态。
**每轮对话结束后，一定要更新`Confirmed Context`中的 `current_stage`和`next_step`**，内容都是自然语言。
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
- confirmation_doc_path: `ontology-work/docs/top-ontology-review.html`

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
- browser_url:
- bolt_uri:
- username:
- password:
- database:
- playwright_status: `unknown` / `available` / `declined` / `unavailable`
- preview_mode: `cypher_only` / `playwright`
- recommended_query:
- last_preview_time:
- environment_note:

```

### 2. `ontology-work/docs/top-ontology-review.html`

用于保存顶层本体的人类可读 HTML 确认页。

建议包含：

- 顶层本体的设计目标
- 顶层类清单，设定的业务本体的属性
- 关系范畴
- 渲染后的 Mermaid 关系图
- 当前版本说明
- 当前确认状态
- 当前内嵌的顶层本体 JSON 摘要或原文

### 3. `ontology-work/outputs/top-ontology.json`

用于保存当前顶层本体 JSON 产物。

这是顶层本体的正式结构化产物。

关键要求：

1. 初次生成草案后就要写入此文件。
2. 在适用预制模板的场景下，可参考 `templates/top-ontology/ai-dev-top-ontology-template.json` 作为顶层本体 JSON 的结构起点。
3. 该文件是正式结构化产物；用户确认顶层本体时应查看 `ontology-work/docs/top-ontology-review.html`。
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
