"""Duplicate row removal."""

from __future__ import annotations

import logging

import pandas as pd

from cleaning_agent.cleaning.base import MAX_LISTED_ROWS, StepRecord, StepResult
from cleaning_agent.config import DuplicatesConfig
from cleaning_agent.errors import SchemaError

logger = logging.getLogger(__name__)

STEP_NAME = "remove_duplicates"


def remove_duplicates(df: pd.DataFrame, cfg: DuplicatesConfig) -> StepResult:
    """Drop duplicate rows, keeping the first (or last) occurrence.

    Raises:
        SchemaError: if cfg.subset names a column that is not in the data.
    """
    if cfg.subset is not None:
        absent = [c for c in cfg.subset if c not in df.columns]
        if absent:
            raise SchemaError(f"{STEP_NAME}: subset columns not found: {absent}")

    duplicated = df.duplicated(subset=cfg.subset, keep=cfg.keep)
    out = df.loc[~duplicated].reset_index(drop=True)
    removed = int(duplicated.sum())
    positions = [int(i) for i in duplicated.to_numpy().nonzero()[0][:MAX_LISTED_ROWS]]
    logger.info("%s: removed %d duplicate rows", STEP_NAME, removed)
    record = StepRecord(
        step=STEP_NAME,
        rows_before=len(df),
        rows_after=len(out),
        details={
            "duplicates_removed": removed,
            "subset": cfg.subset,
            "keep": cfg.keep,
            "removed_input_row_positions": positions,
        },
    )
    return StepResult(out, record)
