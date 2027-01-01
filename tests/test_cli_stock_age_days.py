"""The stock-age page: arrivals and expiries on the warehouse calendar, and what runs out first."""

from __future__ import annotations

import json

import pytest

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order

pytestmark = pytest.mark.usefixtures("march_book")


def a_lot_in_the_evening(invoke: Invoke, database: Database) -> None:
    """The seeded lot, received at 22:30 on the last of March, expiring a year later at midnight."""
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "UPDATE lot SET received_at = '2026-03-31T22:30:00.000000+00:00',"
            " expires_at = '2027-03-31T00:00:00.000000+00:00'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")


def test_the_arrival_and_the_expiry_are_warehouse_days(invoke: Invoke, database: Database) -> None:
    """22:30 UTC on the last of March is April three hours ahead, and so is the expiry."""
    a_lot_in_the_evening(invoke, database)
    found = json.loads(invoke("--json", "report", "stock-age", "--as-of", "2026-04-10").stdout)
    entry = found["lots"][0]
    assert entry["arrived"] == "2026-04-01"
    assert entry["days_held"] == 9
    assert entry["expires_on"] == "2027-03-31"


def test_the_page_can_show_what_runs_out_first(invoke: Invoke, database: Database) -> None:
    """A lot expiring inside the window is on it; one with a year left is not."""
    a_lot_in_the_evening(invoke, database)
    soon = json.loads(
        invoke(
            "--json", "report", "stock-age", "--as-of", "2027-03-20", "--expiring-within", "30"
        ).stdout
    )
    assert [row["lot"] for row in soon["lots"]] == ["L-1"]
    later = json.loads(
        invoke(
            "--json", "report", "stock-age", "--as-of", "2027-03-20", "--expiring-within", "5"
        ).stdout
    )
    assert later["lots"] == []


def test_a_lot_with_no_expiry_is_not_counted_as_running_out(invoke: Invoke) -> None:
    """A lot that never expires cannot be said to run out, so the filter leaves it out."""
    seed_open_order(invoke)
    invoke("lot", "add", "--item", "MILK-1", "--code", "L-9")
    found = json.loads(invoke("--json", "report", "stock-age", "--expiring-within", "365").stdout)
    assert [row["lot"] for row in found["lots"]] == ["L-1"]
