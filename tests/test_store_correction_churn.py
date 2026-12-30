"""The correction gap: a correction on a later day counts as late."""

from __future__ import annotations

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.ids import CounterIdFactory
from baywright.store import audit, correction_churn
from tests.conftest import Invoke, seed_open_order

BACKDATE = "UPDATE receipt SET created_at = '2026-01-01T08:00:00+00:00' WHERE number = 'DN-2'"


def test_a_correction_days_later_counts_as_late(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "SUP-2", "--name", "Delta Foods", "--role", "supplier")
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke("receipt", "supplier", "DN-2", "--supplier", "SUP-2")
    with database.transaction() as tx:
        tx.execute(BACKDATE)
    found = correction_churn.report(database.read())
    assert found.corrections == 1
    assert found.kinds[0].later == 1
    assert found.kinds[0].same_day == 0
    assert found.kinds[0].late_share == 1.0
    assert found.latest_kind == "receipt"


def test_a_correction_on_a_document_that_is_gone_counts_as_late(
    database: Database, clock: FixedClock, ids: CounterIdFactory
) -> None:
    with database.transaction() as tx:
        audit.record(
            tx,
            ids=ids,
            clock=clock,
            actor="tester",
            action="order.note",
            entity="order",
            entity_id="ord_gone",
        )
    found = correction_churn.report(database.read())
    assert found.kinds[0].kind == "order"
    assert found.kinds[0].later == 1
    assert found.kinds[0].same_day == 0


def test_a_correction_the_same_evening_is_the_same_warehouse_day(
    invoke: Invoke, database: Database
) -> None:
    """22:00 and 23:00 UTC are one warehouse evening three hours ahead, not two days."""
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "SUP-2", "--name", "Delta Foods", "--role", "supplier")
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke("receipt", "supplier", "DN-2", "--supplier", "SUP-2")
    with database.transaction() as tx:
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        tx.execute(
            "UPDATE receipt SET created_at = '2026-01-01T22:00:00.000000+00:00'"
            " WHERE number = 'DN-2'"
        )
        tx.execute(
            "UPDATE audit_log SET occurred_at = '2026-01-01T23:00:00.000000+00:00'"
            " WHERE action = 'receipt.supplier'"
        )
    found = correction_churn.report(database.read())
    assert found.kinds[0].same_day == 1
    assert found.kinds[0].later == 0
