# Argus · 离线检查 Agent 输出

[![CI](https://github.com/YifanLiu-AI/hackathon2512/actions/workflows/ci.yml/badge.svg)](https://github.com/YifanLiu-AI/hackathon2512/actions/workflows/ci.yml) [![Python](https://img.shields.io/badge/Python-3.10%2B-306998)](pyproject.toml) [![MIT](https://img.shields.io/badge/license-MIT-087f73)](LICENSE) [![历史发行版](https://img.shields.io/badge/archive-v1.2.0-686868)](https://github.com/YifanLiu-AI/hackathon2512/releases/tag/v1.2.0)

一个黑客松项目留下的可复现实验。给 Argus 一份 Markdown 回复，它会列出围栏代码块的语言和行数。可以用它检查生成结果的结构，无需启动桌面、提供 API 密钥或执行回复中的脚本。

## 用仓库自带的例子试一次

在仓库根目录使用 Python 3.10 或更高版本。以下命令适用于当前源码；旧版 v1.2.0 没有 `--inspect`。

```bash
python main.py --inspect examples/response.md
```

```json
{"count": 2, "blocks": [{"language": "python", "lines": 2}, {"language": "bash", "lines": 1}]}
```

[输入样例](examples/response.md) → [代码块解析](src/argus/agents/code_agent/code_parser.py) → [命令行摘要](src/argus/runtime.py) → [回归测试](tests/test_inspect.py)

- 输入为 UTF-8 文本，使用独立行的三反引号围栏。未注明语言时返回 `text`。当前解析器只处理这一子集，不保证覆盖完整的 Markdown 语法。
- 没有匹配时正常返回空数组。路径错误、编码错误或混用运行模式时退出码为 2。
- 直接运行 `python main.py` 只显示帮助。检查模式输出结构信息，不回显代码正文。

## 复现自动化测试

```bash
uv run --no-project --python 3.11 --with pytest==8.4.2 python -m pytest -q
```

套件覆盖解析器、参数验证、配置诊断、默认入口和只读检查路径。它不会发送模型请求。使用 `--no-project` 可以跳过历史桌面依赖。

## 原型的范围

最初的 [路由器](src/argus/agents/smart_router.py) 在代码和界面两类执行器之间分配任务。仓库保留这些研究代码与 [历史发行包](https://github.com/YifanLiu-AI/hackathon2512/releases)，当前维护重点是可离线验证的 CLI。历史 `--task` 路径可执行本地操作和访问外部服务，不能用作不可信代码的沙箱。检查器不进入该路径。

`python main.py --doctor` 仅检查原型所需的环境配置；未配置提供商时返回 1，不影响离线检查。报告问题请附上 Python 版本、最小脱敏 Markdown 和预期 JSON。不要附密钥、聊天记录或桌面截图。

## 致谢与许可

设计参考 [AutoGen](https://github.com/microsoft/autogen)、[LangGraph](https://github.com/langchain-ai/langgraph)、[Open Interpreter](https://github.com/OpenInterpreter/open-interpreter) 和 [LiteLLM](https://github.com/BerriAI/litellm)。本仓库按 [MIT](LICENSE) 许可发布。
