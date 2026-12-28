"""Smart Router for Argus. Classify first, then initialize only the selected agent."""

from __future__ import annotations

import queue
import re
import time

from argus.agents.completion import completion_issue
from argus.config import AgentConfig, model_id

GUI_KEYWORDS = (
    "打开",
    "点击",
    "拖拽",
    "窗口",
    "界面",
    "按钮",
    "菜单",
    "截图",
    "屏幕",
    "鼠标",
    "键盘输入",
    "应用",
    "程序",
    "浏览器",
    "文件夹",
    "桌面",
    "任务栏",
    "click",
    "drag",
    "screenshot",
    "button",
    "browser",
    "window",
)
CODE_KEYWORDS = (
    "计算",
    "算法",
    "函数",
    "变量",
    "循环",
    "判断",
    "数据处理",
    "文件读写",
    "json",
    "csv",
    "api",
    "数学",
    "统计",
    "绘图",
    "分析数据",
    "print",
    "代码",
    "脚本",
    "程序设计",
    "python",
    "calculate",
    "function",
    "script",
)


class SmartRouter:
    """Route a task, try another connected agent and accept host feedback on failure."""

    def __init__(
        self,
        *,
        config: AgentConfig | None = None,
        code_agent=None,
        gui_agent=None,
        allow_gui: bool = False,
        completion_fn=None,
        approve=None,
    ):
        self.config = config or AgentConfig.from_env(code_only=not allow_gui)
        self.gui_agent = gui_agent
        self.code_agent = code_agent
        self.allow_gui = allow_gui
        self.approve = approve
        self.completion_fn = completion_fn
        self.model = self.config.gui_model
        self.api_key = self.config.gui_api_key
        self.api_base = self.config.gui_api_base
        self.routing_model = self.config.code_model or self.model
        self.routing_api_key = self.config.code_api_key if self.config.code_model else self.api_key
        self.routing_api_base = (
            self.config.code_api_base if self.config.code_model else self.api_base
        )

    @property
    def gui_available(self) -> bool:
        return self.gui_agent is not None or self.allow_gui

    def _get_gui_agent(self):
        if self.gui_agent is None:
            if not self.allow_gui:
                raise RuntimeError("当前会话没有连接 GUIAgent")
            from argus.agents.gui_agent.agent import GUIAgent

            self.gui_agent = GUIAgent()
        return self.gui_agent

    def _get_code_agent(self):
        if self.code_agent is None:
            from argus.agents.code_agent import CodeAgent

            self.code_agent = CodeAgent(config=self.config, approve=self.approve)
        return self.code_agent

    @staticmethod
    def classify(task_description: str) -> tuple[str, float]:
        """The offline rules are shared by the preview and actual task execution."""
        task = task_description.lower()
        gui = sum(word in task for word in GUI_KEYWORDS)
        code = sum(word in task for word in CODE_KEYWORDS)
        if gui == code:
            return "unknown", 0.0
        return ("gui" if gui > code else "code"), min(0.6 + max(gui, code) * 0.1, 0.95)

    def analyze_task(self, task_description: str) -> tuple[str, float]:
        route = self.classify(task_description)
        if route[0] != "unknown":
            return route
        return self._llm_analyze(task_description)

    def _llm_analyze(self, task: str) -> tuple[str, float]:
        """Ask a configured model only for ambiguous tasks. Unclear answers stop here."""
        if not self.routing_model or not self.routing_api_key:
            return "unknown", 0.0
        try:
            completion = self.completion_fn
            if completion is None:
                from litellm import completion

            response = completion(
                model=model_id(self.routing_model),
                api_key=self.routing_api_key,
                api_base=self.routing_api_base or None,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "判断任务类型。界面操作用 GUI，计算、代码或数据分析用 CODE。"
                            "只回答 GUI:0.90 或 CODE:0.85 这样的类型与置信度。"
                        ),
                    },
                    {"role": "user", "content": task},
                ],
                temperature=0.3,
            )
            choice = response.choices[0]
            if completion_issue(choice) or getattr(choice.message, "tool_calls", None):
                return "unknown", 0.0
            answer = choice.message.content.strip()
            match = re.fullmatch(r"(GUI|CODE)\s*[:：]\s*(0(?:\.\d+)?|1(?:\.0+)?)", answer, re.I)
            if match:
                return match[1].lower(), float(match[2])
        except Exception:
            # A provider exception can contain credentials, URLs and request contents.
            pass
        return "unknown", 0.0

    def execute_with_fallback(
        self,
        task: str,
        msg_from_client: queue.Queue,
        msg_to_client: queue.Queue,
        force_agent: str | None = None,
        max_retries: int = 2,
    ) -> str:
        current_task = task
        errors = []

        def send(content, kind="text"):
            msg_to_client.put({"name": "SmartRouter", "type": kind, "content": content})

        for attempt in range(1, max_retries + 1):
            if force_agent not in {None, "gui", "code"}:
                return "任务失败，未知 Agent"
            selected, score = (force_agent, 1.0) if force_agent else self.analyze_task(current_task)
            if selected == "unknown":
                return "任务失败，无法判定任务类型。可为代码任务指定 --force code"
            if selected == "gui" and not self.gui_available:
                return "任务未执行，路由指向 GUIAgent。当前命令行未连接桌面"

            order = [selected]
            if not force_agent and self.gui_available:
                order.append("gui" if selected == "code" else "code")
            for index, name in enumerate(order):
                label = "CodeAgent" if name == "code" else "GUIAgent"
                send(f"[路由] {label} ({score:.2f})" if not index else f"[回退] 切换到 {label}")
                try:
                    agent = self._get_code_agent() if name == "code" else self._get_gui_agent()
                    result = agent.task(current_task, msg_from_client, msg_to_client)
                except Exception as exc:
                    result = f"任务失败 ({type(exc).__name__})"
                if self._is_success(result):
                    return result
                # A decision to decline or cancel applies to the entire task.
                if isinstance(result, str) and result.startswith(
                    ("已取消", "已拒绝", "任务已停止")
                ):
                    return result
                errors.append(f"{label} · {result}")

            if attempt >= max_retries:
                break
            send(
                {
                    "original_task": task,
                    "current_task": current_task,
                    "errors": errors.copy(),
                    "retry_count": attempt,
                    "max_retries": max_retries,
                },
                "human_intervention_needed",
            )
            reply = self._wait_for_human_intervention(msg_from_client, msg_to_client)
            if not reply:
                return "任务失败，等待人工确认超时"
            action = reply.get("action")
            if action == "modify_task":
                current_task = reply.get("modified_task") or current_task
            elif action == "retry":
                force_agent = reply.get("force_agent", force_agent)
            elif action == "provide_context":
                current_task += "\n\n补充信息 " + reply.get("context", "")
            elif action == "completed":
                return "任务已完成 (人类人工执行)"
            elif action == "skip":
                return "任务已跳过（人类介入）"
            else:
                return "任务失败，无法识别人工反馈"
        return "任务失败\n" + "\n".join(errors)

    def _wait_for_human_intervention(
        self,
        msg_from_client: queue.Queue,
        msg_to_client: queue.Queue,
        timeout: int = 300,
    ) -> dict | None:
        deadline = time.monotonic() + timeout
        while (remaining := deadline - time.monotonic()) > 0:
            try:
                msg = msg_from_client.get(timeout=remaining)
            except queue.Empty:
                break
            if msg.get("name") == "SmartRouter" and msg.get("type") == "human_response":
                return msg.get("content")
        return None

    @staticmethod
    def _is_success(result: str) -> bool:
        if not isinstance(result, str):
            return False
        text = result.lower()
        failures = (
            "失败",
            "错误",
            "未完成",
            "未执行",
            "已拒绝",
            "取消",
            "停止",
            "不可能",
            "超过最大",
            "error",
            "failed",
            "impossible",
            "not done",
            "unsuccessful",
        )
        if any(word in text for word in failures):
            return False
        return any(
            word in text
            for word in (
                "完成",
                "成功",
                "finished",
                "success",
                "done",
                "任务结束",
                "task ended",
            )
        )


_routers = {}


def get_router(*, allow_gui: bool = False) -> SmartRouter:
    """Keep sessions with desktop access separate from ordinary code sessions."""
    if allow_gui not in _routers:
        _routers[allow_gui] = SmartRouter(allow_gui=allow_gui)
    return _routers[allow_gui]
