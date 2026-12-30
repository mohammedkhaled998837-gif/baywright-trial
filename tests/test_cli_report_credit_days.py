"""Credit pages date a note from the warehouse day it was written."""

from __future__ import annotations

from datetime import date

from baywright.db.connection import Database
from baywright.store import credit_lag, customer_last_credit
from tests.conftest import Invoke
from tests.test_cli_report_calls import an_invoice


def test_a_credit_written_late_in_the_evening_is_the_next_warehouse_day(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is the next day three hours ahead, so the correction took one day more."""
    total = an_invoice(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", total, "--reason", "wrong rate")
    with database.transaction() as tx:
        tx.execute("UPDATE invoice_credit SET credited_at = '2026-03-01T22:30:00.000000+00:00'")
        tx.execute("UPDATE invoice SET issued_at = '2026-02-25T09:00:00.000000+00:00'")
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        rows = credit_lag.corrections(tx)
        last = customer_last_credit.by_customer(tx)
    assert rows[0].credited_on == date(2026, 3, 2)
    assert rows[0].days == 5
    assert last[0].last_credited == date(2026, 3, 2)
