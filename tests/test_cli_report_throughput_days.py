"""The throughput page buckets moves by the warehouse day, not the UTC day."""

from __future__ import annotations

from datetime import date

from baywright.db.connection import Database
from baywright.store import throughput
from tests.conftest import Invoke, seed_open_order


def test_a_move_late_in_the_evening_counts_on_the_next_warehouse_day(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is the next day three hours ahead, so the move is the next day's work."""
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "UPDATE stock_move SET occurred_at = '2026-03-01T22:30:00.000000+00:00'"
            " WHERE kind = 'putaway'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        rows = throughput.daily(tx, period_start=date(2026, 3, 1), period_end=date(2026, 3, 3))
    days = {row.day: row.moves for row in rows}
    assert days[date(2026, 3, 2)] >= 1
    with database.transaction() as tx:
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 0")
        utc = throughput.daily(tx, period_start=date(2026, 3, 1), period_end=date(2026, 3, 3))
    assert date(2026, 3, 2) not in {row.day for row in utc}
