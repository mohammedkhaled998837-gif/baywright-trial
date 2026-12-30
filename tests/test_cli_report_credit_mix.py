"""The credit-mix report: what the credit notes were given for."""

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


def test_a_reason_is_one_line_with_its_notes(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "4.00", "--reason", "rate corrected")
    invoke("invoice", "credit", "INV-1", "--amount", "3.00", "--reason", "rate corrected")
    report = json.loads(invoke("--json", "report", "credit-mix").stdout)
    assert report["count"] == 1
    row = report["reasons"][0]
    assert row["reason"] == "rate corrected"
    assert row["notes"] == 2
    assert row["amount"] == "7.00"
    assert row["each"] == "3.50"


def test_two_reasons_are_two_lines_the_expensive_one_first(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "3.00", "--reason", "damaged in transit")
    invoke("invoice", "credit", "INV-1", "--amount", "4.00", "--reason", "rate corrected")
    report = json.loads(invoke("--json", "report", "credit-mix").stdout)
    assert [row["reason"] for row in report["reasons"]] == ["rate corrected", "damaged in transit"]


def test_the_share_is_the_credits_against_what_was_billed(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "4.00", "--reason", "rate corrected")
    report = json.loads(invoke("--json", "report", "credit-mix").stdout)
    billed = round(float(report["credited"]) * 100)
    assert billed == round(total * 100)
    assert report["share_basis_points"] == round(400 * 10_000 / billed)


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "4.00", "--reason", "rate corrected")
    result = invoke("report", "credit-mix")
    assert result.exit_code == 0
    assert "REASON" in result.stdout
    assert "credited back" in result.stdout


def test_a_book_with_no_credit_says_so(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "credit-mix")
    assert result.exit_code == 0
    assert "no credit note has been given" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "4.00", "--reason", "rate corrected")
    target = tmp_path / "credits.csv"
    result = invoke("report", "credit-mix", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "REASON,NOTES,AMOUNT,EACH"
    assert "rate corrected" in text
