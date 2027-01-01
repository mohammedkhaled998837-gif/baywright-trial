"""The period-length report: how many days each customer's bills cover."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from tests.conftest import Invoke
from tests.desk_day import TODAY
from tests.test_cli_invoice import price_a_period

YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
PERIOD_DAYS = 2  # Yesterday and today. The next bill starts with tomorrow.


def a_bill(invoke: Invoke) -> None:
    """A priced period, invoiced over two days."""
    price_a_period(invoke)
    invoke(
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
    )


def test_a_bill_of_two_days_counts_two_days(invoke: Invoke) -> None:
    a_bill(invoke)
    report = json.loads(invoke("--json", "report", "period-length").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["customer"] == "CUS-1"
    assert row["bills"] == 1
    assert row["days"] == PERIOD_DAYS
    assert row["average_days"] == PERIOD_DAYS
    assert row["longest"] == PERIOD_DAYS


def test_the_days_are_those_on_the_bill(invoke: Invoke) -> None:
    a_bill(invoke)
    report = json.loads(invoke("--json", "report", "period-length").stdout)
    bill = json.loads(invoke("--json", "invoice", "show", "INV-1").stdout)
    start, end = (date.fromisoformat(bill[key]) for key in ("period_start", "period_end"))
    assert report["customers"][0]["days"] == (end - start).days


def test_a_voided_bill_is_not_a_period(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    result = invoke("report", "period-length")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "period-length")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "period-length")
    assert result.exit_code == 0
    assert "AVERAGE DAYS" in result.stdout
    assert "days a bill" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    target = tmp_path / "lengths.csv"
    result = invoke("report", "period-length", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,BILLS,DAYS,AVERAGE DAYS,LONGEST"
