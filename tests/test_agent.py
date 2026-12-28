"""Offline contracts for the original Argus CLI, router, memory and tool loop."""

from __future__ import annotations

import io
import json
import queue
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from argus import doctor, runtime
from argus.agents.agent_memory import MemoryManager
from argus.agents.code_agent import CodeAgent
from argus.agents.smart_router import SmartRouter
from argus.config import AgentConfig, model_id
from argus.demo import TASK, make_demo
from argus.tools.base_tool import FunctionTool
from argus.tools.tools_registry import ToolsRegistry

CONFIG = AgentConfig(code_model="demo/test", code_api_key="synthetic-fixture")


def reply(text, calls=(), **metadata):
    msg = SimpleNamespace(content=text, tool_calls=calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=msg, **metadata)])


def call(identifier="test-1", name="count", args='{"value": 7}'):
    return {"id": identifier, "type": "function", "function": {"name": name, "arguments": args}}


def make_agent(steps, approve=None, max_iterations=30):
    """The only registered tool echoes an integer. No model or subprocess is started."""
    seen = []
    invoked = []
    registry = ToolsRegistry()
    registry.register(
        FunctionTool(
            name="count",
            description="return a count",
            parameters_schema={
                "type": "object",
                "properties": {"value": {"type": "integer"}},
                "required": ["value"],
            },
            execute_func=lambda value: invoked.append(value) or {"success": True, "count": value},
        )
    )
    iterator = iter(steps)

    def completion(**kwargs):
        seen.append(kwargs)
        response = next(iterator)
        if isinstance(response, Exception):
            raise response
        return response

    agent = CodeAgent(
        config=CONFIG,
        tools_registry=registry,
        completion_fn=completion,
        memory=MemoryManager(save_dir=None, model=CONFIG.code_model),
        approve=approve,
        max_iterations=max_iterations,
    )
    return agent, seen, invoked


class FakeAgent:
    def __init__(self, results):
        self.results = iter(results)
        self.tasks = []

    def task(self, task, _source, _events):
        self.tasks.append(task)
        return next(self.results)


def execute(router, task="计算总数", *, force=None, source=None, retries=1):
    return router.execute_with_fallback(
        task,
        source or queue.Queue(),
        queue.Queue(),
        force_agent=force,
        max_retries=retries,
    )


@pytest.mark.parametrize(
    "text, expected",
    [
        ("计算 CSV 的总和", "code"),
        ("点击浏览器按钮", "gui"),
        ("hello", "unknown"),
    ],
)
def test_route_is_offline_and_does_not_load_config(monkeypatch, capsys, text, expected):
    monkeypatch.setattr(runtime, "_config", lambda: pytest.fail("preview must not load settings"))
    runtime.main(["--route", text])
    assert json.loads(capsys.readouterr().out)["agent"] == expected


def test_demo_shows_actual_result_without_persistence(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(runtime, "_config", lambda: pytest.fail("demo must not load settings"))
    runtime.main(["--demo"])
    output = capsys.readouterr().out
    assert output in (Path(__file__).resolve().parents[1] / "README.md").read_text("utf-8")
    assert "CodeAgent" in output and "sum_orders" in output and "24 单" in output
    assert list(tmp_path.iterdir()) == []
    assert "argus.agents.gui_agent.agent" not in sys.modules
    assert "argus.ui.app" not in sys.modules


@pytest.mark.parametrize("args", [["--task", "点击按钮"], ["--task", "anything", "--force", "gui"]])
def test_cli_never_starts_desktop(monkeypatch, capsys, args):
    monkeypatch.setattr(runtime, "_config", lambda: pytest.fail("desktop tasks must stop early"))
    monkeypatch.setattr(SmartRouter, "_get_gui_agent", lambda _: pytest.fail("desktop access"))
    with pytest.raises(SystemExit) as status:
        runtime.main(args)
    assert status.value.code == 1
    assert "未连接桌面" in capsys.readouterr().out


def test_original_task_and_force_command_runs_the_tool_loop(monkeypatch, capsys):
    router, _ = make_demo()
    monkeypatch.setattr(runtime, "_config", lambda: CONFIG)
    monkeypatch.setattr(doctor, "find_spec", lambda _: object())
    monkeypatch.setattr(SmartRouter, "_get_code_agent", lambda _: router.code_agent)
    monkeypatch.setattr(SmartRouter, "analyze_task", lambda *_: pytest.fail("forced task rerouted"))
    runtime.main(["--task", TASK, "--force", "code"])
    out = capsys.readouterr().out
    assert "24 单" in out and CONFIG.code_api_key not in out


def test_doctor_code_only_includes_agent_requirements(monkeypatch, capsys):
    monkeypatch.setattr(runtime, "_config", lambda: CONFIG)
    monkeypatch.setattr(doctor, "find_spec", lambda _: object())
    runtime.main(["--doctor"])
    out = capsys.readouterr().out
    assert "GUIAgent" not in out and CONFIG.code_api_key not in out
    monkeypatch.setattr(runtime, "_config", AgentConfig)
    with pytest.raises(SystemExit) as status:
        runtime.main(["--task", "统计 CSV"])
    assert status.value.code == 1
    assert "CodeAgent_MODEL" in capsys.readouterr().out


def test_model_id_compatibility_and_tie_breaker():
    assert model_id("ep-example") == "volcengine/ep-example"
    assert model_id("demo/name") == "demo/name"
    router = SmartRouter(config=CONFIG, completion_fn=lambda **_: reply("CODE:0.85"))
    assert router.analyze_task("help") == ("code", 0.85)
    router.completion_fn = lambda **_: reply("GUI:2.0")
    assert router.analyze_task("help") == ("unknown", 0.0)
    assert "无法判定" in execute(router, "help")


@pytest.mark.parametrize(
    "prediction",
    [
        reply("CODE:0.8", finish_reason="length"),
        reply("CODE:0.8", [call()], finish_reason="tool_calls"),
    ],
)
def test_incomplete_prediction_cannot_route_a_task(prediction):
    router = SmartRouter(config=CONFIG, completion_fn=lambda **_: prediction)
    assert router.analyze_task("help") == ("unknown", 0.0)


@pytest.mark.parametrize("first,task", [("gui", "点击按钮"), ("code", "统计 CSV")])
def test_fallback_in_both_directions_with_connected_test_agents(first, task):
    primary, secondary = FakeAgent(["任务失败"]), FakeAgent(["任务完成"])
    router = SmartRouter(
        config=CONFIG,
        code_agent=primary if first == "code" else secondary,
        gui_agent=primary if first == "gui" else secondary,
    )
    assert execute(router, task) == "任务完成"
    assert primary.tasks == secondary.tasks == [task]


@pytest.mark.parametrize("status,force", [("已拒绝工具调用", None), ("任务失败", "code")])
def test_decline_or_forced_agent_never_falls_back(status, force):
    desktop = FakeAgent(["任务完成"])
    router = SmartRouter(config=CONFIG, code_agent=FakeAgent([status]), gui_agent=desktop)
    assert not router._is_success(execute(router, force=force))
    assert desktop.tasks == []


def test_human_feedback_changes_retry_task():
    source = queue.Queue()
    source.put(
        {
            "name": "SmartRouter",
            "type": "human_response",
            "content": {"action": "modify_task", "modified_task": "统计 JSON"},
        }
    )
    code = FakeAgent(["任务失败", "任务完成"])
    router = SmartRouter(config=CONFIG, code_agent=code)
    assert execute(router, source=source, retries=2) == "任务完成"
    assert code.tasks == ["计算总数", "统计 JSON"]


@pytest.mark.parametrize(
    "replies",
    [
        [reply("checking", [call()]), reply("7")],
        [reply("checking", [call()], finish_reason="tool_calls"), reply("7", finish_reason="stop")],
    ],
    ids=["legacy", "with-reason"],
)
def test_completion_receives_tools_and_a_paired_result(replies):
    agent, seen, invoked = make_agent(replies, approve=lambda *_: True)
    assert agent.task("count", queue.Queue(), queue.Queue()) == "任务完成"
    assert invoked == [7]
    assert seen[0]["tools"][0]["function"]["name"] == "count"
    assert seen[1]["messages"][-2]["tool_calls"][0]["id"] == "test-1"
    result = seen[1]["messages"][-1]
    assert result["role"] == "tool" and result["tool_call_id"] == "test-1"
    assert json.loads(result["content"])["count"] == 7
    assert agent.memory.get_function_stats() == {"count": 1}


def test_cli_fails_when_final_answer_is_truncated(capsys):
    agent, _, invoked = make_agent(
        [reply("", [call()]), reply("先计算", finish_reason="length")],
        approve=lambda *_: True,
    )
    router = SmartRouter(config=CONFIG, code_agent=agent)
    with pytest.raises(SystemExit) as status:
        runtime._execute(router, "统计总数", "code")
    assert status.value.code == 1
    output = capsys.readouterr().out
    assert "截断" in output and "任务完成" not in output
    assert invoked == [7]


@pytest.mark.parametrize("reason", ["length", "max_tokens", "content_filter", "error"])
def test_interrupted_response_never_requests_or_invokes_a_tool(reason):
    agent, seen, invoked = make_agent(
        [reply("checking", [call()], finish_reason=reason)],
        approve=lambda *_: pytest.fail("incomplete call reached approval"),
    )
    result = agent.task("count", queue.Queue(), queue.Queue())
    assert "任务失败" in result
    assert not invoked and len(seen) == 1
    assert agent.memory.get_function_stats() == {}


def test_explicit_refusal_cannot_be_reported_as_completion():
    response = reply("抱歉", finish_reason="stop")
    response.choices[0].message.refusal = "无法回答"
    agent, _, _ = make_agent([response])
    assert "任务失败" in agent.task("count", queue.Queue(), queue.Queue())


def test_no_approval_means_no_execution_or_followup():
    agent, seen, invoked = make_agent([reply("", [call()])])
    assert "已拒绝" in agent.task("count", queue.Queue(), queue.Queue())
    assert invoked == [] and len(seen) == 1


def test_batch_decline_cancels_remaining_calls_and_preserves_pairs():
    approvals = iter([True, False])
    agent, _, invoked = make_agent(
        [reply("", [call("1"), call("2"), call("3")])],
        approve=lambda *_: next(approvals),
    )
    assert "已拒绝" in agent.task("count", queue.Queue(), queue.Queue())
    assert invoked == [7]
    assert [m["tool_call_id"] for m in agent.memory.get_context() if m["role"] == "tool"] == [
        "1",
        "2",
        "3",
    ]


def test_noninteractive_approval_is_declined(monkeypatch):
    monkeypatch.setattr(sys, "stdin", io.StringIO("yes\n"))
    assert runtime.confirm_tool("count", {"value": 7}) is False


def test_stopped_before_first_call():
    agent, seen, _ = make_agent([])
    queue_in = queue.Queue()
    queue_in.put({"name": "CodeAgent", "type": "request", "content": "stop_agent"})
    assert agent.task("count", queue_in, queue.Queue()) == "任务已停止"
    assert seen == []


@pytest.mark.parametrize(
    "responses,limit",
    [
        ([RuntimeError("synthetic-fixture")], 30),
        ([reply("The task is impossible.")], 30),
        ([reply("先计算", finish_reason="tool_calls")], 30),
        ([reply("部分回答", finish_reason="content_filter")], 30),
        ([reply("", finish_reason="stop")], 30),
        ([reply("", [call(args="{")]), reply("done")], 30),
        ([reply("", [call(name="unknown")]), reply("done")], 30),
        ([reply("", [call()])], 1),
    ],
)
def test_invalid_replies_errors_and_limits_are_not_successes(responses, limit):
    agent, _, _ = make_agent(responses, approve=lambda *_: True, max_iterations=limit)
    result = agent.task("count", queue.Queue(), queue.Queue())
    assert not SmartRouter._is_success(result)
    assert "synthetic-fixture" not in result


def test_lightweight_registry_does_not_register_desktop_tools():
    agent = CodeAgent(config=CONFIG, memory=MemoryManager(save_dir=None, model=CONFIG.code_model))
    assert set(agent.tools_registry.get_tool_names()) == {"execute_code", "interrupt_code"}
    assert "argus.tools.screen" not in sys.modules and "argus.tools.mouse" not in sys.modules


def test_memory_pruning_retains_whole_batches(tmp_path):
    memory = MemoryManager(save_dir=str(tmp_path), model="fixture", keep_function_calls=1)
    memory.add_insight("unit", "orders")
    for n in ("1", "2"):
        memory.add_function_call([call(n)])
        memory.add_function_result(n, "count", "ok")
    assert [m["role"] for m in memory.get_context()] == ["assistant", "tool"]
    loaded = MemoryManager(save_dir=str(tmp_path), model="fixture")
    assert loaded.get_function_stats() == {"count": 2} and loaded.insights == {"unit": "orders"}
    assert loaded.get_context() == []


def test_registered_code_adapter_collects_worker_errors_without_running_a_process(monkeypatch):
    from argus.tools.code import create_code_tools

    tools, executor = create_code_tools()
    events = queue.Queue()
    events.put({"type": "text", "content": "partial output"})
    events.put({"type": "error", "content": "fixture error"})
    events.put({"type": "end"})
    monkeypatch.setattr(executor, "run", lambda *_: events)
    result = tools[0].execute(language="python", code="fixture")
    assert result["success"] is False and result["outputs"] == ["partial output"]
    assert result["errors"] == ["fixture error"] and events.empty()


def test_mock_kernel_error_reaches_tool_and_worker_terminates(monkeypatch):
    from argus.tools.code.languages import PythonLanguage

    worker = PythonLanguage()
    events = queue.Queue()
    inputs = iter(
        [
            {
                "parent_header": {"msg_id": "1"},
                "msg_type": "error",
                "content": {"traceback": ["fixture traceback"]},
            },
            {
                "parent_header": {"msg_id": "1"},
                "msg_type": "status",
                "content": {"execution_state": "idle"},
            },
        ]
    )
    monkeypatch.setattr(worker, "start", lambda: None)
    monkeypatch.setattr(worker, "stop", lambda: None)
    worker.km = SimpleNamespace(is_alive=lambda: True)
    worker.kc = SimpleNamespace(execute=lambda _: "1", get_iopub_msg=lambda **_: next(inputs))
    worker._execute_jupyter("fixture", events)
    assert events.get_nowait() == {"type": "error", "content": "fixture traceback"}
    assert events.get_nowait()["type"] == "end"


@pytest.mark.parametrize("answer,approved", [("", False), ("y", False), ("yes", True)])
def test_interactive_approval_is_scoped_to_one_call(monkeypatch, answer, approved):
    source = io.StringIO(answer + "\n")
    output = io.StringIO()
    monkeypatch.setattr(source, "isatty", lambda: True)
    monkeypatch.setattr(output, "isatty", lambda: True)
    monkeypatch.setattr(sys, "stdin", source)
    monkeypatch.setattr(sys, "stdout", output)
    assert runtime.confirm_tool("count", {"value": 7}) is approved
    assert '"value": 7' in output.getvalue()
    assert runtime.confirm_tool("count", {"value": 8}) is False
