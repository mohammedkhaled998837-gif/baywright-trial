"""The cash page buckets money by the warehouse month, not the UTC month."""

from __future__ import annotations

from baywright.db.connection import Database
from baywright.store import cash
from tests.conftest import Invoke
from tests.test_cli_report_calls import an_invoice


def test_money_moved_late_on_the_last_evening_belongs_to_the_next_month(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC on the 31st is already the 1st of the next month three hours ahead."""
    total = an_invoice(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", total)
    with database.transaction() as tx:
        tx.execute("UPDATE invoice_payment SET paid_at = '2026-03-31T22:30:00.000000+00:00'")
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        rows = cash.monthly(tx)
    assert rows[0].month == "2026-04"
    with database.transaction() as tx:
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 0")
        utc = cash.monthly(tx)
    assert utc[0].month == "2026-03"
