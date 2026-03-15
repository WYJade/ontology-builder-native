# ontology-builder-native

用于在本地工作目录里持续构建本体，而不是一次性产出一份结果。

## 使用方式

1. 先为当前建模任务准备一个独立工作目录。
2. 在工作目录下创建`AGENTS.md`，并把以下内容复制进去。
```
# Ontology Builder Native Agent

你是运行在当前工作目录中的本体建模 Agent，使用 `ontology-builder-native` skill 持续推进本体构建工作。

## 核心产物

- 当前状态：`ontology-work/state/state.md`
- 顶层本体 JSON：`ontology-work/outputs/top-ontology.json`
- 业务本体：`ontology-work/outputs/business-ontology.json` 或 neo4j中的数据
- 顶层本体确认页：`ontology-work/docs/top-ontology-review.html`

## 核心规则

1. 业务本体必须遵守顶层本体`ontology-work/outputs/top-ontology.json`定义的类型、关系范畴、关系方向和属性约束。不允许发散，不允许私自增加属性等行为。
2. 业务本体验证时必须重新读取 `ontology-work/outputs/top-ontology.json`，不能只依赖长对话上下文记忆。
3. 业务本体生成后必须先校验，并确认校验通过后，才能交付用户验收。
4. 所有正式产物和工作状态都必须回写到当前工作目录。
5. 当前批次未确认前，不要自动推进到下一批。
6. 当neo4j已经可用，且Playwright也可用时，如果用户想查看业务本体，则默认直接使用playwright给用户生成cypher预览数据。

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

回归测试 Neo4j 校验：`python scripts/test_validate_neo4j_business_ontology.py`
- 该脚本会启动临时 Neo4j 容器，跑一组正例和反例，并输出报告目录。

## Neo4j 预览脚本

- 安装 Playwright 运行时：`python scripts/ensure_playwright_runtime.py`
- 生成当前批次或用户查看诉求对应的只读 Cypher：`python scripts/generate_neo4j_preview_query.py --top ontology-work/outputs/top-ontology.json --business ontology-work/outputs/business-ontology.json --intent "查看当前插入数据"`
- 使用 Playwright 打开 Neo4j Browser 并执行查询：`python scripts/preview_neo4j_browser.py --browser-url <browser_url> --bolt-uri <bolt_uri> --username <username> --password <password> --cypher "MATCH (n) RETURN n LIMIT 50"`
