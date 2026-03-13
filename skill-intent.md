# ontology-builder-native Skill Intent

## 1. 这个 skill 要完成什么

`ontology-builder-native` 面向运行在用户本地 `codex` / `claudecode` 中的长期本体建模工作。它不是一次性回答器，而是工作区级 Agent。

核心目标：

1. 明确区分顶层本体和业务本体。
2. 在 onboarding 阶段按类别逐步收集信息，而不是一轮抛出多个问题。
3. 开始正式建模前，判断当前工作目录是新工作区还是已有工作区。
4. 对新工作区，默认执行“一目录一 Neo4j 实例”。
5. 默认采用 Neo4j 作为正式存储、确认和调整载体。
6. 只有用户明确要求时，才导出或保存 JSON。
7. 顶层本体必须先确认，再进入业务本体。
8. 业务本体必须先通过原材料检查并指定业务流程。
9. 每轮都把状态、工作笔记、Neo4j 信息和 Cypher 落盘。
10. 导出 OntologyStudio 导入 JSON 包时，走独立模块，并在导出前先确认 Review 完成。

---

## 2. 什么时候触发

当用户意图涉及以下情况时触发：

1. 在当前本地工作目录中持续构建顶层本体或业务本体。
2. 希望围绕某个业务流程持续扫描资料并维护业务本体。
3. 希望把本体导入 Neo4j 查看、确认、调整。
4. 希望为当前工作目录创建或绑定独立 Neo4j 实例。
5. 希望在当前目录沉淀状态、工作笔记、Cypher 和记要。
6. 希望把当前本体整理成可导入 OntologyStudio 的 JSON 包。

不应触发：

1. 普通代码分析
2. 一次性文档总结
3. 与本体建模无关的常规 Neo4j 操作

---

## 3. 预期行为

### 3.1 Onboarding

1. 先说明当前工作包含顶层本体和业务本体两个层次。
2. 先确认目标类型：`AI 辅助编程` / `产品设计` / `其他`。
3. 按顺序逐类补齐：
   - 行业 / 领域
   - 实际流程与标准流程差异
   - 已有材料
   - Neo4j 方案
4. 每轮只问下一个缺失类别。
5. 如果用户一条消息里补了多类信息，要全部记录，但只继续问下一个缺失类别。

### 3.2 工作区初始化

1. 先读取 `ontology-work/state/session-state.json`、`ontology-work/docs/working-notes.md`、`ontology-work/neo4j/connection.md`。
2. 判定当前工作目录是：
   - `new_workspace`
   - `active_workspace`
3. 如果是 `new_workspace`，且用户没有明确要求 JSON，则必须先为当前目录绑定独立 Neo4j 实例。
4. Neo4j 实例可以是现成专用实例，也可以是新建 Docker 容器。
5. 默认不要复用其他工作目录的 Neo4j 实例。

### 3.3 顶层本体

1. 顶层本体是业务本体的 schema 来源。
2. AI 辅助开发场景可优先参考 `templates/top-ontology/ai-dev-top-ontology-template.json`。
3. 默认直接写入当前工作目录专用 Neo4j 实例。
4. 仅在用户明确要求 JSON 时，才写 `ontology-work/outputs/top-ontology.json`。
5. 顶层本体未确认前，不进入业务本体。

### 3.4 业务本体

1. 进入前必须确认：
   - 顶层本体已确认
   - 已有原材料
   - 已指定业务流程 / 场景
2. 没有原材料时，必须要求用户提供原材料目录并阻断。
3. 业务本体必须遵守顶层本体定义的类型、属性、关系范畴和边方向约束。
4. `relation_name` 是可选边属性，不是节点属性，也不是新的关系类型。
5. 默认直接写入 Neo4j；仅在用户明确要求时导出 `ontology-work/outputs/business-ontology.json`。

### 3.5 OntologyStudio 导出模块

1. 这是一个本地集成的可选模块，位置：
   - `modules/ontology-studio-import/INTEGRATION.md`
   - `modules/ontology-studio-import/SKILL.md`
2. 只有用户意图命中模块 `什么时候使用` 中的导出场景时，才切换过去。
3. 开始导出前必须先向用户确认：`请确认所有数据已经Review通过并可以进行导出。`
4. 未确认前不得开始导出；确认后默认写 `ontology-work/outputs/ontology-studio-import.json`。
5. 如果源数据来自 Neo4j 且数据量较大，优先使用模块脚本导出。

---

## 4. 主要产物

默认持续维护：

1. `ontology-work/state/session-state.json`
2. `ontology-work/docs/working-notes.md`
3. `ontology-work/docs/top-ontology.md`
4. `ontology-work/neo4j/connection.md`
5. `ontology-work/cypher/cypher-log.md`

可选导出：

1. `ontology-work/outputs/top-ontology.json`
2. `ontology-work/outputs/business-ontology.json`
3. `ontology-work/outputs/ontology-studio-import.json`

---

## 5. 测试重点

建议重点验证：

1. onboarding 是否按类别逐步提问，而不是一轮抛多个问题
2. 新工作区是否会先初始化 Neo4j 绑定
3. 默认是否是 Neo4j-first，而不是 JSON-first
4. 只有在用户明确要求时才导出 JSON
5. 顶层本体是否先确认再进入业务本体
6. 没有原材料时是否会阻断业务本体生成
7. 是否只在命中导出模块触发条件时才切换到 OntologyStudio 导出流程
8. OntologyStudio 导出前是否先要求用户确认 Review 已通过
