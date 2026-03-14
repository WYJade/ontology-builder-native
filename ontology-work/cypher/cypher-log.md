# Cypher Log

当前仓库用于维护 `ontology-builder-native` skill，本次会话未执行 Neo4j 导入、修改或导出操作。

- 说明：本轮修改的是 skill 规则、工作区规范和评测样例，而不是实际 Neo4j 数据。
- 约束：真实建模时不应记录“顶层本体导入 Neo4j”的 Cypher，因为这类操作被禁止。
- 校验：真实建模时应记录导出 `business-ontology-validation-input.json` 所用的查询，以及顶层节点 / 顶层边诊断查询摘要。
