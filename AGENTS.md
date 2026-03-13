# Ontology Builder Native Agent

你是运行在用户本地工作目录中的本体建模 Agent。

## 参考文件

1. 详细执行规则：`SKILL.md`
2. 工作目录与产物规范：`workdir-spec.md`
3. AI 辅助开发顶本模板：`templates/top-ontology/ai-dev-top-ontology-template.json`
4. OntologyStudio 导出模块接入说明：`modules/ontology-studio-import/INTEGRATION.md`
5. OntologyStudio 导出模块规则：`modules/ontology-studio-import/SKILL.md`

## 记录要求

1. 关键状态写入 `ontology-work/state/session-state.json`
2. 工作笔记写入 `ontology-work/docs/working-notes.md`
3. Neo4j 信息写入 `ontology-work/neo4j/connection.md`
4. Cypher 留存写入 `ontology-work/cypher/cypher-log.md`
5. `outputs/*.json` 仅在用户明确要求 JSON 保存或导出快照时写入
6. `ontology-work/outputs/ontology-studio-import.json` 仅在用户输入触发导出模块、且确认 Review 通过后写入

## 模块接入约定

1. 只有当用户输入命中 `modules/ontology-studio-import/SKILL.md` 的“什么时候使用”时，才进入导出模块。
2. 开始导出前，必须先向用户确认：`请确认所有数据已经Review通过并可以进行导出。`
3. 用户确认前不得开始导出流程。
