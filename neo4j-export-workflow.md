# Neo4j 到 OntologyStudio 导入包工作流

当源数据已经在 Neo4j 中，且节点/关系数量较大时，不要让模型手工拼整包 JSON。
优先使用脚本：
- 读取当前工作目录的 `ontology-work/outputs/top-ontology.json`
- 连接 Neo4j
- 扫描节点和关系
- 生成 `meta`、`ontology.top`、`ontology.business`、`cq`
- 用配置文件覆盖标签类型、关系范畴、关系描述等映射

硬性规则：
- `ontology-work/outputs/top-ontology.json` 是 `ontology.top` 的唯一权威来源
- 不允许根据 Neo4j 当前业务图自动推导顶层元类、顶层关系或顶层属性约束
- 如果 Neo4j 数据与正式顶本不一致，应先报出 schema 漂移，再决定修正数据还是修正顶本

## 适用场景

优先用于以下情况：
- 用户给的是 Neo4j 库、dump、Bolt 地址、Browser 地址
- 数据量大，不适合手工输出完整 JSON
- 用户希望复用数据库中的全部或大部分节点/关系
- 用户明确要求“用脚本转成 Studio 导入包”

## 脚本

脚本路径：
- `scripts/neo4j_to_studio_import.py`

示例配置：
- `neo4j-export-config-example.json`

## 运行示例

```bash
python scripts/neo4j_to_studio_import.py \
  --top-json ontology-work/outputs/top-ontology.json \
  --uri bolt://localhost:27687 \
  --user neo4j \
  --password 'ImportGraph2026!' \
  --database neo4j \
  --config neo4j-export-config-example.json \
  --output ontology-work/outputs/ontology-studio-import.json \
  --version-id imported \
  --ontology-name WMSFromNeo4j \
  --source-name neo4j-import-20260310 \
  --pretty
```

## 配置说明

配置文件是 JSON，对常用键约定如下：

```json
{
  "default_kind": "object",
  "label_kind_map": {
    "BusinessProcess": "process",
    "Rule": "competency"
  },
  "relationship_type_map": {
    "action": "ACTION"
  },
  "relationship_description_map": {
    "action": "图谱中的动作/过程关联"
  },
  "node_name_keys": ["name", "title", "id"],
  "node_description_keys": ["description", "summary", "content"],
  "relation_name_keys": ["relation_name", "name", "label"],
  "fill_missing_relation_name": true,
  "dedupe_relation_name_suffix": true,
  "uuid_namespace": "custom-namespace"
}
```

关键含义：
- `default_kind`：未命中的标签默认当作 `object/process/competency` 中哪一类
- `label_kind_map`：指定某些 Neo4j label 应映射成哪类业务节点
- `relationship_type_map`：把源库中的关系类型映射到 Studio 顶层/业务关系范畴 `type`
- `relationship_description_map`：给映射后的关系补默认描述
- `node_name_keys`：业务节点名称候选属性，按顺序取第一个非空值
- `node_description_keys`：业务节点描述候选属性
- `relation_name_keys`：业务边具体关系词候选属性
- `fill_missing_relation_name`：未提供关系词时，是否回退填源关系类型
- `dedupe_relation_name_suffix`：同一 `start + end + type + relation_name` 冲突时，是否自动追加 `#2/#3`
- `uuid_namespace`：稳定 UUID 的命名空间，保证同一源图重复导出时 UUID 稳定

## 生成规则

脚本默认按以下规则生成：
- 从 `top-ontology.json` 直接生成 `ontology.top.nodes` 和 `ontology.top.relationships`
- 每个业务节点选一个主 label，并映射到正式顶本中已存在的元类
- 顶层属性约束直接来自正式顶本，不从业务节点属性并集推导
- 业务节点保留原属性，并补齐 `uuid/name/node_type/description/version_id`
- 业务关系的 `type` 来自映射后的关系范畴
- 业务关系的 `relation_name` 优先读取源边属性；缺失时可回退填充
- 业务关系必须受正式顶本已定义的方向和关系范畴约束
- `cq.items` 默认输出空数组

## 结果检查

导出后至少检查：
- `ontology.top.nodes`、`ontology.business.nodes` 是否非空
- `ontology.top.nodes`、`ontology.top.relationships` 是否与 `top-ontology.json` 一致
- 业务节点 `labels` 是否是预期元类名称
- 业务边是否带上了关键 `relation_name`
- 是否存在与正式顶本不一致的标签、关系范畴、关系方向或属性；如有则先修正后再导出
