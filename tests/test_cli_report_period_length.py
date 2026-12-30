"""The period-length report: how many days each customer's bills cover."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
PERIOD_DAYS = 3


def a_bill(invoke: Invoke) -> None:
    """A priced period, invoiced over three days."""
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


def test_a_bill_of_three_days_counts_three_days(invoke: Invoke) -> None:
    a_bill(invoke)
    report = json.loads(invoke("--json", "report", "period-length").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["customer"] == "CUS-1"
    assert row["bills"] == 1
    assert row["days"] == PERIOD_DAYS
    assert row["average_days"] == PERIOD_DAYS
    assert row["longest"] == PERIOD_DAYS


def test_both_ends_of_the_period_are_counted(invoke: Invoke) -> None:
    a_bill(invoke)
    report = json.loads(invoke("--json", "report", "period-length").stdout)
    assert (
        report["customers"][0]["days"]
        == (TODAY - datetime.fromisoformat(YESTERDAY).date()).days + 2
    )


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
