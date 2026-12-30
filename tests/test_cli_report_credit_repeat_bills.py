"""The repeat-credit report: bills that needed more than one credit note."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_bill(invoke: Invoke) -> None:
    """A priced period, invoiced to one customer."""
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


def test_two_credits_on_one_bill_make_a_row(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "3.00", "--reason", "goodwill")
    invoke("invoice", "credit", "INV-1", "--amount", "2.00", "--reason", "count error")
    report = json.loads(invoke("--json", "report", "credit-repeat-bills").stdout)
    assert report["count"] == 1
    row = report["bills"][0]
    assert row["customer"] == "CUS-1"
    assert row["bill"] == "INV-1"
    assert row["notes"] == 2
    assert row["credited"] == "5.00"


def test_one_credit_on_a_bill_is_not_repeated(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "3.00", "--reason", "goodwill")
    result = invoke("report", "credit-repeat-bills")
    assert result.exit_code == 0
    assert "no bill has been credited more than once" in result.stdout


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "credit-repeat-bills")
    assert result.exit_code == 0
    assert "no bill has been credited more than once" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "3.00", "--reason", "goodwill")
    invoke("invoice", "credit", "INV-1", "--amount", "2.00", "--reason", "count error")
    result = invoke("report", "credit-repeat-bills")
    assert result.exit_code == 0
    assert "NOTES" in result.stdout
    assert "given back" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "3.00", "--reason", "goodwill")
    invoke("invoice", "credit", "INV-1", "--amount", "2.00", "--reason", "count error")
    target = tmp_path / "repeat.csv"
    result = invoke("report", "credit-repeat-bills", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,BILL,NOTES,CREDITED"
