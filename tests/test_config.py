"""Configuration layering and the directories it owns."""

from __future__ import annotations

import stat
from pathlib import Path

import pytest
from pydantic import ValidationError

from baywright.config import DATABASE_FILENAME, Config, Paths
from baywright.errors import ConfigError


def test_defaults_are_usable_without_any_configuration() -> None:
    config = Config.load(env={})
    assert config.data_dir == Path("./var")
    assert config.database_path == Path("./var") / DATABASE_FILENAME
    assert config.log_level == "info"
    assert config.log_format == "text"
    assert config.currency == "USD"
    assert config.actor is None
    assert config.timezone_offset_hours == 0


def test_environment_overrides_the_defaults(data_dir: Path) -> None:
    config = Config.load(
        env={
            "BAY_DATA_DIR": str(data_dir),
            "BAY_LOG_LEVEL": "debug",
            "BAY_LOG_FORMAT": "json",
            "BAY_ACTOR": "  nights  ",
            "BAY_CURRENCY": "eur",
            "BAY_TIMEZONE_OFFSET_HOURS": "-3",
        }
    )
    assert config.data_dir == data_dir
    assert config.log_level == "debug"
    assert config.log_format == "json"
    assert config.actor == "nights"
    assert config.currency == "EUR"
    assert config.timezone_offset_hours == -3


def test_a_blank_environment_value_does_not_erase_a_default() -> None:
    config = Config.load(env={"BAY_ACTOR": "   ", "BAY_DATA_DIR": ""})
    assert config.actor is None
    assert config.data_dir == Path("./var")


def test_a_toml_file_layers_under_the_environment(tmp_path: Path) -> None:
    config_file = tmp_path / "baywright.toml"
    config_file.write_text(
        '[baywright]\ndata-dir = "/srv/bay"\nlog-level = "warning"\ncurrency = "gbp"\n',
        encoding="utf-8",
    )
    config = Config.load(env={"BAY_LOG_LEVEL": "error"}, config_path=config_file)
    assert config.data_dir == Path("/srv/bay")
    assert config.log_level == "error"
    assert config.currency == "GBP"


def test_a_missing_configuration_file_is_reported() -> None:
    with pytest.raises(ConfigError) as caught:
        Config.load(env={}, config_path=Path("/nonexistent/baywright.toml"))
    assert caught.value.code == "config"


@pytest.mark.parametrize(
    ("filename", "contents"),
    [
        ("broken.toml", "[baywright\nbroken"),
        ("flat.toml", "[baywright]\nlog-level = 7\n"),
    ],
)
def test_an_unusable_configuration_file_is_reported(
    tmp_path: Path, filename: str, contents: str
) -> None:
    config_file = tmp_path / filename
    config_file.write_text(contents, encoding="utf-8")
    with pytest.raises(ConfigError) as caught:
        Config.load(env={}, config_path=config_file)
    assert caught.value.code == "config"


def test_an_unknown_key_is_refused() -> None:
    with pytest.raises(ConfigError) as caught:
        Config.load(env={"BAY_LOG_LEVEL": "verbose"})
    problems = caught.value.details["problems"]
    assert isinstance(problems, list)
    first = problems[0]
    assert isinstance(first, dict)
    assert first["field"] == "log_level"


def test_a_currency_must_be_three_letters() -> None:
    with pytest.raises(ConfigError):
        Config.load(env={"BAY_CURRENCY": "US"})


def test_a_timezone_offset_outside_the_range_is_refused() -> None:
    with pytest.raises(ConfigError):
        Config.load(env={"BAY_TIMEZONE_OFFSET_HOURS": "20"})


def test_overrides_win_over_the_environment(data_dir: Path) -> None:
    config = Config.load(
        env={"BAY_DATA_DIR": str(data_dir)}, overrides={"data_dir": Path("/srv/x")}
    )
    assert config.data_dir == Path("/srv/x")


def test_a_none_override_does_not_erase_a_value(data_dir: Path) -> None:
    config = Config.load(env={"BAY_DATA_DIR": str(data_dir)}, overrides={"data_dir": None})
    assert config.data_dir == data_dir


def test_an_explicit_database_path_wins(data_dir: Path) -> None:
    config = Config.load(env={"BAY_DB_PATH": str(data_dir / "custom.sqlite3")})
    assert config.database_path == data_dir / "custom.sqlite3"


def test_directories_are_created_owner_only(data_dir: Path) -> None:
    config = Config.load(env={"BAY_DATA_DIR": str(data_dir)})
    config.ensure_directories()
    assert config.data_dir.is_dir()
    assert config.backup_dir.is_dir()
    mode = stat.S_IMODE(config.data_dir.stat().st_mode)
    assert mode == 0o700


def test_paths_are_derived_from_the_configuration(data_dir: Path) -> None:
    config = Config.load(env={"BAY_DATA_DIR": str(data_dir), "BAY_METRICS_DIR": "/srv/metrics"})
    paths = Paths.from_config(config)
    assert paths.database == data_dir / DATABASE_FILENAME
    assert paths.backups == data_dir / "backups"
    assert paths.metrics == Path("/srv/metrics")


def test_the_model_is_frozen() -> None:
    config = Config.load(env={})
    with pytest.raises(ValidationError):
        config.currency = "EUR"
