"""The lead-time page measures a receipt's wait on the warehouse calendar."""

from __future__ import annotations

from baywright.db.connection import Database
from baywright.store import lead_times
from tests.conftest import Invoke, seed_open_order


def test_a_receipt_written_and_posted_the_same_evening_is_no_wait(
    invoke: Invoke, database: Database
) -> None:
    """22:00 and 01:00 UTC are one warehouse evening three hours ahead, so the lead is zero days."""
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        tx.execute(
            "UPDATE receipt SET created_at = '2026-03-01T22:00:00.000000+00:00',"
            " posted_at = '2026-03-02T01:00:00.000000+00:00' WHERE number = 'DN-1'"
        )
        rows = lead_times.receipts(tx)
    assert rows[0].days == 0
    with database.transaction() as tx:
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 0")
        utc = lead_times.receipts(tx)
    assert utc[0].days == 1
