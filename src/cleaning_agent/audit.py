"""Per-run audit report: a JSON record plus a human-readable Markdown summary."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

from cleaning_agent.analysis.profiler import DataProfile
from cleaning_agent.cleaning.base import StepRecord
from cleaning_agent.errors import DataLoadError
from cleaning_agent.validation.row_validator import ValidationReport

logger = logging.getLogger(__name__)

RunStatus = Literal["success", "validation_failed", "raw_data_modified"]


class AuditReport(BaseModel):
    """Everything needed to reproduce and review one cleaning run."""

    run_id: str
    status: RunStatus
    started_at: datetime
    finished_at: datetime
    input_path: str
    output_path: str | None
    input_sha256_before: str
    input_sha256_after: str
    raw_data_unchanged: bool
    config: dict[str, Any]
    profile_before: DataProfile
    profile_after: DataProfile
    validation_before: ValidationReport
    validation_after: ValidationReport
    steps: list[StepRecord]


def render_markdown(report: AuditReport) -> str:
    """Render the audit report as Markdown."""
    lines = [
        f"# Cleaning audit - {report.run_id}",
        "",
        f"- **Status:** {report.status}",
        f"- **Started:** {report.started_at.isoformat()}",
        f"- **Finished:** {report.finished_at.isoformat()}",
        f"- **Input:** `{report.input_path}`",
        f"- **Output:** `{report.output_path}`",
        f"- **Input SHA256 before:** `{report.input_sha256_before}`",
        f"- **Input SHA256 after:** `{report.input_sha256_after}`",
        f"- **Raw data unchanged:** {'yes' if report.raw_data_unchanged else 'NO'}",
        "",
        "## Rows",
        "",
        f"- Before: {report.profile_before.rows}",
        f"- After: {report.profile_after.rows}",
        f"- Duplicate rows before / after: "
        f"{report.profile_before.duplicate_rows} / {report.profile_after.duplicate_rows}",
        "",
        "## Steps",
        "",
        "| # | Step | Rows before | Rows after | Cells changed |",
        "|---|------|-------------|------------|---------------|",
    ]
    for index, step in enumerate(report.steps, start=1):
        lines.append(
            f"| {index} | {step.step} | {step.rows_before} | {step.rows_after} "
            f"| {step.cells_changed} |"
        )
    lines += ["", "### Step details", ""]
    for step in report.steps:
        lines += [f"**{step.step}**", "", "```json", json.dumps(step.details, indent=2), "```", ""]

    lines += [
        "## Validation",
        "",
        f"- Before cleaning: {report.validation_before.rows_invalid} invalid rows, "
        f"{report.validation_before.issues_total} issues",
        f"- After cleaning: {report.validation_after.rows_invalid} invalid rows, "
        f"{report.validation_after.issues_total} issues",
    ]
    for issue in report.validation_after.issues:
        lines.append(f"  - row {issue.row}, `{issue.column}`: {issue.message}")

    lines += [
        "",
        "## Missing values per column (before -> after)",
        "",
        "| Column | Before | After |",
        "|--------|--------|-------|",
    ]
    after = {c.name: c for c in report.profile_after.column_profiles}
    for column in report.profile_before.column_profiles:
        after_missing = after[column.name].missing if column.name in after else "n/a"
        lines.append(f"| {column.name} | {column.missing} | {after_missing} |")
    lines.append("")
    return "\n".join(lines)


def write_audit_report(report: AuditReport, directory: Path) -> tuple[Path, Path]:
    """Write audit.json and audit.md into directory and return their paths.

    Raises:
        DataLoadError: if the files cannot be written.
    """
    json_path = directory / "audit.json"
    md_path = directory / "audit.md"
    try:
        directory.mkdir(parents=True, exist_ok=True)
        json_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        md_path.write_text(render_markdown(report), encoding="utf-8")
    except OSError as exc:
        raise DataLoadError(f"Cannot write audit report to {directory}: {exc}") from exc
    logger.info("Audit report written to %s", directory)
    return json_path, md_path
