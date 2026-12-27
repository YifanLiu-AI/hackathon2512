import json
import sys
from pathlib import Path

import pytest

from argus.runtime import main


def test_default_prints_help_without_gui(capsys):
    main([])
    assert "--inspect" in capsys.readouterr().out
    assert "argus.ui.app" not in sys.modules


def test_offline_example(capsys):
    example = Path(__file__).resolve().parents[1] / "examples" / "response.md"
    main(["--inspect", str(example)])
    assert json.loads(capsys.readouterr().out) == {
        "count": 2,
        "blocks": [{"language": "python", "lines": 2}, {"language": "bash", "lines": 1}],
    }


def test_never_runs_or_echoes_contents(tmp_path, capsys):
    file = tmp_path / "sample.md"
    file.write_text('```python\nraise RuntimeError("not in output")\n```', encoding="utf-8")
    main(["--inspect", str(file)])
    assert "not in output" not in capsys.readouterr().out


@pytest.mark.parametrize("extra", [["--task", "x"], ["--force", "code"], ["--doctor"]])
def test_rejects_mixed_modes(extra):
    with pytest.raises(SystemExit) as exc:
        main(["--inspect", "sample.md", *extra])
    assert exc.value.code == 2


def test_unreadable_input(tmp_path):
    with pytest.raises(SystemExit) as exc:
        main(["--inspect", str(tmp_path / "missing")])
    assert exc.value.code == 2
