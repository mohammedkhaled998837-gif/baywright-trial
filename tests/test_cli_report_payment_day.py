"""The payment-day report: which day of the week the money arrives on."""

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
    """A priced period, invoiced and paid in full."""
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


def test_the_money_lands_on_one_day(invoke: Invoke) -> None:
    a_paid_bill(invoke)
    report = json.loads(invoke("--json", "report", "payment-day").stdout)
    assert report["count"] == 1
    assert report["days"][0]["share_basis_points"] == 10_000
    assert report["days"][0]["payments"] == 1


def test_the_day_is_the_one_the_payment_was_made_on(invoke: Invoke) -> None:
    a_paid_bill(invoke)
    report = json.loads(invoke("--json", "report", "payment-day").stdout)
    assert report["days"][0]["day"] == TODAY.strftime("%A")


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_paid_bill(invoke)
    result = invoke("report", "payment-day")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "the most money arrives on" in result.stdout


def test_a_book_with_no_payment_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "payment-day")
    assert result.exit_code == 0
    assert "no payment has been received yet" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_paid_bill(invoke)
    target = tmp_path / "days.csv"
    result = invoke("report", "payment-day", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "DAY,PAYMENTS,RECEIVED,SHARE %"
