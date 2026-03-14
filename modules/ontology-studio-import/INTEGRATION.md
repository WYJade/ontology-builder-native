# OntologyStudio Import Module Integration

本文件说明 `ontology-builder-native` 如何按低耦合方式接入 `ontology-studio-import` 模块。

## 模块边界

1. `modules/ontology-studio-import/` 保持独立目录结构：
   - `SKILL.md`
   - `references/`
   - `scripts/`
2. 主 skill 不重写模块内的导出格式规则，只在需要时委派给该模块。
3. 顶层本体正式 JSON 文件 `top-ontology.json` 和业务本体 JSON 快照不属于该模块。

## 触发规则

1. 只有当用户输入命中 `SKILL.md` 中“什么时候使用”的场景时，才进入该模块。
2. 典型触发词包括：
   - 生成可导入 OntologyStudio 的 JSON
   - 导入本体包 / `ontology-studio import json`
   - `meta` / `ontology.top` / `ontology.business` / `cq`
3. 如果用户只是要求保存顶层本体 JSON，或要求保存业务本体 JSON 快照，不要进入该模块。

## 导出前确认

1. 进入模块后，先检查用户是否已经明确确认：
   - `请确认所有数据已经Review通过并可以进行导出。`
2. 如果尚未确认，必须先向用户发送上面这句话并等待确认。
3. 只有用户明确确认后，才能开始导出。
4. 如果用户在同一轮消息里同时给出了导出请求和确认，可以直接继续。

## 落盘约定

1. 默认导出文件路径：`ontology-work/outputs/ontology-studio-import.json`
2. 如用户明确要求保留快照，可在同目录输出带时间戳的 JSON 文件。
3. 导出完成后至少回写：
   - `ontology-work/state/session-state.json`
   - `ontology-work/docs/working-notes.md`
4. 如果导出来自 Neo4j 查询或脚本，还要同步更新：
   - `ontology-work/neo4j/connection.md`
   - `ontology-work/cypher/cypher-log.md`

## 大图导出

1. 源数据来自 Neo4j 且节点 / 关系较多时，优先使用 `scripts/neo4j_to_studio_import.py`。
2. 配置模板位于 `references/neo4j-export-config-example.json`。
3. 不要把超大 JSON 正文直接塞进对话输出。
