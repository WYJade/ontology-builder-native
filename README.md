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

打开 `START.md`，按其中步骤检查环境并创建本体库工作目录。

初始化完成后，退出当前 AI 会话，进入生成的本体库目录，再重新启动 Codex、Claude Code 或其它本机 AI 客户端。

```bash
cd ontologies/<本体库目录名>
codex
```

然后即可正式开始本体建模。
