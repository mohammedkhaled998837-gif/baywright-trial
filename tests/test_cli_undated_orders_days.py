"""The undated-orders page: the warehouse day an order opened, and who is waiting on it."""

from __future__ import annotations

import json

import pytest

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order

pytestmark = pytest.mark.usefixtures("march_book")


def undated(invoke: Invoke, database: Database) -> None:
    """The seeded open order, opened at 22:30 UTC with no requested date."""
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "UPDATE outbound_order SET created_at = '2026-03-01T22:30:00.000000+00:00'"
            " WHERE number = 'SO-1'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")


def test_an_order_opened_in_the_evening_is_dated_the_warehouse_day(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is the second of March three hours ahead, so the order has been open a day less."""
    undated(invoke, database)
    payload = json.loads(
        invoke("--json", "report", "orders-no-requested", "--as-of", "2026-03-03").stdout
    )
    row = payload["orders"][0]
    assert row["opened"] == "2026-03-02"
    assert row["days_open"] == 1


def test_the_page_names_the_customer_by_code(invoke: Invoke, database: Database) -> None:
    """The customer who is waiting is named by the code the warehouse uses for them."""
    undated(invoke, database)
    printed = invoke("report", "orders-no-requested", "--as-of", "2026-03-02")
    assert "CUS-1" in printed.stdout
    assert "cus_" not in printed.stdout


def test_the_printed_page_says_how_long_the_oldest_has_waited(
    invoke: Invoke, database: Database
) -> None:
    """The summary line answers the question without reading every row."""
    undated(invoke, database)
    printed = invoke("report", "orders-no-requested", "--as-of", "2026-03-08")
    assert "the oldest open 6 days" in printed.stdout
