"""Pydantic configuration models and the TOML loader."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from cleaning_agent.errors import ConfigError


class _Strict(BaseModel):
    """Base for config models: unknown keys are errors, so typos fail loudly."""

    model_config = ConfigDict(extra="forbid")


class PathsConfig(_Strict):
    """Project folders, relative to the project root unless absolute."""

    raw_dir: Path = Path("data/raw")
    cleaned_dir: Path = Path("data/cleaned")
    reports_dir: Path = Path("reports")


class LoggingConfig(_Strict):
    """Logging settings."""

    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"


class ColumnRule(_Strict):
    """Expected type and limits for one column."""

    dtype: Literal["int", "float", "str"]
    nullable: bool = False
    min: float | None = None
    max: float | None = None
    min_length: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _check_consistency(self) -> ColumnRule:
        numeric = self.dtype in ("int", "float")
        if not numeric and (self.min is not None or self.max is not None):
            raise ValueError("min/max only apply to int or float columns")
        if numeric and self.min_length is not None:
            raise ValueError("min_length only applies to str columns")
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError("min must not exceed max")
        return self


class ValidationConfig(_Strict):
    """Schema expectations checked before and after cleaning."""

    required_columns: list[str] = Field(default_factory=list)
    strict: bool = True
    columns: dict[str, ColumnRule] = Field(default_factory=dict)


class TextConfig(_Strict):
    """Whitespace and case normalisation for text columns."""

    enabled: bool = True
    columns: list[str] | None = None  # None: every text column
    case: Literal["title", "lower", "upper", "none"] = "title"


class DuplicatesConfig(_Strict):
    """Duplicate row removal."""

    enabled: bool = True
    subset: list[str] | None = None  # None: compare all columns
    keep: Literal["first", "last"] = "first"


class MissingConfig(_Strict):
    """Missing value handling."""

    enabled: bool = True
    key_columns: list[str] = Field(default_factory=list)  # rows missing these are dropped
    numeric_strategy: Literal["median", "mean"] = "median"
    categorical_fill: str = "Unknown"


class OutlierConfig(_Strict):
    """IQR-based outlier handling."""

    enabled: bool = True
    columns: list[str] = Field(default_factory=list)
    iqr_multiplier: float = Field(default=1.5, gt=0)
    action: Literal["clip", "null", "flag"] = "clip"


class CleaningConfig(_Strict):
    """Per-step cleaning settings."""

    enforce_ranges: bool = True  # set out-of-range values (per validation.columns) to missing
    text: TextConfig = Field(default_factory=TextConfig)
    duplicates: DuplicatesConfig = Field(default_factory=DuplicatesConfig)
    missing: MissingConfig = Field(default_factory=MissingConfig)
    outliers: OutlierConfig = Field(default_factory=OutlierConfig)


class AppConfig(_Strict):
    """Top-level configuration."""

    paths: PathsConfig = Field(default_factory=PathsConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    validation: ValidationConfig = Field(default_factory=ValidationConfig)
    cleaning: CleaningConfig = Field(default_factory=CleaningConfig)


def load_config(path: Path) -> AppConfig:
    """Load and validate a TOML configuration file.

    Raises:
        ConfigError: if the file is missing, is not valid TOML, or fails validation.
    """
    try:
        with path.open("rb") as handle:
            raw = tomllib.load(handle)
    except FileNotFoundError as exc:
        raise ConfigError(f"Config file not found: {path}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"Invalid TOML in {path}: {exc}") from exc
    except OSError as exc:
        raise ConfigError(f"Cannot read config file {path}: {exc}") from exc

    try:
        return AppConfig.model_validate(raw)
    except ValidationError as exc:
        raise ConfigError(f"Invalid configuration in {path}:\n{exc}") from exc


def resolve_dir(project_root: Path, configured: Path) -> Path:
    """Resolve a configured folder against the project root."""
    return (project_root / configured).resolve()
