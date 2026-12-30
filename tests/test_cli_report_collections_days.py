"""The collections page measures days to pay on the warehouse calendar."""

from __future__ import annotations

from baywright.db.connection import Database
from baywright.store import collections
from tests.conftest import Invoke
from tests.test_cli_report_calls import an_invoice


def test_a_payment_late_in_the_evening_is_the_next_warehouse_day(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is the next day three hours ahead, so the money took five days and not four."""
    total = an_invoice(invoke)
    invoke("invoice", "remind", "INV-1")
    invoke("invoice", "pay", "INV-1", "--amount", total)
    with database.transaction() as tx:
        tx.execute("UPDATE invoice_payment SET paid_at = '2026-03-01T22:30:00.000000+00:00'")
        tx.execute("UPDATE invoice SET issued_at = '2026-02-20T09:00:00.000000+00:00'")
        tx.execute("UPDATE invoice_reminder SET sent_at = '2026-02-25T09:00:00.000000+00:00'")
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        found = collections.report(tx)
    assert found.chased[0].days_to_pay == 5
    with database.transaction() as tx:
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 0")
        plain = collections.report(tx)
    assert plain.chased[0].days_to_pay == 4
