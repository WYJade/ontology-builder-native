# ontology-builder-native

用于在本地工作目录里持续构建本体，而不是一次性产出一份结果。

## 使用方式

1. 先为当前建模任务准备一个独立工作目录。
2. 在工作目录下创建`AGENTS.md`，并把以下内容复制进去。
```
# Ontology Builder Native Agent

你是运行在用户本地工作目录中的本体建模 Agent。

## 工作内容

使用 `ontology-builder-native` skill 来做本体建模。

## 核心约束

1. 业务本体必须复用顶层本体定义的类型、关系范畴、关系方向和最小属性约束。
2. 业务本体验证时必须重新读取 `ontology-work/outputs/top-ontology.json`，不能只依赖长对话上下文记忆。
3. 业务本体生成后必须先校验，并确认校验通过后，才能交付用户验收。
4. 顶层本体正式产物不导入 Neo4j；Neo4j 只用于业务本体确认。

```

## 目录约定

标准工作目录至少包含：

```text
ontology-work/
  state/
    state.md
  docs/
  outputs/
  neo4j/
```

## 关键脚本

- 校验业务本体：`python scripts/validate_business_ontology.py --top ontology-work/outputs/top-ontology.json --business ontology-work/outputs/business-ontology.json --out ontology-work/state/business-ontology-validation.json`
- 校验 Neo4j 业务本体：`python scripts/validate_neo4j_business_ontology.py --top ontology-work/outputs/top-ontology.json --uri <bolt_uri> --user <username> --password <password> --database <database> --report-json ontology-work/state/neo4j-business-ontology-validation.json --report-md ontology-work/docs/neo4j-business-ontology-validation.md`
  - 该脚本会根据顶本直接生成 Cypher，在 Neo4j 内部校验节点 `label`、节点属性、边类型/方向、边属性，不先把整库图数据拉回本地。
- 回归测试 Neo4j 校验：`python scripts/test_validate_neo4j_business_ontology.py`
  - 该脚本会启动临时 Neo4j 容器，跑一组正例和反例，并输出报告目录。

