"""Missing value handling: dropping rows without keys, then imputing."""

from __future__ import annotations

import logging

import pandas as pd
from sklearn.impute import SimpleImputer

from cleaning_agent.cleaning.base import (
    MAX_LISTED_ROWS,
    StepRecord,
    StepResult,
    count_changed_cells,
    is_numeric_column,
    is_text_column,
)
from cleaning_agent.config import MissingConfig
from cleaning_agent.errors import SchemaError

logger = logging.getLogger(__name__)

DROP_STEP_NAME = "drop_missing_keys"
IMPUTE_STEP_NAME = "impute_missing"


def drop_missing_keys(df: pd.DataFrame, cfg: MissingConfig) -> StepResult:
    """Drop rows that are missing any configured key column (they cannot be imputed).

    Raises:
        SchemaError: if a key column is not in the data.
    """
    absent = [c for c in cfg.key_columns if c not in df.columns]
    if absent:
        raise SchemaError(f"{DROP_STEP_NAME}: key columns not found: {absent}")

    drop_mask = df[cfg.key_columns].isna().any(axis=1) if cfg.key_columns else pd.Series(
        False, index=df.index
    )
    out = df.loc[~drop_mask].reset_index(drop=True)
    dropped = int(drop_mask.sum())
    positions = [int(i) for i in drop_mask.to_numpy().nonzero()[0][:MAX_LISTED_ROWS]]
    logger.info("%s: dropped %d rows", DROP_STEP_NAME, dropped)
    record = StepRecord(
        step=DROP_STEP_NAME,
        rows_before=len(df),
        rows_after=len(out),
        details={
            "key_columns": list(cfg.key_columns),
            "rows_dropped": dropped,
            "dropped_input_row_positions": positions,
        },
    )
    return StepResult(out, record)


def impute_missing(df: pd.DataFrame, cfg: MissingConfig) -> StepResult:
    """Impute numeric columns with the median/mean and text columns with a constant."""
    out = df.copy()
    details: dict[str, object] = {}

    numeric_cols = [c for c in out.columns if is_numeric_column(out[c]) and out[c].isna().any()]
    numeric_details: dict[str, dict[str, float | int]] = {}
    if numeric_cols:
        imputer = SimpleImputer(strategy=cfg.numeric_strategy, keep_empty_features=True)
        counts = {c: int(out[c].isna().sum()) for c in numeric_cols}
        out[numeric_cols] = imputer.fit_transform(out[numeric_cols])
        for column, fill_value in zip(numeric_cols, imputer.statistics_, strict=True):
            numeric_details[column] = {
                "filled": counts[column],
                "fill_value": float(fill_value),
            }
    details["numeric"] = numeric_details
    details["numeric_strategy"] = cfg.numeric_strategy

    text_details: dict[str, dict[str, object]] = {}
    for column in out.columns:
        if is_text_column(out[column]) and out[column].isna().any():
            filled = int(out[column].isna().sum())
            out[column] = out[column].fillna(cfg.categorical_fill)
            text_details[column] = {"filled": filled, "fill_value": cfg.categorical_fill}
    details["text"] = text_details

    changed = count_changed_cells(df, out)
    logger.info("%s: %d cells imputed", IMPUTE_STEP_NAME, changed)
    record = StepRecord(
        step=IMPUTE_STEP_NAME,
        rows_before=len(df),
        rows_after=len(out),
        cells_changed=changed,
        details=details,
    )
    return StepResult(out, record)
