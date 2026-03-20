# OntologyStudio Import Package Spec

导入包 JSON 格式定义，与 `OntologyStuido` 的导入接口对齐。

## 外层结构

```json
{
  "meta": {
    "format_version": "2.0",
    "exported_at": "2026-03-20T00:00:00+00:00",
    "source": {
      "ontology_base_id": "generated",
      "effective_version_id": "generated"
    }
  },
  "ontology": {
    "top": { /* 顶本 JSON 原文，classmate 格式 */ },
    "business": {
      "nodes": [],
      "relationships": []
    }
  },
  "cq": { "items": [] }
}
```

## ontology.top

直接使用顶本 JSON 文件原文内容，平台通过 `compile_top_ontology` 自行解析。格式示例：

```json
{
  "meta": { "ontology_name": "...", "version": "..." },
  "classmate": [
    {
      "name": "BusinessObject",
      "description": "...",
      "business_ontology_properties_list": [
        { "property_key": "name", "note": "Required; string." },
        { "property_key": "description", "note": "Required; string." },
        { "property_key": "content", "note": "Required; string." }
      ]
    }
  ],
  "relationships": [
    {
      "source": "BusinessProcess",
      "target": "BusinessObject",
      "relationtype": ["action"],
      "description": "...",
      "business_ontology_relationship_properties_list": [
        { "property_key": "relation_name", "required": true }
      ]
    }
  ]
}
```

不可从 Neo4j 业务图反推、裁剪或重编码顶本。

## 业务节点

```json
{
  "id": "4:b25db7b4-...:35",
  "labels": ["BusinessObject"],
  "properties": {
    "name": "入库单",
    "description": "...",
    "content": "..."
  }
}
```

- `id`：包内唯一标识，平台导入时会重新生成 uuid
- `labels[0]`：必须等于顶本 `classmate[].name`
- `properties`：只包含顶本 `business_ontology_properties_list`  不输出 `uuid`、`node_type`、`version_id`、`custom_properties`

## 业务关系

```json
{
  "id": "rel-001",
  "type": "action",
  "relation_name": "创建入库单",
  "description": "...",
  "start": { "id": "node-001", "name": "创建入库" },
  "end": { "id": "node-002", "name": "入库单" }
}
```

- `type`：关系范畴，必须在顶本 `relationships[].relationtype` 中声明
- `relation_name`：具体业务关系词
- `start`/`end`：端点 `id` 必须映射到包内节点
- 平台校验方向：`StartLabel|type|EndLabel` 必须在顶本 `relationships` 中有对应声明
- 业务关系唯一键：`start.id + end.id + type + relation_name`

## CQ

```json
{
  "cq": {
    "items": [
      { "id": 1, "content": "如何定位入库延迟的根因？", "parent_cq_id": 0, "children": [] }
    ]
  }
}
```
