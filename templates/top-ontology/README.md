# 顶层本体模板格式规范

## 核心定位

这份模板既是顶层本体的结构定义，也是**业务本体抽取的白名单与约束清单**。

对应文件：`templates/top-ontology/ai-dev-top-ontology-template.json`

抽取业务本体时必须遵守以下四件事：

1. 允许抽取哪些元类（`classmate`）
2. 每类元类抽取时必须包含哪些属性（`business_ontology_properties_list`）
3. 关系连接必须符合顶层本体定义的 `source -> target` 合法连接规则（`relationships`）
4. 业务本体抽取出的关系类型必须从顶层本体规定的关系范畴中选择，也就是对应规则的 `relationtype` 列表

---

## 根结构

```json
{
  "classmate": [],
  "relationships": []
}
```

---

## 元类格式（classmate）

每个元类包含以下字段：

- `id`：稳定标识符，作为标准引用键
- `name`：元类显示名称，必须非空，无空格
- `description`：元类语义描述
- `business_ontology_properties_list`：该元类实例允许的业务属性列表

属性定义项使用统一结构：`property_key + required + note`

- `property_key`（字符串）：属性名
- `required`（布尔值）：该属性对实例是否必填
- `note`（字符串）：属性的语义约束说明

### 系统必须属性

每个元类的 `business_ontology_properties_list` 必须包含：

- `name`（required: true）
- `description`（required: true）
- 不得包含 `version_id`

其余属性为业务自定义，按需添加。

### 示例

```json
{
  "id": "business_object",
  "name": "BusinessObject",
  "description": "Business semantic subject directly processed by the system.",
  "business_ontology_properties_list": [
    {
      "property_key": "name",
      "required": true,
      "note": "Canonical business name used for display and reference."
    },
    {
      "property_key": "description",
      "required": true,
      "note": "Defines the semantic boundary and business definition of the node."
    },
    {
      "property_key": "content",
      "required": false,
      "note": "Capture the main semantic details of the node when needed."
    }
  ]
}
```

---

## 关系格式（relationships）

每条关系包含以下字段：

- `source`：源类引用（推荐使用元类 `id`）
- `target`：目标类引用（推荐使用元类 `id`）
- `relationtype`：允许的关系类型列表
- `description`：关系的语义说明
- `business_ontology_relationship_properties_list`：可选的业务侧关系属性

关系属性定义项结构：`property_key + required`

### 示例

```json
{
  "source": "business_process",
  "target": "business_object",
  "relationtype": ["action"],
  "description": "A business process acts on a business object.",
  "business_ontology_relationship_properties_list": []
}
```

---

## 抽取校验清单

输出业务本体前，至少检查：

1. 节点类型是否都在 `classmate[].name` 内
2. 节点属性是否满足 `required` 约束及 `note` 中描述的语义要求
3. 边的 `source -> target` 是否在 `relationships` 中有定义
4. 边的关系范畴是否在对应 `relationtype` 列表中

---

## 一句话总结

这份模板用于明确"能抽什么、怎么抽、最少抽哪些字段"，用于稳定约束业务本体抽取质量。
