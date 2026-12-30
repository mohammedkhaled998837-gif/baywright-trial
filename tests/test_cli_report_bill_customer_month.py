"""The customer-by-month report: how many bills each customer got each month."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
THIS_MONTH = f"{TODAY.year:04d}-{TODAY.month:02d}"


def bill_a_period(invoke: Invoke, *, number: str = "INV-1", customer: str = "CUS-1") -> float:
    """A priced period, invoiced to one customer, with the bill's subtotal."""
    price_a_period(invoke)
    issued = json.loads(
        invoke(
            "--json",
            "invoice",
            "issue",
            "--number",
            number,
            "--customer",
            customer,
            "--from",
            YESTERDAY,
            "--to",
            TOMORROW,
        ).stdout
    )
    return float(issued["subtotal"])


def test_a_customer_month_carries_the_bills_and_the_money(invoke: Invoke) -> None:
    subtotal = bill_a_period(invoke)
    report = json.loads(invoke("--json", "report", "bill-customer-month").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["customer"] == "CUS-1"
    assert row["month"] == THIS_MONTH
    assert row["bills"] == 1
    assert row["charged"] == f"{subtotal:.2f}"
    assert row["average"] == f"{subtotal:.2f}"


def test_a_voided_bill_is_not_counted(invoke: Invoke) -> None:
    bill_a_period(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    result = invoke("report", "bill-customer-month")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_month_comes_from_the_period_end(invoke: Invoke) -> None:
    bill_a_period(invoke)
    report = json.loads(invoke("--json", "report", "bill-customer-month").stdout)
    assert report["customers"][0]["month"] == THIS_MONTH


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "bill-customer-month")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    bill_a_period(invoke)
    result = invoke("report", "bill-customer-month")
    assert result.exit_code == 0
    assert "AVERAGE" in result.stdout
    assert "billed most in" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    bill_a_period(invoke)
    target = tmp_path / "months.csv"
    result = invoke("report", "bill-customer-month", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,MONTH,BILLS,CHARGED,AVERAGE"
