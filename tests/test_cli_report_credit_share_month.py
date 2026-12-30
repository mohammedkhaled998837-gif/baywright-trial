"""The credit-share-by-month report: what part of a month's billing was given back."""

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


def a_credited_bill(invoke: Invoke, *, amount: str = "5.00") -> tuple[float, float]:
    """A priced period, invoiced and credited back a little, with the subtotal and the credit."""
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
    invoke("invoice", "credit", "INV-1", "--amount", amount, "--reason", "goodwill")
    return float(issued["subtotal"]), float(amount)


def test_a_month_carries_its_billing_and_its_credits(invoke: Invoke) -> None:
    billed, credited = a_credited_bill(invoke)
    report = json.loads(invoke("--json", "report", "credit-share-month").stdout)
    assert report["count"] == 1
    row = report["months"][0]
    assert row["month"] == THIS_MONTH
    assert row["billed"] == f"{billed:.2f}"
    assert row["credited"] == f"{credited:.2f}"
    expected = round(credited * 10_000 / billed)
    assert abs(row["share_basis_points"] - expected) <= 1


def test_a_month_with_no_credit_shows_a_share_of_zero(invoke: Invoke) -> None:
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
    report = json.loads(invoke("--json", "report", "credit-share-month").stdout)
    assert report["months"][0]["share_basis_points"] == 0
    assert report["months"][0]["credited"] == "0.00"


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "credit-share-month")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_credited_bill(invoke)
    result = invoke("report", "credit-share-month")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "gave back" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_credited_bill(invoke)
    target = tmp_path / "shares.csv"
    result = invoke("report", "credit-share-month", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,BILLED,CREDITED,SHARE %"
