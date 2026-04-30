# ontology-builder-native 使用指南

`ontology-builder-native` 是 OntologyStudio 的本地建模入口。用户在本机准备一个干净的建模工作目录，然后用 Codex、Claude Code、Kiro、Cursor、Claude Cowork 等 AI 客户端开始建模。

当前阶段先完成一件事：

```text
AI 客户端启动
  -> 打开 Studio 页面获取 client code
  -> AI 把 code 放进本地 MCP adapter 的内存
  -> AI 调 builder_get_session 验证 Studio Builder API 已联通
```

这里的 code 不会写入本地文件。

---

## 一、先理解两个目录

使用时只需要区分两个目录。

### 1. native 安装目录

这是你下载并解压 `ontology-builder-native` 的地方，里面会有这些内容：

```text
adapter/
installer/
scripts/
README.md
```

你只需要记住这个目录的完整路径。后续文档统一称它为 `<native安装目录>`。


### 2. 建模工作目录

这是你真正做本体建模的目录。一个目录对应一个本体项目。

你可以自己选择这个目录。后续文档统一称它为 `<建模工作目录>`。

注意：

- native 安装目录不要当作建模工作目录。
- 建模工作目录一开始最好是空目录。
- 后续生成的 `AGENTS.md`、`CLAUDE.md`、`ontology-work/` 都放在建模工作目录里。

---

## 二、整体工作原理

```text
Codex / Claude Code / Kiro / Cursor / Claude Cowork
        |
        | MCP stdio，本机进程通信
        v
本地 ontology-builder-mcp-adapter
        |
        | HTTP + X-Ontology-Studio-Client-Code
        v
OntologyStudio Builder API
  /api/v1/ontology-builder
```

关键约束：

- client code 只保存在本地 adapter 进程内存中。
- client code 不写入工作目录。
- client code 不写入 `.env`。
- client code 不写入 AI 客户端 MCP 配置。
- client code 不写入 `AGENTS.md` / `CLAUDE.md`。
- 不同 AI 客户端配置方式不同，但都连接同一个本地 adapter。

---

## 三、当前阶段操作流程

当前还没有一键安装器，所以需要手动做几步。后续会收敛成一个安装命令。

下面步骤中统一使用两个占位符：

```text
<native安装目录>：你下载并解压 ontology-builder-native 的目录
<建模工作目录>：你准备开始建模的空目录
```

这里的尖括号不是命令内容。实际执行时，要替换成你电脑上的完整目录路径。路径里有空格时必须加引号。

### 第 1 步：安装本地 MCP adapter

进入 native 安装目录下的 `adapter` 目录：

macOS / Linux：

```bash
cd "<native安装目录>/adapter"
```

Windows PowerShell：

```powershell
cd "<native安装目录>\adapter"
```

创建并启用 Python 运行环境：

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

Windows PowerShell 创建并启用 Python 运行环境：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
```

安装完成后，会得到一个本地 MCP adapter 命令。

macOS / Linux 路径示例：

```text
<native安装目录>/adapter/.venv/bin/ontology-builder-mcp-adapter
```

Windows adapter 命令路径：

```text
<native安装目录>\adapter\.venv\Scripts\ontology-builder-mcp-adapter.exe
```

### 第 2 步：准备建模工作目录

创建一个干净目录：

```bash
mkdir -p "<建模工作目录>"
```

复制 AI 客户端指令文件到建模工作目录：

```bash
cp "<native安装目录>/installer/templates/AGENTS.md" "<建模工作目录>/AGENTS.md"
cp "<native安装目录>/installer/templates/CLAUDE.md" "<建模工作目录>/CLAUDE.md"
```

文件用途：

- Codex 读取 `AGENTS.md`。
- Claude Code 读取 `CLAUDE.md`。
- Kiro、Cursor、Claude Cowork 如果有自己的项目指令文件，就把同一份内容复制过去。

### 第 3 步：配置 AI 客户端 MCP

AI 客户端需要知道怎么启动本地 adapter。

配置内容本质上只有三项：

```text
名称：ontology_builder
通信方式：stdio
启动命令：本机的 ontology-builder-mcp-adapter 路径
```

生产环境默认都是：

```text
https://ontology-studio.item.com
```

#### Codex 配置示例

编辑 Codex 配置文件：

```text
~/.codex/config.toml
```


```toml
[mcp_servers.ontology_builder]
command = "<native安装目录>/adapter/.venv/bin/ontology-builder-mcp-adapter"
args = []
startup_timeout_sec = 60

[mcp_servers.ontology_builder.env]
ONTOLOGY_STUDIO_WEB_BASE_URL = "https://ontology-studio.item.com"
ONTOLOGY_STUDIO_API_BASE_URL = "https://ontology-studio.item.com"
```

注意：不要把 client code 写进这个配置文件。

#### Claude Code / Kiro / Cursor / Claude Cowork

这些客户端的 MCP 配置文件位置可能不同，但配置原则一样：

```text
使用 stdio MCP
启动 ontology-builder-mcp-adapter
设置 ONTOLOGY_STUDIO_WEB_BASE_URL
设置 ONTOLOGY_STUDIO_API_BASE_URL
不要配置 client code
```

后续安装器会自动处理不同客户端的配置差异。

### 第 4 步：启动 AI 客户端

进入建模工作目录：

```bash
cd "<建模工作目录>"
```

启动 Codex：

```bash
codex
```

或在这个目录中启动 Claude Code / Kiro / Cursor。

启动后，AI 至少应该能看到这些 MCP 工具：

```text
builder_get_adapter_status
builder_set_client_code
builder_clear_client_code
builder_get_session
```

联通成功后，还会通过 adapter 使用Studio prompts/resources 和本地 local tools。

如果 AI 看不到这些工具，说明第 3 步 MCP 配置没有生效。

### 第 5 步：获取 Studio client code

在 AI 对话里输入：

```text
开始
```

AI 会打开浏览器，访问：

```text
${ONTOLOGY_STUDIO_WEB_BASE_URL}/client-code
```

你需要做：

1. 如果页面要求登录，先登录 Studio。
2. 登录后复制页面展示的 client code。
3. 把 code 粘贴回 AI 对话。

### 第 6 步：完成联通检查

收到 code 后，AI 会调用：

```text
builder_set_client_code(code)
builder_get_session()
```

成功后会看到类似结果：

```json
{
  "ok": true,
  "service": "ontology-builder-api",
  "user": {
    "user_id": "...",
    "username": "...",
    "tenant_id": "..."
  },
  "scope": ["builder_api"],
  "expires_at": "...",
  "via": "ontology-builder-local-adapter"
}
```

到这里，当前阶段完成。

---

## 四、当前目录说明

```text
ontology-builder-native/
  adapter/                         # 本地 stdio MCP adapter
  installer/templates/AGENTS.md     # Codex 工作目录指令模板
  installer/templates/CLAUDE.md     # Claude Code 工作目录指令模板
  scripts/                          # adapter local tools 依赖的本地执行脚本
  README.md                         # 使用说明
```

建模语义和模板不随 native 包分发，由 Studio Builder API 的 prompts/resources 运行时提供。

---

## 五、线上导入与资料绑定

本地建模完成后，AI 会先导出 `ontology-work/outputs/ontology-studio-import.json`，再在用户确认后导入 Studio 线上本体库。导入成功后，本地会记录：

```text
ontology-work/state/studio-sync.json
```

其中包含线上 `ontology_base_id` 和 `version_id`。

如果用户希望把建模资料上传到 Studio Resource Library，AI 会继续执行：

```text
builder_plan_resource_upload
builder_upload_bind_resources_to_studio
```

上传前会展示本地文件到 Studio workspace 的路径映射，用户确认后才上传。路径规则：

```text
工作目录内：
{user_root}/ontology-builder/{ontology_base_id}/{relative_to_workdir}

工作目录外：
{user_root}/ontology-builder/{ontology_base_id}/_external/{safe_source_label}-{source_hash}/{relative_path_inside_source}
```

Studio 只保存 workspace 相对路径，不保存用户本机绝对路径。

---

## 六、后续目标

后续继续实现：

- 自动安装器：用户选择建模工作目录后自动完成初始化和 MCP 配置。
- 多客户端配置：Codex、Claude Code、Kiro、Cursor、Claude Cowork 等。
- 本地工具模块化：把 `scripts/` 中的执行逻辑逐步收敛为 adapter 内部模块。

## 七、MCP 语义与本地工具分工

新架构下，AI 客户端只需要连接本地 adapter。adapter 负责两类事情：

```text
1. 代理 Studio Builder API 的 prompts/resources
2. 在本机执行 local tools
```

语义层和模板由 Studio Builder API 在运行时提供，adapter 负责鉴权代理。native 包不在本地展开、复写或缓存这些内容。

本地文件、本地 Neo4j、本地浏览器、Docker、Playwright、大文件处理必须走 adapter local tools，不上传到 Studio 后端执行。

Studio prompts/resources 默认只运行时读取，不缓存到本地。只有当前项目产生的正式产物才写入建模工作目录。
