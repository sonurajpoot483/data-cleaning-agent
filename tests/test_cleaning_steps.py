"""Each cleaning step tested on its own, on tiny hand-built frames."""

import numpy as np
import pandas as pd
import pytest

from cleaning_agent.cleaning import (
    drop_missing_keys,
    handle_outliers,
    impute_missing,
    nullify_out_of_range,
    remove_duplicates,
    standardize_text,
)
from cleaning_agent.cleaning.base import count_changed_cells
from cleaning_agent.config import (
    ColumnRule,
    DuplicatesConfig,
    MissingConfig,
    OutlierConfig,
    TextConfig,
)
from cleaning_agent.errors import SchemaError


# --- count_changed_cells -------------------------------------------------------------
def test_count_changed_cells_treats_two_nans_as_equal() -> None:
    a = pd.DataFrame({"x": [1.0, np.nan, 3.0]})
    b = pd.DataFrame({"x": [1.0, np.nan, 4.0]})
    assert count_changed_cells(a, b) == 1


def test_count_changed_cells_counts_value_becoming_missing() -> None:
    a = pd.DataFrame({"x": [1.0, 2.0]})
    b = pd.DataFrame({"x": [1.0, np.nan]})
    assert count_changed_cells(a, b) == 1


def test_count_changed_cells_requires_same_shape() -> None:
    with pytest.raises(ValueError):
        count_changed_cells(pd.DataFrame({"x": [1]}), pd.DataFrame({"x": [1, 2]}))


# --- standardize_text ----------------------------------------------------------------
def test_standardize_text_strips_collapses_and_titlecases() -> None:
    df = pd.DataFrame({"name": ["  alice  ", "BOB   smith", "", None], "n": [1, 2, 3, 4]})
    result = standardize_text(df, TextConfig())
    name = result.df["name"]
    assert name.isna().tolist() == [False, False, True, True]
    assert name.iloc[0] == "Alice"
    assert name.iloc[1] == "Bob Smith"
    assert result.df["n"].tolist() == [1, 2, 3, 4]
    assert result.record.cells_changed == 3  # two rewritten + one blank -> missing


def test_standardize_text_does_not_mutate_input() -> None:
    df = pd.DataFrame({"name": ["  alice "]})
    standardize_text(df, TextConfig())
    assert df["name"].iloc[0] == "  alice "


def test_standardize_text_case_none_only_trims() -> None:
    df = pd.DataFrame({"name": [" aLiCe "]})
    result = standardize_text(df, TextConfig(case="none"))
    assert result.df["name"].iloc[0] == "aLiCe"


def test_standardize_text_unknown_column_is_skipped() -> None:
    df = pd.DataFrame({"name": ["a"]})
    result = standardize_text(df, TextConfig(columns=["nope"]))
    assert result.record.details["columns"] == []


# --- remove_duplicates ---------------------------------------------------------------
def test_remove_duplicates_keeps_first() -> None:
    df = pd.DataFrame({"a": [1, 2, 1], "b": ["x", "y", "x"]})
    result = remove_duplicates(df, DuplicatesConfig())
    assert len(result.df) == 2
    assert result.record.details["duplicates_removed"] == 1
    assert result.record.details["removed_input_row_positions"] == [2]
    assert result.df.index.tolist() == [0, 1]


def test_remove_duplicates_with_subset() -> None:
    df = pd.DataFrame({"id": [1, 1], "v": [10, 20]})
    assert len(remove_duplicates(df, DuplicatesConfig(subset=["id"])).df) == 1
    assert len(remove_duplicates(df, DuplicatesConfig()).df) == 2


def test_remove_duplicates_unknown_subset_column() -> None:
    with pytest.raises(SchemaError):
        remove_duplicates(pd.DataFrame({"a": [1]}), DuplicatesConfig(subset=["zzz"]))


# --- drop_missing_keys ---------------------------------------------------------------
def test_drop_missing_keys_removes_rows_without_key() -> None:
    df = pd.DataFrame({"id": [1.0, np.nan, 3.0], "v": [1, 2, 3]})
    result = drop_missing_keys(df, MissingConfig(key_columns=["id"]))
    assert result.df["v"].tolist() == [1, 3]
    assert result.record.details["rows_dropped"] == 1


def test_drop_missing_keys_unknown_column() -> None:
    with pytest.raises(SchemaError):
        drop_missing_keys(pd.DataFrame({"a": [1]}), MissingConfig(key_columns=["id"]))


def test_drop_missing_keys_without_keys_is_noop() -> None:
    df = pd.DataFrame({"a": [1, np.nan]})
    assert len(drop_missing_keys(df, MissingConfig()).df) == 2


# --- impute_missing ------------------------------------------------------------------
def test_impute_missing_median_and_text_constant() -> None:
    df = pd.DataFrame({"age": [10.0, 20.0, np.nan, 40.0], "city": ["a", None, "b", "c"]})
    result = impute_missing(df, MissingConfig())
    assert result.df["age"].tolist() == [10.0, 20.0, 20.0, 40.0]  # median of 10, 20, 40
    assert result.df["city"].tolist() == ["a", "Unknown", "b", "c"]
    assert result.record.cells_changed == 2
    assert result.record.details["numeric"]["age"] == {"filled": 1, "fill_value": 20.0}


def test_impute_missing_mean_strategy() -> None:
    df = pd.DataFrame({"x": [1.0, 2.0, np.nan, 9.0]})
    result = impute_missing(df, MissingConfig(numeric_strategy="mean"))
    assert result.df["x"].iloc[2] == pytest.approx(4.0)


def test_impute_missing_leaves_complete_columns_alone() -> None:
    df = pd.DataFrame({"n": [1, 2, 3]})
    result = impute_missing(df, MissingConfig())
    assert result.df["n"].tolist() == [1, 2, 3]
    assert str(result.df["n"].dtype).startswith("int")
    assert result.record.cells_changed == 0


def test_impute_missing_all_nan_column_does_not_crash() -> None:
    df = pd.DataFrame({"x": [np.nan, np.nan], "y": [1.0, 2.0]})
    result = impute_missing(df, MissingConfig())
    assert list(result.df.columns) == ["x", "y"]


# --- nullify_out_of_range ------------------------------------------------------------
def test_nullify_out_of_range_sets_nan_and_keeps_valid() -> None:
    df = pd.DataFrame({"age": [25, 200, -1, 40]})
    rules = {"age": ColumnRule(dtype="float", min=0, max=120)}
    result = nullify_out_of_range(df, rules)
    assert result.df["age"].isna().tolist() == [False, True, True, False]
    assert result.record.details["columns"]["age"]["values_nullified"] == 2
    assert result.record.details["columns"]["age"]["original_values"] == [200.0, -1.0]


def test_nullify_out_of_range_ignores_rules_without_bounds_and_unknown_columns() -> None:
    df = pd.DataFrame({"age": [25, 200]})
    rules = {
        "age": ColumnRule(dtype="float"),
        "ghost": ColumnRule(dtype="float", min=0),
    }
    result = nullify_out_of_range(df, rules)
    assert result.df["age"].tolist() == [25, 200]
    assert result.record.cells_changed == 0


# --- handle_outliers -----------------------------------------------------------------
@pytest.fixture
def skewed() -> pd.DataFrame:
    return pd.DataFrame({"sales": [10.0, 11.0, 12.0, 13.0, 14.0, 1000.0]})


def test_handle_outliers_clip(skewed: pd.DataFrame) -> None:
    result = handle_outliers(skewed, OutlierConfig(columns=["sales"], action="clip"))
    info = result.record.details["columns"]["sales"]
    assert info["outliers"] == 1
    assert result.df["sales"].iloc[-1] == pytest.approx(info["upper_bound"])
    assert result.df["sales"].iloc[:5].tolist() == [10.0, 11.0, 12.0, 13.0, 14.0]


def test_handle_outliers_null(skewed: pd.DataFrame) -> None:
    result = handle_outliers(skewed, OutlierConfig(columns=["sales"], action="null"))
    assert result.df["sales"].isna().tolist() == [False] * 5 + [True]


def test_handle_outliers_flag_changes_nothing(skewed: pd.DataFrame) -> None:
    result = handle_outliers(skewed, OutlierConfig(columns=["sales"], action="flag"))
    assert result.df["sales"].tolist() == skewed["sales"].tolist()
    assert result.record.cells_changed == 0
    assert result.record.details["columns"]["sales"]["row_positions"] == [5]


def test_handle_outliers_constant_and_text_columns_skipped() -> None:
    df = pd.DataFrame({"flat": [5, 5, 5, 5], "word": ["a", "b", "c", "d"]})
    result = handle_outliers(df, OutlierConfig(columns=["flat", "word", "ghost"]))
    assert result.record.details["columns"] == {}
    assert result.df.equals(df)


def test_handle_outliers_clip_on_integer_column_stays_integer() -> None:
    # Q1=2, Q3=3, IQR=1 -> raw upper bound 4.5; integers must clip to 4, not 4.5.
    df = pd.DataFrame({"q": [1, 1, 2, 2, 2, 2, 3, 3, 3, 5]})
    result = handle_outliers(df, OutlierConfig(columns=["q"]))
    assert result.df["q"].max() == 4
    assert str(result.df["q"].dtype).startswith("int")
    assert result.record.details["columns"]["q"]["upper_bound"] == 4.0


def test_handle_outliers_keeps_integer_dtype_when_no_outliers() -> None:
    df = pd.DataFrame({"q": [1, 2, 3, 4, 5]})
    result = handle_outliers(df, OutlierConfig(columns=["q"]))
    assert str(result.df["q"].dtype).startswith("int")
