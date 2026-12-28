"""Folder mode through the same CLI used in scripts and in CI."""

import json
from pathlib import Path

import pytest

from argus.runtime import main


def note(root: Path, name: str, text: str = "~~~py\nomitted-code\n~~~\n") -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def run(capsys, root, *args, status=0):
    if status:
        with pytest.raises(SystemExit) as exit:
            main([str(root), *args])
        assert exit.value.code == status
    else:
        main([str(root), *args])
    return capsys.readouterr().out


def test_walk_in_order_ignore_prose_and_generated_files(tmp_path, capsys):
    note(tmp_path, "月报/介绍.md", "只是文字")
    note(tmp_path, "b/notes.MARKDOWN", "\ufeff标题\n\n~~~python\nomitted-code\n~~~\n")
    note(tmp_path, "a.MD")
    for name in (".git", "node_modules", "build", "dist", ".venv", "__pycache__"):
        note(tmp_path, name + "/bad.md", "~~~")
    note(tmp_path, "other.txt", "~~~")
    output = run(capsys, tmp_path, "--strict", "--format", "json")
    assert "omitted-code" not in output and str(tmp_path) not in output
    report = json.loads(output)
    assert report["summary"] == {"files": 3, "blocks": 2, "issues": 0, "errors": 0}
    a, b, prose = report["files"]
    assert [x["path"] for x in (a, b, prose)] == ["a.MD", "b/notes.MARKDOWN", "月报/介绍.md"]
    assert b["blocks"] == [{"language": "python", "lines": 1, "start": 3}]
    assert prose["issues"] == [] and prose["blocks"] == []


def test_relative_path_and_exact_edit(tmp_path, capsys):
    note(tmp_path, "guides/notes.md", "标题\n\n~~~py\nomitted-code")
    note(tmp_path, "ready.md")
    report = run(capsys, tmp_path)
    assert "guides/notes.md:3" in report and "代码块没有结束" in report
    assert "omitted-code" not in report and "ready.md" not in report
    assert run(capsys, tmp_path, "--strict", status=1) == report
    main(["--inspect", str(tmp_path)])
    output = json.loads(capsys.readouterr().out)
    assert output["files"][0]["issues"] == [{"code": "unclosed-fence", "line": 3}]
    assert output["summary"]["issues"] == 1


def test_bad_input_keeps_other_results(tmp_path, capsys):
    note(tmp_path, "a.md").write_bytes(b"\xff")
    note(tmp_path, "b.md", "~~~")
    note(tmp_path, "c.md")
    data = json.loads(run(capsys, tmp_path, "--format", "json", "--strict", status=2))
    assert data["errors"] == [{"path": "a.md", "code": "invalid-utf8"}]
    assert data["summary"] == {"files": 2, "blocks": 1, "issues": 2, "errors": 1}
    assert "a.md" in run(capsys, tmp_path, status=2)


def test_markdown_escapes_path_and_preserves_location(tmp_path, capsys):
    note(tmp_path, "b[1].md", "~~~\n~~~")
    result = run(capsys, tmp_path, "--format", "markdown")
    assert "b[1].md" in result and "empty-block" in result and "missing-language" in result


def test_empty_folder_suggests_supported_formats(tmp_path, capsys):
    assert ".md" in run(capsys, tmp_path, status=2)


def test_does_not_follow_links(tmp_path, capsys):
    doc = note(tmp_path, "book/start.md")
    outside = note(tmp_path, "external.md", "~~~")
    try:
        (doc.parent / "linked.md").symlink_to(outside)
        (doc.parent / "loop").symlink_to(tmp_path, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks unavailable on this platform")
    data = json.loads(run(capsys, doc.parent, "--format", "json", "--strict"))
    assert [r["path"] for r in data["files"]] == ["start.md"]


def test_walk_error_has_relative_location(tmp_path, monkeypatch, capsys):
    hidden = tmp_path / "chapter"
    note(tmp_path, "reading.md")
    original = __import__("os").scandir

    def fail_one_dir(path):
        if path == str(hidden) or path == hidden:
            raise PermissionError(13, "denied", str(hidden))
        return original(path)

    hidden.mkdir()
    monkeypatch.setattr("os.scandir", fail_one_dir)
    data = json.loads(run(capsys, tmp_path, "--format", "json", status=2))
    assert data["errors"] == [{"path": "chapter", "code": "unreadable"}]
    assert data["summary"]["files"] == 1


def test_quickstart_matches_the_actual_folder_and_repair(tmp_path, capsys):
    root = Path(__file__).resolve().parents[1]
    for example in (root / "examples").glob("*.md"):
        (tmp_path / example.name).write_bytes(example.read_bytes())
    result = run(capsys, tmp_path, "--strict", status=1)
    assert result in (root / "docs/REPRODUCE.md").read_text(encoding="utf-8")
    doc = tmp_path / "incomplete.md"
    doc.write_bytes(doc.read_bytes() + b"\n~~~\n")
    assert "0 条提示" in run(capsys, tmp_path, "--strict")
