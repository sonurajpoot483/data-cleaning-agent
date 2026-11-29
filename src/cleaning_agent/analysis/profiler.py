"""Dataset profiling: shape, missing values, duplicates and basic statistics."""

from __future__ import annotations

import pandas as pd
from pydantic import BaseModel

from cleaning_agent.cleaning.base import is_numeric_column


class ColumnProfile(BaseModel):
    """Summary of one column."""

    name: str
    dtype: str
    missing: int
    missing_pct: float
    unique: int
    min: float | None = None
    max: float | None = None
    mean: float | None = None


class DataProfile(BaseModel):
    """Summary of a whole dataset."""

    rows: int
    columns: int
    duplicate_rows: int
    column_profiles: list[ColumnProfile]


def profile_dataframe(df: pd.DataFrame) -> DataProfile:
    """Profile a DataFrame without modifying it."""
    rows = len(df)
    profiles: list[ColumnProfile] = []
    for column in df.columns:
        series = df[column]
        missing = int(series.isna().sum())
        profile = ColumnProfile(
            name=str(column),
            dtype=str(series.dtype),
            missing=missing,
            missing_pct=round(100.0 * missing / rows, 2) if rows else 0.0,
            unique=int(series.nunique(dropna=True)),
        )
        if is_numeric_column(series) and missing < rows:
            profile.min = float(series.min())
            profile.max = float(series.max())
            profile.mean = round(float(series.mean()), 4)
        profiles.append(profile)
    return DataProfile(
        rows=rows,
        columns=df.shape[1],
        duplicate_rows=int(df.duplicated().sum()),
        column_profiles=profiles,
    )
