# Working Notes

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
