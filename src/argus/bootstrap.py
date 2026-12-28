"""Load the project's model settings only when an actual task needs them."""

from __future__ import annotations

import os
from pathlib import Path


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def setup_environment(*, code_only: bool = False) -> Path:
    root = Path.cwd()
    env_path = root / ".env"
    if env_path.is_file():
        from dotenv import dotenv_values

        settings = dotenv_values(env_path, interpolate=False)
        agents = ("CodeAgent",) if code_only else ("CodeAgent", "GUIAgent")
        for agent in agents:
            for suffix in ("MODEL", "API_BASE", "API_KEY"):
                key = f"{agent}_{suffix}"
                if settings.get(key):
                    os.environ.setdefault(key, settings[key])
    return root
