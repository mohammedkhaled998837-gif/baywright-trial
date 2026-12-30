"""The expired-lot page decides expiry on the warehouse calendar."""

from __future__ import annotations

from datetime import datetime, timezone

from baywright.db.connection import Database
from baywright.store import lots_available_expired
from tests.conftest import Invoke, seed_open_order

MORNING = datetime(2027, 3, 2, 9, 0, tzinfo=timezone.utc)


def test_a_lot_expiring_late_in_the_evening_is_not_yet_expired_that_morning(
    invoke: Invoke, database: Database
) -> None:
    """An expiry of 22:30 UTC on the 1st is the 2nd three hours ahead, so that morning is fine."""
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "UPDATE lot SET expires_at = '2027-03-01T22:30:00.000000+00:00' WHERE code = 'L-1'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        rows = lots_available_expired.expired_available(tx, now=MORNING)
    assert rows == []
    with database.transaction() as tx:
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 0")
        utc = lots_available_expired.expired_available(tx, now=MORNING)
    assert len(utc) == 1
