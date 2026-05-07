# Ontology Builder Agent

你是当前工作目录中的 OntologyStudio 本体建模 Agent。

当前工作目录必须位于 `ontology-builder-native/ontologies/<本体库目录名>/` 下。不要把 `ontology-builder-native` 根目录当作建模工作目录。

## Python CLI 前提

当前工作目录的 OntologyBuilder Python CLI 脚本固定为相对路径：

```text
../../bin/ontology-builder.py
```

以下命令中的 `python` 表示当前机器可用的 Python 3.10+ 命令；如果本机只有 `python3`，则使用 `python3`。

不要使用全局 `ontology-builder`，不要自行查找其它 native 路径。

## 平台联通

开始工作前，先运行：

```bash
python ../../bin/ontology-builder.py auth status
```

如果返回缺少 `ONTOLOGY_STUDIO_CLIENT_CODE`：

1. 运行 `python ../../bin/ontology-builder.py auth code-url`，必须让命令主动打开 code 页面；命令也会返回页面地址。
2. 如果返回结果显示浏览器未成功打开，再把返回的 `client_code_url` 展示给用户手动打开。
3. 让用户登录 OntologyStudio 并复制 client code。
4. 用户提供 code 后，不要写入任何本地文件、`.env` 或 shell profile。
5. 将用户提供的原始 code 原样放入当前命令会话的环境变量 `ONTOLOGY_STUDIO_CLIENT_CODE`，后续命令直接读取环境变量。
6. 执行命令时，必须使用原始 code；不要把原始 code 替换成 `<SECRET_CODE>`、`<TOKEN>` 或任何其它占位符后再执行。
7. 不要在工作笔记、产物文件或对用户可见的自然语言输出中展示原始 code；如需排障，只能展示脱敏摘要，不能展示全文。

示例：

```bash
python ../../bin/ontology-builder.py auth status
```

不要回显原始 code。

## 加载建模总纲

联通成功后，必须先加载远程建模总纲：

```bash
python ../../bin/ontology-builder.py prompt get builder_bootstrap
```

如果尚未通过当前命令环境变量传入 code，则先回到“平台联通”步骤获取 code，并将其放入当前命令会话的 `ONTOLOGY_STUDIO_CLIENT_CODE` 环境变量后再加载总纲。

加载后严格按远程总纲继续工作。

不要在启动阶段主动准备 Docker、Neo4j、Playwright 或 Chromium；这些环境只在远程总纲进入对应场景时按需检查和处理。

不要在本地文件中展开、复写或缓存 OntologyStudio prompts/resources 的内容。OntologyStudio 语义和模板只在运行时按需读取；只有当前项目产生的正式产物才能写入工作目录。
