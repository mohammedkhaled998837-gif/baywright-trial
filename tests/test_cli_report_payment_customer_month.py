"""The paid-by-month report: what each customer paid in each month."""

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


def a_paid_bill(invoke: Invoke) -> float:
    """A priced period, invoiced and paid in full, with the amount paid."""
    price_a_period(invoke)
    issued = json.loads(
        invoke(
            "--json",
            "invoice",
            "issue",
            "--number",
            "INV-1",
            "--customer",
            "CUS-1",
            "--from",
            YESTERDAY,
            "--to",
            TOMORROW,
        ).stdout
    )
    total = float(issued["total"])
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    return total


def test_a_customer_month_carries_the_payments_and_the_money(invoke: Invoke) -> None:
    total = a_paid_bill(invoke)
    report = json.loads(invoke("--json", "report", "paid-customer-month").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["customer"] == "CUS-1"
    assert row["month"] == THIS_MONTH
    assert row["payments"] == 1
    assert row["received"] == f"{total:.2f}"
    assert row["average"] == f"{total:.2f}"


def test_the_month_is_the_month_the_money_arrived_in(invoke: Invoke) -> None:
    a_paid_bill(invoke)
    report = json.loads(invoke("--json", "report", "paid-customer-month").stdout)
    assert report["customers"][0]["month"] == TODAY.strftime("%Y-%m")


def test_a_book_with_no_payment_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "paid-customer-month")
    assert result.exit_code == 0
    assert "no payment has arrived yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_paid_bill(invoke)
    result = invoke("report", "paid-customer-month")
    assert result.exit_code == 0
    assert "RECEIVED" in result.stdout
    assert "paid most in" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_paid_bill(invoke)
    target = tmp_path / "paid.csv"
    result = invoke("report", "paid-customer-month", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,MONTH,PAYMENTS,RECEIVED,AVERAGE"
