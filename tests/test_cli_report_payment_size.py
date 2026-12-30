"""The payment-size report: how a customer pays, in how many pieces."""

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


def test_one_payment_is_one_piece(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    report = json.loads(invoke("--json", "report", "payment-size").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["payments"] == 1
    assert row["bills"] == 1
    assert row["per_bill"] == 1
    assert row["average"] == f"{total:.2f}"


def test_two_payments_on_one_bill_are_two_pieces(invoke: Invoke) -> None:
    total = a_bill(invoke)
    half = round(total * 100 // 2)
    invoke("invoice", "pay", "INV-1", "--amount", f"{half / 100:.2f}")
    invoke("invoice", "pay", "INV-1", "--amount", f"{(round(total * 100) - half) / 100:.2f}")
    report = json.loads(invoke("--json", "report", "payment-size").stdout)
    row = report["customers"][0]
    assert row["payments"] == 2
    assert row["per_bill"] == 2


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    result = invoke("report", "payment-size")
    assert result.exit_code == 0
    assert "PER BILL" in result.stdout
    assert "the most pieces is CUS-1" in result.stdout


def test_a_book_with_no_payment_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "payment-size")
    assert result.exit_code == 0
    assert "no payment has been received yet" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    target = tmp_path / "sizes.csv"
    result = invoke("report", "payment-size", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "CUSTOMER,PAYMENTS,BILLS,PAID,AVERAGE,PER BILL"
    assert "CUS-1" in text
