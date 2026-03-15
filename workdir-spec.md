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

在当前工作目录中，默认维护以下目录结构：

```text
./ontology-work/
  state/
    session-state.json
  docs/
    working-notes.md
    top-ontology.md
  outputs/
    top-ontology.json
    business-ontology.json
  cypher/
    cypher-log.md
  neo4j/
    connection.md
```

如果目录或文件不存在，就按需创建。

---

## 核心文件说明

### 1. `ontology-work/state/session-state.json`

用于记录当前最关键的工作状态。

只记录核心信息，例如：

- 当前目标
- 当前行业 / 领域
- 当前已确认的实际业务流程摘要
- 当前已确认的“实际流程 vs 标准行业流程”差异摘要
- 当前已盘点的材料清单（数据库、代码、文档、APIFOX、样例数据等）
- 当前已确认的原材料目录 / 材料位置
- 原材料检查是否通过
- 如果未通过，当前阻断原因是什么
- 本地 Neo4j 是否可用
- 当前 Neo4j 连接信息是否已记录
- 当前正在处理的阶段
- 顶层本体是否已生成
- 顶层本体当前是否待确认 / 已确认
- 顶层本体当前通过 Neo4j 还是 JSON 文件确认
- 当前正在处理的业务流程 / 业务场景
- 业务本体是否已生成
- 当前业务流程的业务本体是否待确认 / 已确认
- 当前业务本体通过 Neo4j 还是 JSON 文件确认
- 当前推荐的下一步
- 当前仍缺失的待确认项

不要把所有对话内容都塞进去。

关键要求：

1. 用户每次确认一个关键输入项后，就立即覆盖更新这个文件，不要等到整轮对话结束。
2. 记录结构化摘要即可，不要求保存逐字聊天记录。
3. 后续 session 恢复时，优先依赖这个文件判断哪些信息已经确认、哪些仍需补问。
4. 如果业务本体流程因缺少原材料、缺少业务流程或顶层本体未确认而被阻断，也要把阻断原因和待用户补充项写入这个文件。
5. 顶层本体或业务本体进入待确认、导入 Neo4j、导回工作目录、完成确认时，都要立即更新这个文件。

### 2. `ontology-work/docs/working-notes.md`

用于记录持续性的工作笔记。

只保留核心结论，例如：

- 本轮用户新增或确认的目标、行业、流程差异、资料清单
- 本轮用户新增或确认的原材料目录 / 材料位置
- 本轮确认的本地 Neo4j 可用性
- 本轮识别出的关键对象
- 本轮识别出的关键关系
- 本轮发现的重要约束
- 本轮进入了哪个确认阶段
- 本轮是否导入 Neo4j、是否已导回工作目录
- 本轮对下一步的判断

不要把它写成完整聊天记录，但要按轮次保留足够的结构化摘要，确保会话中断后能恢复上下文。

最低要求：

1. 每轮用户交互结束后，都要追加一条结构化摘要。
2. 关键确认项在写入工作笔记的同时，也要立即同步到 `ontology-work/state/session-state.json`。
3. 如果本轮因为缺少原材料、缺少业务流程或顶层本体未确认而无法进入业务本体，也要明确记下阻断原因和待补充项。
4. 如果本轮处于顶层本体或业务本体确认阶段，也要记下当前确认方式是 Neo4j 还是 JSON 文件。

### 3. `ontology-work/docs/top-ontology.md`

用于记录顶层本体的人类可读说明。

建议包含：

- 顶层本体的设计目标
- 顶层类清单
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
3. 用户没有 Neo4j 时，要明确告诉用户此文件路径，供其直接确认。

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

Onboarding 至少更新：

1. `ontology-work/state/session-state.json`
2. `ontology-work/docs/working-notes.md`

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
3. `ontology-work/state/session-state.json`

如果使用 AI 辅助开发内置模板，默认从以下文件加载：

- `templates/top-ontology/ai-dev-top-ontology-template.json`

顶层本体生成后的确认闭环要求：

1. 草案生成后立即写入 `ontology-work/outputs/top-ontology.json`。
2. 立即把顶层本体状态更新为“待确认”。
3. 如果本地有可用 Neo4j，则导入 Neo4j 并额外更新：
   - `ontology-work/neo4j/connection.md`
   - `ontology-work/cypher/cypher-log.md`
4. 如果用户在 Neo4j 中完成调整，必须把调整后的结果导回 `ontology-work/outputs/top-ontology.json`，并同步更新：
   - `ontology-work/docs/top-ontology.md`
   - `ontology-work/state/session-state.json`
5. 如果没有 Neo4j，则必须明确告诉用户 `ontology-work/outputs/top-ontology.json` 的路径并等待确认。
6. 顶层本体确认前，不允许进入业务本体。

### 业务本体场景

构建业务本体时，至少更新：

1. `ontology-work/outputs/business-ontology.json`
2. `ontology-work/cypher/cypher-log.md`
3. `ontology-work/state/session-state.json`
4. `ontology-work/docs/working-notes.md`

如果本轮已经导入 Neo4j，还要更新：

5. `ontology-work/neo4j/connection.md`

业务本体 JSON 默认参考以下模板起步：

- `templates/business-ontology/neo4j-business-ontology-template.json`

如果用户在业务本体阶段继续补充材料、修正流程差异或切换当前业务流程，也要同步更新：

- `ontology-work/state/session-state.json`
- `ontology-work/docs/working-notes.md`

进入业务本体前必须先做前置检查：

1. 顶层本体必须已经确认。
2. 必须先明确当前业务流程 / 业务场景。
3. 如果已有数据库、代码、文档、APIFOX、样例数据等任一原材料，可继续。
4. 如果没有任何原材料，则必须先要求用户提供原材料目录。
5. 在用户提供原材料目录前，不允许继续生成 `ontology-work/outputs/business-ontology.json`。
6. 如果没有业务流程名称，也不允许继续生成 `ontology-work/outputs/business-ontology.json`。
7. 这类阻断状态都要写入 `ontology-work/state/session-state.json` 与 `ontology-work/docs/working-notes.md`。

业务本体生成后的确认闭环要求：

1. 草案生成后立即写入 `ontology-work/outputs/business-ontology.json`。
2. 立即把当前业务流程的业务本体状态更新为“待确认”。
3. 如果本地有可用 Neo4j，则导入 Neo4j 并更新：
   - `ontology-work/neo4j/connection.md`
   - `ontology-work/cypher/cypher-log.md`
4. 如果用户在 Neo4j 中完成调整，必须把调整后的结果导回 `ontology-work/outputs/business-ontology.json`，并同步更新状态文件和工作笔记。
5. 如果没有 Neo4j，则必须明确告诉用户 `ontology-work/outputs/business-ontology.json` 的路径并等待确认。
6. 当前业务流程确认前，不允许直接切换到下一个业务流程。

---

## 每轮对话的最低记录要求

每轮对话结束后，不要求保留完整聊天记录，但至少要沉淀以下核心内容：

1. 本轮用户新增或确认的目标、行业、流程差异、资料、原材料目录
2. 本轮确认的本地 Neo4j 可用性
3. 本轮处理的阶段
4. 本轮处理的业务流程 / 业务场景
5. 本轮新增的关键节点和关系
6. 本轮是否写入 JSON
7. 本轮是否产生 Cypher
8. 本轮是否导入 Neo4j
9. 本轮是否已经从 Neo4j 导回工作目录
10. 当前本体是否仍待确认
11. 下一步建议
12. 如果本轮被阻断，阻断原因是什么

这些内容优先写入：

- `ontology-work/docs/working-notes.md`
- `ontology-work/state/session-state.json`

---

## 会话恢复最低要求

新 session 开始时，至少执行以下恢复动作：

1. 读取 `ontology-work/state/session-state.json`
2. 查看 `ontology-work/docs/working-notes.md` 最近几轮摘要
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
5. 所有运行状态都应回到 `ontology-work/state/session-state.json`。
6. 如果在 Neo4j 中完成了调整，最终状态必须回写到 `ontology-work/outputs/*.json`。
