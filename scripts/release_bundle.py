"""Create portable, allowlisted CLI bundles. Does not publish anything."""

from __future__ import annotations

import gzip
import hashlib
import io
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from argus import __version__

MODULES = (
    "__init__.py",
    "__main__.py",
    "agents/__init__.py",
    "agents/agent_memory/__init__.py",
    "agents/agent_memory/memory.py",
    "agents/code_agent/__init__.py",
    "agents/code_agent/agent.py",
    "agents/code_agent/code_parser.py",
    "agents/code_agent/default_prompt.py",
    "agents/completion.py",
    "agents/gui_agent/__init__.py",
    "agents/gui_agent/action_parser.py",
    "agents/gui_agent/agent.py",
    "agents/gui_agent/default_prompt.py",
    "agents/smart_router.py",
    "bootstrap.py",
    "config.py",
    "demo.py",
    "doctor.py",
    "folder.py",
    "inspect_cli.py",
    "inspector.py",
    "runtime.py",
    "tools/__init__.py",
    "tools/base_tool.py",
    "tools/code/__init__.py",
    "tools/code/base_language.py",
    "tools/code/code.py",
    "tools/code/languages/__init__.py",
    "tools/code/languages/bash.py",
    "tools/code/languages/powershell.py",
    "tools/code/languages/python.py",
    "tools/keyboard/__init__.py",
    "tools/keyboard/keyboard.py",
    "tools/mouse/__init__.py",
    "tools/mouse/mouse.py",
    "tools/screen/__init__.py",
    "tools/screen/screen.py",
    "tools/tools_registry.py",
    "tools/window/__init__.py",
    "tools/window/window.py",
    "ui/app.py",
    "ui/visualizer.py",
)
FILES = (
    "LICENSE",
    "README.md",
    "main.py",
    "pyproject.toml",
    "uv.lock",
    "examples/response.md",
    "examples/incomplete.md",
    "docs/PRD.md",
    "docs/REPRODUCE.md",
    ".env.example",
    "src/argus/tools/code/README.md",
    "tests/test_agent.py",
    "tests/test_base_tool.py",
    "tests/test_code_parser.py",
    "tests/test_doctor.py",
    "tests/test_folder.py",
    "tests/test_inspect.py",
    "tests/test_markdown.py",
    "tests/test_bundles.py",
    "Dockerfile",
    "docker-compose.yml",
    ".dockerignore",
    "Makefile",
    "scripts/release_bundle.py",
) + tuple("src/argus/" + name for name in MODULES)


def write_zip(target: Path, entries: dict[str, bytes]):
    with zipfile.ZipFile(target, "w") as z:
        for name, content in sorted(entries.items()):
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, content, compress_type=zipfile.ZIP_DEFLATED)


def build(output: Path, root: Path = ROOT):
    files = {}
    for name in FILES:
        source = root / name
        if (
            not source.is_file()
            or source.is_symlink()
            or not source.resolve().is_relative_to(root.resolve())
        ):
            raise ValueError(f"missing or invalid distribution file: {name}")
        files[name] = source.read_bytes()

    output.mkdir(exist_ok=True, parents=True)
    name = f"argus-dual-agent-{__version__}"
    portable = output / f"{name}.pyz"
    zip_path = output / f"{name}.zip"
    tar_path = output / f"{name}.tar.gz"
    sources = {name + "/" + k: v for k, v in files.items()}
    write_zip(zip_path, sources)
    modules = {"argus/" + k: files["src/argus/" + k] for k in MODULES}
    write_zip(
        portable,
        {
            **modules,
            "__main__.py": b"from argus.runtime import main\nmain()\n",
            "LICENSE": files["LICENSE"],
        },
    )
    with (
        tar_path.open("wb") as stream,
        gzip.GzipFile(fileobj=stream, mode="wb", filename="", mtime=0) as compressed,
        tarfile.open(mode="w", fileobj=compressed) as bundle,
    ):
        for path, body in sorted(sources.items()):
            info = tarfile.TarInfo(path)
            info.size = len(body)
            bundle.addfile(info, io.BytesIO(body))

    items = (portable, zip_path, tar_path)
    checksums = output / (name + ".sha256")
    checksums.write_bytes(
        "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in items).encode(
            "ascii"
        )
    )
    return (*items, checksums)


if __name__ == "__main__":
    for artifact in build(ROOT / "dist"):
        print(artifact.name)
