"""Structured logging for a command-line program.

Logs go to stderr so that stdout stays a clean data channel: a JSON document on
stdout is the answer, and a log line that shares the stream would corrupt it. The
format is either a readable line for a terminal or one JSON object per line for a
log pipeline, and the level comes from configuration rather than a module
constant.
"""

from __future__ import annotations

import logging
import sys
from typing import Final, TextIO

import structlog
from structlog.typing import BindableLogger

LEVELS: Final[dict[str, int]] = {
    "debug": logging.DEBUG,
    "info": logging.INFO,
    "warning": logging.WARNING,
    "error": logging.ERROR,
}


def configure_logging(
    *, level: str, fmt: str, stream: TextIO | None = None, service: str = "baywright"
) -> None:
    """Configure the logging pipeline for this process.

    Called once by the CLI entry point before any work starts. Tests call it with
    their own stream so they can assert on what a failing command logged.
    """
    numeric_level = LEVELS[level]
    target = sys.stderr if stream is None else stream
    shared: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
    ]
    renderer: structlog.types.Processor
    if fmt == "json":
        renderer = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer(colors=False, pad_level=True)
    structlog.configure(
        processors=[*shared, structlog.processors.format_exc_info, renderer],
        wrapper_class=structlog.make_filtering_bound_logger(numeric_level),
        logger_factory=structlog.PrintLoggerFactory(file=target),
        cache_logger_on_first_use=True,
    )
    structlog.contextvars.bind_contextvars(service=service)


def get_logger(name: str) -> BindableLogger:
    """Return a logger bound to the calling module's name."""
    logger: BindableLogger = structlog.get_logger(name)
    return logger
