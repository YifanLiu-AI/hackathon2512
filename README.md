<div align="center">

# Argus Dual-Agent System

**用一句话交代任务，由 Argus 选择合适的助手，调用工具，再把结果交还给你。**

[![CI](https://github.com/YifanLiu-AI/hackathon2512/actions/workflows/ci.yml/badge.svg)](https://github.com/YifanLiu-AI/hackathon2512/actions/workflows/ci.yml)
[![Windows CLI](https://github.com/YifanLiu-AI/hackathon2512/actions/workflows/build-exe.yml/badge.svg)](https://github.com/YifanLiu-AI/hackathon2512/actions/workflows/build-exe.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-306998)](pyproject.toml)
[![uv](https://img.shields.io/badge/uv-locked-6842ec)](uv.lock)
[![MIT](https://img.shields.io/badge/license-MIT-087f73)](LICENSE)

[快速体验](#快速体验) · [接入模型](#接入模型) · [工作原理](#工作原理) · [复现与测试](docs/REPRODUCE.md)

</div>

“统计这三天的订单量”和“点击窗口里的导出按钮”需要两种不同的能力。Argus 的 **Smart Router** 会把前者分给 **CodeAgent**，把后者识别为 **GUIAgent** 任务。每次调用工具后，助手都能看到执行结果，再决定下一步。

Argus 源于阿里 Agent 挑战赛与 Gemini Hackathon。现在打开终端就能使用代码助手。桌面适配器保留在库中，命令行遇到需要操作屏幕的请求会说明原因并停止。

## 快速体验

准备好 Python 3.10 或更新版本。这个例子用固定的模型回复演示两轮对话，不需要密钥。

```bash
git clone https://github.com/YifanLiu-AI/hackathon2512.git
cd hackathon2512
python main.py --demo
```

```text
[离线示例] 计算三天的订单总数，每天分别有 7、12、5 单。
[路由] CodeAgent (0.70)
先把三天的订单数相加。
[工具] sum_orders · 成功
三天共收到 24 单。
任务完成
```

数字由示例工具 `sum_orders` 实际相加。第二轮回复从工具结果中读取总数。想看看自己的任务会分到哪一边，可以先离线试一下路由规则。

```bash
python main.py --route "统计 CSV 中每个商品的销量"
python main.py --route "点击浏览器里的导出按钮"
```

两条命令分别返回 `code` 和 `gui`。命中数相同时显示 `unknown`，留给模型在正式运行时判断。

## 接入模型

安装 [uv](https://docs.astral.sh/uv/) 后，在项目目录执行以下命令。

```bash
uv sync --locked --python 3.11 --extra agent
```

把 [`.env.example`](.env.example) 复制为 `.env`，填写你有权使用、支持工具调用的模型。也可以直接设置同名环境变量。

| 变量 | 怎么填 |
| --- | --- |
| `CodeAgent_MODEL` | LiteLLM 的 `服务商/模型名`，也支持原有的火山引擎接入点 ID |
| `CodeAgent_API_KEY` | 对应服务的密钥，只放在本机 |
| `CodeAgent_API_BASE` | 可选。使用自定义服务时填写接口地址 |

```bash
uv run --locked --extra agent argus --doctor
uv run --locked --extra agent argus --task "计算三天订单数 7、12、5 的平均值，给出计算过程"
uv run --locked --extra agent python main.py --task "写一个按商品汇总销量的 Python 函数" --force code
```

`--doctor` 只检查配置和依赖。`--task` 会把任务与相关上下文发给配置的模型。`--force code` 直接指定代码助手，跳过任务分类。

**遇到工具请求时，先看清代码。** 你可以直接回车拒绝，或输入 `yes` 同意这一次调用。Python、Bash 和 PowerShell 在本机以当前用户权限运行，输出会回传给模型。请在隔离的工作目录里处理可信数据。非交互终端会拒绝执行工具。

## 工作原理

```mermaid
flowchart LR
    U[任务] --> R{Smart Router}
    R -->|计算与代码| C[CodeAgent]
    R -->|界面操作| G[GUIAgent]
    C --> A{用户确认}
    A -->|同意| T[本机代码工具]
    T --> M[Agent Memory]
    M --> C
    C --> O[回答]
    G --> H[由桌面宿主接入]
```

- **任务分派** 先用关键词判断，难以区分时再询问模型。接入两种助手的宿主可在失败后换另一种助手尝试，也能把问题交给人来修正。
- **工具调用** CodeAgent 只向模型提供代码执行和中断工具。终端按次确认，拒绝后整项任务停止。
- **上下文** Agent Memory 将工具请求和返回值成组保留。默认在 `memory_storage/code_agent/` 保存调用计数和显式记录的经验，短期对话留在内存里。

## 项目结构

```text
hackathon2512/
├── main.py                     # 原有命令行入口
├── src/argus/
│   ├── runtime.py              # 参数、提示和工具确认
│   ├── agents/
│   │   ├── smart_router.py     # 分派、回退与人工反馈
│   │   ├── code_agent/         # 模型与工具的多轮对话
│   │   ├── gui_agent/          # 原有桌面适配器
│   │   └── agent_memory/       # 上下文和调用统计
│   └── tools/                  # 工具注册和各语言执行器
├── tests/                      # 无需密钥的回归测试
├── docs/                       # 产品需求与复现步骤
├── pyproject.toml
└── uv.lock
```

[产品需求](docs/PRD.md) · [复现、Docker 和打包](docs/REPRODUCE.md) · [工具接口](src/argus/tools/code/README.md) · [MIT 许可证](LICENSE)

旧版 Markdown 检查命令仍可通过 `argus-inspect` 或 `python main.py --inspect examples/response.md` 使用。
