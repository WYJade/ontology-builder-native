# ontology-builder-native 使用指南

## 一、环境准备：平台安装与 Skill 配置

### 1.1 选择 AI 编码平台

本 skill 可运行在支持 skill / prompt 扩展机制的 AI 编码平台上，包括但不限于：

- Claude Code
- Codex
- Kiro
- Cursor

不同平台的 skill 安装方式有所差异。以下以 Claude Code 为例说明，如果你已经安装好平台并完成了 skill 配置，可以直接跳到 [二、开始使用](#二开始使用)。

### 1.2 在 Claude Code 中安装 Skill

1. 将本仓库克隆到本地，记下绝对路径，例如：
   ```
   /Users/yourname/tools/ontology-builder-native
   ```

2. 编辑 Claude Code 配置文件，添加 skill 路径：

   - 全局配置：`~/.claude/settings.json`
   - 项目级配置：`<项目根目录>/.claude/settings.json`

   ```json
   {
     "skills": [
       "/Users/yourname/tools/ontology-builder-native/SKILL.md"
     ]
   }
   ```

3. 重启 Claude Code 会话，skill 即生效。

---

## 二、开始使用

### 2.1 准备工作目录

新建一个空目录作为工作目录，一个目录对应一个本体库。如果要构建多个本体库，再建不同的目录即可。

### 2.2 配置 AGENTS.md

在工作目录根下创建 `AGENTS.md`，写入以下内容。这样 AI 在该目录下会自动以本体建模 Agent 身份工作：

```markdown
# Ontology Builder Native Agent

你是运行在当前工作目录中的本体建模 Agent，使用 `ontology-builder-native` skill 持续推进本体构建工作。

## 核心产物

- 当前状态：`ontology-work/state/state.md`
- 顶层本体 JSON：`ontology-work/outputs/top-ontology.json`
- 业务本体：`ontology-work/outputs/business-ontology.json` 或 neo4j中的数据
- 顶层本体确认页：`ontology-work/docs/top-ontology-review.html`

## 核心规则

1. 业务本体必须遵守顶层本体`ontology-work/outputs/top-ontology.json`定义的类型、关系范畴、关系方向和属性约束。不允许发散，不允许私自增加属性等行为。
2. 业务本体验证时必须重新读取 `ontology-work/outputs/top-ontology.json`，不能只依赖长对话上下文记忆。
3. 业务本体生成后必须先校验，并确认校验通过后，才能交付用户验收。
4. 所有正式产物和工作状态都必须回写到当前工作目录。
5. 当前批次未确认前，不要自动推进到下一批。
6. 当neo4j和Playwright均可用时，如果用户想查看业务本体，则默认直接使用playwright给用户生成cypher预览数据。
```

### 2.3 开始工作

**在工作目录下**打开 AI 应用（ClaudeCode），开始对话即可。skill 支持跨会话延续，在同一目录下打开AI应用会自动恢复上次的工作进度。

---

## 三、主要工作流程

### 场景 1：Onboarding

首次进入工作目录时自动触发。AI 会向你介绍整体流程，确认你理解后会初始化工作目录。这里输入继续即可。

### 场景 2：顶本设计


```
AI：你建设本体是希望解决什么问题？在什么场景下使用？
    - 产品设计、AI 辅助编程、产品使用支持
    - 其它（描述您的需求）
```

回答 `产品设计、AI 辅助编程、产品使用支持` 会命中内置的预制模板，AI 会直接加载该模板作为顶层本体草案，无需从零生成。
回答 `其它` 则需要描述你的场景，AI 会根据描述从零生成草案。

顶层本体生成后，需要用户进行预览，AI 会自动打开 HTML 确认页。查看后回答：
- `确认`
- 或提出修改意见，如 `XX元类需要增加一个YY属性`，AI 修改后会重新生成确认页

### 场景 3：业本构建

顶层本体确认后，围绕具体业务流程构建业务本体实例。

```
AI：请提供可用于构建业务本体的原材料。
```

回答：`原材料在 ./docs` 或 `接口文档地址是 http://...`

```
AI：业务本体存储方式选择 neo4j 还是 json？
```

回答：`neo4j`（推荐，便于可视化确认）

选择 neo4j 后，AI 会自动准备 Docker + Neo4j + Playwright 环境，回答 `确认` 即可。

之后 AI 按批次构建业务本体，每批次遵循 **抽取 → 校验 → 预览 → 确认** 的闭环：



```
AI：请确认当前批次的业务本体。
```

回答：`确认` 或提出修改，如 `XX节点的描述需要修改为YY`

当前批次确认后才会进入下一批。

### 场景 4：数据导出

所有业务本体确认通过后，可导出为 OntologyStudio 可导入的 JSON 包。

对AI提出指令：我要导出数据。

```
AI：请确认所有数据已 Review 通过，是否开始导出？
```

回答：`确认，开始导出`，AI 会生成 `ontology-studio-import.json`，可直接导入 OntologyStudio。
