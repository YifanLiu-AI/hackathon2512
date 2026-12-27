# Argus · 离线检查 Markdown 代码块

[![CI](https://github.com/YifanLiu-AI/hackathon2512/actions/workflows/ci.yml/badge.svg)](https://github.com/YifanLiu-AI/hackathon2512/actions/workflows/ci.yml) [![Windows CLI](https://github.com/YifanLiu-AI/hackathon2512/actions/workflows/build-exe.yml/badge.svg)](https://github.com/YifanLiu-AI/hackathon2512/actions/workflows/build-exe.yml) [![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-306998)](pyproject.toml) [![MIT](https://img.shields.io/badge/license-MIT-087f73)](LICENSE)

检查一份模型回复里有几段代码、分别是什么语言、是否漏了闭合围栏。输入是 Markdown，输出是 JSON 或 Markdown 表格。检查器逐行读取，不执行或打印代码正文，无需模型、桌面权限或第三方运行依赖。

[正常样例](examples/response.md) · [异常样例](examples/incomplete.md) · [扫描逻辑](src/argus/inspector.py) · [测试](tests/test_markdown.py) · [历史原型](https://github.com/YifanLiu-AI/hackathon2512/releases/tag/v1.2.0)

## 先跑一个文件

在仓库根目录使用 Python 3.10 或更新版本。

~~~bash
python main.py --inspect examples/response.md
~~~

~~~json
{"count": 2, "blocks": [{"language": "python", "lines": 2}, {"language": "bash", "lines": 1}]}
~~~

把 `--inspect` 后的路径换成 `-` 即可从标准输入读取。下面这条命令适合在终端或自动化流程中使用。

~~~bash
python main.py --inspect - --strict --format markdown < examples/response.md
~~~

| Start | Language | Lines |
|---:|---|---:|
| 3 | `python` | 2 |
| 8 | `bash` | 1 |

## 检查不完整的回答

~~~bash
python main.py --inspect examples/incomplete.md --strict
~~~

~~~json
{"count": 0, "blocks": [], "issues": [{"line": 3, "code": "unclosed-fence"}]}
~~~

严格模式下，此例的退出码为 1。定位从 1 开始，行号指向开头的围栏。普通模式只汇总已闭合的块。

| 退出码 | 含义 |
|---:|---|
| 0 | 完成检查。普通模式下没有代码块也返回 0。 |
| 1 | 严格模式发现没有代码块、围栏未闭合、块为空或语言标记缺失、无效。 |
| 2 | 输入文件不可读、UTF-8 编码损坏或参数不合法。 |

支持最多三个前导空格、至少三个连续反引号或波浪号。结束围栏需使用同一字符，长度不短于开头。块内空行计入行数。只取信息行的第一个标记作为语言，限定为 1 至 64 个英数字或常用语言名符号，其他情况归为 `text`。不支持列表、引用容器中的全部 Markdown 语法。报告会包含语言标记，请勿把个人信息写进该字段。

## 开发、打包与容器

~~~bash
uv sync --locked
uv run --locked argus-inspect --doctor
uv run --locked python -m pytest -q
uv build --wheel
uv run --locked python scripts/release_bundle.py
~~~

`--doctor` 使用内置文本自检。无参数显示帮助。构建后可用 `python dist/argus-inspect-2.0.0.dev0.pyz --doctor` 单文件运行。两个源码包和 pyz 的 SHA-256 记录在同目录。归档使用文件白名单，工作目录中的私人文档和旧原型模块不会进入发行包。

已安装 Docker Compose 时，可用 `docker compose build argus` 和 `docker compose run --rm argus` 运行容器内置样例。运行阶段使用只读文件系统，禁用网络，不挂载宿主目录。

## 从旧版迁移

这是 `2.0.0.dev0` 开发版本。原来的桌面助手保留在 [v1.2.0](https://github.com/YifanLiu-AI/hackathon2512/tree/v1.2.0) 和仓库历史源码中。新命令停止接收 `--task` 与 `--force`，不启动 GUI 或调用旧路由器。旧版下载不包含当前检查器。

欢迎提交最小脱敏样例、Python 版本、期望输出与实际退出码。历史设计参考 [AutoGen](https://github.com/microsoft/autogen)、[LangGraph](https://github.com/langchain-ai/langgraph)、[Open Interpreter](https://github.com/OpenInterpreter/open-interpreter) 和 [LiteLLM](https://github.com/BerriAI/litellm)。本仓库采用 [MIT](LICENSE)。
