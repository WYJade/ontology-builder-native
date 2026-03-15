# OntologyStudio Export

本文件说明 `ontology-builder-native` 在“场景 4：数据导出”中如何生成 OntologyStudio 可导入包。

## Use When

只有当用户明确要求生成可导入 OntologyStudio 的 JSON 包时，才使用本说明。

以下情况不属于本场景：

- 导出普通快照

## Pre-check

开始导出前，必须先确认用户已经明确表示：

`请确认所有数据已经Review通过并可以进行导出。`

如果尚未确认：

1. 先向用户发送上面这句话。
2. 在收到明确确认前，不开始导出。

## Output Path

- 默认输出路径：`ontology-work/outputs/ontology-studio-import.json`
- 如果用户要求保留快照，可在同目录输出带时间戳的快照文件。

## Export Method

1. `ontology-work/outputs/top-ontology.json` 是导出包中 `ontology.top` 的唯一权威来源。导出时必须直接读取该文件，禁止根据 Neo4j 当前业务图反推、裁剪、重命名或重编码出另一份顶本。
2. `Neo4j` 结果只用于生成或补齐 `ontology.business`，不能替代正式顶本，也不能自动推导新的顶层元类、顶层关系或顶层属性约束。
3. 如果源数据来自 Neo4j 且数据量较大，应优先使用脚本方式导出，而不是手工拼装大 JSON；但脚本也必须显式传入当前工作目录的 `top-ontology.json`，并严格遵守其中定义。
4. 当前默认脚本入口是 `scripts/neo4j_to_studio_import.py`。
5. 如需确认脚本参数或配置方式，可参考：
   - `neo4j-export-workflow.md`
   - `neo4j-export-config-example.json`
6. 如果 Neo4j 中存在超出正式顶本的标签、关系范畴、方向或属性，导出应直接报错或输出校验结论，不能自动生成一个“兼容新顶本”继续导出。
7. 不要把超大 JSON 正文直接输出到对话中。

## Record Updates

导出完成后，至少更新：

- `ontology-work/state/state.md`

如果导出依赖 Neo4j 查询或脚本，还要同步更新：

- `ontology-work/neo4j/connection.md`
