"""End-to-end cleaning job: read, profile, clean, validate, write, audit.

This module coordinates the other packages; it contains no cleaning logic.
It is deliberately independent of any future LLM-based agent.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from cleaning_agent.analysis import profile_dataframe
from cleaning_agent.agent.pipeline import CleaningPipeline
from cleaning_agent.audit import AuditReport, RunStatus, write_audit_report
from cleaning_agent.config import AppConfig, resolve_dir
from cleaning_agent.errors import DataLoadError, DataValidationError, RawDataProtectionError
from cleaning_agent.io import (
    ensure_not_in_raw,
    read_dataset,
    sha256_file,
    write_cleaned,
)
from cleaning_agent.logging_setup import attach_file_handler, detach_file_handler
from cleaning_agent.validation import check_required_columns, validate_dataframe

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class JobResult:
    """Paths and the audit report produced by a successful run."""

    cleaned_path: Path
    audit_json_path: Path
    audit_md_path: Path
    log_path: Path
    report: AuditReport


class CleaningOrchestrator:
    """Runs one cleaning job and guarantees raw data is left untouched."""

    def __init__(
        self,
        config: AppConfig,
        project_root: Path,
        pipeline: CleaningPipeline | None = None,
    ) -> None:
        self._config = config
        self._raw_dir = resolve_dir(project_root, config.paths.raw_dir)
        self._cleaned_dir = resolve_dir(project_root, config.paths.cleaned_dir)
        self._reports_dir = resolve_dir(project_root, config.paths.reports_dir)
        self._pipeline = pipeline or CleaningPipeline.from_config(config)

    def run(self, input_path: Path, output_path: Path | None = None) -> JobResult:
        """Clean input_path and write the cleaned CSV plus an audit report.

        Raises:
            DataLoadError: input cannot be read or outputs cannot be written.
            SchemaError: required columns are missing.
            RawDataProtectionError: output would land in the raw folder, or the
                input file's hash changed during the run.
            DataValidationError: cleaned data violates the rules in strict mode.
        """
        started = datetime.now(UTC)
        run_id = f"{started:%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}"
        run_dir = self._reports_dir / run_id
        log_path = run_dir / "run.log"
        handler = attach_file_handler(log_path)
        try:
            return self._run(input_path.resolve(), output_path, started, run_id, run_dir, log_path)
        finally:
            detach_file_handler(handler)

    def _run(
        self,
        input_path: Path,
        output_path: Path | None,
        started: datetime,
        run_id: str,
        run_dir: Path,
        log_path: Path,
    ) -> JobResult:
        config = self._config
        logger.info("Run %s: cleaning %s", run_id, input_path)

        target = (output_path or self._cleaned_dir / f"{input_path.stem}_cleaned.csv").resolve()
        ensure_not_in_raw(target, self._raw_dir)
        if target == input_path:
            raise RawDataProtectionError(f"Output path equals the input path: {target}")

        if not input_path.is_file():
            raise DataLoadError(f"Dataset not found: {input_path}")

        hash_before = sha256_file(input_path)
        logger.info("Input SHA256: %s", hash_before)

        df = read_dataset(input_path)
        check_required_columns(df, config.validation.required_columns)

        profile_before = profile_dataframe(df)
        validation_before = validate_dataframe(df, config.validation.columns)
        logger.info(
            "Before cleaning: %d rows, %d duplicates, %d invalid rows",
            profile_before.rows,
            profile_before.duplicate_rows,
            validation_before.rows_invalid,
        )

        result = self._pipeline.run(df)
        profile_after = profile_dataframe(result.df)
        validation_after = validate_dataframe(result.df, config.validation.columns)
        logger.info(
            "After cleaning: %d rows, %d invalid rows",
            profile_after.rows,
            validation_after.rows_invalid,
        )

        status: RunStatus = "success"
        output_str: str | None = None
        if validation_after.is_valid or not config.validation.strict:
            write_cleaned(result.df, target, self._raw_dir)
            output_str = str(target)
        else:
            status = "validation_failed"
            logger.error("Cleaned data failed validation; no output file written")

        hash_after = sha256_file(input_path)
        unchanged = hash_before == hash_after
        if not unchanged:
            status = "raw_data_modified"
            logger.critical("Input file changed during the run: %s -> %s", hash_before, hash_after)

        report = AuditReport(
            run_id=run_id,
            status=status,
            started_at=started,
            finished_at=datetime.now(UTC),
            input_path=str(input_path),
            output_path=output_str,
            input_sha256_before=hash_before,
            input_sha256_after=hash_after,
            raw_data_unchanged=unchanged,
            config=config.model_dump(mode="json"),
            profile_before=profile_before,
            profile_after=profile_after,
            validation_before=validation_before,
            validation_after=validation_after,
            steps=result.records,
        )
        json_path, md_path = write_audit_report(report, run_dir)

        if not unchanged:
            raise RawDataProtectionError(
                f"Input file {input_path} changed during the run. See {md_path}."
            )
        if status == "validation_failed":
            raise DataValidationError(
                f"Cleaned data still has {validation_after.issues_total} rule violations. "
                f"See {md_path}."
            )
        return JobResult(
            cleaned_path=target,
            audit_json_path=json_path,
            audit_md_path=md_path,
            log_path=log_path,
            report=report,
        )
