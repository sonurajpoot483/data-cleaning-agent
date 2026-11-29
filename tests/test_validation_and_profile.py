"""Row validation and profiling."""

import numpy as np
import pandas as pd
import pytest

from cleaning_agent.analysis import profile_dataframe
from cleaning_agent.config import ColumnRule
from cleaning_agent.errors import SchemaError
from cleaning_agent.validation import check_required_columns, validate_dataframe

RULES = {
    "id": ColumnRule(dtype="int", min=1),
    "name": ColumnRule(dtype="str", min_length=1),
    "age": ColumnRule(dtype="float", min=0, max=120),
}


def test_valid_frame_passes() -> None:
    df = pd.DataFrame({"id": [1, 2], "name": ["a", "b"], "age": [30.0, 40.5]})
    report = validate_dataframe(df, RULES)
    assert report.is_valid
    assert report.rows_checked == 2


def test_violations_are_reported_with_row_and_column() -> None:
    df = pd.DataFrame(
        {"id": [1, 0, 3], "name": ["a", "b", None], "age": [30.0, 200.0, np.nan]}
    )
    report = validate_dataframe(df, RULES)
    found = {(i.row, i.column) for i in report.issues}
    assert (1, "id") in found      # below min
    assert (1, "age") in found     # above max
    assert (2, "name") in found    # missing, not nullable
    assert (2, "age") in found     # missing, not nullable
    assert report.rows_invalid == 2
    assert not report.is_valid


def test_nullable_column_accepts_missing() -> None:
    rules = {"age": ColumnRule(dtype="float", nullable=True)}
    report = validate_dataframe(pd.DataFrame({"age": [1.0, np.nan]}), rules)
    assert report.is_valid


def test_fractional_value_fails_int_rule() -> None:
    report = validate_dataframe(pd.DataFrame({"q": [1.5]}), {"q": ColumnRule(dtype="int")})
    assert report.issues_total == 1


def test_whole_number_floats_pass_int_rule() -> None:
    report = validate_dataframe(pd.DataFrame({"q": [2.0]}), {"q": ColumnRule(dtype="int")})
    assert report.is_valid


def test_issue_list_is_capped_but_total_is_exact() -> None:
    df = pd.DataFrame({"age": [500.0] * 5})
    report = validate_dataframe(df, {"age": ColumnRule(dtype="float", max=1)}, max_issues=2)
    assert report.issues_total == 5
    assert len(report.issues) == 2
    assert report.truncated


def test_no_rules_means_valid() -> None:
    assert validate_dataframe(pd.DataFrame({"a": [1]}), {}).is_valid


def test_check_required_columns() -> None:
    df = pd.DataFrame({"a": [1]})
    check_required_columns(df, ["a"])
    with pytest.raises(SchemaError, match="b"):
        check_required_columns(df, ["a", "b"])


def test_profile_counts() -> None:
    df = pd.DataFrame(
        {"n": [1.0, np.nan, 3.0, 3.0], "s": ["a", "b", None, "b"]}
    )
    profile = profile_dataframe(df)
    assert profile.rows == 4
    assert profile.columns == 2
    by_name = {c.name: c for c in profile.column_profiles}
    assert by_name["n"].missing == 1
    assert by_name["n"].missing_pct == 25.0
    assert by_name["n"].min == 1.0 and by_name["n"].max == 3.0
    assert by_name["s"].unique == 2
    assert by_name["s"].min is None


def test_profile_counts_duplicate_rows() -> None:
    df = pd.DataFrame({"a": [1, 1, 2]})
    assert profile_dataframe(df).duplicate_rows == 1
