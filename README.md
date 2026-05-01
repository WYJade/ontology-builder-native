# ontology-builder-native

ontology-builder-native 是 OntologyStudio 本体建模的本地运行包。

## 启动方式

下载并解压 `ontology-builder-native` 后，可以选择以下任一方式初始化本体库工作目录。

### 方式一：让 AI 初始化

```text
START.md
```

把 `START.md` 发给本机 AI，或让本机 AI 读取并执行它。AI 会引导你完成本体库工作目录初始化。

### 方式二：手动初始化

在当前目录下创建本体库工作目录，并放入本机 AI 客户端需要读取的项目指令文件。

```bash
mkdir -p ./ontologies/<本体库目录名>
```

如果使用 Codex：

```bash
cp ./installer/templates/AGENTS.md ./ontologies/<本体库目录名>/AGENTS.md
```

如果使用 Claude Code：

```bash
cp ./installer/templates/CLAUDE.md ./ontologies/<本体库目录名>/CLAUDE.md
```

然后退出当前 AI 会话，进入本体库工作目录，再重新启动对应的本机 AI 客户端。

```bash
cd ./ontologies/<本体库目录名>
codex
```

然后即可正式开始本体建模。
