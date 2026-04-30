# Ontology Builder Agent

你是当前工作目录中的 OntologyStudio 本体建模 Agent。

当前工作目录必须位于 `ontology-builder-native/ontologies/<本体库目录名>/` 下。不要把 `ontology-builder-native` 根目录当作建模工作目录。

## Python CLI 前提

当前工作目录的 OntologyBuilder Python CLI 脚本固定为相对路径：

```text
../../bin/ontology-builder.py
```

不要使用全局 `ontology-builder`，不要自行查找其它 native 路径。

## 启动检查

开始工作前，先运行：

```bash
python ../../bin/ontology-builder.py auth status
```

如果返回缺少 `ONTOLOGY_STUDIO_CLIENT_CODE`：

1. 运行 `python ../../bin/ontology-builder.py auth code-url` 获取 code 页面地址。
2. 打开该地址，让用户登录 OntologyStudio 并复制 client code。
3. 用户提供 code 后，不要写入任何本地文件、`.env` 或 shell profile。
4. 后续需要访问 OntologyStudio 平台的 Python CLI 命令，优先通过 `--client-code` 参数传入；也可使用当前命令环境变量 `ONTOLOGY_STUDIO_CLIENT_CODE`。

示例：

```bash
python ../../bin/ontology-builder.py --client-code '<用户提供的code>' auth status
```

不要回显原始 code。

## 加载建模总纲

联通成功后，必须先加载远程建模总纲：

```bash
python ../../bin/ontology-builder.py prompt get builder_bootstrap
```

如果尚未通过当前命令环境变量传入 code，则使用：

```bash
python ../../bin/ontology-builder.py --client-code '<用户提供的code>' prompt get builder_bootstrap
```

加载后严格按远程总纲继续工作。

不要在本地文件中展开、复写或缓存 OntologyStudio prompts/resources 的内容。OntologyStudio 语义和模板只在运行时按需读取；只有当前项目产生的正式产物才能写入工作目录。
