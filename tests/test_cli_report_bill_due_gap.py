"""The due-gap report: how many days each customer actually gets to pay."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_bill_with_terms(invoke: Invoke, *, days: int = 30) -> None:
    """A priced period, invoiced to a customer on terms, so the bill falls due."""
    price_a_period(invoke)
    invoke("partner", "terms", "CUS-1", "--days", str(days))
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


def test_a_customer_on_terms_carries_the_gap(invoke: Invoke) -> None:
    a_bill_with_terms(invoke, days=30)
    report = json.loads(invoke("--json", "report", "bill-due-gap").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["customer"] == "CUS-1"
    assert row["bills"] == 1
    # The due day is counted from the day the bill was issued, so the gap from the end of the
    # period is the terms less the day the period ended on.
    assert 28 <= row["average_days"] <= 30
    assert row["shortest"] == row["average_days"]
    assert report["without_due_day"] == 0


def test_a_bill_with_no_due_day_is_counted_separately(invoke: Invoke) -> None:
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
    report = json.loads(invoke("--json", "report", "bill-due-gap").stdout)
    assert report["count"] == 0
    assert report["without_due_day"] == 1


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "bill-due-gap")
    assert result.exit_code == 0
    assert "no bill has been given a day it falls due" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill_with_terms(invoke, days=30)
    result = invoke("report", "bill-due-gap")
    assert result.exit_code == 0
    assert "SHORTEST" in result.stdout
    assert "bills have no due day" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill_with_terms(invoke, days=30)
    target = tmp_path / "gaps.csv"
    result = invoke("report", "bill-due-gap", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,BILLS,AVERAGE DAYS,SHORTEST"
