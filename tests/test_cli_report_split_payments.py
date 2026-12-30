"""The split-payments report: bills that were paid in more than one payment."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_bill(invoke: Invoke) -> float:
    """A priced period, invoiced to one customer, with the bill's total."""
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
    return float(issued["total"])


def test_a_bill_paid_in_two_parts_is_listed(invoke: Invoke) -> None:
    total = a_bill(invoke)
    half = round(total / 2, 2)
    invoke("invoice", "pay", "INV-1", "--amount", f"{half:.2f}")
    invoke("invoice", "pay", "INV-1", "--amount", f"{round(total - half, 2):.2f}")
    report = json.loads(invoke("--json", "report", "split-payments").stdout)
    assert report["count"] == 1
    row = report["bills"][0]
    assert row["customer"] == "CUS-1"
    assert row["bill"] == "INV-1"
    assert row["parts"] == 2
    assert row["received"] == f"{total:.2f}"


def test_a_bill_paid_once_is_not_split(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    result = invoke("report", "split-payments")
    assert result.exit_code == 0
    assert "every bill was paid in one payment" in result.stdout


def test_a_book_with_no_payment_says_every_bill_was_paid_once(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "split-payments")
    assert result.exit_code == 0
    assert "every bill was paid in one payment" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    total = a_bill(invoke)
    half = round(total / 2, 2)
    invoke("invoice", "pay", "INV-1", "--amount", f"{half:.2f}")
    invoke("invoice", "pay", "INV-1", "--amount", f"{round(total - half, 2):.2f}")
    result = invoke("report", "split-payments")
    assert result.exit_code == 0
    assert "PARTS" in result.stdout
    assert "paid in parts" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    total = a_bill(invoke)
    half = round(total / 2, 2)
    invoke("invoice", "pay", "INV-1", "--amount", f"{half:.2f}")
    invoke("invoice", "pay", "INV-1", "--amount", f"{round(total - half, 2):.2f}")
    target = tmp_path / "split.csv"
    result = invoke("report", "split-payments", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,BILL,PARTS,DAYS,RECEIVED"
