"""A delivery's expected day is compared on the warehouse calendar."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.errors import ConflictError
from baywright.ids import CounterIdFactory
from baywright.store import order_requested, receipt_expected
from tests.conftest import Invoke, seed_open_order


def test_the_utc_day_of_writing_is_in_the_past_in_the_warehouse(
    invoke: Invoke, database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    """22:30 UTC is the next day three hours ahead, so the UTC day of writing is already behind."""
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    with database.transaction() as tx:
        tx.execute(
            "UPDATE receipt SET created_at = '2026-03-01T22:30:00.000000+00:00'"
            " WHERE number = 'DN-2'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        receipt_id = str(
            tx.query_one("SELECT id FROM receipt WHERE number = 'DN-2'")["id"]  # type: ignore[index]
        )
        with pytest.raises(ConflictError) as raised:
            receipt_expected.set_expected(
                tx,
                ids=ids,
                clock=clock,
                actor="tester",
                receipt_id=receipt_id,
                expected_at=datetime(2026, 3, 1, tzinfo=timezone.utc),
            )
    assert "before the receipt was written" in str(raised.value)


def test_an_order_wanted_on_the_utc_day_of_writing_is_in_the_past_in_the_warehouse(
    invoke: Invoke, database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    """The same rule on the order side: 22:30 UTC is already the next day three hours ahead."""
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "UPDATE outbound_order SET created_at = '2026-03-01T22:30:00.000000+00:00'"
            " WHERE number = 'SO-1'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        order_id = str(
            tx.query_one("SELECT id FROM outbound_order WHERE number = 'SO-1'")["id"]  # type: ignore[index]
        )
        with pytest.raises(ConflictError) as raised:
            order_requested.set_requested(
                tx,
                ids=ids,
                clock=clock,
                actor="tester",
                order_id=order_id,
                requested_at=datetime(2026, 3, 1, tzinfo=timezone.utc),
            )
    assert "before it was taken" in str(raised.value)
