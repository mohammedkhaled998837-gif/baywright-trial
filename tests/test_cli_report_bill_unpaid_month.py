"""The unpaid-by-month report: what part of each month's billing is still unpaid."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
THIS_MONTH = f"{TODAY.year:04d}-{TODAY.month:02d}"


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


def test_an_unpaid_month_is_all_unpaid(invoke: Invoke) -> None:
    total = a_bill(invoke)
    report = json.loads(invoke("--json", "report", "bill-unpaid-month").stdout)
    assert report["count"] == 1
    row = report["months"][0]
    assert row["month"] == THIS_MONTH
    assert row["billed"] == f"{total:.2f}"
    assert row["paid"] == "0.00"
    assert row["unpaid"] == f"{total:.2f}"
    assert row["share_basis_points"] == 10_000


def test_a_paid_month_is_not_unpaid(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    report = json.loads(invoke("--json", "report", "bill-unpaid-month").stdout)
    assert report["months"][0]["unpaid"] == "0.00"
    assert report["months"][0]["share_basis_points"] == 0


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "bill-unpaid-month")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "bill-unpaid-month")
    assert result.exit_code == 0
    assert "UNPAID" in result.stdout
    assert "unpaid" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    target = tmp_path / "unpaid.csv"
    result = invoke("report", "bill-unpaid-month", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,BILLED,PAID,UNPAID,SHARE %"
