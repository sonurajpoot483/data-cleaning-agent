"""Row-level validation driven by the configured column rules.

A Pydantic row model is built from the rules, and every DataFrame row is
validated against it.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, ValidationError, create_model

from cleaning_agent.config import ColumnRule
from cleaning_agent.errors import SchemaError

_PY_TYPES: dict[str, type] = {"int": int, "float": float, "str": str}


class ValidationIssue(BaseModel):
    """One rule violation."""

    row: int  # zero-based row position
    column: str
    message: str


class ValidationReport(BaseModel):
    """Outcome of validating a DataFrame."""

    rows_checked: int
    rows_invalid: int
    issues_total: int
    issues: list[ValidationIssue]  # capped at max_issues
    truncated: bool

    @property
    def is_valid(self) -> bool:
        """True when no row violated any rule."""
        return self.issues_total == 0


def check_required_columns(df: pd.DataFrame, required: list[str]) -> None:
    """Raise SchemaError if any required column is missing from df."""
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise SchemaError(
            f"Missing required columns: {missing}. Found columns: {list(df.columns)}"
        )


def build_row_model(rules: dict[str, ColumnRule]) -> type[BaseModel]:
    """Create a Pydantic model that enforces the given column rules."""
    fields: dict[str, Any] = {}
    for name, rule in rules.items():
        base = _PY_TYPES[rule.dtype]
        annotation = (base | None) if rule.nullable else base
        constraints: dict[str, Any] = {}
        if rule.dtype in ("int", "float"):
            if rule.min is not None:
                constraints["ge"] = rule.min
            if rule.max is not None:
                constraints["le"] = rule.max
        elif rule.min_length is not None:
            constraints["min_length"] = rule.min_length
        fields[name] = (annotation, Field(..., **constraints))
    return create_model("RowModel", __config__=ConfigDict(extra="ignore"), **fields)


def validate_dataframe(
    df: pd.DataFrame, rules: dict[str, ColumnRule], max_issues: int = 100
) -> ValidationReport:
    """Validate every row against the rules and summarise the violations."""
    if not rules:
        return ValidationReport(
            rows_checked=len(df), rows_invalid=0, issues_total=0, issues=[], truncated=False
        )

    model = build_row_model(rules)
    records = df.astype(object).where(df.notna(), None).to_dict("records")

    issues: list[ValidationIssue] = []
    issues_total = 0
    rows_invalid = 0
    for position, record in enumerate(records):
        try:
            model.model_validate(record)
        except ValidationError as exc:
            rows_invalid += 1
            for error in exc.errors():
                issues_total += 1
                if len(issues) < max_issues:
                    column = str(error["loc"][0]) if error["loc"] else "?"
                    issues.append(
                        ValidationIssue(row=position, column=column, message=error["msg"])
                    )
    return ValidationReport(
        rows_checked=len(records),
        rows_invalid=rows_invalid,
        issues_total=issues_total,
        issues=issues,
        truncated=issues_total > len(issues),
    )
