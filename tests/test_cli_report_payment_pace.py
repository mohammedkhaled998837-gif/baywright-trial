"""The payment-pace report: how long each customer takes to pay a bill."""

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


def test_a_payment_on_the_day_of_issue_is_no_days(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    report = json.loads(invoke("--json", "report", "payment-pace").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["customer"] == "CUS-1"
    assert row["payments"] == 1
    assert row["average_days"] == 0
    assert row["worst_days"] == 0


def test_the_payment_page_carries_the_two_days(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    report = json.loads(invoke("--json", "report", "payment-pace", "--by-payment").stdout)
    assert report["count"] == 1
    row = report["payments"][0]
    assert row["invoice"] == "INV-1"
    assert row["days"] == 0
    assert row["issued"][:10] == TODAY.isoformat()
    assert row["paid"][:10] == TODAY.isoformat()


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    result = invoke("report", "payment-pace")
    assert result.exit_code == 0
    assert "CUSTOMER" in result.stdout
    assert "the slowest is CUS-1" in result.stdout


def test_a_book_with_no_payment_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "payment-pace")
    assert result.exit_code == 0
    assert "no payment has been received yet" in result.stdout
    by_payment = invoke("report", "payment-pace", "--by-payment")
    assert "no payment has been received yet" in by_payment.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    target = tmp_path / "pace.csv"
    result = invoke("report", "payment-pace", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "CUSTOMER,PAYMENTS,AVERAGE DAYS,WORST DAYS,PAID"
    assert "CUS-1" in text
