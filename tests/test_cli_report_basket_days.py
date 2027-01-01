"""The basket window and the late list use the warehouse day."""

from __future__ import annotations

from datetime import date

import pytest

from baywright.db.connection import Database
from baywright.store import backorder, basket
from tests.conftest import Invoke, seed_open_order

pytestmark = pytest.mark.usefixtures("march_book")


def test_an_order_placed_late_in_the_evening_is_the_next_warehouse_day(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is the next day three hours ahead, so the window that starts there holds it."""
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "UPDATE outbound_order SET created_at = '2026-03-01T22:30:00.000000+00:00',"
            " updated_at = '2026-03-01T22:30:00.000000+00:00'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        windowed = basket.report(tx, as_of=date(2026, 3, 2), window_days=0)
    assert [row.customer for row in windowed] == ["CUS-1"]
    with database.transaction() as tx:
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 0")
        utc = basket.report(tx, as_of=date(2026, 3, 2), window_days=0)
    assert utc == []


def test_a_requested_day_late_in_the_evening_is_the_next_warehouse_day(
    invoke: Invoke, database: Database
) -> None:
    """The late list dates the request by the day the warehouse was working."""
    seed_open_order(invoke)
    invoke("order", "requested", "SO-1", "--on", "2026-03-01")
    with database.transaction() as tx:
        tx.execute("UPDATE outbound_order SET requested_at = '2026-03-01T22:30:00.000000+00:00'")
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        rows = backorder.late(tx, as_of=date(2026, 3, 5))
    assert rows[0].requested_on == date(2026, 3, 2)
