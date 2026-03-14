# ontology-builder-native 工作目录与产物规范

## 目标

`ontology-builder-native` 必须把长期建模工作沉淀在当前工作目录中，并满足以下目标：

1. 当前工作区是不是新工作区是清楚的。
2. 当前工作区绑定了哪个 Neo4j 实例是清楚的。
3. 当前做到哪一步、卡在哪里、下一步做什么是清楚的。
4. 顶层本体和业务本体的状态是可恢复的。
5. 业务本体验证结果是可追溯的。
6. Neo4j 操作和关键结论是可追溯的。

默认原则：

1. 顶层本体正式结果只保存为 `ontology-work/outputs/top-ontology.json`。
2. 业务本体默认使用 Neo4j 作为正式存储、确认和调整载体。
3. Neo4j 中不保存顶层本体，也不允许顶层本体与业务本体之间有边。
4. `ontology-work/outputs/business-ontology.json` 仅在用户明确要求保存 / 导出时才写入。

---

## 标准目录结构

```text
./ontology-work/
  state/
    session-state.json
    top-ontology-constraints.json
    business-ontology-validation-input.json
    business-ontology-validation.json
  docs/
    working-notes.md
    top-ontology.md
    business-ontology-validation.md
  outputs/
    top-ontology.json            # required after top ontology generation
    business-ontology.json       # optional
    ontology-studio-import.json  # optional
  cypher/
    cypher-log.md
  neo4j/
    connection.md
```

要求：

1. `ontology-work/` 目录必须存在。
2. `state/`、`docs/`、`cypher/`、`neo4j/` 子目录必须存在。
3. `outputs/` 目录建议创建。
4. 如果目录或文件不存在，就按需创建。

---

## 工作区初始化判定

### `new_workspace`

满足以下任一条件即可判定为新工作区：

1. `ontology-work/state/session-state.json` 不存在
2. 状态文件中没有 `workspace_status` 或 `workspace_initialized`
3. 没有顶层本体或业务本体状态记录

### `active_workspace`

满足以下条件时判定为已有工作区：

1. 状态文件存在
2. 已有 `workspace_initialized: true` 或等价标记
3. 已有 Neo4j 绑定记录，或已有顶层 / 业务本体状态

### 初始化要求

如果当前是 `new_workspace`：

1. 可以先生成顶层本体 JSON 草案。
2. 如果业务本体默认要进入 Neo4j，则在进入业务本体阶段前必须先收集 Neo4j 方案。
3. Neo4j 绑定方式可以是：
   - 绑定用户已准备好的专用实例
   - 创建新的 Neo4j Docker 容器
4. 不要默认复用其他工作目录的实例。
5. 绑定完成后，立即更新：
   - `ontology-work/state/session-state.json`
   - `ontology-work/neo4j/connection.md`
   - `ontology-work/docs/working-notes.md`

---

## 核心文件说明

### 1. `ontology-work/state/session-state.json`

用于记录最关键、最适合恢复 session 的结构化状态。

至少记录：

1. `workspace_status`
2. `workspace_initialized`
3. `storage_mode`
   - `hybrid`
   - `json`
4. `intent_type`
5. `industry_domain`
6. `process_delta_summary`
7. `materials_summary`
8. `materials_directory`
9. `material_check_passed`
10. `neo4j`
    - `bound`
    - `instance_mode`
    - `instance_name`
    - `container_name`
    - `bolt_url`
    - `http_url`
    - `username`
    - `password_recorded`
11. `current_stage`
12. `top_ontology`
    - `status`
    - `storage_mode`
    - `confirmation_mode`
    - `last_output_path`
    - `compiled_constraints_path`
    - `constraints_compiled_at`
    - `constraints_compiler_script`
13. `business_ontology`
    - `current_process`
    - `status`
    - `storage_mode`
    - `confirmation_mode`
    - `validation`
      - `input_path`
      - `status`
      - `report_path`
      - `report_json_path`
      - `constraint_source_path`
      - `validator_script`
      - `delivery_ready`
      - `last_validated_at`
14. `modules`
    - `ontology_studio_import`
      - `integrated`
      - `status`
      - `review_confirmed`
      - `last_output_path`
      - `last_exported_at`
15. `blocked_reason`
16. `next_recommended_step`
17. `updated_at`

关键要求：

1. 用户每确认一个关键类别，就立即更新，不要等整轮结束。
2. 当前如果是新工作区，也要立即写入工作区状态。
3. 当前如果已经绑定 Neo4j 实例，也要立即写入。
4. 默认 `storage_mode` 为 `hybrid`，表示顶层本体走 JSON、业务本体走 Neo4j。
5. 如果用户明确要求业务本体也走 JSON，要把 `storage_mode` 改成 `json`。
6. 顶层本体每次生成、调整或确认后，都要刷新 `top_ontology.compiled_constraints_path` 和 `constraints_compiled_at`。
7. 如果业务本体因缺少原材料、缺少业务流程、顶层本体未确认、约束文件缺失或校验失败而阻断，也要写清楚。
8. 如果用户触发 OntologyStudio 导出模块但尚未确认 Review，要把模块状态写为 `awaiting_review_confirmation`。
9. 如果当前仍在 onboarding，要明确写出当前只追问的缺失类别；在 `intent_type`、`industry_domain`、`process_delta_summary`、`materials_summary` 补齐前，不要把顶层本体状态推进到草案生成。

### 2. `ontology-work/docs/working-notes.md`

用于记录每轮工作的结构化摘要。

每轮至少写入：

1. 本轮场景
2. 用户新增或确认的信息类别
3. 当前只追问了哪个缺失类别
4. 当前工作区是否为新工作区
5. 当前是否已绑定 Neo4j 实例
6. 当前处理阶段
7. 当前阻断原因或待确认对象
8. 当前业务本体验证状态
9. 当前是否触发 OntologyStudio 导出模块
10. 下一步建议

### 3. `ontology-work/state/top-ontology-constraints.json`

这是顶层本体编译后的机器约束文件。

至少包含：

1. 允许的节点类型
2. 允许的关系范畴
3. 允许的关系方向
4. 必填属性
5. 每类节点的可选属性
6. Neo4j 污染防护规则
7. 编译来源路径与时间

关键要求：

1. 每次顶层本体生成、调整或确认后，都要重新生成。
2. 业务本体阶段必须优先读取这个文件，不依赖长对话上下文记忆规则。
3. 如果该文件缺失或时间早于最新顶层本体更新时间，业务本体流程必须阻断。

### 4. `ontology-work/state/business-ontology-validation-input.json`

这是业务本体验证输入快照文件。

至少包含：

1. 当前业务流程的节点
2. 当前业务流程的关系
3. 如果来自 Neo4j，建议附带 `snapshot_diagnostics`
   - `top_nodes_detected`
   - `top_to_business_edges_detected`
   - `relation_category_nodes_detected`

关键要求：

1. 业务本体生成或调整后，先把当前流程草案规范化到这个文件。
2. 该文件是验证脚本的直接输入，不属于用户显式导出物。

### 5. `ontology-work/state/business-ontology-validation.json`

这是业务本体验证脚本输出的机器报告。

至少包含：

1. 验证时间
2. 验证来源文件
3. 校验状态：`pass` / `warning` / `fail`
4. `delivery_ready`
5. 错误和警告明细
6. 各校验项通过 / 失败结果

### 6. `ontology-work/docs/top-ontology.md`

用于记录顶层本体的人类可读说明。

建议包含：

1. 设计目标
2. 顶层类清单
3. 关系范畴
4. Mermaid 图
5. 当前确认状态
6. 当前 JSON 路径
7. 顶层本体禁止写入 Neo4j 的约束说明

### 7. `ontology-work/docs/business-ontology-validation.md`

用于记录业务本体验证报告。

每次验证至少记录：

1. 时间或轮次
2. 当前业务流程
3. 校验输入来源
   - `top-ontology-constraints.json`
   - `business-ontology-validation-input.json`
4. 校验结果：`pass` / `warning` / `fail`
5. 校验项摘要
   - 节点类型
   - 关系范畴
   - 关系方向
   - 最小属性约束
   - 是否存在顶层节点或顶层到业务边
6. 阻断项与修复建议
7. 是否允许交付用户验收

### 8. `ontology-work/neo4j/connection.md`

这是业务本体阶段的主产物之一。

至少记录：

1. 当前工作目录标识
2. 当前是否为新工作区
3. 当前 Neo4j 是否已绑定
4. 实例类型
   - 专用实例
   - Docker 容器
5. 实例名 / 容器名
6. `bolt` 地址
7. `http` 地址
8. 用户名
9. 密码记录方式
10. 当前导入对象
11. 当前推荐的确认查询
12. 当前 Neo4j 只承载业务本体的约束
13. 最近一次导入 / 调整 / 导出摘要

### 9. `ontology-work/cypher/cypher-log.md`

用于留存所有 Neo4j 相关操作。

每条至少包含：

1. 时间或轮次
2. 阶段
3. 用途说明
4. Cypher 或操作摘要

需要记录：

1. 工作区初始化相关 Cypher 或容器初始化摘要
2. 业务本体导入 / 修改 / 查询
3. 校验相关查询
4. JSON 导出时的对应说明

不要记录把顶层本体导入 Neo4j 的 Cypher，因为这类操作不允许执行。

### 10. `ontology-work/outputs/top-ontology.json`

这是顶层本体的正式结果文件。

在以下场景写入：

1. 顶层本体首次生成
2. 顶层本体调整完成
3. 顶层本体确认后回写最新结果

### 11. `ontology-work/outputs/business-ontology.json`

这是可选导出文件。

只在以下情况写入：

1. 用户明确要求“把业务本体保存成 JSON”
2. 用户明确要求“导出业务本体 JSON 快照”

### 12. `ontology-work/outputs/ontology-studio-import.json`

这是可选导出文件。

只在以下情况写入：

1. 用户输入命中 `modules/ontology-studio-import/SKILL.md` 的“什么时候使用”
2. 用户已经明确确认“所有数据已经Review通过并可以进行导出”

---

## 场景产物规范

### Onboarding

至少更新：

1. `ontology-work/state/session-state.json`
2. `ontology-work/docs/working-notes.md`

关键要求：

1. 每轮只追问一个信息类别。
2. 如果用户一次提供了多个类别，要一次性记录，但只继续问下一个缺失类别。
3. 目标、行业、流程差异、材料、Neo4j 方案每确认一个类别，都要立即写状态文件。
4. 如果当前是 `new_workspace`，要把工作区状态写入状态文件和工作笔记。
5. 如果用户明确要求业务本体 JSON，要立即写入 `storage_mode: json`。

### 工作区初始化

至少更新：

1. `ontology-work/state/session-state.json`
2. `ontology-work/neo4j/connection.md`
3. `ontology-work/docs/working-notes.md`
4. `ontology-work/cypher/cypher-log.md`

关键要求：

1. 必须明确当前实例是否只服务当前工作目录。
2. 必须记录实例名或容器名。
3. 必须记录连接地址和当前推荐的确认查询。
4. 初始化完成后，把 `workspace_initialized` 标为 `true`。

### 顶层本体

至少更新：

1. `ontology-work/outputs/top-ontology.json`
2. `ontology-work/state/top-ontology-constraints.json`
3. `ontology-work/docs/top-ontology.md`
4. `ontology-work/state/session-state.json`
5. `ontology-work/docs/working-notes.md`

关键要求：

1. 顶层本体正式结果必须写入 JSON。
2. 顶层本体生成前，必须先确认 `intent_type`、`industry_domain`、`process_delta_summary`、`materials_summary` 已经补齐；如果还有缺失，本轮只继续追问下一个缺失类别，不生成草案。
3. `Neo4j` 方案不是顶层本体生成前的必备条件，但进入业务本体 Neo4j 阶段前必须补齐。
4. 每次顶层本体生成、调整或确认后，都必须运行 `scripts/compile_top_constraints.py` 更新约束文件。
5. 顶层本体不得写入 Neo4j。
6. 当前确认方式固定为 `json`。
7. 顶层本体确认前，不允许进入业务本体。

### 业务本体

至少更新：

1. `ontology-work/state/session-state.json`
2. `ontology-work/state/business-ontology-validation-input.json`
3. `ontology-work/state/business-ontology-validation.json`
4. `ontology-work/docs/working-notes.md`
5. `ontology-work/docs/business-ontology-validation.md`
6. `ontology-work/cypher/cypher-log.md`
7. `ontology-work/neo4j/connection.md`

如果用户明确要求 JSON，再额外更新：

8. `ontology-work/outputs/business-ontology.json`

关键要求：

1. 顶层本体必须已确认。
2. 必须已指定当前业务流程 / 场景。
3. 必须已有原材料，或至少已有原材料目录。
4. 业务本体阶段必须先读取 `ontology-work/state/top-ontology-constraints.json`。
5. 业务本体生成或调整后，必须先把当前流程草案写入 `business-ontology-validation-input.json`。
6. 然后运行 `scripts/validate_business_ontology.py` 生成 JSON 报告和 Markdown 报告。
7. 业务本体必须先通过校验，才能进入用户验收。
8. Neo4j 中只允许业务节点和业务关系。
9. `relation_name` 只作为边属性使用。
10. 当前流程未确认前，不允许直接切换到下一个流程。

### OntologyStudio 导出模块

至少更新：

1. `ontology-work/state/session-state.json`
2. `ontology-work/docs/working-notes.md`

如果导出依赖 Neo4j 查询或脚本，再额外更新：

3. `ontology-work/neo4j/connection.md`
4. `ontology-work/cypher/cypher-log.md`

如果用户确认导出，再额外更新：

5. `ontology-work/outputs/ontology-studio-import.json`

关键要求：

1. 只有当用户意图命中 `modules/ontology-studio-import/SKILL.md` 的“什么时候使用”时，才进入该模块。
2. 进入模块后，必须先要求用户确认：`请确认所有数据已经Review通过并可以进行导出。`
3. 未确认前，把 `modules.ontology_studio_import.status` 标记为 `awaiting_review_confirmation`。
4. 只有用户确认后，才能开始导出。
5. 如果源数据来自 Neo4j 且数据量较大，优先使用模块脚本。

---

## 每轮对话的最低记录要求

每轮至少要落盘：

1. 本轮新增或确认的类别
2. 本轮当前只追问了哪个缺失类别
3. 当前工作区状态
4. 当前存储模式
5. 当前是否已绑定 Neo4j 实例
6. 当前阶段
7. 当前待确认对象或阻断原因
8. 当前业务本体验证状态
9. 当前约束文件是否已刷新
10. 是否产生 Cypher
11. 是否产生 JSON 导出
12. 是否触发 OntologyStudio 导出模块
13. 是否已收到 Review 通过确认
14. 下一步建议

---

## 会话恢复最低要求

新 session 开始时，至少执行：

1. 读取 `ontology-work/state/session-state.json`
2. 查看 `ontology-work/docs/working-notes.md` 最近几轮摘要
3. 查看 `ontology-work/neo4j/connection.md`
4. 恢复工作区状态、存储模式、Neo4j 绑定情况、顶层 / 业务本体状态
5. 恢复顶层约束文件路径与最近编译时间
6. 恢复业务本体验证状态
7. 恢复 OntologyStudio 导出模块状态
8. 仅补问缺失类别，不重新盘问已确认类别
9. 如果业务本体计划走 Neo4j，且仍未绑定当前目录专用实例，则优先继续工作区初始化
10. 不要把 `skill-maintenance` 或其他非建模状态误当成当前本体建模已经完成 onboarding

---

## 使用原则

1. 文件要少而稳定。
2. 工作状态优先写 `session-state.json`。
3. 顶层本体正式结果优先写 `top-ontology.json`。
4. 顶层规则优先编译为 `top-ontology-constraints.json`。
5. 业务本体验证优先写 `business-ontology-validation.json` 和 `business-ontology-validation.md`。
6. Neo4j 相关事实优先写 `connection.md` 和 `cypher-log.md`。
7. 不要把顶层本体写入 Neo4j。
8. 只有通过校验的业务本体才能交付用户验收。
