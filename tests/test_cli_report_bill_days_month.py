"""The days-billed report: how many days each month's bills covered."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

from tests.conftest import Invoke
from tests.desk_day import TODAY
from tests.test_cli_invoice import price_a_period

YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
THIS_MONTH = f"{TODAY.year:04d}-{TODAY.month:02d}"
PERIOD_DAYS = 2  # Yesterday and today. The next bill starts with tomorrow.


def a_bill(invoke: Invoke) -> float:
    """A priced period over two days, invoiced to one customer, with the subtotal."""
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
    return float(issued["subtotal"])


def test_a_month_carries_the_days_and_the_money_per_day(invoke: Invoke) -> None:
    subtotal = a_bill(invoke)
    report = json.loads(invoke("--json", "report", "bill-days-month").stdout)
    assert report["count"] == 1
    row = report["months"][0]
    assert row["month"] == THIS_MONTH
    assert row["bills"] == 1
    assert row["days"] == PERIOD_DAYS
    assert row["average_days"] == PERIOD_DAYS
    assert row["per_day"] == f"{round(subtotal / PERIOD_DAYS, 2):.2f}"


def test_a_voided_bill_covers_no_days(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    result = invoke("report", "bill-days-month")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "bill-days-month")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "bill-days-month")
    assert result.exit_code == 0
    assert "PER DAY" in result.stdout
    assert "a day" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    target = tmp_path / "days.csv"
    result = invoke("report", "bill-days-month", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,BILLS,DAYS,AVERAGE DAYS,PER DAY"
