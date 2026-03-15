# 顶层本体抽取规范说明

## 核心定位

这份模板的核心不仅仅“展示结构”，更是作为**业务本体抽取白名单与约束清单**。

对应文件：`templates/top-ontology/ai-dev-top-ontology-template.json`

抽取业务本体时必须遵守以下四件事：

1. 允许抽取哪些元类（`classmate`）
2. 每类元类抽取时必须包含哪些属性（`business_ontology_properties_list`）
3. 关系连接必须符合顶层本体定义的 `source -> target` 合法连接规则（`relationships`）
4. 业务本体抽取出的关系类型必须从顶层本体规定的关系范畴中选择，也就是对应规则的 `relationtype` 列表

---

## 节点抽取规范（classmate）

`classmate[].id` 定义了业务本体可用的元类类型边界。

`classmate[].name` 作为元类展示名称，必须使用无空格命名，不允许出现空格。

每个元类下的 `business_ontology_properties_list` 用于约束抽取属性。
属性定义项使用统一结构：`property_key + note`。
当前模板中的属性清单均包含以下三个属性项：

1. `name`
2. `description`
3. `content`

当前模板通过 `note` 文本说明这些属性的约束语义，当前内容为：

- `name`：必填字符串。用于业务语义下的规范名称，不是技术 ID、路径或表名。
- `description`：必填字符串。用于定义语义边界与业务定义，不重复 `name`，不展开流程步骤。
- `content`：必填字符串。按元类提取核心业务语义内容。

---

## 关系抽取规范（relationships）

`relationships` 中的每一项表示一条合法的 `source -> target` 关系规则。

每条规则定义：

1. `source`
2. `target`
3. `relationtype`（列表：允许的关系范畴）
4. `business_ontology_relationship_properties_list`
5. 关系属性定义项结构：`property_key + required`

关系属性规则当前仅在 `business_object -> business_object` 上定义：`relation_name`。

`required` 规则：

1. `business_object -> business_object`：`relation_name` 必填（`true`）
2. 其他 `source -> target`：不定义 `relation_name`（关系属性列表为空）

---

## 抽取校验清单

输出业务本体前，至少检查：

1. 节点类型是否都在 `classmate[].id` 内
2. 节点属性是否覆盖该元类当前模板定义的属性项（`name/description/content`），并满足各属性 `note` 中描述的约束
3. 边的 `source -> target` 是否在 `relationships` 中有定义
4. 边的关系范畴是否在对应 `relationtype` 列表中
5. `business_object -> business_object` 的边是否填写 `relation_name`

---

## 一句话总结

这份模板用于明确“能抽什么、怎么抽、最少抽哪些字段”，用于稳定约束业务本体抽取质量。
