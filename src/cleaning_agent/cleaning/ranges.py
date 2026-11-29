"""Turn values outside the configured min/max limits into missing values."""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from cleaning_agent.cleaning.base import (
    MAX_LISTED_ROWS,
    StepRecord,
    StepResult,
    count_changed_cells,
    is_numeric_column,
)
from cleaning_agent.config import ColumnRule

logger = logging.getLogger(__name__)

STEP_NAME = "invalid_range_to_null"


def nullify_out_of_range(df: pd.DataFrame, rules: dict[str, ColumnRule]) -> StepResult:
    """Set values outside [min, max] to NaN so a later step can impute them.

    Only numeric columns that have a min or max rule are examined.
    """
    out = df.copy()
    details: dict[str, dict[str, object]] = {}

    for column, rule in rules.items():
        if rule.min is None and rule.max is None:
            continue
        if column not in out.columns:
            logger.warning("%s: column '%s' not found, skipped", STEP_NAME, column)
            continue
        if not is_numeric_column(out[column]):
            logger.warning("%s: column '%s' is not numeric, skipped", STEP_NAME, column)
            continue

        series = out[column]
        mask = pd.Series(False, index=series.index)
        if rule.min is not None:
            mask |= series < rule.min
        if rule.max is not None:
            mask |= series > rule.max
        count = int(mask.sum())
        if count:
            original = [float(v) for v in series[mask].head(MAX_LISTED_ROWS)]
            out[column] = series.astype("float64")
            out.loc[mask, column] = np.nan
            details[column] = {
                "min": rule.min,
                "max": rule.max,
                "values_nullified": count,
                "original_values": original,
            }

    changed = count_changed_cells(df, out)
    logger.info("%s: %d values nullified", STEP_NAME, changed)
    record = StepRecord(
        step=STEP_NAME,
        rows_before=len(df),
        rows_after=len(out),
        cells_changed=changed,
        details={"columns": details},
    )
    return StepResult(out, record)
