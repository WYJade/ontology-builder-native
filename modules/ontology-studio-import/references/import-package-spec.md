# OntologyStudio Import Package Spec

本文件总结自当前代码实现，目标是帮助 skill 生成与 OntologyStudio 导入功能兼容的 JSON 包。

## 外层结构

导入功能读取的 JSON 包结构如下：

```json
{
  "meta": {
    "format_version": "1.0",
    "exported_at": "2026-03-08T00:00:00Z",
    "source": {
      "ontology_base_id": "generated",
      "effective_version_id": "generated",
      "ontology_base_name": "GeneratedOntology"
    }
  },
  "ontology": {
    "top": {
      "nodes": [],
      "relationships": []
    },
    "business": {
      "nodes": [],
      "relationships": []
    }
  },
  "cq": {
    "items": []
  }
}
```

说明：
- 前端上传文件后，直接 `JSON.parse` 并把整个对象作为 `package` 传给后端
- 后端导入逻辑读取 `package.ontology.top`、`package.ontology.business`、`package.cq`
- `meta` 主要用于来源信息展示，其中 `meta.source.ontology_base_name` 会影响导入任务里的显示名称

## 顶层节点

顶层节点格式：

```json
{
  "labels": ["TopObject"],
  "properties": {
    "uuid": "9de7b1c0-2ca2-4d89-9c43-55a8b5d4d4fa",
    "name": "Warehouse",
    "node_type": "top_object",
    "description": "仓库对象元类",
    "custom_properties": [
      { "attribute": "code" },
      { "attribute": "capacity" }
    ],
    "version_id": "imported"
  }
}
```

固定规则：
- `labels` 只能是 `TopObject`、`TopProcess`、`TopCompetency`
- `properties.node_type` 必须分别对应：
  - `TopObject` -> `top_object`
  - `TopProcess` -> `top_process`
  - `TopCompetency` -> `top_competency`

## 业务节点

业务节点格式：

```json
{
  "labels": ["Warehouse"],
  "properties": {
    "uuid": "94f19ca2-5122-4ccc-a9cf-34b3ca674932",
    "name": "华东一号仓",
    "node_type": "business_object",
    "description": "实际业务仓库",
    "code": "WH-EAST-001",
    "capacity": 5000,
    "version_id": "imported"
  }
}
```

关键规则：
- 业务节点的 `labels` 必须等于其对应顶层元类的 `name`
- 业务节点 `node_type` 取值只能是：
  - `business_object`
  - `business_process`
  - `business_competency`
- 业务节点扩展属性直接平铺到 `properties`
- 导出时业务节点通常不会保留 `custom_properties`；导入时也不要求把动态属性包装为 `custom_properties`

## 关系

顶层关系与业务关系的结构基本一致，但业务关系支持 `relation_name`：

顶层关系示例：

```json
{
  "uuid": "9b14151e-8011-48c1-85af-c0ce34f43f4a",
  "type": "LOCATED_IN",
  "description": "仓位位于仓库中",
  "start": {
    "labels": ["Location"],
    "properties": {
      "uuid": "start-node-uuid",
      "name": "Location",
      "version_id": "imported"
    }
  },
  "end": {
    "labels": ["Warehouse"],
    "properties": {
      "uuid": "end-node-uuid",
      "name": "Warehouse",
      "version_id": "imported"
    }
  }
}
```

业务关系示例：

```json
{
  "uuid": "9b14151e-8011-48c1-85af-c0ce34f43f4a",
  "type": "LOCATED_IN",
  "relation_name": "实际驻留",
  "description": "A-01 实际驻留在华东一号仓",
  "start": {
    "labels": ["Location"],
    "properties": {
      "uuid": "start-node-uuid",
      "name": "A-01",
      "version_id": "imported"
    }
  },
  "end": {
    "labels": ["Warehouse"],
    "properties": {
      "uuid": "end-node-uuid",
      "name": "华东一号仓",
      "version_id": "imported"
    }
  }
}
```

关键规则：
- `start.properties.uuid` 和 `end.properties.uuid` 必须能映射到包内某个节点
- 导入时系统会重建关系 UUID，但导入包里仍然要给出 UUID
- 顶层关系的 `type` 表示关系范畴，不需要 `relation_name`
- 业务关系的 `type` 也表示关系范畴，需受顶层边约束
- 业务关系的 `relation_name` 表示具体业务关系词，用于支持同一对节点之间的多条业务边
- 顶层关系唯一键：同一 `start + end + type` 只允许一条边
- 业务关系唯一键：同一 `start + end + type + relation_name` 只允许一条边
- 兼容旧数据时，如果业务边缺失 `relation_name`，读取与匹配时会回退按 `type` 处理；但新生成导入包应优先填写 `relation_name`

## CQ

CQ 采用树结构：

```json
{
  "cq": {
    "items": [
      {
        "id": 1,
        "content": "如何定位入库延迟的根因？",
        "parent_cq_id": 0,
        "children": [
          {
            "id": 2,
            "content": "延迟是否发生在收货环节？",
            "parent_cq_id": 1,
            "children": []
          }
        ]
      }
    ]
  }
}
```

关键规则：
- 每个 CQ 节点都要有正整数 `id`
- 每个 CQ 节点都要有 `content`
- 子节点通过 `children` 嵌套
- 根节点的 `parent_cq_id` 视为 `0`

## 推荐生成约定

为了稳定生成导入包，建议采用以下约定：
- `meta.format_version` 固定为 `1.0`
- `meta.exported_at` 使用 ISO 8601 UTC 时间
- `meta.source.ontology_base_id`、`effective_version_id` 在没有真实来源时可填 `"generated"`
- `version_id` 在没有真实目标版本时统一填 `"imported"`

## 校验清单

输出前至少校验：
- JSON 可解析
- `ontology.top.nodes`、`ontology.top.relationships`、`ontology.business.nodes`、`ontology.business.relationships`、`cq.items` 都存在
- 每个节点都有 `labels` 和 `properties.uuid`
- 每个关系都能在节点列表中找到对应端点 UUID
- 每个业务节点都存在对应顶层元类
- 同一本包中节点 `name` 不重复
- 顶层关系满足 `start + end + type` 唯一
- 业务关系满足 `start + end + type + relation_name` 唯一
- 若同一对业务节点存在多条边，这些边应共享合法的顶层关系范畴 `type`，并通过不同 `relation_name` 区分
