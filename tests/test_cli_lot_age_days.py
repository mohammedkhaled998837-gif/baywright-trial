"""The lot-age page: age and shelf life on the warehouse calendar, and one item at a time."""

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


def test_the_age_and_the_shelf_life_are_warehouse_days(invoke: Invoke, database: Database) -> None:
    """Nine days from an April arrival, and 355 days left to the end of March."""
    a_lot_in_the_evening(invoke, database)
    found = json.loads(invoke("--json", "report", "lot-age", "--as-of", "2026-04-10").stdout)
    row = found["lots"][0]
    assert row["age_days"] == 9
    assert row["days_left"] == 355


def test_the_page_can_be_narrowed_to_one_item(invoke: Invoke, database: Database) -> None:
    """The item a buyer is deciding on is the one whose vintages they want to see."""
    a_lot_in_the_evening(invoke, database)
    mine = json.loads(
        invoke("--json", "report", "lot-age", "--as-of", "2026-04-10", "--sku", "MILK-1").stdout
    )
    assert [row["code"] for row in mine["lots"]] == ["L-1"]
    other = json.loads(
        invoke("--json", "report", "lot-age", "--as-of", "2026-04-10", "--sku", "NONE-1").stdout
    )
    assert other["lots"] == []
