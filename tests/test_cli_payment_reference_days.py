"""The unreferenced-payments page: the warehouse day a payment landed, and how long it waited."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period
from tests.test_cli_statement import issue


def a_payment_in_the_evening(invoke: Invoke, database: Database) -> None:
    """A bill, and cash against it recorded at 22:30 on the last of March, three hours ahead."""
    price_a_period(invoke)
    issue(invoke, "INV-1")
    invoke("invoice", "pay", "INV-1", "--amount", "2.00")
    with database.transaction() as tx:
        tx.execute("UPDATE invoice SET issued_at = '2026-03-30T09:00:00.000000+00:00'")
        tx.execute("UPDATE invoice_payment SET paid_at = '2026-03-31T22:30:00.000000+00:00'")
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")


def test_the_payment_is_dated_the_warehouse_day(invoke: Invoke, database: Database) -> None:
    """22:30 UTC on the last of March is April three hours ahead, so it has waited one day less."""
    a_payment_in_the_evening(invoke, database)
    found = json.loads(
        invoke("--json", "report", "payment-reference", "--as-of", "2026-04-02").stdout
    )
    row = found["payments"][0]
    assert row["paid"] == "2026-04-01"
    assert row["days"] == 1


def test_the_page_can_skip_the_cash_from_this_morning(invoke: Invoke, database: Database) -> None:
    """A payment that has waited one day is not on the list of what has waited a week."""
    a_payment_in_the_evening(invoke, database)
    fresh = json.loads(
        invoke(
            "--json", "report", "payment-reference", "--as-of", "2026-04-02", "--older-than", "7"
        ).stdout
    )
    assert fresh["payments"] == []
    waited = json.loads(
        invoke(
            "--json", "report", "payment-reference", "--as-of", "2026-04-09", "--older-than", "7"
        ).stdout
    )
    assert [row["invoice"] for row in waited["payments"]] == ["INV-1"]
