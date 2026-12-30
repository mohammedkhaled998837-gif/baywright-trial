"""The paid-share report: what part of the money received came from each customer."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_paid_bill(invoke: Invoke) -> float:
    """A priced period, invoiced and paid in full, with the amount paid."""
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
    total = float(issued["total"])
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    return total


def test_a_customer_carries_the_payment_and_the_share(invoke: Invoke) -> None:
    total = a_paid_bill(invoke)
    report = json.loads(invoke("--json", "report", "customer-paid-share").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["customer"] == "CUS-1"
    assert row["payments"] == 1
    assert row["received"] == f"{total:.2f}"
    assert row["share_basis_points"] == 10_000


def test_a_book_with_no_payment_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "customer-paid-share")
    assert result.exit_code == 0
    assert "no payment has arrived yet" in result.stdout


def test_a_bill_that_was_never_paid_is_not_cash(invoke: Invoke) -> None:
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
    result = invoke("report", "customer-paid-share")
    assert result.exit_code == 0
    assert "no payment has arrived yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_paid_bill(invoke)
    result = invoke("report", "customer-paid-share")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "of the cash" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_paid_bill(invoke)
    target = tmp_path / "paid.csv"
    result = invoke("report", "customer-paid-share", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,PAYMENTS,RECEIVED,SHARE %"
