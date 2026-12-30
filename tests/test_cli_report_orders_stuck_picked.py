"""The stuck-picked report: orders picked and never shipped."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def _picked(invoke: Invoke) -> None:
    """Take the seeded order through allocation and picking, leaving it short of shipped."""
    invoke("allocate", "SO-1")
    invoke("pick", "SO-1")


def test_a_picked_order_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _picked(invoke)
    report = json.loads(invoke("--json", "report", "orders-stuck-picked").stdout)
    assert report["count"] == 1
    assert report["orders"][0]["number"] == "SO-1"
    result = invoke("report", "orders-stuck-picked")
    assert "1 picked orders are waiting to ship" in result.stdout


def test_an_open_order_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "orders-stuck-picked")
    assert result.exit_code == 0
    assert "no picked order is waiting to ship" in result.stdout


def test_a_shipped_order_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _picked(invoke)
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    result = invoke("report", "orders-stuck-picked")
    assert "SO-1" not in result.stdout
    assert "no picked order is waiting to ship" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    _picked(invoke)
    target = tmp_path / "stuck.csv"
    result = invoke("report", "orders-stuck-picked", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "ORDER,CUSTOMER,LAST MOVED,DAYS STUCK"
