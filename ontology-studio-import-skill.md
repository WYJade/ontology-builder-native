---
name: ontology-studio-import
description: 生成可直接导入 OntologyStudio 的本体 JSON 包。用户只要提到“生成导入 OntologyStudio 的 JSON”“把领域知识整理成可导入本体包”“按 OntologyStudio 导入格式输出 JSON”“把对象/过程/能力/关系转成导入文件”“生成 ontology-studio import json”“relation_name”“多边关系”“同一对节点多条边”，就必须使用这个 skill。
---

# ontology-studio-import

用于把用户给出的领域信息整理成 OntologyStudio 当前导入功能可接受的 JSON 包。

在 `ontology-builder-native` 工作区内集成使用时，先读取根目录下的 `ontology-studio-export.md`，确认导出场景边界、Review 确认和落盘要求。

在 `ontology-builder-native` 工作区内，`ontology-work/outputs/top-ontology.json` 是导出包中 `ontology.top` 的唯一依据，必须严格遵守。
- 必须直接读取该文件生成 `ontology.top`
- 不允许根据 Neo4j 业务图自动推导、裁剪、重命名或重编码顶层本体
- 如果源图与正式顶本不一致，必须先报出 schema 漂移，而不是继续导出一个漂移后的顶本

注意：OntologyStudio 当前已支持“节点间多边协议”。
- 顶层边的 `type` 表示关系范畴
- 业务边的 `type` 也表示关系范畴
- 业务边的 `relation_name` 表示具体业务关系词

生成导入包时，必须兼容这一协议，不能再假设“同一对节点只能有一条边”。

不要自己发明格式。始终按 OntologyStudio 实际导入包结构输出：
- `meta`
- `ontology.top`
- `ontology.business`
- `cq`

必要时先读取 [import-package-spec.md](import-package-spec.md) 确认格式细节。

如果输入源是 Neo4j 库或 dump，且数据量较大，优先读取 [neo4j-export-workflow.md](neo4j-export-workflow.md)，并使用 `scripts/neo4j_to_studio_import.py --top-json ontology-work/outputs/top-ontology.json` 生成导入包，而不是手工在对话里拼完整 JSON。

## 什么时候使用

以下场景必须触发：
- 用户要求生成可导入 OntologyStudio 的 JSON
- 用户给了一批对象、流程、能力、关系，要求整理成导入文件
- 用户要把文档、表格、草稿、需求描述转成 OntologyStudio 导入包
- 用户明确提到 `meta`、`ontology.top`、`ontology.business`、`cq`、导入本体包、导出包兼容格式
- 用户给的是 Neo4j 数据库、Bolt 地址、Browser 地址、dump 文件，并要求转成 Studio 导入 JSON

以下场景不要用这个 skill：
- 用户要直接写入数据库或调用接口落库
- 用户要生成的是 Neo4j Cypher，而不是导入 JSON
- 用户要查询已有本体，而不是生成导入包

## 目标

产出一份“可直接被 OntologyStudio 导入功能读取”的 JSON 包，而不是仅给出建模建议。

如果用户信息不足，也要尽量产出一个结构合法、假设清晰标注的 JSON 草稿，并把缺失项单列说明。

## 工作流程

按以下顺序执行。

### 1. 识别输入材料

如果用户给的是 Neo4j 数据源：
- 先判断是否属于大规模图数据
- 大规模图数据优先走脚本导出，不要在对话里手写整包 JSON
- 必要时先生成或调整映射配置，再执行脚本
- 但脚本必须读取当前工作目录的 `ontology-work/outputs/top-ontology.json` 作为 `ontology.top` 的唯一来源


从用户输入中提取这些信息：
- 顶层对象元类
- 顶层过程元类
- 顶层能力元类
- 顶层关系
- 业务对象实例
- 业务过程实例
- 业务能力实例
- 业务关系
- 业务关系词（`relation_name`）
- CQ 树

如果用户没有显式区分“顶层”和“业务”，按下面规则推断：
- 描述“类型、类别、元类、模板、schema、字段约束”的，优先归为顶层
- 描述“具体实体、具体流程、实际能力、真实业务项”的，优先归为业务

### 2. 先建顶层，再建业务

不要直接从业务数据开始拼 JSON。

必须先明确顶层节点：
- `TopObject`
- `TopProcess`
- `TopCompetency`

然后再生成业务节点。业务节点的 `labels` 必须使用对应顶层节点的 `name`。

示例：
- 顶层对象元类 `Warehouse`
- 则业务仓库节点的 `labels` 必须是 `["Warehouse"]`

### 3. 严格遵守映射规则

顶层节点固定映射：
- `TopObject` -> `node_type: top_object`
- `TopProcess` -> `node_type: top_process`
- `TopCompetency` -> `node_type: top_competency`

业务节点固定映射：
- 顶层对象元类对应的业务节点 -> `node_type: business_object`
- 顶层过程元类对应的业务节点 -> `node_type: business_process`
- 顶层能力元类对应的业务节点 -> `node_type: business_competency`

不要混用。

### 4. 处理属性

顶层节点：
- `custom_properties` 使用数组形式
- 每项至少包含 `attribute`
- 可选包含 `value`，但通常顶层只需要 `attribute`

业务节点：
- 不要把业务自定义字段塞进 `custom_properties`
- 应直接展开为真实属性键
- 例如顶层定义了 `category`、`capacity`，业务节点就直接写：
  - `"category": "冷库"`
  - `"capacity": 5000`

### 5. 处理 UUID 和 version_id

导入时系统会重建 UUID 并覆盖 `version_id`，但导入包里仍然必须提供可用值。

因此：
- 每个节点都生成 UUID
- 每条关系都生成 UUID
- 节点和关系端点里都保留 `uuid`
- 可以统一填一个占位 `version_id`，推荐 `"imported"`

不要省略这些字段。

### 6. 构造关系

每条关系都必须包含：
- `uuid`
- `type`
- `description`
- `start`
- `end`

其中：
- 顶层关系：`type` 表示关系范畴；不要生成 `relation_name`
- 业务关系：`type` 表示引用的关系范畴；`relation_name` 表示业务上的具体关系词

当用户材料里出现“管理”“负责”“供给”“协同”“触发”“依赖”等具体关系词时：
- 先抽象出一个顶层关系范畴作为 `type`
- 再把业务具体关系词写入 `relation_name`

示例：
- 顶层边：`Supplier -[ASSOCIATED_WITH]-> Warehouse`
- 业务边1：`供应商A -[ASSOCIATED_WITH {relation_name: "上游供给"}]-> 华东仓`
- 业务边2：`供应商A -[ASSOCIATED_WITH {relation_name: "应急补货"}]-> 华东仓`

关系端点必须引用包内已存在节点的 UUID。

不要生成悬挂关系。

不要再使用旧假设“同一方向上两个节点之间只能有一条边”。

当前推荐按以下唯一性生成：
- 顶层关系唯一键：`start + end + type`
- 业务关系唯一键：`start + end + type + relation_name`

如果出现同一对业务节点之间的多条边：
- 允许存在
- 但它们的 `relation_name` 必须不同

如果用户没有明确给出业务关系词，但明显存在多条业务边需求：
- 必须为每条边补出清晰、可区分的 `relation_name`
- 并在输出前的极短说明里标注这是建模假设

如果用户只给了单条业务边，且没有关系词：
- 为兼容旧数据，可以省略 `relation_name`
- 但优先仍建议补一个最贴切的 `relation_name`

### 7. 处理 CQ

如果用户提供了能力问句、问题树、问题分解结构，则生成：
- `cq.items`

CQ 必须是树结构：
- 根节点 `parent_cq_id` 视为 `0`
- 每个节点包含 `id`
- 每个节点包含 `content`
- 子节点放在 `children`

如果用户没提供 CQ，则输出：

```json
{
  "cq": {
    "items": []
  }
}
```

### 8. 输出前自检

最终输出前，逐项检查：
- 节点 `name` 在同一包中是否唯一
- 每个业务节点是否能找到对应顶层元类
- 每个业务节点的 `labels` 是否等于对应顶层元类的 `name`
- `node_type` 是否与节点层级一致
- 所有关系统计端点 UUID 是否都能映射到节点
- 顶层关系是否满足 `start + end + type` 唯一
- 业务关系是否满足 `start + end + type + relation_name` 唯一
- 若同一对业务节点存在多条边，是否都绑定到同一个顶层关系范畴 `type`
- JSON 顶层结构是否完整

若发现不一致，先修正再输出。

## Neo4j 大图专用策略

当源数据在 Neo4j 中，且节点或关系较多时：
- 优先使用 `scripts/neo4j_to_studio_import.py`
- 必须显式传入 `--top-json ontology-work/outputs/top-ontology.json`
- 先根据标签、关系类型准备配置文件
- 先导出 JSON 文件，再把文件路径、统计信息、关键建模假设返回给用户
- 不要把超大 JSON 正文直接塞进聊天输出

脚本默认支持：
- 自动扫描节点/关系
- 直接复用正式顶本 JSON 生成 `ontology.top`
- 保留业务边 `relation_name`
- 自动处理重复业务边键冲突

具体参数和配置字段见：
- [neo4j-export-workflow.md](neo4j-export-workflow.md)
- [neo4j-export-config-example.json](neo4j-export-config-example.json)

## 输出要求

默认直接输出 JSON，不要夹杂大段解释文字。

如果用户没有要求“只要 JSON”，则在 JSON 前给一个极短说明：
- 建模假设
- 缺失信息
- 是否包含 CQ

## 输出模板

默认输出为以下结构：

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

## UUID 规则

如果只是生成导入包草稿，直接使用标准 UUID v4 字符串。

不要使用以下伪值：
- `"1"`
- `"uuid-1"`
- `"todo"`
- 空字符串

## 建模规则

- 顶层节点 `name` 是业务节点的 label 来源
- 顶层中，同一方向上，同一对节点之间不要重复生成同类型关系
- 业务中，同一方向上，同一对节点之间允许多条关系，但不要重复生成同一 `type + relation_name`
- 用户没给清楚关系方向时，必须根据语义选一个最合理方向，并在说明中标注
- 若某个对象/过程存在明确能力支持关系，优先补出对应能力元类和能力实体
- 用户给的是具体业务关系词时，不要直接把这些词无脑塞进顶层 `type`；应优先抽象为关系范畴 `type`，并把原词保留到业务边 `relation_name`

## 生成策略

当用户给的是自然语言材料，而不是结构化表格时：
- 先抽取候选元类
- 再抽取实例
- 再补关系
- 最后补 CQ

当用户给的是表格或清单时：
- 先按“类型定义”和“实例数据”拆分
- 无法拆分时，不要臆造过多业务实例；宁可只输出顶层和少量明确实例

## 禁止事项

- 不要输出 OntologyStudio 当前导入格式之外的自定义字段层级
- 不要把业务节点的扩展字段放进 `custom_properties`
- 不要让业务节点的 label 继续使用 `TopObject`、`TopProcess`、`TopCompetency`
- 不要省略 `cq`
- 不要生成引用不存在节点的关系

## 参考

格式与规则参考：
- [import-package-spec.md](import-package-spec.md)
