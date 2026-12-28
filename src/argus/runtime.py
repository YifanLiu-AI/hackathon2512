"""Argus command-line host. Desktop agents are never connected here."""

from __future__ import annotations

import argparse
import json
import queue
import sys

from argus import __version__
from argus.agents.smart_router import SmartRouter
from argus.config import AgentConfig
from argus.doctor import run_doctor


def _printable(text) -> str:
    # Keep output from providers and tools from injecting terminal control sequences.
    return "".join(ch if ch.isprintable() or ch in "\n\t" else ascii(ch)[1:-1] for ch in str(text))


class ConsoleEvents:
    """Handle the original queue events synchronously, including the last answer."""

    def put(self, event):
        content = event.get("content", "")
        if event["type"] in {"ai_content", "text"}:
            print(_printable(content), flush=True)
        elif event["type"] == "tool_result":
            status = "成功" if content.get("success") else "未成功"
            print(f"[工具] {_printable(content['function'])} · {status}", flush=True)


def confirm_tool(name: str, arguments: dict) -> bool:
    print(f"[待确认] {_printable(name)}")
    print(_printable(json.dumps(arguments, ensure_ascii=False, indent=2)))
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print("工具调用需要在交互终端中确认。")
        return False
    try:
        return (
            input(
                "将以当前用户权限在本机运行，输出会发给模型。输入 yes 同意本次调用 [默认拒绝] "
            ).strip()
            == "yes"
        )
    except EOFError:
        return False


def print_doctor_result(result: dict) -> None:
    print("Argus Doctor · CodeAgent")
    for check in result["checks"]:
        print(f"[{check['status'].upper()}] {check['name']} · {check['detail']}")
    print(f"通过 {result['passed']} 项，提醒 {result['warned']} 项，失败 {result['failed']} 项")


def _execute(router: SmartRouter, task: str, force: str | None) -> None:
    result = router.execute_with_fallback(
        task,
        queue.Queue(),
        ConsoleEvents(),
        force_agent=force,
        max_retries=1,
    )
    print(_printable(result))
    if not router._is_success(result):
        raise SystemExit(1)


def _config() -> AgentConfig:
    from argus.bootstrap import setup_environment

    try:
        setup_environment(code_only=True)
    except ImportError:
        print("读取 .env 需要安装模型依赖。执行 uv sync --locked --extra agent", file=sys.stderr)
        raise SystemExit(1) from None
    return AgentConfig.from_env(code_only=True)


def run_smart_agent(task_description: str, force_agent: str | None = None):
    if force_agent == "gui" or (
        not force_agent and SmartRouter.classify(task_description)[0] == "gui"
    ):
        # A desktop request can be identified before reading any model configuration.
        return _execute(SmartRouter(config=AgentConfig()), task_description, force_agent)
    config = _config()
    readiness = run_doctor(config, code_only=True)
    if readiness["failed"]:
        print_doctor_result(readiness)
        raise SystemExit(1)
    router = SmartRouter(config=config, approve=confirm_tool)
    return _execute(router, task_description, force_agent)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="argus",
        description="Argus 双 Agent 任务路由与代码助手",
        allow_abbrev=False,
        epilog='示例  argus --task "分析 7、12、5 的均值" --force code',
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--task", metavar="TASK", help="交给 Smart Router 分派的任务")
    mode.add_argument("--route", metavar="TASK", help="离线查看规则给出的路由建议")
    mode.add_argument("--demo", action="store_true", help="用模拟回复演示工具调用与结果回传")
    mode.add_argument("--doctor", action="store_true", help="检查代码模型配置与依赖，不请求模型")
    mode.add_argument("--inspect", metavar="FILE", help="兼容旧版 Markdown 检查命令")
    parser.add_argument("--force", choices=("code", "gui"), help="指定任务类型，命令行仅执行 code")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def run_cli(argv: list[str] | None = None):
    argv = list(sys.argv[1:] if argv is None else argv)
    # Preserve positional Markdown paths, stdin and the legacy --inspect options.
    agent_options = {
        "--task",
        "--route",
        "--demo",
        "--doctor",
        "--force",
        "--version",
        "--help",
        "-h",
    }
    if argv and not any(arg.split("=", 1)[0] in agent_options for arg in argv):
        from argus.inspect_cli import main as inspect_main

        return inspect_main(argv)
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.force and args.task is None:
        parser.error("--force 需要指定 --task")
    if args.task is not None:
        if not args.task.strip():
            parser.error("请提供任务描述")
        return run_smart_agent(args.task, args.force)
    if args.route is not None:
        if not args.route.strip():
            parser.error("请提供任务描述")
        agent, score = SmartRouter.classify(args.route)
        print(json.dumps({"agent": agent, "confidence": round(score, 2)}))
    elif args.demo:
        from argus.demo import make_demo

        router, task = make_demo()
        print(f"[离线示例] {task}")
        _execute(router, task, None)
    elif args.doctor:
        result = run_doctor(_config(), code_only=True)
        print_doctor_result(result)
        if result["failed"]:
            raise SystemExit(1)
    else:
        parser.print_help()


def main(argv: list[str] | None = None):
    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8")
    try:
        return run_cli(argv)
    except KeyboardInterrupt:
        print("任务已中断", file=sys.stderr)
        raise SystemExit(130) from None
