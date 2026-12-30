"""A fee and a credit are dated against the warehouse day the bill was issued."""

from __future__ import annotations

from baywright.db.connection import Database
from tests.conftest import Invoke
from tests.test_cli_report_calls import an_invoice


def test_a_fee_on_the_utc_day_of_issue_is_before_the_bill_in_the_warehouse(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is already the next day three hours ahead, so that UTC day is before the bill."""
    an_invoice(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE invoice SET issued_at = '2026-03-01T22:30:00.000000+00:00'")
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
    refused = invoke(
        "invoice",
        "fee",
        "INV-1",
        "--amount",
        "1.00",
        "--reason",
        "handling",
        "--charged-on",
        "2026-03-01",
    )
    assert refused.exit_code != 0
    assert "before the bill was issued" in refused.stderr


def test_a_credit_on_the_utc_day_of_issue_is_before_the_bill_in_the_warehouse(
    invoke: Invoke, database: Database
) -> None:
    """The same rule on the credit path."""
    an_invoice(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE invoice SET issued_at = '2026-03-01T22:30:00.000000+00:00'")
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
    refused = invoke(
        "invoice",
        "credit",
        "INV-1",
        "--amount",
        "1.00",
        "--reason",
        "wrong rate",
        "--credited-on",
        "2026-03-01",
    )
    assert refused.exit_code != 0
    assert "before the invoice was issued" in refused.stderr
