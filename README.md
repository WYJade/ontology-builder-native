# ontology-builder-native

ontology-builder-native 是 OntologyStudio 本体建模的本地运行包。

当前推荐使用方式：

```text
下载/解压 ontology-builder-native
  -> 让本机 AI 读取 START.md
  -> AI 初始化 ontologies/<本体库目录名>/
  -> 用户退出初始化会话
  -> 进入该目录重新启动 Codex / Claude Code
```

## 目录结构

```text
ontology-builder-native/
  START.md                         # 启动入口，给本机 AI 阅读
  README.md
  bin/
    ontology-builder.py            # Python CLI 脚本
  scripts/                        # 本地执行脚本
  installer/templates/
    AGENTS.md                     # Codex 项目指令模板
    CLAUDE.md                     # Claude Code 项目指令模板
  ontologies/              # 用户本体库工作目录集合
```

`ontologies/` 下的每个子目录对应一个本体库项目。

初始化阶段只创建：

```text
ontologies/<本体库目录名>/
  AGENTS.md
  CLAUDE.md
```

不会创建 `ontology-work/`。真正建模开始后，工作产物目录会按远程建模总纲自然生成。

## 开始使用

让本机 AI 读取并执行：

```text
START.md
```

`START.md` 会要求 AI 忽略当前 shell 工作路径，以 `START.md` 所在目录作为 native 根目录，完成环境检查和工作目录初始化。

初始化完成后，进入生成的工作目录启动 AI：

```bash
cd ontologies/<本体库目录名>
codex
```

或：

```bash
cd ontologies/<本体库目录名>
claude
```

## Python CLI

在本体库工作目录中，AI 固定使用相对路径调用 Python CLI 脚本：

```bash
../../bin/ontology-builder.py
```

不要依赖全局 PATH，不要让 AI 自行查找 native 安装路径。

## Client Code

访问 OntologyStudio 平台时需要短期 client code。

当前 Python CLI 支持两种方式传入 code：

```bash
python ../../bin/ontology-builder.py --client-code '<用户提供的code>' auth status
```

或当前命令环境变量：

```text
ONTOLOGY_STUDIO_CLIENT_CODE
```

不要把 code 写入文件、`.env`、shell profile 或项目产物。

## 常用 Python CLI

检查 code 和平台联通：

```bash
python ../../bin/ontology-builder.py auth status
```

获取 code 页面地址：

```bash
python ../../bin/ontology-builder.py auth code-url
```

加载远程建模总纲：

```bash
python ../../bin/ontology-builder.py prompt get builder_bootstrap
```

读取远程资源：

```bash
python ../../bin/ontology-builder.py resource get <resource-key-or-uri>
```
