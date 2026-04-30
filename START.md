# ontology-builder-native 启动指令

你是用户本机 AI。请按本文档初始化一个 OntologyStudio 本体建模工作目录。

本文档是启动入口，不是建模总纲。你只负责创建本体库工作目录和 AI 指令文件；不要开始本体建模。

## 核心原则

1. 忽略当前 AI 的 shell 工作路径。
2. 以本文档 `START.md` 所在目录作为 `NATIVE_ROOT`。
3. 如果当前 AI 客户端无法知道本文档的文件路径，先询问用户 `ontology-builder-native` 的下载/解压目录，并把该目录作为 `NATIVE_ROOT`。
4. 后续所有路径都从 `NATIVE_ROOT` 计算，不要根据当前 shell 目录猜测。

## 1. 验证 Native 根目录

确认 `NATIVE_ROOT` 下存在：

```text
START.md
bin/ontology-builder.py
installer/templates/AGENTS.md
installer/templates/CLAUDE.md
ontologies/
```

如果不满足，停止初始化，并让用户提供正确的 `ontology-builder-native` 目录。

## 2. 检查 Python

运行以下命令，选择第一个可用且版本满足要求的命令作为 `PYTHON_BIN`：

```bash
python3 --version
python --version
```

要求 Python 3.10 或更高版本。若不可用，停止初始化并告诉用户需要先安装 Python。

## 3. 检查 Python CLI

macOS / Linux：

```bash
"$PYTHON_BIN" "$NATIVE_ROOT/bin/ontology-builder.py" --help
```

Windows PowerShell：

```powershell
& $PYTHON_BIN "$NATIVE_ROOT\bin\ontology-builder.py" --help
```

如果 Python CLI 不可用，停止初始化并报告错误。

## 4. 创建本体库工作目录

询问用户本体库工作目录名称。

目录名规则：

- 去掉首尾空白。
- 禁止为空。
- 禁止包含 `/`、`\`、`..`。
- 如果目录已存在，先询问用户是否继续使用，不要覆盖未知文件。

创建目录：

```text
NATIVE_ROOT/ontologies/<本体库目录名>/
```

只写入：

```text
AGENTS.md
CLAUDE.md
```

来源：

```text
NATIVE_ROOT/installer/templates/AGENTS.md
NATIVE_ROOT/installer/templates/CLAUDE.md
```

不要创建 `ontology-work`。

不要在初始化阶段主动准备 Docker、Neo4j、Playwright 或 Chromium；这些环境只在正式建模进入对应场景时按需检查和处理。

## 5. 完成后告诉用户

初始化完成后，提示用户退出当前初始化会话。

然后给出下一步命令。

macOS / Linux：

```bash
cd "$NATIVE_ROOT/ontologies/<本体库目录名>"
codex
```

Claude Code：

```bash
cd "$NATIVE_ROOT/ontologies/<本体库目录名>"
claude
```

Windows PowerShell：

```powershell
cd "$NATIVE_ROOT\ontologies\<本体库目录名>"
codex
```

再次强调：当前初始化会话到这里结束，不要继续建模。
