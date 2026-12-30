"""What happens to a failure nobody planned for.

Two things, always in this order. Every unexpected failure is appended to a local
error log - one JSON object per line, with the version, the command, the
exception and its traceback - so an operator can read what happened on the
machine that failed without any network. And when ``BAY_SENTRY_DSN`` is set and
the telemetry extra is installed, the same failure is also reported to that
endpoint with the release and the command name attached, and the log line keeps
the event identifier so the two can be matched.

The DSN is read at run time, not at import: a machine that has no DSN still
writes the local log, and enabling reporting later needs no rebuild. The import
of the SDK is guarded, because reporting is an extra and the base install must
not need it.
"""

from __future__ import annotations

import inspect
import json
import os
import traceback
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import Final

from baywright.version import __version__

sentry_sdk: ModuleType | None
try:  # pragma: no cover - the extra is installed only where reporting is used
    sentry_sdk = import_module("sentry_sdk")
except ModuleNotFoundError:  # pragma: no cover - base install
    sentry_sdk = None

TELEMETRY_AVAILABLE: Final[bool] = sentry_sdk is not None
ERROR_LOG_NAME: Final[str] = "errors.log"
DEFAULT_DATA_DIR: Final[str] = "var"


@dataclass
class _State:
    """Whether a reporting endpoint is installed for this process."""

    active: bool = False


_STATE = _State()


def is_active() -> bool:
    """Whether a DSN has been installed for this process."""
    return _STATE.active


def _init_options(dsn: str) -> dict[str, object]:
    """The options to start the SDK with, narrowed to what this release accepts.

    ``send_default_pii`` existed through the 2.x line and was dropped in 3.0, so
    the key is offered only when the installed SDK still declares it. Reading the
    signature is cheaper than a failed call, and it keeps one install line working
    against both versions instead of pinning the extra to a single major.
    """
    options: dict[str, object] = {
        "dsn": dsn,
        "release": f"baywright@{__version__}",
        "traces_sample_rate": 0.0,
        "environment": "production",
    }
    if (
        sentry_sdk is not None
        and "send_default_pii" in inspect.signature(sentry_sdk.init).parameters
    ):
        options["send_default_pii"] = False
    return options


def install_error_tracking(dsn: str | None, *, command: str | None = None) -> bool:
    """Enable crash reporting when a DSN is configured and the extra is installed.

    Returns whether reporting is now active, so the CLI can log the fact once
    instead of silently pretending it is on.
    """
    if not dsn or sentry_sdk is None:
        _STATE.active = False
        return False
    sentry_sdk.init(**_init_options(dsn))
    sentry_sdk.set_tag("component", "cli")
    if command is not None:
        sentry_sdk.set_tag("command", command)
    _STATE.active = True
    return True


@dataclass(frozen=True, slots=True)
class FailureRecord:
    """Where one unexpected failure was recorded, and whether a report was sent."""

    path: Path
    event_id: str | None

    @property
    def reported(self) -> bool:
        """Whether a reporting endpoint accepted the failure."""
        return self.event_id is not None


def error_log_path(data_dir: Path | None = None) -> Path:
    """The local error log, defaulting to the data directory the database uses."""
    configured = os.environ.get("BAY_DATA_DIR", DEFAULT_DATA_DIR)
    base = data_dir if data_dir is not None else Path(configured)
    return base / ERROR_LOG_NAME


def report_failure(
    error: BaseException, *, command: str | None, data_dir: Path | None = None
) -> FailureRecord:
    """Record one unexpected failure locally, and at the endpoint when one is configured."""
    event_id: str | None = None
    if _STATE.active and sentry_sdk is not None:
        if command is not None:
            sentry_sdk.set_tag("command", command)
        event_id = sentry_sdk.capture_exception(error)
    path = error_log_path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "at": datetime.now(tz=timezone.utc).isoformat(timespec="seconds"),
        "version": __version__,
        "command": command,
        "error": type(error).__name__,
        "message": str(error),
        "traceback": "".join(traceback.format_exception(type(error), error, error.__traceback__)),
        "event_id": event_id,
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry) + "\n")
    return FailureRecord(path=path, event_id=event_id)


def recorded_failures(data_dir: Path | None = None) -> int:
    """How many unexpected failures this installation has written down."""
    path = error_log_path(data_dir)
    if not path.exists():
        return 0
    with path.open("r", encoding="utf-8") as handle:
        return sum(1 for line in handle if line.strip())
