"""The statement: a window is a warehouse day, and it carries a balance forward."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period
from tests.test_cli_statement import issue


def a_payment_in_the_evening(invoke: Invoke, database: Database) -> None:
    """An issued bill and a payment recorded at 22:30 on the last of March, three hours ahead."""
    price_a_period(invoke)
    issue(invoke, "INV-1")
    invoke("invoice", "pay", "INV-1", "--amount", "2.00")
    with database.transaction() as tx:
        tx.execute("UPDATE partner SET created_at = '2026-03-29T09:00:00.000000+00:00'")
        tx.execute("UPDATE invoice SET issued_at = '2026-03-30T09:00:00.000000+00:00'")
        tx.execute("UPDATE invoice_payment SET paid_at = '2026-03-31T22:30:00.000000+00:00'")
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")


def test_a_payment_in_the_evening_belongs_to_the_next_day(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC on the last of March is April three hours ahead, so April's window holds it."""
    a_payment_in_the_evening(invoke, database)
    asked = invoke("--json", "statement", "CUS-1", "--from", "2026-04-01", "--to", "2026-04-02")
    statement = json.loads(asked.stdout)
    assert statement["count"] == 1
    assert statement["entries"][0]["kind"] == "payment INV-1"


def test_the_utc_day_before_the_window_does_not_hold_it(invoke: Invoke, database: Database) -> None:
    """The day UTC had it on is not a day the warehouse moved anything."""
    a_payment_in_the_evening(invoke, database)
    asked = invoke("--json", "statement", "CUS-1", "--from", "2026-03-31", "--to", "2026-04-01")
    assert json.loads(asked.stdout)["count"] == 0


def test_a_window_carries_its_own_closing_balance(invoke: Invoke, database: Database) -> None:
    """A closed month asks what was owed when it ended, not what is owed today."""
    a_payment_in_the_evening(invoke, database)
    statement = json.loads(
        invoke("--json", "statement", "CUS-1", "--from", "2026-04-01", "--to", "2026-04-02").stdout
    )
    assert statement["closing"] == statement["entries"][-1]["balance_after"]
    assert statement["closing"] == statement["outstanding"]
    printed = invoke("statement", "CUS-1", "--from", "2026-04-01", "--to", "2026-04-02")
    assert f"{statement['closing']} carried forward" in printed.stdout


def test_a_window_holding_everything_closes_at_the_open_balance(invoke: Invoke) -> None:
    """When nothing is left out, the closing balance and the open balance are the same number."""
    price_a_period(invoke)
    issue(invoke, "INV-1")
    invoke("invoice", "pay", "INV-1", "--amount", "2.00")
    statement = json.loads(invoke("--json", "statement", "CUS-1").stdout)
    assert statement["closing"] == statement["outstanding"]
