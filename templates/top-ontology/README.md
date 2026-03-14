# 顶层本体抽取规范说明

## 核心定位

这份模板的核心不仅仅“展示结构”，更是作为**业务本体抽取白名单与约束清单**。

对应文件：`templates/top-ontology/ai-dev-top-ontology-template.json`

抽取业务本体时必须遵守以下四件事：

1. 允许抽取哪些元类（`classmate`）
2. 每类元类抽取时必须包含哪些属性（`business_ontology_needed_properties_list`）
3. 关系连接必须符合顶层本体定义的 `source -> target` 合法连接规则（`relationships`）
4. 业务本体抽取出的关系类型必须从顶层本体规定的关系范畴中选择，也就是对应规则的 `relationtype` 列表

---

## 节点抽取规范（classmate）

`classmate[].id` 定义了业务本体可用的元类类型边界。

每个元类下的 `business_ontology_needed_properties_list` 用于约束抽取属性。
当前最小属性集：

1. `name`
2. `centent`
3. `description`

说明：

- `centent` 按当前模板字段约定保留。
- `centent` 的 `note` 已按每个元类分别定义“应抽取内容”。

---

## 关系抽取规范（relationships）

`relationships` 以 `source + target` 为规则主键。

每条规则定义：

1. `source`
2. `target`
3. `relationtype`（列表：允许的关系范畴）
4. `business_ontology_needed_relationship_properties_list`

关系属性规则当前只定义：`relation_name`。

`requried` 规则：

1. `business_object -> business_object`：`relation_name` 必填（`true`）
2. 其他 `source -> target`：`relation_name` 非必填（`false`）

---

## 抽取校验清单

输出业务本体前，至少检查：

1. 节点类型是否都在 `classmate[].id` 内
2. 节点属性是否满足该元类要求（`name/centent/description`）
3. 边的 `source -> target` 是否在 `relationships` 中有定义
4. 边的关系范畴是否在对应 `relationtype` 列表中
5. `business_object -> business_object` 的边是否填写 `relation_name`

---

## 一句话总结

这份模板用于明确“能抽什么、怎么抽、最少抽哪些字段”，用于稳定约束业务本体抽取质量。
