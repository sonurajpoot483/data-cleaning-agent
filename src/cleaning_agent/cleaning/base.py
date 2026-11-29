"""Shared types and helpers for cleaning steps.

A cleaning step is a pure function: it receives a DataFrame (plus its own
config), never mutates it, and returns a StepResult with the new DataFrame and
an audit record describing what changed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd
from pydantic import BaseModel, Field

MAX_LISTED_ROWS = 50


class StepRecord(BaseModel):
    """Audit record for one executed cleaning step."""

    step: str
    rows_before: int
    rows_after: int
    cells_changed: int = 0
    details: dict[str, Any] = Field(default_factory=dict)


@dataclass(frozen=True)
class StepResult:
    """Output of a cleaning step."""

    df: pd.DataFrame
    record: StepRecord


def count_changed_cells(before: pd.DataFrame, after: pd.DataFrame) -> int:
    """Count cells whose value differs between two same-shaped frames.

    Two missing values count as equal; a value that became missing (or the
    reverse) counts as a change. Frames must have the same columns and length.
    """
    if list(before.columns) != list(after.columns) or len(before) != len(after):
        raise ValueError("count_changed_cells needs frames with identical columns and length")
    total = 0
    for column in before.columns:
        b_na = before[column].isna().to_numpy()
        a_na = after[column].isna().to_numpy()
        total += int((b_na ^ a_na).sum())
        both_valid = ~b_na & ~a_na
        if both_valid.any():
            b_vals = before[column].to_numpy(dtype=object)[both_valid]
            a_vals = after[column].to_numpy(dtype=object)[both_valid]
            total += int((b_vals != a_vals).sum())
    return total


def is_numeric_column(series: pd.Series) -> bool:
    """True for integer/float columns (booleans are not treated as numeric)."""
    return pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series)


def is_text_column(series: pd.Series) -> bool:
    """True for string-like columns."""
    return pd.api.types.is_string_dtype(series) and not is_numeric_column(series)
