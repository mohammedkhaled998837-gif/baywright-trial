"""The unreferenced report: the payments that arrived with nothing to match them by."""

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


def test_a_payment_with_no_reference_is_named(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    report = json.loads(invoke("--json", "report", "payment-reference").stdout)
    assert report["count"] == 1
    row = report["payments"][0]
    assert row["invoice"] == "INV-1"
    assert row["amount"] == f"{total:.2f}"
    assert report["share_basis_points"] == 10_000


def test_a_payment_with_a_reference_is_not_on_the_page(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}", "--reference", "BANK-1")
    result = invoke("report", "payment-reference")
    assert result.exit_code == 0
    assert "every payment carries a reference" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    result = invoke("report", "payment-reference")
    assert result.exit_code == 0
    assert "PAID" in result.stdout
    assert "of what came in" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    target = tmp_path / "loose.csv"
    result = invoke("report", "payment-reference", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "INVOICE,AMOUNT,PAID,DAYS"
