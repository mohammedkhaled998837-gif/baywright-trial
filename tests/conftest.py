"""Shared fixtures: a frozen clock, deterministic identifiers, a throwaway database.

Every test that touches persistence gets its own directory and its own database,
so tests never share state and the suite is safe to run in any order.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pytest

from baywright.cli.main import run
from baywright.clock import FixedClock, SystemClock
from baywright.config import Config
from baywright.db.connection import Database, Transaction
from baywright.db.migrations import apply_migrations
from baywright.db.schema import MIGRATIONS
from baywright.ids import CounterIdFactory
from tests.desk_day import DESK

START = datetime(2026, 3, 1, 9, 0, 0, tzinfo=timezone.utc)

ENVIRONMENT_KEYS = (
    "BAY_DATA_DIR",
    "BAY_DB_PATH",
    "BAY_ACTOR",
    "BAY_LOG_LEVEL",
    "BAY_LOG_FORMAT",
    "BAY_CURRENCY",
    "BAY_SENTRY_DSN",
    "BAY_METRICS_DIR",
    "BAY_TIMEZONE_OFFSET_HOURS",
)


@dataclass(frozen=True, slots=True)
class CliResult:
    """What one CLI invocation produced."""

    exit_code: int
    stdout: str
    stderr: str


SETTING_INSERT = "INSERT INTO setting (key, value, updated_at) VALUES (?, ?, 'now')"


def insert_setting(tx: Transaction, key: str, value: str = "v") -> None:
    """Seed one settings row through the schema's own insert shape."""
    tx.execute(SETTING_INSERT, (key, value))


@pytest.fixture(autouse=True)
def desk_clock(monkeypatch: pytest.MonkeyPatch) -> FixedClock:
    """Keep successive ledger timestamps ordered, even on a fast machine."""
    desk = FixedClock(DESK)
    monkeypatch.setattr(SystemClock, "now", lambda _self: desk.advance(milliseconds=1))
    return desk


@pytest.fixture
def march_book(desk_clock: FixedClock) -> None:
    """Seed warehouse-day boundary cases before the March dates they query."""
    desk_clock.set(START)


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(START)


@pytest.fixture
def ids(clock: FixedClock) -> CounterIdFactory:
    return CounterIdFactory(clock=clock)


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "var"


@pytest.fixture
def config(data_dir: Path) -> Config:
    return Config.load(env={"BAY_DATA_DIR": str(data_dir), "BAY_ACTOR": "tester"})


@pytest.fixture
def database(config: Config, clock: FixedClock) -> Iterator[Database]:
    config.ensure_directories()
    db = Database.open(config.database_path, create=True)
    apply_migrations(db, clock=clock, migrations=MIGRATIONS)
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def transaction(database: Database) -> Iterator[Transaction]:
    with database.transaction() as tx:
        yield tx


def run_cli(
    arguments: Sequence[str],
    *,
    env: dict[str, str] | None,
    data_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> CliResult:
    """Run the real entry point with a clean environment and capture the result."""
    for key in ENVIRONMENT_KEYS:
        monkeypatch.delenv(key, raising=False)
    values = {"BAY_DATA_DIR": str(data_dir), "BAY_ACTOR": "tester"}
    values.update(env or {})
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    exit_code = run(list(arguments))
    captured = capsys.readouterr()
    return CliResult(exit_code=exit_code, stdout=captured.out, stderr=captured.err)


@pytest.fixture
def invoke(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    data_dir: Path,
) -> Callable[..., CliResult]:
    """A callable that runs one CLI invocation against this test's data directory."""

    def invoke_cli(*args: str, env: dict[str, str] | None = None) -> CliResult:
        return run_cli(args, env=env, data_dir=data_dir, monkeypatch=monkeypatch, capsys=capsys)

    return invoke_cli


def seed_open_order(
    invoke: Callable[..., CliResult], *, ordered: str = "4", stocked: str = "10"
) -> None:
    """A stocked shelf with one lot, a staging location and an open order for part of that stock.

    Every command test that starts from "there is stock on a shelf and an order
    waiting" builds that world here once, so the seeding stays identical across
    the allocate, pick and ship suites.
    """
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L", "--shelf-life-days", "10")
    invoke("partner", "add", "--code", "SUP-1", "--name", "Nile Dairy", "--role", "supplier")
    invoke("partner", "add", "--code", "CUS-1", "--name", "Cafe Nile", "--role", "customer")
    invoke(
        "location",
        "add",
        "--code",
        "A-01-01",
        "--aisle",
        "1",
        "--bay",
        "1",
        "--level",
        "1",
        "--capacity",
        "100",
    )
    invoke(
        "location",
        "add",
        "--code",
        "STAGE-1",
        "--aisle",
        "0",
        "--bay",
        "0",
        "--level",
        "0",
        "--capacity",
        "500",
        "--kind",
        "staging",
    )
    invoke("receipt", "add", "--number", "DN-1", "--supplier", "SUP-1", "--customer", "CUS-1")
    invoke(
        "receipt",
        "add-line",
        "DN-1",
        "--item",
        "MILK-1",
        "--quantity",
        stocked,
        "--lot",
        "L-1",
        "--expires",
        "2027-01-15",
    )
    invoke("receipt", "post", "DN-1")
    invoke("putaway", "place", "--item", "MILK-1", "--quantity", stocked, "--lot", "L-1")
    invoke("order", "add", "--number", "SO-1", "--customer", "CUS-1")
    invoke("order", "add-line", "SO-1", "--item", "MILK-1", "--quantity", ordered)
    invoke("order", "open", "SO-1")


# The callable a CLI test uses to run one command against its own data directory.
Invoke = Callable[..., CliResult]
