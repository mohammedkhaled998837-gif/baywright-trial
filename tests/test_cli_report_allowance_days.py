"""The allowances page windows money by the warehouse day it was given up."""

from __future__ import annotations

from datetime import date

from baywright.db.connection import Database
from baywright.store import allowances
from tests.conftest import Invoke
from tests.test_cli_report_calls import an_invoice


def test_a_write_off_late_in_the_evening_is_the_next_warehouse_day(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is the next day three hours ahead, so a window from that day includes it."""
    an_invoice(invoke)
    invoke("invoice", "write-off", "INV-1", "--reason", "gone quiet")
    with database.transaction() as tx:
        tx.execute(
            "UPDATE invoice_writeoff SET written_off_at = '2026-03-01T22:30:00.000000+00:00'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        windowed = allowances.report(tx, since=date(2026, 3, 2))
    assert [row.reason for row in windowed] == ["gone quiet"]
    with database.transaction() as tx:
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 0")
        utc = allowances.report(tx, since=date(2026, 3, 2))
    assert utc == []
