"""The fee-lag report: how long after a bill the extra charge was discovered."""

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


def test_a_fee_on_the_day_of_issue_is_no_days(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "2.00", "--reason", "waiting time")
    report = json.loads(invoke("--json", "report", "fee-lag").stdout)
    assert report["count"] == 1
    row = report["fees"][0]
    assert row["invoice"] == "INV-1"
    assert row["days"] == 0
    assert row["amount"] == "2.00"


def test_the_customer_page_adds_the_fees_up(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "2.00", "--reason", "waiting time")
    invoke("invoice", "fee", "INV-1", "--amount", "3.00", "--reason", "second delivery")
    report = json.loads(invoke("--json", "report", "fee-lag", "--by-customer").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["customer"] == "CUS-1"
    assert row["fees"] == 2
    assert row["charged"] == "5.00"


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "2.00", "--reason", "waiting time")
    result = invoke("report", "fee-lag")
    assert result.exit_code == 0
    assert "INVOICE" in result.stdout
    assert "the latest found was" in result.stdout


def test_a_book_with_no_fee_says_so(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "fee-lag")
    assert result.exit_code == 0
    assert "no fee has been added after issue" in result.stdout
    by_customer = invoke("report", "fee-lag", "--by-customer")
    assert "no fee has been added after issue" in by_customer.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "2.00", "--reason", "waiting time")
    target = tmp_path / "fee-lag.csv"
    result = invoke("report", "fee-lag", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "INVOICE,CUSTOMER,ISSUED,CHARGED,DAYS,AMOUNT"
