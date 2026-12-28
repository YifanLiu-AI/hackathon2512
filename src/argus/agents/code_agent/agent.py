"""The CodeAgent conversation loop. A host must explicitly approve each tool call."""

from __future__ import annotations

import json
import queue
from queue import Queue

from argus.agents.agent_memory import MemoryManager
from argus.agents.completion import completion_issue
from argus.config import AgentConfig, model_id
from argus.tools.tools_registry import ToolsRegistry

from .default_prompt import default_prompt, default_prompt_end


class CodeAgent:
    def __init__(
        self,
        *,
        config: AgentConfig | None = None,
        tools_registry: ToolsRegistry | None = None,
        memory: MemoryManager | None = None,
        completion_fn=None,
        approve=None,
        max_iterations=30,
    ):
        config = config or AgentConfig.from_env(code_only=True)
        self.model = config.code_model
        self.api_key = config.code_api_key
        self.api_base = config.code_api_base
        self.completion_fn = completion_fn
        self.approve = approve
        self.max_iterations = max_iterations
        self.stop_agent = False
        self.code_executer = None
        # Never reuse a global registry that a desktop client might have populated.
        if tools_registry is None:
            from argus.tools.code import create_code_tools

            tools_registry = ToolsRegistry()
            tools, self.code_executer = create_code_tools()
            tools_registry.register_multiple(tools)
        self.tools_registry = tools_registry
        languages = self.code_executer.language_list if self.code_executer else []
        self.SYSTEM_PROMPT = default_prompt.format(language=", ".join(languages) or "none")
        self.SYSTEM_PROMPT_END = default_prompt_end
        self.memory = memory or MemoryManager(
            agent_name="CodeAgent",
            max_tokens=8000,
            keep_last_screenshots=0,
            keep_function_calls=10,
            save_dir="./memory_storage/code_agent",
            model=self.model,
        )
        self.memory.set_system_prompt(self.SYSTEM_PROMPT)

    @staticmethod
    def _send(target: Queue, kind: str, content):
        target.put({"name": "CodeAgent", "type": kind, "content": content})

    def _check_stop(self, source: Queue):
        # Poll between turns, preserving unrelated host events. The original listener
        # survived completed tasks and could steal the next agent's messages.
        for _ in range(source.qsize()):
            try:
                event = source.get_nowait()
            except queue.Empty:
                break
            if (
                event.get("name") == "CodeAgent"
                and event.get("type") == "request"
                and event.get("content") == "stop_agent"
            ):
                self.stop_agent = True
                break
            source.put(event)
        return self.stop_agent

    def _complete(self):
        completion = self.completion_fn
        if completion is None:
            from litellm import completion

        response = completion(
            model=model_id(self.model),
            api_base=self.api_base or None,
            api_key=self.api_key,
            messages=self.memory.get_context(),
            tools=self.tools_registry.get_function_schemas(),
            tool_choice="auto",
            stream=False,
        )
        return response.choices[0]

    def _invoke(self, name: str, raw):
        try:
            arguments = json.loads(raw) if isinstance(raw, str) else raw
        except ValueError:
            arguments = None
        tool = self.tools_registry.get_tool(name)
        if not tool or not isinstance(arguments, dict):
            return {"success": False, "error": "未知工具或参数格式不正确"}
        valid, error = tool.validate_parameters(arguments)
        if not valid:
            return {"success": False, "error": error}
        if self.approve is None or self.approve(name, arguments) is not True:
            return {"success": False, "declined": True, "error": "用户未授权"}
        return self.tools_registry.execute_tool_call(name, arguments)

    def _execute_tool_calls(self, tool_calls, message_to_client, message_from_client=None):
        results = []
        declined = False
        for call in tool_calls:
            function = call["function"]
            name = function["name"]
            if message_from_client is not None:
                self._check_stop(message_from_client)
            if declined or self.stop_agent:
                result = {"success": False, "declined": True, "error": "已跳过"}
            else:
                result = self._invoke(name, function.get("arguments", "{}"))
            declined = declined or result.get("declined", False)
            # Every request needs a paired response, even if the user declined the batch.
            self.memory.add_function_result(
                call["id"],
                name,
                json.dumps(result, ensure_ascii=False),
            )
            for output in result.get("outputs", []):
                self._send(message_to_client, "text", output)
            if result.get("error"):
                self._send(message_to_client, "text", result["error"])
            self._send(
                message_to_client,
                "tool_result",
                {
                    "function": name,
                    "success": bool(result.get("success")),
                },
            )
            results.append(result)
        return results

    def task(self, description: str, message_from_client: Queue, message_to_client: Queue) -> str:
        self.stop_agent = False
        self.memory.add("user", description)
        self._send(message_to_client, "status", "[START]")
        last_failed = False
        try:
            for _ in range(self.max_iterations):
                if self._check_stop(message_from_client):
                    return "任务已停止"
                choice = self._complete()
                if self._check_stop(message_from_client):
                    return "任务已停止"
                issue = completion_issue(choice)
                if issue:
                    return f"任务失败，{issue}"
                message = choice.message
                content = message.content or ""
                if content.strip():
                    self._send(message_to_client, "ai_content", content)

                calls = getattr(message, "tool_calls", None)
                if not calls:
                    self.memory.add("assistant", content)
                    if not content.strip() or last_failed:
                        return "任务失败，缺少有效回复或最后一次工具调用失败"
                    if any(
                        word in content.lower()
                        for word in (
                            "the task is impossible",
                            "任务不可能",
                            "无法完成",
                            "任务失败",
                            "未完成",
                        )
                    ):
                        return "任务失败，模型未完成请求"
                    return "任务完成"

                batch = [
                    call.model_dump() if hasattr(call, "model_dump") else call for call in calls
                ]
                if any(
                    not call.get("id") or not call.get("function", {}).get("name") for call in batch
                ):
                    return "任务失败，模型返回了不完整的工具调用"
                self.memory.add_function_call(batch, content)
                results = self._execute_tool_calls(batch, message_to_client, message_from_client)
                if self.stop_agent:
                    return "任务已停止"
                if any(result.get("declined") for result in results):
                    return "已拒绝工具调用，任务已停止"
                last_failed = any(not result.get("success") for result in results)
            return f"任务失败，达到 {self.max_iterations} 轮上限"
        except KeyboardInterrupt:
            if self.code_executer and self.code_executer.is_running():
                self.code_executer.interrupt()
            return "已取消任务"
        except Exception as exc:
            self._send(message_to_client, "status", "[ERROR]")
            # Never print a provider exception verbatim. It can include request secrets.
            return f"任务失败 ({type(exc).__name__})，请检查模型配置和工具参数"
        finally:
            self._send(message_to_client, "status", "[STOP]")
