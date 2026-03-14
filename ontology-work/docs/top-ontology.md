# Top Ontology

当前仓库用于维护 `ontology-builder-native` skill，本次会话未生成实际顶层本体。

- 状态：占位文件
- 用途：满足 `ontology-work/` 标准结构，供后续真实建模 session 复用
- 约束：真实建模时，顶层本体正式结果只保存到 `ontology-work/outputs/top-ontology.json`
- 约束：真实建模时，必须从顶层本体编译生成 `ontology-work/state/top-ontology-constraints.json`
- 约束：顶层本体不得写入 Neo4j，也不得在 Neo4j 中与业务本体建立边
