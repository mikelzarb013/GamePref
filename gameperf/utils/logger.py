"""Logging for GamePerf - logs all changes made."""

from __future__ import annotations

import logging
import os
import sys
from datetime import datetime

from gameperf.core.constants import LOG_FILE, LOG_DIR


def setup_logging() -> logging.Logger:
    """Configure and return the application logger."""
    os.makedirs(LOG_DIR, exist_ok=True)

    logger = logging.getLogger("gameperf")
    logger.setLevel(logging.DEBUG)

    # Avoid duplicate handlers if called multiple times
    if logger.handlers:
        return logger

    # File handler - detailed
    fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh_formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )
    fh.setFormatter(fh_formatter)
    logger.addHandler(fh)

    # Console handler - errors only
    ch = logging.StreamHandler(sys.stderr)
    ch.setLevel(logging.WARNING)
    ch_formatter = logging.Formatter("%(levelname)s: %(message)s")
    ch.setFormatter(ch_formatter)
    logger.addHandler(ch)

    logger.info("=" * 60)
    logger.info("GamePerf logging started - version %s", "0.1.0")
    logger.info("Log file: %s", LOG_FILE)
    logger.info("=" * 60)

    return logger


logger = setup_logging()


def log_change(action: str, detail: str, success: bool = True, reversible: bool = True) -> None:
    """Log a system change made by the application.

    Args:
        action: Short description of the action (e.g. "apply_tweak", "restore_all").
        detail: Full details of what was changed.
        success: Whether the action succeeded.
        reversible: Whether the change can be undone.
    """
    status = "OK" if success else "FAILED"
    rev = "reversible" if reversible else "NOT_REVERSIBLE"
    logger.info("[CHANGE] %s | %s | %s | %s", status, rev, action, detail)


def log_info(message: str) -> None:
    logger.info(message)


def log_warning(message: str) -> None:
    logger.warning(message)


def log_error(message: str) -> None:
    logger.error(message)
