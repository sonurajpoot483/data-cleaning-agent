"""Whitespace and case normalisation for text columns."""

from __future__ import annotations

import logging

import pandas as pd

from cleaning_agent.cleaning.base import (
    StepRecord,
    StepResult,
    count_changed_cells,
    is_text_column,
)
from cleaning_agent.config import TextConfig

logger = logging.getLogger(__name__)

STEP_NAME = "standardize_text"


def standardize_text(df: pd.DataFrame, cfg: TextConfig) -> StepResult:
    """Strip and collapse whitespace, turn blanks into missing, apply the configured case."""
    out = df.copy()
    if cfg.columns is None:
        columns = [c for c in out.columns if is_text_column(out[c])]
    else:
        columns = [c for c in cfg.columns if c in out.columns]
        for absent in set(cfg.columns) - set(columns):
            logger.warning("%s: column '%s' not found, skipped", STEP_NAME, absent)

    for column in columns:
        original_dtype = out[column].dtype
        values = out[column].astype("string").str.strip().str.replace(r"\s+", " ", regex=True)
        values = values.mask(values == "", pd.NA)
        if cfg.case == "title":
            values = values.str.title()
        elif cfg.case == "lower":
            values = values.str.lower()
        elif cfg.case == "upper":
            values = values.str.upper()
        out[column] = values.astype(original_dtype)

    changed = count_changed_cells(df, out)
    logger.info("%s: %d cells changed in %d columns", STEP_NAME, changed, len(columns))
    record = StepRecord(
        step=STEP_NAME,
        rows_before=len(df),
        rows_after=len(out),
        cells_changed=changed,
        details={"columns": list(columns), "case": cfg.case},
    )
    return StepResult(out, record)
