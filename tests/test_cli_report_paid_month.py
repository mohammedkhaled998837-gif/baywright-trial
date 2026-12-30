"""The paid-by-month report: how much money arrived each month."""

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


def test_a_month_carries_its_payments_and_the_average(invoke: Invoke) -> None:
    total = a_paid_bill(invoke)
    report = json.loads(invoke("--json", "report", "paid-month").stdout)
    assert report["count"] == 1
    row = report["months"][0]
    assert row["month"] == THIS_MONTH
    assert row["payments"] == 1
    assert row["received"] == f"{total:.2f}"
    assert row["average"] == f"{total:.2f}"


def test_the_month_is_the_month_the_money_arrived_in(invoke: Invoke) -> None:
    a_paid_bill(invoke)
    report = json.loads(invoke("--json", "report", "paid-month").stdout)
    assert report["months"][0]["month"] == TODAY.strftime("%Y-%m")


def test_a_book_with_no_payment_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "paid-month")
    assert result.exit_code == 0
    assert "no payment has arrived yet" in result.stdout


def test_the_page_reads_the_table_and_the_busiest_month(invoke: Invoke) -> None:
    a_paid_bill(invoke)
    result = invoke("report", "paid-month")
    assert result.exit_code == 0
    assert "RECEIVED" in result.stdout
    assert "took 1 payments" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_paid_bill(invoke)
    target = tmp_path / "months.csv"
    result = invoke("report", "paid-month", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,PAYMENTS,RECEIVED,AVERAGE"


def test_two_payments_in_one_month_share_the_row(invoke: Invoke) -> None:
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
    half = round(total / 2, 2)
    invoke("invoice", "pay", "INV-1", "--amount", f"{half:.2f}")
    invoke("invoice", "pay", "INV-1", "--amount", f"{round(total - half, 2):.2f}")
    report = json.loads(invoke("--json", "report", "paid-month").stdout)
    row = report["months"][0]
    assert row["payments"] == 2
    assert float(row["received"]) == round(total, 2)
