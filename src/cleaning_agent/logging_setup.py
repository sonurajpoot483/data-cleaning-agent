"""Logging helpers built on the standard library."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

PACKAGE_LOGGER = "cleaning_agent"
_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"


def configure_logging(level: str = "INFO") -> logging.Logger:
    """Configure the package logger with a single stderr handler.

    Safe to call repeatedly: existing handlers are replaced, not duplicated.
    """
    logger = logging.getLogger(PACKAGE_LOGGER)
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter(_FORMAT))
    logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    return logger


def attach_file_handler(log_path: Path) -> logging.Handler:
    """Add a per-run log file to the package logger and return the handler.

    The caller must pass the handler to detach_file_handler when the run ends.
    """
    log_path.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(log_path, encoding="utf-8")
    handler.setFormatter(logging.Formatter(_FORMAT))
    logging.getLogger(PACKAGE_LOGGER).addHandler(handler)
    return handler


def detach_file_handler(handler: logging.Handler) -> None:
    """Remove and close a handler created by attach_file_handler."""
    logging.getLogger(PACKAGE_LOGGER).removeHandler(handler)
    handler.close()
