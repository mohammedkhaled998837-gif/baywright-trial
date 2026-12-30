"""The cycle page measures an order's stay on the warehouse calendar."""

from __future__ import annotations

from baywright.db.connection import Database
from baywright.store import cycle
from tests.conftest import Invoke, seed_open_order


def test_a_shipment_late_in_the_evening_is_the_next_warehouse_day(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is the next day three hours ahead, so the order stayed one day longer."""
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    with database.transaction() as tx:
        tx.execute("UPDATE outbound_order SET created_at = '2026-03-01T09:00:00.000000+00:00'")
        tx.execute(
            "UPDATE stock_move SET occurred_at = '2026-03-01T22:30:00.000000+00:00'"
            " WHERE kind = 'shipment'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        rows = cycle.rows(tx)
    assert rows[0].shipped_on.isoformat() == "2026-03-02"
    assert rows[0].days == 1
