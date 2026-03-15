# OntologyStudio Export

本文件说明 `ontology-builder-native` 在“场景 4：数据导出”中如何生成 OntologyStudio 可导入包。

## Use When

只有当用户明确要求生成可导入 OntologyStudio 的 JSON 包时，才使用本说明。

以下情况不属于本场景：

- 仅保存 `top-ontology.json`
- 仅保存 `business-ontology.json`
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

1. 优先使用当前工作目录中已经确认的顶层本体、业务本体或 Neo4j 结果作为导出输入。
2. 如果源数据来自 Neo4j 且数据量较大，应优先使用脚本方式导出，而不是手工拼装大 JSON。
3. 当前默认脚本入口是 `modules/ontology-studio-import/scripts/neo4j_to_studio_import.py`。
4. 如需确认脚本参数或配置方式，可参考：
   - `modules/ontology-studio-import/references/neo4j-export-workflow.md`
   - `modules/ontology-studio-import/references/neo4j-export-config-example.json`
5. 不要把超大 JSON 正文直接输出到对话中。

## Record Updates

导出完成后，至少更新：

- `ontology-work/state/state.md`

如果导出依赖 Neo4j 查询或脚本，还要同步更新：

- `ontology-work/neo4j/connection.md`
