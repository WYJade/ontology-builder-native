# Business Ontology Validation

当前仓库用于维护 `ontology-builder-native` skill，本次会话未执行实际业务本体验证。

- 状态：占位文件
- 用途：记录真实建模 session 中的业务本体交付前校验结果
- 脚本：`scripts/validate_business_ontology.py`
- 输入：`ontology-work/state/business-ontology-validation-input.json`
- 约束源：`ontology-work/state/top-ontology-constraints.json`
- 必检项：
  - 节点类型是否全部来自 `ontology-work/state/top-ontology-constraints.json`
  - 关系范畴和方向是否符合顶层本体
  - 最小属性约束是否满足
  - Neo4j 中是否误写入顶层节点或顶层到业务本体的边
- 交付门槛：只有校验通过，业务本体才能进入用户验收
