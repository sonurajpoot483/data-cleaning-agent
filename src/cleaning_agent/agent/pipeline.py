"""In-memory cleaning pipeline: runs the configured steps in order."""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import partial

import pandas as pd

from cleaning_agent.cleaning import (
    StepRecord,
    StepResult,
    drop_missing_keys,
    handle_outliers,
    impute_missing,
    nullify_out_of_range,
    remove_duplicates,
    standardize_text,
)
from cleaning_agent.config import AppConfig
from cleaning_agent.errors import CleaningAgentError

logger = logging.getLogger(__name__)

StepFn = Callable[[pd.DataFrame], StepResult]


@dataclass(frozen=True)
class PipelineResult:
    """Cleaned data plus one audit record per executed step."""

    df: pd.DataFrame
    records: list[StepRecord]


class CleaningPipeline:
    """Runs a sequence of step functions. The input DataFrame is never mutated."""

    def __init__(self, steps: Sequence[StepFn]) -> None:
        self._steps = list(steps)

    @classmethod
    def from_config(cls, config: AppConfig) -> CleaningPipeline:
        """Build the standard step sequence from configuration.

        Order matters: rows without keys go first, text is normalised before
        duplicates are compared, invalid values and outliers are handled before
        imputation so imputed values are not skewed by them.
        """
        cleaning = config.cleaning
        steps: list[StepFn] = []
        if cleaning.missing.enabled and cleaning.missing.key_columns:
            steps.append(partial(drop_missing_keys, cfg=cleaning.missing))
        if cleaning.text.enabled:
            steps.append(partial(standardize_text, cfg=cleaning.text))
        if cleaning.duplicates.enabled:
            steps.append(partial(remove_duplicates, cfg=cleaning.duplicates))
        if cleaning.enforce_ranges:
            steps.append(partial(nullify_out_of_range, rules=config.validation.columns))
        if cleaning.outliers.enabled and cleaning.outliers.columns:
            steps.append(partial(handle_outliers, cfg=cleaning.outliers))
        if cleaning.missing.enabled:
            steps.append(partial(impute_missing, cfg=cleaning.missing))
        return cls(steps)

    def run(self, df: pd.DataFrame) -> PipelineResult:
        """Apply every step in order.

        Raises:
            CleaningAgentError: if a step fails (expected errors pass through unchanged).
        """
        current = df
        records: list[StepRecord] = []
        for step in self._steps:
            name = getattr(step, "func", step).__name__
            try:
                result = step(current)
            except CleaningAgentError:
                logger.error("Step '%s' failed", name)
                raise
            except Exception as exc:
                logger.exception("Step '%s' failed unexpectedly", name)
                raise CleaningAgentError(f"Step '{name}' failed: {exc}") from exc
            current = result.df
            records.append(result.record)
        return PipelineResult(df=current, records=records)
