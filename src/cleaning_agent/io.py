"""Dataset I/O with protection for raw data.

Reading never modifies a file. Writing refuses any destination inside the
raw data directory, so a cleaning run cannot overwrite an original dataset.
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

import pandas as pd

from cleaning_agent.errors import DataLoadError, RawDataProtectionError

logger = logging.getLogger(__name__)

_CSV_SUFFIXES = {".csv"}
_EXCEL_SUFFIXES = {".xlsx", ".xlsm"}
_CHUNK = 1024 * 1024


def sha256_file(path: Path) -> str:
    """Return the hex SHA256 digest of a file, reading it in chunks.

    Raises:
        DataLoadError: if the file cannot be read.
    """
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(_CHUNK), b""):
                digest.update(chunk)
    except OSError as exc:
        raise DataLoadError(f"Cannot read {path}: {exc}") from exc
    return digest.hexdigest()


def read_dataset(path: Path) -> pd.DataFrame:
    """Read a CSV or Excel file into a DataFrame (read-only).

    Raises:
        DataLoadError: if the file is missing, empty, or has an unsupported type.
    """
    if not path.is_file():
        raise DataLoadError(f"Dataset not found: {path}")
    suffix = path.suffix.lower()
    try:
        if suffix in _CSV_SUFFIXES:
            df = pd.read_csv(path)
        elif suffix in _EXCEL_SUFFIXES:
            df = pd.read_excel(path)
        else:
            raise DataLoadError(
                f"Unsupported file type '{suffix}' for {path}. Use .csv, .xlsx or .xlsm."
            )
    except DataLoadError:
        raise
    except (pd.errors.EmptyDataError, pd.errors.ParserError, ValueError, OSError) as exc:
        raise DataLoadError(f"Cannot parse {path}: {exc}") from exc
    if df.empty:
        raise DataLoadError(f"Dataset has no rows: {path}")
    logger.info("Read %d rows x %d columns from %s", len(df), df.shape[1], path)
    return df


def is_within(path: Path, directory: Path) -> bool:
    """Return True if path is inside directory (after resolving both)."""
    return path.resolve().is_relative_to(directory.resolve())


def ensure_not_in_raw(path: Path, raw_dir: Path) -> None:
    """Raise if path points inside the raw data directory."""
    if is_within(path, raw_dir):
        raise RawDataProtectionError(
            f"Refusing to write to {path}: it is inside the protected raw directory {raw_dir}."
        )


def write_cleaned(df: pd.DataFrame, path: Path, raw_dir: Path) -> Path:
    """Write the cleaned DataFrame as CSV, never inside the raw directory.

    Raises:
        RawDataProtectionError: if path is inside raw_dir.
        DataLoadError: if the file cannot be written.
    """
    ensure_not_in_raw(path, raw_dir)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(path, index=False)
    except OSError as exc:
        raise DataLoadError(f"Cannot write {path}: {exc}") from exc
    logger.info("Wrote %d rows to %s", len(df), path)
    return path
