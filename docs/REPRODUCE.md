# 复现 Argus

在仓库根目录运行以下命令。推荐 Python 3.11，项目要求 Python 3.10 及以上。测试和离线示例无需模型密钥、桌面或系统输入权限。

## 1. 先看本地结果

```bash
python main.py --demo
python main.py --route "统计 CSV 中每个商品的销量"
python main.py --route "点击浏览器里的导出按钮"
python main.py --route "请帮我看看"
```

示例先显示 `CodeAgent` 和 `sum_orders`，随后显示 `三天共收到 24 单。`。三个路由预览依次返回 `code`、`gui` 和 `unknown`。规则分数仅反映关键词命中情况。

```bash
python main.py --task "点击浏览器里的导出按钮"
```

预期退出码为 `1`，原因是命令行没有连接桌面。这个例子不会请求模型或打开窗口。

## 2. 安装和测试

```bash
uv sync --locked --python 3.11
uv run --locked ruff check main.py src tests scripts
uv run --locked python -m pytest -q
uv run --locked python -m argus --demo
```

[核心回归测试](../tests/test_agent.py) 使用内存队列、模拟模型回复和无副作用的计数工具。它覆盖两种助手互相回退、人工修改任务、强制路由、逐次拒绝、模型错误、轮次上限和工具上下文配对。测试没有访问真实模型、运行模型生成的代码或操作桌面。

## 3. 接入真实模型

复制 [`.env.example`](../.env.example) 为当前工作目录下的 `.env`，填写 `CodeAgent_MODEL` 与 `CodeAgent_API_KEY`。需要自定义接口时再设置 `CodeAgent_API_BASE`。系统环境变量优先。命令行不会向上级目录寻找配置。

```bash
uv sync --locked --python 3.11 --extra agent
uv run --locked --extra agent argus --doctor
uv run --locked --extra agent python main.py --task "计算 7、12、5 的总和" --force code
```

`--doctor` 检查变量名与依赖。服务商地址留空时会提示使用默认地址。真实请求需要支持工具调用的模型，可能产生费用。助手可直接回答，也可申请调用工具。确认前请检查代码和可能回传的输出。脚本在当前用户的本机环境运行，可能读取或修改该用户能访问的文件。

| 现象 | 处理方法 |
| --- | --- |
| 显示 `缺少 litellm` 等提示 | 运行带 `--extra agent` 的安装和启动命令 |
| 出现 `无法判定任务类型` | 明确描述任务，或给代码任务加上 `--force code` |
| 工具调用被拒绝 | 在交互终端检查请求。输入 `yes` 只批准当前一次调用 |
| 模型请求失败 | 核对服务商前缀、接入点、密钥和工具调用支持。请勿在日志或 issue 中粘贴密钥 |
| 需要重置短期对话 | 启动新的 CLI 任务。嵌入式宿主也可调用 `MemoryManager.clear_short_term()` |

CodeAgent 每项任务最多运行 30 轮。命令行正常完成返回 `0`，配置缺失、任务停止或失败返回 `1`，参数错误返回 `2`。`--doctor` 通过只表示依赖和配置齐备，首次实际请求才能确认模型可用。

## 4. 使用 Docker 复现离线示例

```bash
docker compose build argus
docker compose run --rm -T argus
docker compose run --rm -T argus --route "统计 CSV"
```

Compose 将容器设为只读并关闭运行时网络。容器只安装离线示例所需的代码，正式任务请使用带 `agent` 依赖的 Python 环境。

## 5. 检查分发包

```bash
uv build
uv run --locked python scripts/release_bundle.py
```

`dist/` 中的 wheel 提供 `argus` 与 `argus-inspect` 两条命令。`argus-dual-agent-*.pyz` 可用 Python 直接执行 `--demo`，同时生成 ZIP、tar.gz 和对应的 SHA-256 清单。Windows 的 `argus-offline.exe` 面向离线示例、路由预览和旧版检查命令。正式任务请使用 Python 包的 `agent` 可选依赖。

```bash
uv run --locked argus-inspect --doctor
uv run --locked argus-inspect examples/response.md --strict
```

这两条命令检查旧版 Markdown 辅助工具。主命令的 `argus --doctor` 则检查 CodeAgent。

若要检查整个示例目录，可执行 `uv run --locked argus-inspect examples --strict`。其中一份示例故意缺少结束标记，命令因此返回 `1`。

```text
已读 2 份文档，找到 2 个完整代码块，1 条提示，0 个读取问题。
incomplete.md:3 · 代码块没有结束。请在末尾另起一行，补上和开头相同的标记。
```
