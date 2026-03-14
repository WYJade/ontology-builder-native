# Neo4j Connection

当前仓库用于维护 `ontology-builder-native` skill，本次会话未绑定实际 Neo4j 实例。

- workspace_status: `active_workspace`
- neo4j.bound: `false`
- 说明：当前目录是 skill 规则维护仓库，不是实际业务建模工作区
- 边界：真实建模时，Neo4j 只承载业务本体；顶层本体和顶层到业务本体的边禁止写入 Neo4j
- 校验约定：真实建模时，业务本体验证前应从 Neo4j 导出当前流程快照到 `ontology-work/state/business-ontology-validation-input.json`，并补充顶层节点 / 顶层边诊断计数
