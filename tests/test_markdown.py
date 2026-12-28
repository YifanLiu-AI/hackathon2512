import io
import json
import sys

import pytest

from argus.inspect_cli import main
from argus.inspector import Block, Finding, inspect


def test_long_fence_preserves_shorter_lines():
    blocks, issues = inspect(["````c++ title", "```", "body", "`````"])
    assert blocks == [Block("c++", 2, 1)]
    assert issues == []


def test_inline_code_and_deep_indent_do_not_open():
    blocks, issues = inspect(["See ```example``` here", "    ```ignored", "    ```"])
    assert not blocks
    assert issues == [Finding(1, "no-blocks")]


def test_bom_crlf_and_details():
    lines = ["\ufeff  ~~~c# title=redacted\r\n", "one\r\n", "\r\n", "   ~~~~ \t\r\n"]
    assert inspect(lines) == ([Block("c#", 2, 1)], [])


def test_matching_marker_required():
    assert inspect(["~~~c", "```", "~~~"]) == ([Block("c", 1, 1)], [])


def test_empty_not_merged_with_next_block():
    blocks, issues = inspect(["```", "```", "~~~bash", "x", "~~~"])
    assert blocks == [Block("text", 0, 1), Block("bash", 1, 3)]
    assert issues == [Finding(1, "missing-language"), Finding(1, "empty-block")]


def test_strict_reports_opening_line_without_body(monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO("intro\n~~~python\nprivate contents\n"))
    with pytest.raises(SystemExit) as exc:
        main(["--strict", "--inspect", "-"])
    assert exc.value.code == 1
    assert json.loads(capsys.readouterr().out) == {
        "count": 0,
        "blocks": [],
        "issues": [{"line": 2, "code": "unclosed-fence"}],
    }


def test_bad_label_is_not_echoed(monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO("~~~<img>\nprivate\n~~~"))
    with pytest.raises(SystemExit) as exc:
        main(["--inspect", "-", "--format", "markdown", "--strict"])
    assert exc.value.code == 1
    out = capsys.readouterr().out
    assert "| 1 | `text` | 1 |" in out
    assert "invalid-language" in out and "private" not in out and "<img>" not in out


def test_invalid_file_encoding(tmp_path):
    f = tmp_path / "bad.md"
    f.write_bytes(b"\xff")
    with pytest.raises(SystemExit) as exc:
        main(["--inspect", str(f)])
    assert exc.value.code == 2


def test_doctor_without_providers(capsys):
    main(["--doctor"])
    assert json.loads(capsys.readouterr().out)["ok"]


@pytest.mark.parametrize("args", [["--strict"], ["--force", "gui"], ["--task", "anything"]])
def test_offline_only(args):
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2
    assert "argus.ui.app" not in sys.modules
    assert "argus.agents.gui_agent.agent" not in sys.modules


def test_human_example(monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO("note\n\n~~~python\nsensitive\npass\n~~~\n"))
    main(["-"])
    assert capsys.readouterr().out == "找到 1 个完整代码块。\n第 3 行开始 · python · 2 行\n"


def test_positional_file_suggests_fix(tmp_path, capsys):
    path = tmp_path / "my answer.md"
    path.write_text("intro\n\n```python\nsecret", encoding="utf-8")
    main([str(path)])
    assert (
        capsys.readouterr().out
        == "第 3 行 · 代码块没有结束。请在末尾另起一行，补上和开头相同的标记。\n"
    )


def test_plain_report_and_machine_format_agree(monkeypatch, capsys):
    for fmt in ("text", "json", "markdown"):
        monkeypatch.setattr(sys, "stdin", io.StringIO("~~~\n~~~\n"))
        with pytest.raises(SystemExit) as err:
            main(["-", "--strict", "--format", fmt])
        assert err.value.code == 1
        output = capsys.readouterr().out
        if fmt == "text":
            assert "没有标明语言" in output and "代码块是空的" in output
        else:
            assert "missing-language" in output and "empty-block" in output


def test_empty_stdin_has_a_next_step(monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO("plain text"))
    main(["--inspect", "-", "--format", "text"])
    assert "没有找到代码块" in capsys.readouterr().out


@pytest.mark.parametrize("argv", [["-", "--inspect", "-"], ["-", "--doctor"], ["--format", "text"]])
def test_one_source_only(argv):
    with pytest.raises(SystemExit) as err:
        main(argv)
    assert err.value.code == 2
