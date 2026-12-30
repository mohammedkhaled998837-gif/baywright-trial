"""The dispute-by-month report: how many bills each month ended up disputed."""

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


def test_a_month_with_one_dispute_carries_it(invoke: Invoke) -> None:
    total = a_disputed_bill(invoke)
    report = json.loads(invoke("--json", "report", "dispute-month").stdout)
    assert report["count"] == 1
    row = report["months"][0]
    assert row["month"] == THIS_MONTH
    assert row["issued"] == 1
    assert row["disputed"] == 1
    assert row["held"] == f"{total:.2f}"


def test_the_share_is_the_disputed_bills_against_the_issued(invoke: Invoke) -> None:
    a_disputed_bill(invoke)
    report = json.loads(invoke("--json", "report", "dispute-month").stdout)
    assert report["months"][0]["share_basis_points"] == 10_000


def test_a_bill_that_was_voided_is_not_counted(invoke: Invoke) -> None:
    a_disputed_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "customer was right")
    result = invoke("report", "dispute-month")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "dispute-month")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_a_month_with_no_dispute_still_shows_its_bills(invoke: Invoke) -> None:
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
    report = json.loads(invoke("--json", "report", "dispute-month").stdout)
    assert report["months"][0]["issued"] == 1
    assert report["months"][0]["disputed"] == 0
    assert report["months"][0]["share_basis_points"] == 0


def test_the_page_reads_the_table_and_the_worst_month(invoke: Invoke) -> None:
    a_disputed_bill(invoke)
    result = invoke("report", "dispute-month")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "had 100.0% disputed" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_disputed_bill(invoke)
    target = tmp_path / "months.csv"
    result = invoke("report", "dispute-month", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,ISSUED,DISPUTED,HELD,SHARE %"
