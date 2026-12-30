"""The dispute-share report: what part of each customer's billing ended up disputed."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_disputed_bill(invoke: Invoke) -> float:
    """A priced period, invoiced and then disputed, with the bill's total."""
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
    invoke("invoice", "dispute", "INV-1", "--reason", "wrong rate")
    return float(issued["total"])


def test_a_customer_carries_the_dispute_and_the_money(invoke: Invoke) -> None:
    total = a_disputed_bill(invoke)
    report = json.loads(invoke("--json", "report", "customer-dispute-share").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["customer"] == "CUS-1"
    assert row["issued"] == 1
    assert row["disputed"] == 1
    assert row["held"] == f"{total:.2f}"
    assert row["share_basis_points"] == 10_000


def test_a_voided_bill_counts_on_neither_side(invoke: Invoke) -> None:
    a_disputed_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "customer was right")
    result = invoke("report", "customer-dispute-share")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "customer-dispute-share")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_disputed_bill(invoke)
    result = invoke("report", "customer-dispute-share")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "disputes 100.0%" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_disputed_bill(invoke)
    target = tmp_path / "disputes.csv"
    result = invoke("report", "customer-dispute-share", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,ISSUED,DISPUTED,HELD,SHARE %"
