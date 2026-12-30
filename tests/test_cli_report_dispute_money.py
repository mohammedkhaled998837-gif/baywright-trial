"""The dispute-money report: what the open arguments are holding back."""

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
    """A priced period, invoiced to one customer and then argued about."""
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


def test_the_held_money_is_one_row(invoke: Invoke) -> None:
    total = a_disputed_bill(invoke)
    report = json.loads(invoke("--json", "report", "dispute-money").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["customer"] == "CUS-1"
    assert row["disputes"] == 1
    assert row["held"] == f"{total:.2f}"


def test_the_share_is_of_what_the_book_owes(invoke: Invoke) -> None:
    a_disputed_bill(invoke)
    report = json.loads(invoke("--json", "report", "dispute-money").stdout)
    assert report["share_basis_points"] == 10_000


def test_a_paid_bill_holds_nothing(invoke: Invoke) -> None:
    total = a_disputed_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    result = invoke("report", "dispute-money")
    assert result.exit_code == 0
    assert "no bill is under dispute" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_disputed_bill(invoke)
    result = invoke("report", "dispute-money")
    assert result.exit_code == 0
    assert "HELD" in result.stdout
    assert "of what is owed" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_disputed_bill(invoke)
    target = tmp_path / "disputes.csv"
    result = invoke("report", "dispute-money", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "CUSTOMER,DISPUTES,HELD,OLDEST DAYS"
