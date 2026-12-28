"""Readiness checks without model requests or desktop imports."""

from __future__ import annotations

import platform
from dataclasses import asdict, dataclass
from importlib.util import find_spec
from typing import Any

from .config import AgentConfig


@dataclass
class Check:
    name: str
    status: str
    detail: str


def run_doctor(config: AgentConfig, *, code_only: bool = False) -> dict[str, Any]:
    missing = config.missing_required(code_only=code_only)
    bases = [] if config.code_api_base else ["CodeAgent_API_BASE"]
    if not code_only and not config.gui_api_base:
        bases.append("GUIAgent_API_BASE")
    packages = ("litellm", "dotenv", "jupyter_client", "ipykernel")
    absent = [name for name in packages if find_spec(name) is None]
    checks = [
        Check(
            "required_env",
            "fail" if missing else "pass",
            "缺少 " + ", ".join(missing) if missing else "模型和密钥已配置",
        ),
        Check(
            "api_base",
            "warn" if bases else "pass",
            ", ".join(bases) + " 使用服务商默认地址" if bases else "已配置服务地址",
        ),
        Check(
            "agent",
            "fail" if absent else "pass",
            "缺少 " + ", ".join(absent) + "。执行 uv sync --locked --extra agent"
            if absent
            else "模型和代码工具依赖已安装",
        ),
    ]
    if not code_only:
        checks.append(_check_platform())
    return {
        "total": len(checks),
        "passed": sum(c.status == "pass" for c in checks),
        "warned": sum(c.status == "warn" for c in checks),
        "failed": sum(c.status == "fail" for c in checks),
        "checks": [asdict(c) for c in checks],
    }


def _check_platform() -> Check:
    system = platform.system().lower()
    if system != "windows":
        return Check(
            "platform", "warn", f"current platform is {system}, GUI mode is Windows-priority"
        )
    return Check("platform", "pass", "windows platform detected")
