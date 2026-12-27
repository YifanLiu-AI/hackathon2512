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
        [sys.executable, "-I", "-S", str(app), "--strict", "--inspect", "-"],
        input="~~~json\n{}\n~~~\n",
        text=True,
        capture_output=True,
        check=True,
    )
    assert json.loads(result.stdout)["blocks"] == [{"language": "json", "lines": 1}]
    with zipfile.ZipFile(archive) as z, tarfile.open(tar, "r:gz") as t:
        assert sorted(z.namelist()) == sorted(t.getnames())
        for name in z.namelist():
            assert "/ui/" not in name and "/agents/" not in name and ".env" not in name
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
