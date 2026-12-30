"""Layered configuration: defaults, then a TOML file, then the environment.

The configuration is a frozen model built by :meth:`Config.load`, which takes the
environment and the optional file path as arguments. Nothing reads ``os.environ``
behind a caller's back, so a test can state the configuration it exercises.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Literal

import tomli as tomllib
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from baywright.errors import ConfigError

DEFAULT_DATA_DIR: Final[str] = "./var"
DATABASE_FILENAME: Final[str] = "baywright.sqlite3"
LogLevel = Literal["debug", "info", "warning", "error"]
LogFormat = Literal["text", "json"]

ENVIRONMENT_KEYS: Final[dict[str, str]] = {
    "BAY_DATA_DIR": "data_dir",
    "BAY_DB_PATH": "db_path",
    "BAY_LOG_LEVEL": "log_level",
    "BAY_LOG_FORMAT": "log_format",
    "BAY_ACTOR": "actor",
    "BAY_CURRENCY": "currency",
    "BAY_SENTRY_DSN": "sentry_dsn",
    "BAY_METRICS_DIR": "metrics_dir",
    "BAY_TIMEZONE_OFFSET_HOURS": "timezone_offset_hours",
}


class Config(BaseModel):
    """The effective configuration for one invocation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    data_dir: Path = Path(DEFAULT_DATA_DIR)
    db_path: Path | None = None
    log_level: LogLevel = "info"
    log_format: LogFormat = "text"
    actor: str | None = None
    currency: str = "USD"
    sentry_dsn: str | None = None
    metrics_dir: Path | None = None
    timezone_offset_hours: int = Field(default=0, ge=-12, le=14)

    @field_validator("actor", "sentry_dsn")
    @classmethod
    def _blank_is_unset(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        return trimmed or None

    @field_validator("currency")
    @classmethod
    def _currency_shape(cls, value: str) -> str:
        code = value.strip().upper()
        if len(code) != 3 or not code.isalpha():
            raise ValueError("currency must be a three-letter ISO 4217 code")
        return code

    @property
    def database_path(self) -> Path:
        """The database file this configuration resolves to."""
        return self.db_path if self.db_path is not None else self.data_dir / DATABASE_FILENAME

    @property
    def backup_dir(self) -> Path:
        return self.data_dir / "backups"

    @classmethod
    def load(
        cls,
        *,
        env: Mapping[str, str] | None = None,
        config_path: Path | None = None,
        overrides: Mapping[str, Any] | None = None,
    ) -> Config:
        """Build the effective configuration, later layers winning over earlier ones."""
        source = os.environ if env is None else env
        merged: dict[str, Any] = {}
        if config_path is not None:
            merged.update(read_toml(config_path))
        for key, field_name in ENVIRONMENT_KEYS.items():
            raw = source.get(key)
            if raw is not None and raw.strip() != "":
                merged[field_name] = raw.strip()
        if overrides:
            merged.update({key: value for key, value in overrides.items() if value is not None})
        try:
            return cls.model_validate(merged)
        except ValidationError as exc:
            raise ConfigError(
                "configuration is invalid",
                problems=[
                    {"field": ".".join(str(part) for part in error["loc"]), "problem": error["msg"]}
                    for error in exc.errors()
                ],
            ) from exc

    def ensure_directories(self) -> None:
        """Create the data and backup directories with owner-only permissions."""
        for directory in (self.data_dir, self.backup_dir):
            directory.mkdir(parents=True, exist_ok=True)
            directory.chmod(0o700)


def read_toml(path: Path) -> dict[str, Any]:
    """Read a configuration table from a TOML file."""
    if not path.exists():
        raise ConfigError("configuration file does not exist", path=str(path))
    try:
        with path.open("rb") as handle:
            parsed = tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError("configuration file cannot be read", path=str(path)) from exc
    section = parsed.get("baywright", parsed)
    if not isinstance(section, dict):
        raise ConfigError("configuration file must hold a table", path=str(path))
    return {str(key).replace("-", "_"): value for key, value in section.items()}


@dataclass(frozen=True, slots=True)
class Paths:
    """Filesystem locations derived from the configuration, kept in one place."""

    database: Path
    backups: Path
    metrics: Path | None

    @classmethod
    def from_config(cls, config: Config) -> Paths:
        return cls(
            database=config.database_path,
            backups=config.backup_dir,
            metrics=config.metrics_dir,
        )
