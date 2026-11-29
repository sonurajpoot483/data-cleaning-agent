"""Command-line interface (argparse)."""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from cleaning_agent import __version__
from cleaning_agent.agent import CleaningOrchestrator, JobResult
from cleaning_agent.config import load_config
from cleaning_agent.errors import CleaningAgentError
from cleaning_agent.logging_setup import configure_logging

logger = logging.getLogger(__name__)

DEFAULT_PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXIT_OK = 0
EXIT_EXPECTED_ERROR = 1
EXIT_UNEXPECTED_ERROR = 3


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser."""
    parser = argparse.ArgumentParser(
        prog="data-cleaning-agent",
        description="Clean a dataset and write an audit report. Raw data is never modified.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    clean = subparsers.add_parser("clean", help="clean a CSV or Excel file")
    clean.add_argument("input", type=Path, help="path to the dataset to clean")
    clean.add_argument(
        "--output", type=Path, default=None,
        help="cleaned CSV path (default: <cleaned_dir>/<name>_cleaned.csv; never inside raw_dir)",
    )
    clean.add_argument(
        "--project-root", type=Path, default=DEFAULT_PROJECT_ROOT,
        help="project root that config folders resolve against",
    )
    clean.add_argument(
        "--config", type=Path, default=None,
        help="TOML config file (default: <project-root>/config/cleaning.toml)",
    )
    clean.add_argument(
        "--log-level", choices=["DEBUG", "INFO", "WARNING", "ERROR"], default=None,
        help="override the configured log level",
    )
    clean.add_argument(
        "--no-strict", action="store_true",
        help="write output even if cleaned data still violates validation rules",
    )
    return parser


def _print_summary(result: JobResult) -> None:
    report = result.report
    print("Cleaning complete")
    print(f"  Run id:        {report.run_id}")
    print(f"  Rows:          {report.profile_before.rows} -> {report.profile_after.rows}")
    for step in report.steps:
        print(f"  Step {step.step:<22} rows {step.rows_before}->{step.rows_after}, "
              f"cells changed {step.cells_changed}")
    print(f"  Invalid rows:  {report.validation_before.rows_invalid} -> "
          f"{report.validation_after.rows_invalid}")
    print(f"  Input SHA256:  {report.input_sha256_after}")
    print(f"  Raw unchanged: {'yes' if report.raw_data_unchanged else 'NO'}")
    print(f"  Cleaned data:  {result.cleaned_path}")
    print(f"  Audit report:  {result.audit_md_path}")
    print(f"  Audit JSON:    {result.audit_json_path}")
    print(f"  Run log:       {result.log_path}")


def _run_clean(args: argparse.Namespace) -> int:
    project_root: Path = args.project_root.resolve()
    config_path = args.config or project_root / "config" / "cleaning.toml"
    config = load_config(config_path)
    if args.no_strict:
        config = config.model_copy(
            update={"validation": config.validation.model_copy(update={"strict": False})}
        )
    configure_logging(args.log_level or config.logging.level)
    result = CleaningOrchestrator(config, project_root).run(args.input, args.output)
    _print_summary(result)
    return EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    args = build_parser().parse_args(argv)
    try:
        if args.command == "clean":
            return _run_clean(args)
    except CleaningAgentError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_EXPECTED_ERROR
    except Exception:
        logger.exception("Unexpected failure")
        print("error: unexpected failure (see log output above)", file=sys.stderr)
        return EXIT_UNEXPECTED_ERROR
    return EXIT_OK
