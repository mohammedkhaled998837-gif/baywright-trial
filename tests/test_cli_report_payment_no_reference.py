"""The unreferenced-payments report: money nobody can match to a bank line."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_paid_bill(invoke: Invoke, *, reference: str | None = None) -> float:
    """A priced period, invoiced and paid, optionally with a reference."""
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
    total = float(issued["total"])
    extra = ["--reference", reference] if reference else []
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}", *extra)
    return total


def test_a_payment_without_a_reference_is_listed(invoke: Invoke) -> None:
    total = a_paid_bill(invoke)
    report = json.loads(invoke("--json", "report", "payment-no-reference").stdout)
    assert report["count"] == 1
    row = report["payments"][0]
    assert row["bill"] == "INV-1"
    assert row["amount"] == f"{total:.2f}"


def test_a_payment_with_a_reference_is_not_listed(invoke: Invoke) -> None:
    a_paid_bill(invoke, reference="BANK-9")
    result = invoke("report", "payment-no-reference")
    assert result.exit_code == 0
    assert "every payment carries a reference" in result.stdout


def test_a_book_with_no_payment_says_every_one_is_referenced(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "payment-no-reference")
    assert result.exit_code == 0
    assert "every payment carries a reference" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    total = a_paid_bill(invoke)
    result = invoke("report", "payment-no-reference")
    assert result.exit_code == 0
    assert "PAID AT" in result.stdout
    assert f"{total:.2f} unmatched" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_paid_bill(invoke)
    target = tmp_path / "unmatched.csv"
    result = invoke("report", "payment-no-reference", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "BILL,AMOUNT,PAID AT"
