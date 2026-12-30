"""Unexpected failures: the local error log, and the endpoint when one is configured."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from baywright import telemetry
from baywright.cli import main as cli_main


class FakeSentry:
    """A stand-in for the SDK: records what the CLI asked it to do."""

    def __init__(self) -> None:
        self.initialised: dict[str, object] = {}
        self.tags: dict[str, str] = {}
        self.captured: list[BaseException] = []

    def init(self, **options: object) -> None:
        self.initialised = options

    def set_tag(self, key: str, value: str) -> None:
        self.tags[key] = value

    def capture_exception(self, error: BaseException) -> str:
        self.captured.append(error)
        return "event-1"


def failure(message: str) -> BaseException:
    """An exception that was actually raised, so it carries a traceback."""
    with pytest.raises(RuntimeError) as caught:
        raise RuntimeError(message)
    return caught.value


def test_a_failure_is_written_to_the_local_log(tmp_path: Path) -> None:
    record = telemetry.report_failure(failure("boom"), command="item", data_dir=tmp_path)
    assert record.path == tmp_path / telemetry.ERROR_LOG_NAME
    assert not record.reported
    entry = json.loads(record.path.read_text(encoding="utf-8").strip())
    assert entry["error"] == "RuntimeError"
    assert entry["message"] == "boom"
    assert entry["command"] == "item"
    assert entry["event_id"] is None
    assert "Traceback" in entry["traceback"]
    assert entry["version"]


def test_recorded_failures_counts_the_lines(tmp_path: Path) -> None:
    assert telemetry.recorded_failures(tmp_path) == 0
    for _ in range(2):
        telemetry.report_failure(ValueError("bad"), command="ship", data_dir=tmp_path)
    assert telemetry.recorded_failures(tmp_path) == 2


def test_reporting_stays_off_without_a_dsn(tmp_path: Path) -> None:
    assert telemetry.install_error_tracking(None) is False
    assert telemetry.is_active() is False
    record = telemetry.report_failure(RuntimeError("boom"), command="item", data_dir=tmp_path)
    assert record.event_id is None


def test_the_dsn_receives_the_failure_when_configured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeSentry()
    monkeypatch.setattr(telemetry, "sentry_sdk", fake)
    assert telemetry.install_error_tracking("https://key@example.invalid/1") is True
    assert telemetry.is_active() is True
    assert fake.initialised["dsn"] == "https://key@example.invalid/1"
    error = RuntimeError("boom")
    record = telemetry.report_failure(error, command="count", data_dir=tmp_path)
    assert record.reported
    assert record.event_id == "event-1"
    assert fake.captured == [error]
    assert fake.tags["command"] == "count"
    entry = json.loads(record.path.read_text(encoding="utf-8").strip())
    assert entry["event_id"] == "event-1"


def test_an_unexpected_failure_is_reported_by_the_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def boom(*args: object, **kwargs: object) -> int:
        raise RuntimeError("the floor gave way")

    monkeypatch.setenv("BAY_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(cli_main.cli, "main", boom)
    status = cli_main.run(["item", "list"])
    assert status == 2
    captured = capsys.readouterr()
    assert "error [internal]: RuntimeError: the floor gave way" in captured.err
    assert str(tmp_path / telemetry.ERROR_LOG_NAME) in captured.err
    entry = json.loads((tmp_path / telemetry.ERROR_LOG_NAME).read_text(encoding="utf-8").strip())
    assert entry["command"] == "item"
