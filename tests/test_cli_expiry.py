"""The expiry report command: what falls inside the window an operator asks for."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from tests.conftest import Invoke

TODAY = datetime.now(tz=timezone.utc).date()


def seed_lots(invoke: Invoke) -> None:
    """Two items whose lots expire at different distances from today."""
    near = (TODAY + timedelta(days=10)).isoformat()
    far = (TODAY + timedelta(days=200)).isoformat()
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L", "--shelf-life-days", "30")
    invoke("item", "add", "--sku", "BREAD-1", "--name", "Bread")
    invoke("partner", "add", "--code", "SUP-1", "--name", "Nile Dairy", "--role", "supplier")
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
        "--max-lots",
        "5",
        "--mixed-items",
    )
    invoke("receipt", "add", "--number", "DN-1", "--supplier", "SUP-1")
    invoke(
        "receipt",
        "add-line",
        "DN-1",
        "--item",
        "MILK-1",
        "--quantity",
        "10",
        "--lot",
        "L-1",
        "--expires",
        near,
    )
    invoke(
        "receipt",
        "add-line",
        "DN-1",
        "--item",
        "BREAD-1",
        "--quantity",
        "4",
        "--lot",
        "B-1",
        "--expires",
        far,
    )
    invoke("receipt", "post", "DN-1")
    invoke("putaway", "place", "--item", "MILK-1", "--quantity", "10", "--lot", "L-1")
    invoke("putaway", "place", "--item", "BREAD-1", "--quantity", "4", "--lot", "B-1")


def test_the_default_window_reports_the_lot_that_expires_soon(invoke: Invoke) -> None:
    seed_lots(invoke)
    result = invoke("expiry", "report")
    assert result.exit_code == 0
    assert "MILK-1" in result.stdout
    assert "BREAD-1" not in result.stdout
    assert "1 lots, 10 units, 0 already expired" in result.stdout


def test_a_wider_window_reports_both_lots(invoke: Invoke) -> None:
    seed_lots(invoke)
    result = invoke("expiry", "report", "--days", "365")
    assert result.exit_code == 0
    assert "MILK-1" in result.stdout
    assert "BREAD-1" in result.stdout
    assert "2 lots" in result.stdout


def test_the_json_carries_the_days_left(invoke: Invoke) -> None:
    seed_lots(invoke)
    payload = json.loads(invoke("--json", "expiry", "report").stdout)
    assert payload["count"] == 1
    assert payload["expired"] == 0
    lot = payload["lots"][0]
    assert lot["sku"] == "MILK-1"
    assert lot["lot"] == "L-1"
    assert lot["location"] == "A-01-01"
    assert lot["days_left"] == 10
    assert lot["expired"] is False


def test_a_window_with_nothing_in_it_says_so_and_returns_one(invoke: Invoke) -> None:
    seed_lots(invoke)
    result = invoke("expiry", "report", "--days", "0")
    assert result.exit_code == 1
    assert "nothing expires within 0 days" in result.stdout


def test_the_report_narrows_to_one_item(invoke: Invoke) -> None:
    seed_lots(invoke)
    result = invoke("expiry", "report", "--days", "365", "--item", "BREAD-1")
    assert "BREAD-1" in result.stdout
    assert "MILK-1" not in result.stdout
