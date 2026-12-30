"""The credit-by-month report: how much was credited back each month."""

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


def a_credited_bill(invoke: Invoke, *, amount: str = "5.00") -> float:
    """A priced period, invoiced and then credited back a little, with the amount credited."""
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
    invoke("invoice", "credit", "INV-1", "--amount", amount, "--reason", "goodwill")
    return float(amount)


def test_a_month_carries_its_credit_notes_and_the_average(invoke: Invoke) -> None:
    credited = a_credited_bill(invoke)
    report = json.loads(invoke("--json", "report", "credit-month").stdout)
    assert report["count"] == 1
    row = report["months"][0]
    assert row["month"] == THIS_MONTH
    assert row["notes"] == 1
    assert row["credited"] == f"{credited:.2f}"
    assert row["average"] == f"{credited:.2f}"


def test_the_month_is_the_month_the_note_was_written_in(invoke: Invoke) -> None:
    a_credited_bill(invoke)
    report = json.loads(invoke("--json", "report", "credit-month").stdout)
    assert report["months"][0]["month"] == TODAY.strftime("%Y-%m")


def test_a_book_with_no_credit_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "credit-month")
    assert result.exit_code == 0
    assert "no credit note has been written yet" in result.stdout


def test_a_bill_with_no_credit_is_not_a_note(invoke: Invoke) -> None:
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
    result = invoke("report", "credit-month")
    assert result.exit_code == 0
    assert "no credit note has been written yet" in result.stdout


def test_the_page_reads_the_table_and_the_heaviest_month(invoke: Invoke) -> None:
    a_credited_bill(invoke)
    result = invoke("report", "credit-month")
    assert result.exit_code == 0
    assert "CREDITED" in result.stdout
    assert "gave back" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_credited_bill(invoke)
    target = tmp_path / "credits.csv"
    result = invoke("report", "credit-month", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,NOTES,CREDITED,AVERAGE"
