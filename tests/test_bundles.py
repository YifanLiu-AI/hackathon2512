import hashlib
import json
import runpy
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
bundle = runpy.run_path(str(ROOT / "scripts/release_bundle.py"))


def test_rebuild_matches_and_cli_runs_without_dependencies(tmp_path):
    app, archive, tar, checksums = bundle["build"](tmp_path / "first")
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-X", "utf8", str(app), "--strict", "--inspect", "-"],
        input="~~~json\n{}\n~~~\n",
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=True,
    )
    assert json.loads(result.stdout)["blocks"] == [{"language": "json", "lines": 1}]
    demo = subprocess.run(
        [sys.executable, "-I", "-S", "-X", "utf8", str(app), "--demo"],
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=True,
    )
    assert "CodeAgent" in demo.stdout and "sum_orders" in demo.stdout and "24" in demo.stdout
    with zipfile.ZipFile(archive) as z, tarfile.open(tar, "r:gz") as t:
        assert sorted(z.namelist()) == sorted(t.getnames())
        paths = {name.split("/", 1)[1] for name in z.namelist()}
        assert {
            "src/argus/agents/smart_router.py",
            "src/argus/agents/code_agent/agent.py",
            "src/argus/agents/completion.py",
            "src/argus/agents/gui_agent/agent.py",
            "src/argus/agents/agent_memory/memory.py",
            "src/argus/tools/tools_registry.py",
            "tests/test_agent.py",
            "docs/REPRODUCE.md",
            ".env.example",
        } <= paths
        assert all(".env" not in name or name == ".env.example" for name in paths)
        assert all("memory_storage" not in name for name in paths)
    for line in checksums.read_text().splitlines():
        digest, name = line.split()
        assert hashlib.sha256((app.parent / name).read_bytes()).hexdigest() == digest
    again = bundle["build"](tmp_path / "second")
    assert [p.read_bytes() for p in again] == [
        p.read_bytes() for p in (app, archive, tar, checksums)
    ]


def test_rejects_incomplete_source(tmp_path):
    with pytest.raises(ValueError, match="missing or invalid"):
        bundle["build"](tmp_path / "dist", root=tmp_path)
