"""The fee-mix report: what the fees added after issue were for."""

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


def test_a_reason_is_one_line_with_its_fees(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "2.00", "--reason", "waiting time")
    invoke("invoice", "fee", "INV-1", "--amount", "3.00", "--reason", "waiting time")
    report = json.loads(invoke("--json", "report", "fee-mix").stdout)
    assert report["count"] == 1
    row = report["reasons"][0]
    assert row["reason"] == "waiting time"
    assert row["fees"] == 2
    assert row["amount"] == "5.00"
    assert row["each"] == "2.50"


def test_the_share_is_the_fees_against_what_was_billed(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "2.00", "--reason", "waiting time")
    report = json.loads(invoke("--json", "report", "fee-mix").stdout)
    billed = round(float(report["billed"]) * 100)
    assert billed == round(total * 100)
    assert report["share_basis_points"] == round(200 * 10_000 / billed)


def test_a_fee_on_a_voided_bill_is_left_out(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "2.00", "--reason", "waiting time")
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    result = invoke("report", "fee-mix")
    assert result.exit_code == 0
    assert "no fee has been added after issue" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "2.00", "--reason", "waiting time")
    result = invoke("report", "fee-mix")
    assert result.exit_code == 0
    assert "REASON" in result.stdout
    assert "added (" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "2.00", "--reason", "waiting time")
    target = tmp_path / "fees.csv"
    result = invoke("report", "fee-mix", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "REASON,FEES,AMOUNT,EACH"
    assert "waiting time" in text
