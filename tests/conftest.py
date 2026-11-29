"""Shared fixtures."""

from __future__ import annotations

import logging
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from cleaning_agent.config import AppConfig, load_config

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def _reset_package_logger() -> Iterator[None]:
    """Remove handlers a test may have attached so they never outlive the test."""
    yield
    logger = logging.getLogger("cleaning_agent")
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    logger.propagate = True


@pytest.fixture
def default_config() -> AppConfig:
    """The shipped default configuration."""
    return load_config(PROJECT_ROOT / "config" / "cleaning.toml")


@pytest.fixture
def make_config(default_config: AppConfig):
    """Factory: default config with nested overrides, e.g. make_config(validation={"strict": False})."""

    def _make(**overrides: dict[str, Any]) -> AppConfig:
        data = default_config.model_dump(mode="json")
        for section, values in overrides.items():
            data[section].update(values)
        return AppConfig.model_validate(data)

    return _make


@pytest.fixture
def synthetic_csv() -> Path:
    """Path of the small synthetic dataset (committed, safe to share)."""
    return FIXTURES / "sales_synthetic.csv"


@pytest.fixture
def tmp_project(tmp_path: Path, synthetic_csv: Path) -> Path:
    """A throwaway project root with data/raw/sales_synthetic.csv and the default config."""
    (tmp_path / "data" / "raw").mkdir(parents=True)
    (tmp_path / "config").mkdir()
    shutil.copy(synthetic_csv, tmp_path / "data" / "raw" / "sales_synthetic.csv")
    shutil.copy(PROJECT_ROOT / "config" / "cleaning.toml", tmp_path / "config" / "cleaning.toml")
    return tmp_path
