# Ontology Builder MCP Adapter

本目录提供运行在用户本机的 stdio MCP adapter。

## 作用

Codex/ClaudeCode 连接本地 adapter；adapter 再携带短期 client code 请求 Studio Builder API。

```text
Codex/ClaudeCode --MCP stdio--> local adapter --HTTP--> Studio /api/v1/ontology-builder
```

client code 只保存在 adapter 进程内存中，不写入本地文件。

## 环境变量

- `ONTOLOGY_STUDIO_WEB_BASE_URL`：Studio 前端地址，默认 `https://ontology-studio.item.com`
- `ONTOLOGY_STUDIO_API_BASE_URL`：Studio 接口地址，未设置时默认等于前端地址

## 本地运行

```bash
cd adapter
python -m ontology_builder_mcp_adapter.server
```

## Codex MCP 配置示例

```toml
[mcp_servers.ontology_builder]
command = "python"
args = ["-m", "ontology_builder_mcp_adapter.server"]
cwd = "/absolute/path/to/ontology-builder-native/adapter"

[mcp_servers.ontology_builder.env]
ONTOLOGY_STUDIO_WEB_BASE_URL = "https://ontology-studio.item.com"
ONTOLOGY_STUDIO_API_BASE_URL = "https://ontology-studio.item.com"
```

本地调试时只覆盖上述两个地址，例如前端 `http://localhost:5174`、接口 `http://localhost:8000`。

## 暴露工具

- `builder_get_adapter_status`：查看本地 adapter 状态，不返回 code
- `builder_set_client_code`：把用户复制的短期 code 放入 adapter 内存
- `builder_clear_client_code`：清除内存中的 code
- `builder_get_session`：调用 Studio Builder API 的 `/session` 做联通检查
- `builder_get_local_job`：查询本地后台任务状态
- `builder_list_local_jobs`：查看当前 adapter 进程内的本地后台任务
- `builder_cancel_local_job`：取消正在运行的本地后台任务
- `builder_plan_resource_upload`：规划本地资料上传路径，不上传内容
- `builder_upload_bind_resources_to_studio`：上传本地资料到 Studio Resource Library 并绑定线上本体库

部分本地工具会返回 `background=true` 和 `job_id`。这表示任务仍在 adapter 后台运行，调用方应使用 `builder_get_local_job(job_id)` 轮询结果，避免超过 AI 客户端的 MCP 单次调用超时。
