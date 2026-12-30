"""The lateness report: how late the money arrives against the day it was due."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_paid_bill(invoke: Invoke, *, terms: int = 7) -> float:
    """A priced period invoiced on terms and then paid the same day."""
    price_a_period(invoke)
    invoke("partner", "terms", "CUS-1", "--days", str(terms))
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


def test_paying_on_the_day_of_issue_is_not_late(invoke: Invoke) -> None:
    a_paid_bill(invoke)
    report = json.loads(invoke("--json", "report", "payment-late").stdout)
    assert report["count"] == 1
    row = report["payments"][0]
    assert row["days_late"] == 0


def test_the_customer_page_adds_the_lateness_up(invoke: Invoke) -> None:
    a_paid_bill(invoke)
    report = json.loads(invoke("--json", "report", "payment-late", "--by-customer").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["payments"] == 1
    assert row["average_days_late"] == 0


def test_a_bill_with_no_due_day_is_left_out(invoke: Invoke) -> None:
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
    invoke("invoice", "pay", "INV-1", "--amount", f"{float(issued['total']):.2f}")
    result = invoke("report", "payment-late")
    assert result.exit_code == 0
    assert "no payment has been received against a dated bill" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_paid_bill(invoke)
    result = invoke("report", "payment-late")
    assert result.exit_code == 0
    assert "DAYS LATE" in result.stdout
    assert "the latest was INV-1" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_paid_bill(invoke)
    target = tmp_path / "late.csv"
    result = invoke("report", "payment-late", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "INVOICE,CUSTOMER,DUE,PAID,DAYS LATE,AMOUNT"
