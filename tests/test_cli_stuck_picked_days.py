"""The stuck-picked page: the warehouse day an order last moved, and how long it has waited."""

from __future__ import annotations

import json

import pytest

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order

pytestmark = pytest.mark.usefixtures("march_book")


def picked(invoke: Invoke, database: Database) -> None:
    """Pick the seeded order and leave it short of shipped, last touched at 22:30."""
    seed_open_order(invoke)
    invoke("allocate", "SO-1")
    invoke("pick", "SO-1")
    with database.transaction() as tx:
        tx.execute(
            "UPDATE outbound_order SET updated_at = '2026-03-01T22:30:00.000000+00:00'"
            " WHERE number = 'SO-1'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")


def test_the_last_move_is_the_warehouse_day(invoke: Invoke, database: Database) -> None:
    """22:30 UTC is the second of March three hours ahead, so the order has waited a day less."""
    picked(invoke, database)
    payload = json.loads(
        invoke("--json", "report", "orders-stuck-picked", "--as-of", "2026-03-03").stdout
    )
    row = payload["orders"][0]
    assert row["last_moved"] == "2026-03-02"
    assert row["days_stuck"] == 1


def test_the_page_names_the_customer_by_code(invoke: Invoke, database: Database) -> None:
    """The customer is chased by code, so the identifier never reaches the page."""
    picked(invoke, database)
    printed = invoke("report", "orders-stuck-picked")
    assert "CUS-1" in printed.stdout
    assert "cus_" not in printed.stdout


def test_the_printed_page_says_how_long_the_longest_has_waited(
    invoke: Invoke, database: Database
) -> None:
    """The last line answers the question the page exists for without reading every row."""
    picked(invoke, database)
    printed = invoke("report", "orders-stuck-picked", "--as-of", "2026-03-06")
    assert "the longest 4 days" in printed.stdout
