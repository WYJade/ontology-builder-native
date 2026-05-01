# OntologyStudio 导入后严格校验差异记录

## 背景

本地 ontology-builder-native 生成的 Neo4j 业务本体可以通过本地校验，并成功导入 OntologyStudio；但在 Studio chat 频道执行线上 `valid` 校验时，可能发现顶本和业务本体不对齐。

本记录只描述当前发现的原因，不修改任何校验或导入逻辑。

## 结论

问题不是“本地完全没有校验”，也不是“CLI 导入前完全不校验”。

当前链路存在三层差异：

1. 本地 `neo4j validate` 会校验 Neo4j 图是否符合本地顶本约束。
2. 本地 `neo4j export-import-json` 会在导出 OntologyStudio import JSON 时再次按顶本约束转换和检查。
3. Studio 导入成功后，没有自动调用线上 strict business validation 作为导入完成前的最终兜底。

因此，“导入成功”目前只代表 import package 被写入线上本体库，不等价于线上 `valid` 一定通过。

## 已确认的代码链路

本地 Neo4j 校验：

- `scripts/validate_neo4j_business_ontology.py`
- 校验内容包括：
  - 节点 label 是否在顶本声明中
  - 每个节点是否只有一个顶本业务 label
  - 节点必填属性和未声明属性
  - 关系类型是否在顶本声明中
  - 关系方向是否匹配顶本规则
  - 关系属性是否符合顶本规则

本地导出 import JSON：

- `scripts/neo4j_to_studio_import.py`
- 会解析顶本约束并转换 Neo4j 图。
- 默认非 strict 模式下，缺失必填属性的节点可能 warn 后跳过，而不是直接失败。

Studio Builder API 上传：

- `scripts/import_ontology_to_studio.py`
- 上传 import JSON 并轮询导入任务。
- 该脚本本身不做业务语义校验。

Studio 接口层导入编排：

- `ontology-studio/services/ontology_import_orchestration_service.py`
- `ontology-studio/services/ontology_service/ontology_transfer_service.py`
- 负责创建本体库、创建版本、调用 ontology-service import stream。
- 当前没有在导入完成前调用 strict business validation。

ontology-service 导入：

- `ontology-service/services/ontology_transfer_service.py`
- 导入时会编译顶本、转换业务节点和关系，然后写入 Neo4j。
- 其中业务节点会被自动补充平台内部字段 `node_type`。

线上 strict validation：

- `ontology-service/services/ontology_business_validation_service.py`
- `ontology-service/adapters/neo4j_adapter.py::validate_business_constraints`
- 校验内容比导入写入更严格，包括：
  - 未声明业务类型
  - 缺失必填属性
  - 未声明属性
  - 关系规则不匹配
  - 关系必填属性缺失
  - 重复业务节点名称
  - 关系端点错误

## 当前风险点

### 1. 导入后没有自动 strict valid

导入流程只要写入成功，就会标记 import task 成功；没有在成功前执行线上 strict validation。

结果是：线上本体库可能已经创建完成，但后续 chat `valid` 才发现阻塞问题。

### 2. 服务端导入会新增 `node_type`

ontology-service 导入业务节点时会自动写入 `node_type`。

但线上 strict validation 的允许属性集合默认是：

- `id`
- `uuid`
- `version_id`
- 顶本声明的业务属性

如果 `node_type` 没被 strict validation 当作平台内部字段放行，就可能被判定为“未声明属性”。

### 3. 本地导出默认不是严格失败

`neo4j export-import-json` 默认非 strict。

当节点缺少必填属性时，当前行为可能是 warn 并跳过节点，而不是中断导出。

这会造成两个问题：

- 本地 Neo4j 图通过某些阶段后，导出的线上包与本地原始图不完全一致。
- 被跳过节点关联的关系也可能随之减少，影响线上数据完整性。

## 暂不修改的事项

本记录不修改以下内容：

- 本地 Neo4j 校验规则
- 本地 export-import-json strict 策略
- Studio Builder API 导入接口
- ontology-service 导入逻辑
- 线上 strict validation 规则

## 后续建议

后续如果要修，应优先讨论以下方向：

1. 导入任务成功前，自动执行线上 strict business validation。
2. 明确 `node_type` 是否属于平台内部字段，并让导入和 strict validation 规则一致。
3. `neo4j export-import-json` 是否默认启用 strict，或至少在非 strict 跳过节点时输出更强的风险提示。
4. CLI 是否增加“导入后 valid”命令，让本地流程能直接拉取线上 strict validation 结果。
