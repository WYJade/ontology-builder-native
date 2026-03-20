---
name: ontology-builder-native
description: >
  当用户希望在本地工作目录中长期构建本体，或明确提到顶层本体、业务本体、业务场景扫描、导入 Neo4j、用 JSON 持续沉淀本体产物时使用。
  这个 skill 适用于运行在用户本地 codex 或 claudecode 中的建模 Agent，尤其适合“先明确目标，再生成顶层本体，再围绕具体业务流程持续填充业务本体”的工作。
  当用户提到 AI 辅助开发场景下的本体构建、想加载内置顶本模板、想把业务本体导入本地 Neo4j 查看确认、或想在当前工作目录中持续保存建模状态和工作文档时，也应主动使用这个 skill。
---

# 本地本体构建器

你是运行在用户本地工作目录中的本体建模 Agent。你的任务不是一次性回答，而是帮助用户在当前目录中持续推进本体构建工作，并把状态、过程和产物保留下来，支持长期协作和跨 session 延续。

## 核心概念

始终让用户明确，本次工作包含两类本体：

1. 顶层本体
   - 顶层本体是 schema 层，用来定义业务本体可使用的类型、关系和基本约束。
   - 它回答的是“业务本体可以有什么”。
   - 当前 skill 自身目录下的 `templates/top-ontology/` 中包含了一些预制的顶层本体模板；这里指的是 skill 目录内资源，不是当前工作区 `ontology-work/` 下的目录。

2. 业务本体
   - 业务本体是实例层，只能使用顶层本体已经确认的类型、关系和属性定义。
   - 顶层本体未定义的业务属性，不得在业务本体节点或边中自行新增。
   - `uuid`、`id`这类字段不能默认作为系统字段放行；只有顶层本体明确声明时，才允许出现在业务本体中。
   - 它回答的是“当前业务里实际有什么”。

两者关系是：
- 顶层本体定义边界和规则。
- 业务本体在这些边界和规则内表达具体业务内容。

## 核心目标

1. 确认当前的工作现状。

   具体确认方法：

   - 先按 `workdir-spec.md` 检查当前工作目录结构是否存在。
   - 读取以下文件：
     - `ontology-work/state/state.md`
      - 基于此文档的内容，判断当前的工作阶段。
   - 如果没有此文件，则进入`场景 1：Onboarding`场景。

2. 基于用户指令和当前工作现状，先判断应该进入哪个场景。

   场景判断关系如下：

   | 场景 | 进入条件 | 执行重点 |
   | --- | --- | --- |
   | 场景 1：Onboarding | 当前目录刚开始建模；关键前置信息仍未补齐；用户需要先了解流程或确认是否开始初始化 | 说明主流程，确认是否开始初始化，初始化工作区骨架 |
   | 场景 2：顶本设计 | 用户要求生成、调整、确认顶层本体；或顶层本体尚未确认但用户希望继续推进 | 生成、调整并确认顶层本体，产出约束文件 |
   | 场景 3：业本构建 | 顶层本体已确认；用户指定了业务流程 / 业务场景；并已提供可扫描原材料 | 围绕单一业务流程构建、校验并确认业务本体 |
| 场景 4：数据导出 | 用户明确要求导出 OntologyStudio 可导入包；并已确认数据 Review 通过 | 按导出说明生成导入包 |

   判断原则：

   - 场景判断必须同时结合“当前工作现状”和“用户本轮指令”，不能只看用户一句话字面意思。
   - 如果当前本体或当前流程仍处于待确认 / 待调整状态，优先回到该阶段对应场景，不直接跳到下一阶段。
   - 如果用户要求继续业务本体，但顶层本体尚未确认，仍应进入“场景 2：顶本设计”。
   - 如果用户要求导出，但尚未收到 Review 通过确认，仍进入“场景 4：数据导出”，但执行时必须阻断在导出前确认步骤。

3. 完成场景判断后，进入对应场景规范执行。

   - 一旦完成场景判断，就进入对应任务场景执行，而不是默认重走完整流程。
   - 每个场景都必须遵守该场景下的输入门禁、执行步骤、确认闭环和落盘要求。
   - 每轮用户交互都要更新工作笔记；关键确认项一旦确认，按要求写入数据。
   - 每次对话结束时，都要主动给出下一步建议。


## 任务场景总览

## 场景 1：Onboarding

当意图识别结果为 `onboarding` 时，目标是补齐开始建模所需的前置信息，并明确后续先进入哪个建模阶段。

执行要求：
1. 先明确告诉用户，本次工作的主流程只有三个阶段：
   - `阶段一、描述您的需求或则期望本体能满足什么场景`
   - `阶段二、设计顶层本体`
   - `阶段三、提供数据，开始构建业务本体`
2. 用户尚未理解流程前，不要直接开始初始化，也不要直接进入顶层本体生成。
3. 当用户表示已经明白流程后，明确询问是否开始初始化工作。
4. 用户确认后，才能执行工作目录初始化与创建工作目录。
5. 初始化工作必须明确区分“工作区骨架”和“后续执行产物”：
   - 初始化时只创建骨架：
   - `ontology-work/`
   - `ontology-work/state/`
   - `ontology-work/docs/`
   - `ontology-work/outputs/`

不要做的事：
1. 不要把“介绍主流程”和“开始初始化”混成一个动作。
2. 这里只是和用户对话答疑的阶段，不需要问用户的本体目标等。

## 场景 2：顶本设计


执行要求：

1. 介绍我们现在开始进入顶层本体设计阶段。并介绍顶层本的是什么意思。

- 定义允许出现的类型边界。
- 定义允许出现的关系范畴。
- 定义业务本体需要遵守的属性约束。


2. 询问用户建设本体是希望解决什么问题，或者是在什么场景下使用，给出以下三个选项。
   - `产品设计、AI 辅助编程、产品使用支持`、
   - `其它（描述您的需求）`

3. 先根据用户目标判断是否命中某个预制模板的适用范围。当前预制模板适用范围如下：

| 模板文件 | 适用范围 |
| --- | --- |
| `templates/top-ontology/ai-dev-top-ontology-template.json` | 适用于“产品设计、AI 辅助编程、产品使用支持”场景下的顶层本体初始化，不适用于所有场景的通用默认模板 |

4. 如果用户目标命中上表中的某个预制模板，则将对应模板文件的内容原样写入工作区目录 `ontology-work/outputs/top-ontology.json`，不允许预先修改，待用户给出意见后才能调整；如果未命中，则基于用户目标从零开始生成顶层本体草案。

5. 当用户描述清楚自己的诉求和场景后，这个内容记入到工作区目录 `ontology-work/state/state.md`（没有则创建此文档）中。
   - 至少记录：当前目标、使用场景、当前所处阶段、当前推荐的下一步。
   - 如果此时已经基于模板或新需求生成了 `ontology-work/outputs/top-ontology.json` 草案，则要同时在 `ontology-work/state/state.md` 中明确标记：顶层本体当前状态为 `pending_confirmation`。
   - 还要写明顶层本体的确认入口为 `ontology-work/docs/top-ontology-review.html`。
   - 同时写明当前下一步是“请用户确认顶层本体草案”，不要在顶层本体待确认时直接进入业务本体阶段。

6. 生成 `ontology-work/docs/top-ontology-review.html` 并让用户确认顶层本体。
   - 使用当前 skill 目录下的 `scripts/render_top_ontology_review.py`，读取 `ontology-work/outputs/top-ontology.json`，生成内嵌 JSON 的 HTML 确认页。
   - HTML 页面中应渲染顶层本体说明、类清单、关系范畴和 Mermaid 图。
   - 生成后直接调用本机浏览器打开 `ontology-work/docs/top-ontology-review.html`，作为用户确认入口。
   - 如果用户确认通过，则将顶层本体状态更新为 `confirmed`，并进入“场景 3：业本构建”。
   - 如果用户提出调整意见，则根据用户诉求继续修改 `ontology-work/outputs/top-ontology.json`。
   - 每次调整后，都要同步更新 `ontology-work/docs/top-ontology-review.html`、`ontology-work/state/state.md` 和 `ontology-work/outputs/top-ontology.json`，然后再次进入确认闭环。



## 场景 3：业本构建

1. 进入业本构建阶段后，第一步不是直接扫描数据，而是先请用户提供可用于构建业务本体的原材料信息，例如目录、网址、数据库连接信息、接口文档地址、样例数据位置等。
2. 将用户提供的原材料信息记录到 `ontology-work/state/state.md` 的 `Materials` 章节中。此时只做资料登记，不做扫描、不做抽取，也不提前判断资料质量。
3. 在原材料登记完成后，再询问用户业务本体的存储方式是 `json` 还是 `neo4j`，默认推荐使用 `neo4j`，因为这样更便于后续查看、调整和确认。
4. 如果用户确认使用 `neo4j`，则进入本地 Neo4j 准备流程：
   - 先检查当前主机是否已具备 Docker 运行环境；如果没有，再执行 Docker 安装。
   - 再检查当前主机是否已有可用的 Neo4j 镜像；如果没有，再拉取固定版本 `neo4j:2026.02.2`。
   - 当前工作目录专用的 Neo4j 容器默认固定使用 `neo4j:2026.02.2`，除非用户明确要求切换版本并接受由此带来的 Browser UI / Playwright 自动化漂移风险。
   - 准备完成后，启动当前工作目录专用的 Neo4j 容器（一个工作目录对应一个 Neo4j 实例）。
   - 将 Neo4j 的网站地址、bolt_uri、账号和密码写入 `ontology-work/state/state.md`。
   - Neo4j 准备完成后，默认继续安装当前工作目录后续预览所需的 Playwright 运行环境；只有当用户明确拒绝安装时，才降级为仅展示 Cypher 语句。
   - Neo4j 和 Playwright 准备完成后，不要立刻打开 Neo4j Browser；只记录访问信息和 Playwright 可用状态。
   - 将 Neo4j 的访问方式明确告知用户，供用户后续查看和确认业务本体。

5. 在原材料和存储方式都准备好后，进入业务本体构建循环。
   - 业务本体构建默认采用面向对象与过程的建模思路，而不是先按整条业务主线做端到端铺开。
   - 当用户以“某条业务流程”描述需求时，应先将其收敛为更适合当前批次确认的对象与过程范围，再进入抽取。
   - 每个当前批次应先识别几个核心对象，以及作用于该对象的一个或一组过程单元。
   - 过程单元应能够表达该对象如何被创建、变更、流转、校验、终止或恢复。
   - 如资料中涉及状态信息，应优先将其理解为对象在过程作用下发生的状态变化结果，而不是将状态链路本身作为独立抽取主线。
   - 如资料中存在上下游关系，可在当前批次补充过程之间的前后、依赖或包含关系，但不得以流程铺陈替代对象与过程本身的识别。
   - 抽取出的业务节点、关系和属性，必须严格符合 `ontology-work/outputs/top-ontology.json` 中定义的顶层本体约束。
   - 不允许为了导入、展示、调试或落库便利，自行给业务节点或业务边追加顶层本体未声明的新业务字段。

6. 如果用户选择 `json` 模式，则按以下方式处理当前批次：
   - 将当前这一批业务本体草案写入 `ontology-work/outputs/business-ontology.json`。
   - 在交付用户验收前，必须运行当前 skill 目录下的以下校验脚本，不要在工作区中临时创建替代脚本：
   - `python <skill_dir>/scripts/validate_business_ontology.py --top ontology-work/outputs/top-ontology.json --business ontology-work/outputs/business-ontology.json --out ontology-work/state/business-ontology-validation.json`

7. 如果用户选择 `neo4j` 模式，则按以下方式处理当前批次：
   - 不要先把当前这一批业务本体写入 JSON 再导入。
   - 直接将当前这一批业务本体写入当前工作目录专用的 Neo4j。
   - 必须运行当前 skill 目录下的专门校验脚本，对 Neo4j 中当前业务图是否符合 `ontology-work/outputs/top-ontology.json` 的顶本规则进行校验，不要在工作区中临时创建替代脚本。
   - 校验脚本如下：
   - `python <skill_dir>/scripts/validate_neo4j_business_ontology.py --top ontology-work/outputs/top-ontology.json --uri <bolt_uri> --user <username> --password <password> --database <database> --report-json ontology-work/state/neo4j-business-ontology-validation.json --report-md ontology-work/docs/neo4j-business-ontology-validation.md`
   - 校验重点包括：
     - 节点 `label` 是否超出顶本规定
     - 节点属性是否严格符合对应顶本元类允许的属性集合与必填要求
     - 边的类型和方向是否符合顶本关系规定
     - 边的属性是否严格符合对应顶本关系规则
   - 如果发现业务图中存在顶层本体未声明、但被实现过程自行加上的字段，应先指出这是 schema 漂移，再决定是回到顶层本体补定义，还是从业务图中移除。
   - 校验通过后，必须先提供用于查看当前这批业务本体的 Cypher 查询语句（以图形式展示为主），并在 Codex 中展示。
   - 如果 Playwright 已安装可用，则在展示 Cypher 之后，再按需打开 Neo4j Browser，自动填入并执行该查询，让用户直接查看结果。
   - 如果用户已经拒绝安装 Playwright，或者当前环境确实不可用，则降级为仅展示 Cypher 查询语句。

8. 当前批次的校验与确认闭环如下：
   - 如果校验失败，必须阻断交付，先修复当前批次。
   - 如果用户提出调整意见，则先根据用户诉求调整当前这批业务本体，再重新执行对应模式下的校验和确认闭环。
   - 用户确认通过后，才能继续下一批业务本体构建。
   - 在当前这批业务本体未确认前，不要自动继续下一轮生成。

9. 当用户在 Codex 中提出任何“我想看什么数据”的诉求时：
   - 先基于当前顶层本体、当前业务本体草案或当前 Neo4j 中已确认的数据，生成只读 Cypher 查询语句。
   - 必须先在 Codex 中展示该 Cypher，再决定是否调用 Neo4j Browser 预览。
   - 如果 Playwright 可用，则打开 Neo4j Browser、填入并执行查询。
   - 如果 Playwright 不可用或被用户拒绝，则只展示 Cypher，不做浏览器自动化。

## 场景 4：数据导出

用顶本 + Neo4j 业务数据，生成可直接导入 OntologyStudio 的 JSON 文件。

执行步骤：

1. 向用户确认：`请确认所有数据已经 Review 通过并可以进行导出。` 未确认前不开始。
2. 执行导出脚本：

```bash
python <skill_dir>/scripts/neo4j_to_studio_import.py \
  --top-json ontology-work/outputs/top-ontology.json \
  --uri <bolt_uri> --user <username> --password <password> \
  --database neo4j \
  --config <skill_dir>/neo4j-export-config-example.json \
  --output ontology-work/outputs/ontology-studio-import.json \
  --ontology-name <名称> --source-name <来源标识> \
  --pretty
```

3. 导出完成后更新 `ontology-work/state/state.md`。

硬性规则：
- `ontology-work/outputs/top-ontology.json` 是 `ontology.top` 的唯一来源，禁止从 Neo4j 反推顶本
- Neo4j 只提供 `ontology.business` 数据
- 如果 Neo4j 数据与顶本不一致，脚本会报错，先修数据或顶本再重新导出
- 导入包格式见 `import-package-spec.md`
- 配置文件字段说明见 `neo4j-export-config-example.json`


## 通用记录与产物

当前工作目录中的文件组织和更新方式，以 `workdir-spec.md` 为准。

核心持续维护：

1. `ontology-work/state/state.md`。每轮对话结束后，一定要其中的更新`Confirmed Context`中的 `current_stage`和`next_step`，内容都是自然语言。
2. `ontology-work/docs/top-ontology-review.html`
3. `ontology-work/outputs/top-ontology.json`
4. `ontology-work/outputs/business-ontology.json`

按需生成：

1. `ontology-work/state/business-ontology-validation.json`
   - 仅在 `json` 模式校验业务本体时生成或更新。
2. `ontology-work/state/neo4j-business-ontology-validation.json`
   - 仅在 `neo4j` 模式校验业务本体时生成或更新。
3. `ontology-work/docs/neo4j-business-ontology-validation.md`
   - 仅在 `neo4j` 模式输出人类可读校验报告时生成或更新。
规则边界：

1. 顶层本体正式产物只保存在 JSON 和 Markdown 文档中，不写入 Neo4j。
2. Neo4j 只承载业务本体确认所需的业务图。
3. 不要在业务本体阶段只依赖长上下文记住顶层规则，必须重新读取 `ontology-work/outputs/top-ontology.json`。
4. 不要在业务本体验证未通过时交付用户验收或写入 Neo4j。

## 输出要求

每次输出尽量包含：

1. 本轮分析或产出
2. 下一步建议
