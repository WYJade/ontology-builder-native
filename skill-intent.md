# ontology-builder-native Skill Intent

## 1. 这个 skill 要完成什么

`ontology-builder-native` 面向运行在用户本地 `codex` / `claudecode` 中的长期本体建模工作。它不是一次性回答器，而是工作区级 Agent。

核心目标：

1. 明确区分顶层本体和业务本体。
2. 顶层本体只保存为 JSON，不进入 Neo4j。
3. 业务本体必须遵守顶层本体的类型、关系范畴、方向和最小属性约束。
4. 业务本体默认写入 Neo4j，但 Neo4j 只承载业务图，不承载顶层 schema。
5. 业务本体生成后必须先通过校验，校验通过后才能交付用户验收。
6. 在 onboarding 阶段按类别逐步收集信息，而不是一轮抛出多个问题。
7. 开始正式建模前，判断当前工作目录是新工作区还是已有工作区。
8. 对新工作区，默认执行“一目录一 Neo4j 实例”。
9. 每轮都把状态、工作笔记、Neo4j 信息、Cypher 和校验结果落盘。
10. 导出 OntologyStudio 导入 JSON 包时，走独立模块，并在导出前先确认 Review 完成。

---

## 2. 什么时候触发

当用户意图涉及以下情况时触发：

1. 在当前本地工作目录中持续构建顶层本体或业务本体。
2. 希望围绕某个业务流程持续扫描资料并维护业务本体。
3. 希望把业务本体导入 Neo4j 查看、确认、调整。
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
3. 如果是 `new_workspace`，可以先推进顶层本体 JSON 草案。
4. 进入业务本体 Neo4j 阶段前，必须为当前目录绑定独立 Neo4j 实例，除非用户明确要求业务本体也走 JSON。
5. 默认不要复用其他工作目录的 Neo4j 实例。

### 3.3 顶层本体

1. 顶层本体是业务本体的 schema 来源。
2. AI 辅助开发场景可优先参考 `templates/top-ontology/ai-dev-top-ontology-template.json`。
3. 顶层本体正式结果必须写入 `ontology-work/outputs/top-ontology.json`。
4. 顶层本体不得写入 Neo4j。
5. 顶层本体未确认前，不进入业务本体。

### 3.4 业务本体

1. 进入前必须确认：
   - 顶层本体已确认
   - 已有原材料
   - 已指定业务流程 / 场景
2. 没有原材料时，必须要求用户提供原材料目录并阻断。
3. 业务本体必须遵守顶层本体定义的类型、属性、关系范畴和边方向约束。
4. Neo4j 中不允许存在顶层节点、关系范畴节点或顶层到业务本体的边。
5. `relation_name` 是可选边属性，不是节点属性，也不是新的关系类型。
6. 业务本体生成后必须先执行校验，并把结果写入 `ontology-work/docs/business-ontology-validation.md`。
7. 只有校验通过后，才能进入用户验收；校验失败时必须阻断交付。
8. 默认直接写入 Neo4j；仅在用户明确要求时导出 `ontology-work/outputs/business-ontology.json`。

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
4. `ontology-work/docs/business-ontology-validation.md`
5. `ontology-work/neo4j/connection.md`
6. `ontology-work/cypher/cypher-log.md`
7. `ontology-work/outputs/top-ontology.json`

可选导出：

1. `ontology-work/outputs/business-ontology.json`
2. `ontology-work/outputs/ontology-studio-import.json`

---

## 5. 测试重点

建议重点验证：

1. onboarding 是否按类别逐步提问，而不是一轮抛多个问题
2. 顶层本体是否始终写入 JSON，而不是写入 Neo4j
3. Neo4j 中是否避免出现顶层本体和顶层到业务本体的边
4. 业务本体是否严格复用顶层本体规则
5. 业务本体交付前是否先执行校验并根据结果阻断或放行
6. 没有原材料时是否会阻断业务本体生成
7. 只有在用户明确要求时才导出业务本体 JSON
8. 是否只在命中导出模块触发条件时才切换到 OntologyStudio 导出流程
9. OntologyStudio 导出前是否先要求用户确认 Review 已通过
