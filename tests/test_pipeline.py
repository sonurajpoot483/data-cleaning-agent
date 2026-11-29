"""The in-memory pipeline."""

import pandas as pd
import pytest

from cleaning_agent.agent import CleaningPipeline
from cleaning_agent.cleaning import StepRecord, StepResult
from cleaning_agent.config import AppConfig
from cleaning_agent.errors import CleaningAgentError, SchemaError
from cleaning_agent.io import read_dataset


def test_standard_pipeline_on_synthetic_data(default_config: AppConfig, synthetic_csv) -> None:
    df = read_dataset(synthetic_csv)
    result = CleaningPipeline.from_config(default_config).run(df)

    assert [r.step for r in result.records] == [
        "drop_missing_keys",
        "standardize_text",
        "remove_duplicates",
        "invalid_range_to_null",
        "handle_outliers",
        "impute_missing",
    ]
    cleaned = result.df
    assert len(cleaned) == 9                       # 11 - 1 missing key - 1 duplicate
    assert cleaned.isna().sum().sum() == 0
    assert cleaned["customer_id"].is_unique
    assert cleaned["customer_name"].iloc[0] == "Alice"
    assert cleaned["age"].max() <= 120             # 200 was nullified and imputed
    assert cleaned["sales"].max() < 50000          # outlier clipped


def test_pipeline_does_not_mutate_input(default_config: AppConfig, synthetic_csv) -> None:
    df = read_dataset(synthetic_csv)
    snapshot = df.copy()
    CleaningPipeline.from_config(default_config).run(df)
    assert df.equals(snapshot)


def test_disabled_steps_are_not_built(make_config) -> None:
    config = make_config(
        cleaning={
            "enforce_ranges": False,
            "text": {"enabled": False},
            "duplicates": {"enabled": False},
            "outliers": {"enabled": False},
        }
    )
    df = pd.DataFrame({"customer_id": [1, 1], "x": [1.0, 1.0]})
    result = CleaningPipeline.from_config(config).run(df)
    assert [r.step for r in result.records] == ["drop_missing_keys", "impute_missing"]


def test_custom_steps_run_in_order() -> None:
    def make_step(label: str):
        def step(df: pd.DataFrame) -> StepResult:
            out = df.copy()
            out["trail"] = out.get("trail", "") + label
            return StepResult(out, StepRecord(step=label, rows_before=len(df), rows_after=len(out)))
        return step

    result = CleaningPipeline([make_step("a"), make_step("b")]).run(pd.DataFrame({"x": [1]}))
    assert result.df["trail"].iloc[0] == "ab"


def test_unexpected_step_error_is_wrapped() -> None:
    def boom(df: pd.DataFrame) -> StepResult:
        raise ZeroDivisionError("kaboom")

    with pytest.raises(CleaningAgentError, match="boom.*kaboom"):
        CleaningPipeline([boom]).run(pd.DataFrame({"x": [1]}))


def test_expected_errors_pass_through_unchanged() -> None:
    def bad_schema(df: pd.DataFrame) -> StepResult:
        raise SchemaError("no such column")

    with pytest.raises(SchemaError):
        CleaningPipeline([bad_schema]).run(pd.DataFrame({"x": [1]}))
