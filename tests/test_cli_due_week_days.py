"""The orders-due page counts days on the warehouse calendar."""

from __future__ import annotations

from datetime import datetime, timezone

from baywright.db.connection import Database
from baywright.store import orders_due_week
from tests.conftest import Invoke, seed_open_order


def test_an_order_wanted_late_in_the_evening_is_due_the_next_warehouse_day(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is the next day three hours ahead, so the order is due then, not before."""
    seed_open_order(invoke)
    invoke("order", "requested", "SO-1", "--on", "2026-03-02")
    with database.transaction() as tx:
        tx.execute(
            "UPDATE outbound_order SET requested_at = '2026-03-01T22:30:00.000000+00:00'"
            " WHERE number = 'SO-1'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        rows = orders_due_week.orders_due(tx, now=datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc))
    assert rows[0].due_on == "2026-03-02"
