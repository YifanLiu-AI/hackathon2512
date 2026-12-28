"""Model configuration shared by the router and its agents."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def model_id(name: str) -> str:
    """Preserve the project's bare Volcengine IDs and accept LiteLLM provider/name."""
    return name if "/" in name else f"volcengine/{name}"


@dataclass(frozen=True)
class AgentConfig:
    gui_model: str = ""
    gui_api_base: str = ""
    gui_api_key: str = field(default="", repr=False)
    code_model: str = ""
    code_api_base: str = ""
    code_api_key: str = field(default="", repr=False)

    @classmethod
    def from_env(cls, *, code_only: bool = False) -> "AgentConfig":
        return cls(
            gui_model="" if code_only else os.getenv("GUIAgent_MODEL", "").strip(),
            gui_api_base="" if code_only else os.getenv("GUIAgent_API_BASE", "").strip(),
            gui_api_key="" if code_only else os.getenv("GUIAgent_API_KEY", "").strip(),
            code_model=os.getenv("CodeAgent_MODEL", "").strip(),
            code_api_base=os.getenv("CodeAgent_API_BASE", "").strip(),
            code_api_key=os.getenv("CodeAgent_API_KEY", "").strip(),
        )

    def missing_required(self, *, code_only: bool = False) -> list[str]:
        required = {
            "CodeAgent_MODEL": self.code_model,
            "CodeAgent_API_KEY": self.code_api_key,
        }
        if not code_only:
            required.update(GUIAgent_MODEL=self.gui_model, GUIAgent_API_KEY=self.gui_api_key)
        return [name for name, value in required.items() if not value]
