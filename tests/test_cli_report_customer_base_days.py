"""The customer-base page dates a relationship from the warehouse day it started."""

from __future__ import annotations

from datetime import date

from baywright.db.connection import Database
from baywright.store import customer_base
from tests.conftest import Invoke, seed_open_order


def test_an_order_late_in_the_evening_starts_the_relationship_the_next_day(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is the next day three hours ahead, so the customer is one day newer."""
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE outbound_order SET created_at = '2026-03-01T22:30:00.000000+00:00'")
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        rows = customer_base.ages(tx)
    assert rows[0].first_order == date(2026, 3, 2)
