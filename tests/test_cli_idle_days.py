"""The idle-partner page dates a partner's last activity on the warehouse calendar."""

from __future__ import annotations

from datetime import date

from baywright.db.connection import Database
from baywright.store import idle_partners
from tests.conftest import Invoke, seed_open_order


def test_an_order_late_in_the_evening_counts_as_activity_on_the_next_warehouse_day(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is the next day three hours ahead, so the partner was busy then, not before."""
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE outbound_order SET created_at = '2026-03-01T22:30:00.000000+00:00'")
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        activity = idle_partners._activity(tx)
    assert activity["CUS-1"] == date(2026, 3, 2)
