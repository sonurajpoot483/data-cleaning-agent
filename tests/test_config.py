"""Configuration loading and validation."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from cleaning_agent.config import AppConfig, ColumnRule, load_config
from cleaning_agent.errors import ConfigError


def test_default_config_loads(default_config: AppConfig) -> None:
    assert "customer_id" in default_config.validation.required_columns
    assert default_config.cleaning.missing.key_columns == ["customer_id"]
    assert default_config.paths.raw_dir == Path("data/raw")


def test_missing_file_raises_config_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "nope.toml")


def test_invalid_toml_raises_config_error(tmp_path: Path) -> None:
    bad = tmp_path / "bad.toml"
    bad.write_text("[paths\nraw_dir =", encoding="utf-8")
    with pytest.raises(ConfigError, match="Invalid TOML"):
        load_config(bad)


def test_unknown_key_is_rejected(tmp_path: Path) -> None:
    typo = tmp_path / "typo.toml"
    typo.write_text('[paths]\nraw_directory = "x"\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="Invalid configuration"):
        load_config(typo)


def test_bad_enum_value_is_rejected(tmp_path: Path) -> None:
    bad = tmp_path / "bad.toml"
    bad.write_text('[cleaning.outliers]\naction = "explode"\n', encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(bad)


def test_column_rule_min_above_max_is_invalid() -> None:
    with pytest.raises(ValidationError):
        ColumnRule(dtype="int", min=10, max=1)


def test_column_rule_min_length_only_for_text() -> None:
    with pytest.raises(ValidationError):
        ColumnRule(dtype="int", min_length=1)
    with pytest.raises(ValidationError):
        ColumnRule(dtype="str", min=1)
