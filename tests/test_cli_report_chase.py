"""The chase list dates each bill from the warehouse day it was issued."""

from __future__ import annotations

from datetime import date

from baywright.db.connection import Database
from baywright.store import chase
from tests.conftest import Invoke
from tests.test_cli_report_calls import an_invoice


def test_a_bill_issued_late_in_the_evening_has_waited_the_warehouse_days(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is the next day three hours ahead, so the bill has waited one day less."""
    an_invoice(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE invoice SET issued_at = '2026-03-01T22:30:00.000000+00:00'")
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        rows = chase.unchased(tx, as_of=date(2026, 3, 5))
    assert rows[0].days_open == 3
