"""Command-line interface."""

from pathlib import Path

import pytest

from app.cli import main
from cleaning_agent import __version__
from cleaning_agent.io import sha256_file


def test_version_flag(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_no_command_is_a_usage_error() -> None:
    with pytest.raises(SystemExit) as exc:
        main([])
    assert exc.value.code == 2


def test_clean_command_succeeds(
    tmp_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    raw = tmp_project / "data" / "raw" / "sales_synthetic.csv"
    before = sha256_file(raw)
    code = main(["clean", str(raw), "--project-root", str(tmp_project)])
    out = capsys.readouterr().out
    assert code == 0
    assert "Cleaning complete" in out
    assert "Raw unchanged: yes" in out
    assert any((tmp_project / "data" / "cleaned").glob("*_cleaned.csv"))
    assert sha256_file(raw) == before


def test_missing_input_returns_error_code(
    tmp_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["clean", str(tmp_project / "ghost.csv"), "--project-root", str(tmp_project)])
    assert code == 1
    assert "not found" in capsys.readouterr().err


def test_bad_config_returns_error_code(
    tmp_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    raw = tmp_project / "data" / "raw" / "sales_synthetic.csv"
    code = main(
        ["clean", str(raw), "--project-root", str(tmp_project),
         "--config", str(tmp_project / "missing.toml")]
    )
    assert code == 1
    assert "Config file not found" in capsys.readouterr().err


def test_output_into_raw_is_refused_by_cli(
    tmp_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    raw = tmp_project / "data" / "raw" / "sales_synthetic.csv"
    code = main(
        ["clean", str(raw), "--project-root", str(tmp_project),
         "--output", str(tmp_project / "data" / "raw" / "x.csv")]
    )
    assert code == 1
    assert "protected raw directory" in capsys.readouterr().err
