"""The early-payment report: who pays before the day they were asked for."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_dated_bill(invoke: Invoke, *, terms: int = 30) -> float:
    """A priced period invoiced on terms, with its total."""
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
    return float(issued["total"])


def test_paying_on_the_day_of_issue_is_early_by_the_terms(invoke: Invoke) -> None:
    total = a_dated_bill(invoke, terms=30)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    report = json.loads(invoke("--json", "report", "early-payment").stdout)
    assert report["count"] == 1
    assert report["payments"][0]["days_early"] == 30


def test_the_customer_page_adds_the_early_payments_up(invoke: Invoke) -> None:
    total = a_dated_bill(invoke, terms=30)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    report = json.loads(invoke("--json", "report", "early-payment", "--by-customer").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["payments"] == 1
    assert row["average_days_early"] == 30
    assert row["amount"] == f"{total:.2f}"


def test_a_bill_with_no_terms_is_not_early(invoke: Invoke) -> None:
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
    result = invoke("report", "early-payment")
    assert result.exit_code == 0
    assert "no payment has arrived before its due day" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    total = a_dated_bill(invoke, terms=30)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    result = invoke("report", "early-payment")
    assert result.exit_code == 0
    assert "DAYS EARLY" in result.stdout
    assert "early payments, the earliest" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    total = a_dated_bill(invoke, terms=30)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    target = tmp_path / "early.csv"
    result = invoke("report", "early-payment", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "INVOICE,CUSTOMER,DUE,PAID,DAYS EARLY,AMOUNT"
