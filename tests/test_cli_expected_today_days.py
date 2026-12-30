"""The due-today page decides the day on the warehouse calendar."""

from __future__ import annotations

from datetime import datetime, timezone

from baywright.db.connection import Database
from baywright.store import receipts_expected_today
from tests.conftest import Invoke, seed_open_order


def test_a_delivery_expected_late_in_the_evening_is_due_today_in_the_warehouse(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is the next day three hours ahead, so that morning it is due today."""
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke("receipt", "expected", "DN-2", "--on", "2026-03-02")
    with database.transaction() as tx:
        tx.execute(
            "UPDATE receipt SET expected_at = '2026-03-01T22:30:00.000000+00:00'"
            " WHERE number = 'DN-2'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        rows = receipts_expected_today.due_today(
            tx, now=datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc)
        )
    assert [row.number for row in rows] == ["DN-2"]
