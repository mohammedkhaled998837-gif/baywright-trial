"""The credit-size report: how big the corrections are."""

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
    """A priced period, invoiced to one customer, with its total."""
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


def test_one_note_is_its_own_average(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "2.00", "--reason", "rate corrected")
    report = json.loads(invoke("--json", "report", "credit-size").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["notes"] == 1
    assert row["credited"] == "2.00"
    assert row["average"] == "2.00"


def test_two_notes_average_their_money(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "2.00", "--reason", "rate corrected")
    invoke("invoice", "credit", "INV-1", "--amount", "4.00", "--reason", "damaged")
    report = json.loads(invoke("--json", "report", "credit-size").stdout)
    row = report["customers"][0]
    assert row["notes"] == 2
    assert row["credited"] == "6.00"
    assert row["average"] == "3.00"


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "2.00", "--reason", "rate corrected")
    result = invoke("report", "credit-size")
    assert result.exit_code == 0
    assert "AVERAGE" in result.stdout
    assert "the largest note is CUS-1" in result.stdout


def test_a_book_with_no_credit_says_so(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "credit-size")
    assert result.exit_code == 0
    assert "no credit note has been given" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "2.00", "--reason", "rate corrected")
    target = tmp_path / "credit-sizes.csv"
    result = invoke("report", "credit-size", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "CUSTOMER,NOTES,CREDITED,AVERAGE"
