# CodeAgent 工具接口

CodeAgent 为每个会话创建一个独立的 `ToolsRegistry`，注册 `execute_code` 和 `interrupt_code`。终端会在调用前显示函数名与完整参数，只有用户确认本次调用后才执行。

| 工具 | 参数 | 结果 |
| --- | --- | --- |
| `execute_code` | `language` 和 `code` | `success`、`outputs`、`errors`、`output` 与 `error` |
| `interrupt_code` | 无 | `success`、`message` 与 `was_running` |

Python 使用 Jupyter 内核。Bash、PowerShell 根据本机可用命令注册。代码以当前用户权限运行，输出会作为工具结果进入下一轮模型上下文。工具注册表本身不负责隔离或授权。自行嵌入时应在宿主中逐次确认。

## 查看可用工具

```python
from argus.tools.code import create_code_tools
from argus.tools.tools_registry import ToolsRegistry

tools, executor = create_code_tools()
registry = ToolsRegistry()
registry.register_multiple(tools)
print(registry.get_tool_names())
print(executor.language_list)
```

上面的代码只创建注册表并查看可用语言。内核在批准实际的 Python 调用后启动。

## 读取执行结果

底层 `Code.run` 返回消息队列。`text` 表示文本，`error` 表示执行失败，`end` 表示本次执行结束。Python 还可以发出图像和富文本消息。工具适配器收集文本与错误并回传给助手。内核启动期间队列可能暂时为空，宿主应等到 `end` 再汇总结果。

完整示例请见[项目首页](../../../../README.md)和[离线测试](../../../../tests/test_agent.py)。
