"""The write-off-lag report: how long a bill was chased before it was given up."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_bill(invoke: Invoke, *, number: str = "INV-1") -> float:
    """A priced period, invoiced to one customer, with its total."""
    price_a_period(invoke)
    issued = json.loads(
        invoke(
            "--json",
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
        ).stdout
    )
    return float(issued["total"])


def test_a_write_off_on_the_day_of_issue_is_no_days(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "write-off", "INV-1", "--reason", "customer gone")
    report = json.loads(invoke("--json", "report", "writeoff-lag").stdout)
    assert report["count"] == 1
    row = report["write_offs"][0]
    assert row["invoice"] == "INV-1"
    assert row["days"] == 0


def test_the_customer_page_adds_the_write_offs_up(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "write-off", "INV-1", "--reason", "customer gone")
    report = json.loads(invoke("--json", "report", "writeoff-lag", "--by-customer").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["customer"] == "CUS-1"
    assert row["write_offs"] == 1
    assert row["average_days"] == 0


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "write-off", "INV-1", "--reason", "customer gone")
    result = invoke("report", "writeoff-lag")
    assert result.exit_code == 0
    assert "GIVEN UP" in result.stdout
    assert "the longest chase was" in result.stdout


def test_a_book_with_no_write_off_says_so(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "writeoff-lag")
    assert result.exit_code == 0
    assert "no bill has been written off yet" in result.stdout
    by_customer = invoke("report", "writeoff-lag", "--by-customer")
    assert "no bill has been written off yet" in by_customer.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    invoke("invoice", "write-off", "INV-1", "--reason", "customer gone")
    target = tmp_path / "writeoffs.csv"
    result = invoke("report", "writeoff-lag", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "INVOICE,CUSTOMER,ISSUED,GIVEN UP,DAYS,AMOUNT"
