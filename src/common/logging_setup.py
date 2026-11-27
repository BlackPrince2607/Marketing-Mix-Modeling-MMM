"""Shared logging setup for the Sobeys MMM monorepo.

Usage:
    from common.logging_setup import get_logger, configure_logging
    configure_logging()  # once at process entry (CLI / notebook)
    log = get_logger(__name__)
    log.info("event", extra={...})  # or plain message formatting
"""
from __future__ import annotations

import logging
import os
import sys
from typing import Optional

_CONFIGURED = False

DEFAULT_FORMAT = (
    "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
)
DEFAULT_DATEFMT = "%Y-%m-%d %H:%M:%S"


def configure_logging(
    level: Optional[str] = None,
    *,
    stream: Optional[object] = None,
) -> None:
    """Idempotent root logging configuration for local CLI and tests.

    Level resolution order:
      1. explicit ``level`` argument
      2. ``SOBEYS_LOG_LEVEL`` env (DEBUG/INFO/WARNING/ERROR)
      3. INFO
    """
    global _CONFIGURED
    if _CONFIGURED:
        return

    resolved = (level or os.environ.get("SOBEYS_LOG_LEVEL") or "INFO").upper()
    numeric = getattr(logging, resolved, logging.INFO)
    handler = logging.StreamHandler(stream or sys.stderr)
    handler.setFormatter(logging.Formatter(DEFAULT_FORMAT, datefmt=DEFAULT_DATEFMT))

    root = logging.getLogger()
    # Avoid duplicate handlers when re-imported under Databricks / pytest
    if not any(isinstance(h, logging.StreamHandler) for h in root.handlers):
        root.addHandler(handler)
    root.setLevel(numeric)
    _CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    """Return a named logger; ensures default config exists."""
    configure_logging()
    return logging.getLogger(name)
