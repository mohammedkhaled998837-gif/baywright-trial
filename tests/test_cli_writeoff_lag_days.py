"""The write-off-lag page counts on the warehouse calendar."""

from __future__ import annotations

from baywright.db.connection import Database
from baywright.store import writeoff_lag
from tests.conftest import Invoke
from tests.test_cli_report_calls import an_invoice


def test_a_write_off_late_in_the_evening_is_the_next_warehouse_day(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is the next day three hours ahead, so the money was given up a day later."""
    an_invoice(invoke)
    invoke("invoice", "write-off", "INV-1", "--reason", "gone quiet")
    with database.transaction() as tx:
        tx.execute("UPDATE invoice SET issued_at = '2026-03-01T09:00:00.000000+00:00'")
        tx.execute(
            "UPDATE invoice_writeoff SET written_off_at = '2026-03-02T22:30:00.000000+00:00'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        rows = writeoff_lag.write_offs(tx)
    assert rows[0].given_up_on.isoformat() == "2026-03-03"
    assert rows[0].days == 2
