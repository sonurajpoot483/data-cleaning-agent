"""IQR-based outlier handling."""

from __future__ import annotations

import logging
import math

import numpy as np
import pandas as pd

from cleaning_agent.cleaning.base import (
    MAX_LISTED_ROWS,
    StepRecord,
    StepResult,
    count_changed_cells,
    is_numeric_column,
)
from cleaning_agent.config import OutlierConfig

logger = logging.getLogger(__name__)

STEP_NAME = "handle_outliers"


def handle_outliers(df: pd.DataFrame, cfg: OutlierConfig) -> StepResult:
    """Find values outside Q1 - k*IQR .. Q3 + k*IQR and clip, null or just flag them."""
    out = df.copy()
    details: dict[str, dict[str, object]] = {}

    for column in cfg.columns:
        if column not in out.columns:
            logger.warning("%s: column '%s' not found, skipped", STEP_NAME, column)
            continue
        series = out[column]
        if not is_numeric_column(series):
            logger.warning("%s: column '%s' is not numeric, skipped", STEP_NAME, column)
            continue

        q1, q3 = series.quantile(0.25), series.quantile(0.75)
        iqr = q3 - q1
        if pd.isna(iqr) or iqr == 0:
            logger.info("%s: column '%s' has no spread, skipped", STEP_NAME, column)
            continue

        lower = float(q1 - cfg.iqr_multiplier * iqr)
        upper = float(q3 + cfg.iqr_multiplier * iqr)
        is_integer = pd.api.types.is_integer_dtype(series)
        if is_integer:
            # Integer data can only take integer values: tighten fractional bounds inward.
            lower, upper = float(math.ceil(lower)), float(math.floor(upper))
        mask = (series < lower) | (series > upper)
        count = int(mask.sum())
        if count == 0:
            continue

        positions = [int(i) for i in mask.to_numpy().nonzero()[0][:MAX_LISTED_ROWS]]
        original = [float(v) for v in series[mask].head(MAX_LISTED_ROWS)]
        if cfg.action == "clip":
            clipped = series.astype("float64").clip(lower=lower, upper=upper)
            out[column] = clipped.astype(series.dtype) if is_integer else clipped
        elif cfg.action == "null":
            out[column] = series.astype("float64")
            out.loc[mask, column] = np.nan
        details[column] = {
            "lower_bound": lower,
            "upper_bound": upper,
            "outliers": count,
            "action": cfg.action,
            "row_positions": positions,
            "original_values": original,
        }
        logger.info("%s: column '%s': %d outliers (%s)", STEP_NAME, column, count, cfg.action)

    changed = count_changed_cells(df, out)
    record = StepRecord(
        step=STEP_NAME,
        rows_before=len(df),
        rows_after=len(out),
        cells_changed=changed,
        details={"iqr_multiplier": cfg.iqr_multiplier, "columns": details},
    )
    return StepResult(out, record)
