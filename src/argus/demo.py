"""A deterministic two-turn example with a real registry and no external services."""

from __future__ import annotations

import json
from types import SimpleNamespace

from argus.agents.agent_memory import MemoryManager
from argus.agents.code_agent import CodeAgent
from argus.agents.smart_router import SmartRouter
from argus.config import AgentConfig
from argus.tools.base_tool import FunctionTool
from argus.tools.tools_registry import ToolsRegistry

TASK = "计算三天的订单总数，每天分别有 7、12、5 单。"


def _reply(*, messages, **_):
    last = messages[-1]
    if last["role"] == "user":
        message = SimpleNamespace(
            content="先把三天的订单数相加。",
            tool_calls=[
                {
                    "type": "function",
                    "id": "demo-1",
                    "function": {"name": "sum_orders", "arguments": '{"orders":[7,12,5]}'},
                }
            ],
        )
    else:
        total = json.loads(last["content"])["total"]
        message = SimpleNamespace(content=f"三天共收到 {total} 单。", tool_calls=[])
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def make_demo() -> tuple[SmartRouter, str]:
    registry = ToolsRegistry()
    registry.register(
        FunctionTool(
            name="sum_orders",
            description="Sum the supplied order counts.",
            parameters_schema={
                "type": "object",
                "properties": {"orders": {"type": "array", "items": {"type": "integer"}}},
                "required": ["orders"],
            },
            execute_func=lambda orders: {"success": True, "total": sum(orders)},
        )
    )
    config = AgentConfig(code_model="example/local")
    agent = CodeAgent(
        config=config,
        tools_registry=registry,
        completion_fn=_reply,
        memory=MemoryManager(save_dir=None, model=config.code_model),
        approve=lambda name, args: name == "sum_orders" and args == {"orders": [7, 12, 5]},
    )
    return SmartRouter(config=config, code_agent=agent), TASK
