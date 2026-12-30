"""The void-by-month report: how many bills each month lost to a void."""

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


def test_a_month_with_one_void_carries_it(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    report = json.loads(invoke("--json", "report", "void-month").stdout)
    assert report["count"] == 1
    row = report["months"][0]
    assert row["month"] == THIS_MONTH
    assert row["issued"] == 1
    assert row["voided"] == 1
    assert row["lost"] == f"{total:.2f}"


def test_the_share_is_the_voided_bills_against_the_issued(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    report = json.loads(invoke("--json", "report", "void-month").stdout)
    assert report["months"][0]["share_basis_points"] == 10_000


def test_a_live_bill_is_counted_as_issued_and_not_voided(invoke: Invoke) -> None:
    a_bill(invoke)
    report = json.loads(invoke("--json", "report", "void-month").stdout)
    row = report["months"][0]
    assert row["issued"] == 1
    assert row["voided"] == 0
    assert row["share_basis_points"] == 0


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "void-month")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_a_book_with_no_void_says_so_in_the_sentence(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "void-month")
    assert result.exit_code == 0
    assert "no bill has been voided" in result.stdout


def test_the_page_reads_the_table_and_the_worst_month(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    result = invoke("report", "void-month")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "voided 100.0% of its bills" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    target = tmp_path / "months.csv"
    result = invoke("report", "void-month", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,ISSUED,VOIDED,LOST,SHARE %"
