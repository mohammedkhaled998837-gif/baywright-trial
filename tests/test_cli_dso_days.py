"""The days-to-pay pages count on the warehouse calendar."""

from __future__ import annotations

from baywright.db.connection import Database
from baywright.store import dso
from tests.conftest import Invoke
from tests.test_cli_report_calls import an_invoice


def test_a_bill_issued_late_in_the_evening_is_dated_the_next_warehouse_day(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is the next day three hours ahead, so the bill is a day younger than UTC says."""
    total = an_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    with database.transaction() as tx:
        tx.execute("UPDATE invoice SET issued_at = '2026-03-01T22:30:00.000000+00:00'")
        tx.execute("UPDATE invoice_payment SET paid_at = '2026-03-05T09:00:00.000000+00:00'")
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        found = dso.by_customer(tx)
    assert found[0].days == 3
    with database.transaction() as tx:
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 0")
        plain = dso.by_customer(tx)
    assert plain[0].days == 4
