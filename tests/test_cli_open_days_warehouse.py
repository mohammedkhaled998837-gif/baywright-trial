"""The book-age page: a bill aged on the warehouse calendar, and one account at a time."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period
from tests.test_cli_statement import issue


def a_bill_issued_in_the_evening(invoke: Invoke, database: Database) -> None:
    """A bill issued at 22:30 on the last of March, three hours ahead of UTC."""
    price_a_period(invoke)
    issue(invoke, "INV-1")
    with database.transaction() as tx:
        tx.execute("UPDATE invoice SET issued_at = '2026-03-31T22:30:00.000000+00:00'")
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")


def test_a_bill_is_aged_from_the_warehouse_day(invoke: Invoke, database: Database) -> None:
    """Issued on the first of April three hours ahead, so ten days later it is nine days old."""
    a_bill_issued_in_the_evening(invoke, database)
    found = json.loads(invoke("--json", "report", "open-days", "--as-of", "2026-04-10").stdout)
    assert found["age_days"] == 9
    assert found["worst_days"] == 9


def test_the_page_can_be_narrowed_to_one_customer(invoke: Invoke, database: Database) -> None:
    """The collector's question is about one account, and another code is a different book."""
    a_bill_issued_in_the_evening(invoke, database)
    invoke("partner", "add", "--code", "CUS-2", "--name", "Other Cafe", "--role", "customer")
    with database.transaction() as tx:
        tx.execute("UPDATE partner SET created_at='2026-03-30T12:00:00.000000+00:00'")
    mine = json.loads(
        invoke(
            "--json", "report", "open-days", "--as-of", "2026-04-10", "--customer", "CUS-1"
        ).stdout
    )
    assert mine["bills"] == 1
    theirs = json.loads(
        invoke(
            "--json", "report", "open-days", "--as-of", "2026-04-10", "--customer", "CUS-2"
        ).stdout
    )
    assert theirs["bills"] == 0
    assert theirs["owed"] == "0.00"
