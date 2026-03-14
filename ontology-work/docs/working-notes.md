# Working Notes

## 2026-03-14

- 场景：skill 维护
- 用户诉求：修正 `ontology-builder-native` 在测试时跳过信息收集、直接生成顶层本体的问题，确保生成前先按类别逐轮确认信息。
- 当前处理：补强 `SKILL.md`、`AGENTS.md`、`workdir-spec.md`、`skill-intent.md` 和 `evals/evals.json`，新增“顶层本体生成前门禁”，并把“用户直接要求构建顶层本体但信息未补齐”改成显式回归样例。
- 关键变化：`active_workspace` 不再被视为可直接跳过提问；若当前恢复的是 `skill-maintenance` 等非建模状态，也不能直接当作 onboarding 已完成；顶层本体生成前至少确认目标类型、行业 / 领域、流程差异、材料清单四类信息；Neo4j 方案仍可延后到业务本体阶段前补齐。
- 当前工作区状态：`active_workspace`
- 当前是否已绑定 Neo4j 实例：未绑定；当前仓库仅用于维护 skill 规则
- 当前业务本体验证状态：`not_started`
- 下一步：运行对话回归，重点验证 eval 6 会先追问行业 / 领域，而不是直接输出顶层本体草案。

- 场景：skill 维护
- 用户诉求：扫描当前工程并调整核心规则，使顶层本体只保存为 JSON、不进入 Neo4j，Neo4j 中禁止顶层本体与业务本体连边，并为业务本体增加交付前校验机制。
- 当前处理：重写 `SKILL.md`、`AGENTS.md`、`workdir-spec.md`、`skill-intent.md` 和 `evals/evals.json`，同步更新顶层 / 业务模板、状态文件、连接说明与占位产物，并新增 `ontology-work/docs/business-ontology-validation.md`。
- 关键变化：默认存储模式改为 `top-json / business-neo4j`；顶层本体正式结果固定写入 `ontology-work/outputs/top-ontology.json`；业务本体进入用户验收前必须完成顶层约束校验；Neo4j 中禁止顶层节点和顶层到业务本体的边。
- 当前工作区状态：`active_workspace`
- 当前是否已绑定 Neo4j 实例：未绑定；当前仓库仅用于维护 skill 规则
- 当前业务本体验证状态：`not_started`，已补充验证报告文件规范
- 下一步：复查是否还有残留的“顶层本体写入 Neo4j”或“业务本体无需校验即可交付”的旧口径。

- 追加维护：引入 `scripts/compile_top_constraints.py` 和 `scripts/validate_business_ontology.py`，把顶层规则编译为 `ontology-work/state/top-ontology-constraints.json`，并要求业务本体每次先生成 `business-ontology-validation-input.json`，再输出 `business-ontology-validation.json` 和 Markdown 报告。
- 追加目标：避免业务本体在大上下文后期继续依赖聊天记忆规则，改为强制读取约束文件并通过脚本门禁。

## 2026-03-13

- 场景：skill 维护
- 用户诉求：把 `ontology-studio-import` 作为低耦合模块整合到当前 `ontology-builder-native` skill 中，并确保只有命中模块触发条件时才进入导出流程，且导出前必须先确认 Review 已通过。
- 当前处理：新增 `modules/ontology-studio-import/` 独立目录，引入原始 `SKILL.md`、`references/`、`scripts/`，增加 `INTEGRATION.md` 作为桥接层，并同步更新主 `SKILL.md`、`AGENTS.md`、`skill-intent.md`、`workdir-spec.md` 与 `evals/evals.json`。
- 关键变化：普通 `top-ontology.json` / `business-ontology.json` 快照导出继续走主 skill；只有命中 OntologyStudio 导入包场景时才切换到模块；开始导出前必须先询问“请确认所有数据已经Review通过并可以进行导出。”
- 当前工作区状态：`active_workspace`
- 当前是否已绑定 Neo4j 实例：未绑定；当前仓库仅用于维护 skill 规则
- 下一步：复核模块位置、路径示例和评测断言，确认模块边界与落盘约定一致。

## 2026-03-12

- 场景：skill 维护
- 用户诉求：修复 `ontology-builder-native` 中顶层本体和业务本体生成后的确认闭环，补上本地 Neo4j 导入确认、自然语言 / 手工调整、调整完成后导回工作目录，以及业务本体生成前必须指定业务流程。
- 当前处理：更新 `SKILL.md`、`workdir-spec.md`、`skill-intent.md` 和 `evals/evals.json`，并创建标准 `ontology-work/` 骨架。
- 下一步：复核变更内容，确认文档和评测样例一致。

- 场景：skill 维护
- 用户诉求：优化 onboarding 提问节奏、精简 `AGENTS.md`、改为 Neo4j-first，并补充新工作区一目录一 Neo4j 实例初始化规则。
- 当前处理：重写 `AGENTS.md`、`SKILL.md`、`skill-intent.md`、`workdir-spec.md`、`evals/evals.json`，并同步更新模板说明，使规则、评测和工作目录规范一致。
- 关键变化：onboarding 改为每轮只追问一个类别；默认正式存储切换为 Neo4j；`outputs/*.json` 改为显式导出；新工作区默认先绑定专用 Neo4j 实例或 Docker 容器。
- 当前工作区状态：`active_workspace`
- 当前是否已绑定 Neo4j 实例：未绑定；当前仓库仅用于维护 skill 规则
- 下一步：复核文件一致性，确认没有残留的 JSON-first 或多类别追问规则。
