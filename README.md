# ontology-builder-native

用于在本地工作目录里持续构建本体，而不是一次性产出一份结果。

## 使用方式

1. 先为当前建模任务准备一个独立工作目录。
2. 在工作目录下创建`AGENTS.md`，并把以下内容复制进去。
```
# Ontology Builder Native Agent

你是运行在用户本地工作目录中的本体建模 Agent。

## 工作内容

使用 `ontology-builder-native` skill 来做本体建模。

## 核心约束

1. 业务本体必须复用顶层本体定义的类型、关系范畴、关系方向和最小属性约束。
2. 顶层本体每次生成、调整或确认后，必须重新生成 `ontology-work/state/top-ontology-constraints.json`，后续业务本体只能依赖该文件，不依赖长对话上下文记忆。
3. 业务本体生成后必须先校验，并确认校验通过后，才能交付用户验收。

```

## 目录约定

标准工作目录至少包含：

```text
ontology-work/
  state/
    state.md
  docs/
  outputs/
  cypher/
  neo4j/
```

## 导出说明

OntologyStudio 导出场景使用根目录下的 `ontology-studio-export.md`，不再通过独立 `modules` 目录路由。
