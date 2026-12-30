"""The billing-cadence report: how often each customer is actually billed."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from baywright.db.connection import Database
from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_bill(invoke: Invoke, *, number: str = "INV-1") -> None:
    """A priced period, invoiced to one customer."""
    price_a_period(invoke)
    invoke(
        "invoice",
        "issue",
        "--number",
        number,
        "--customer",
        "CUS-1",
        "--from",
        YESTERDAY,
        "--to",
        TOMORROW,
    )


def test_one_bill_has_no_cadence_yet(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "billing-cadence")
    assert result.exit_code == 0
    assert "no customer has been billed twice yet" in result.stdout


def test_two_bills_are_one_gap(invoke: Invoke, database: Database) -> None:
    a_bill(invoke)
    with database.transaction() as tx:
        tx.execute(
            "INSERT INTO invoice (id, number, period_start, period_end, currency, "
            "subtotal_cents, tax_cents, total_cents, tax_basis_points, issued_at, "
            "customer_id, created_at, updated_at) SELECT 'inv2', 'INV-2', period_start, "
            "date(period_end, '+30 day'), currency, subtotal_cents, tax_cents, total_cents, "
            "tax_basis_points, issued_at, customer_id, created_at, updated_at FROM invoice "
            "WHERE number = 'INV-1'"
        )
    report = json.loads(invoke("--json", "report", "billing-cadence").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["bills"] == 2
    assert row["shortest_days"] == row["longest_days"] == 30


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke, database: Database) -> None:
    a_bill(invoke)
    with database.transaction() as tx:
        tx.execute(
            "INSERT INTO invoice (id, number, period_start, period_end, currency, "
            "subtotal_cents, tax_cents, total_cents, tax_basis_points, issued_at, "
            "customer_id, created_at, updated_at) SELECT 'inv2', 'INV-2', period_start, "
            "date(period_end, '+30 day'), currency, subtotal_cents, tax_cents, total_cents, "
            "tax_basis_points, issued_at, customer_id, created_at, updated_at FROM invoice "
            "WHERE number = 'INV-1'"
        )
    result = invoke("report", "billing-cadence")
    assert result.exit_code == 0
    assert "CUSTOMER" in result.stdout
    assert "the longest cycle is" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, database: Database, tmp_path: Path) -> None:
    a_bill(invoke)
    with database.transaction() as tx:
        tx.execute(
            "INSERT INTO invoice (id, number, period_start, period_end, currency, "
            "subtotal_cents, tax_cents, total_cents, tax_basis_points, issued_at, "
            "customer_id, created_at, updated_at) SELECT 'inv2', 'INV-2', period_start, "
            "date(period_end, '+30 day'), currency, subtotal_cents, tax_cents, total_cents, "
            "tax_basis_points, issued_at, customer_id, created_at, updated_at FROM invoice "
            "WHERE number = 'INV-1'"
        )
    target = tmp_path / "cadence.csv"
    result = invoke("report", "billing-cadence", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "CUSTOMER,BILLS,SHORTEST,AVERAGE,LONGEST"
