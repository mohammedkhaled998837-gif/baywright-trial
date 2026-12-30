"""The slow-item page: what nobody has bought and how long it has been."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
LATER = (TODAY + timedelta(days=200)).isoformat()


def ship_it_all(invoke: Invoke) -> None:
    """Ship the seeded order so the item has a real shipment in the ledger."""
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")


def test_an_item_that_shipped_today_is_not_slow(invoke: Invoke) -> None:
    seed_open_order(invoke)
    ship_it_all(invoke)
    printed = invoke("report", "slow-items")
    assert printed.exit_code == 0
    assert "every active item shipped inside" in printed.stdout


def test_an_item_that_never_shipped_is_named(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "slow-items").stdout)
    assert found["count"] == 1
    entry = found["items"][0]
    assert entry["sku"] == "MILK-1"
    assert entry["on_hand"] == "10"
    assert entry["last_shipped"] is None
    assert entry["days_quiet"] is None
    printed = invoke("report", "slow-items")
    assert "MILK-1" in printed.stdout
    assert "never" in printed.stdout


def test_an_item_that_stopped_shipping_counts_after_the_window(invoke: Invoke) -> None:
    seed_open_order(invoke)
    ship_it_all(invoke)
    found = json.loads(invoke("--json", "report", "slow-items", "--as-of", LATER).stdout)
    assert found["count"] == 1
    entry = found["items"][0]
    assert entry["last_shipped"] is not None
    assert entry["days_quiet"] == 200


def test_the_window_can_be_widened_so_nothing_counts(invoke: Invoke) -> None:
    """Two hundred quiet days is inside a year, so a year-long window finds nothing."""
    seed_open_order(invoke)
    ship_it_all(invoke)
    found = json.loads(
        invoke("--json", "report", "slow-items", "--as-of", LATER, "--days", "365").stdout
    )
    assert found["count"] == 0


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "slow.csv"
    printed = invoke("report", "slow-items", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of items" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "SKU,NAME,ON HAND,LAST SHIPPED,DAYS QUIET"
    assert lines[1] == "MILK-1,Milk 1L,10,never,"
