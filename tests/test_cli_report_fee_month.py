"""The fee-month report: what the fees added after issue came to each month."""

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


def test_a_month_carries_its_fees_and_the_billed_money(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "2.00", "--reason", "waiting time")
    report = json.loads(invoke("--json", "report", "fee-month").stdout)
    assert report["count"] == 1
    row = report["months"][0]
    assert row["fees"] == 1
    assert row["added"] == "2.00"
    assert float(row["billed"]) > 0


def test_the_share_is_the_fees_against_the_bills_of_that_month(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "2.00", "--reason", "waiting time")
    report = json.loads(invoke("--json", "report", "fee-month").stdout)
    row = report["months"][0]
    billed = round(float(row["billed"]) * 100)
    assert row["share_basis_points"] == round(200 * 10_000 / billed)


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "2.00", "--reason", "waiting time")
    result = invoke("report", "fee-month")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "added after issue" in result.stdout


def test_a_book_with_no_fee_says_so(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "fee-month")
    assert result.exit_code == 0
    assert "no fee has been added after issue" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "2.00", "--reason", "waiting time")
    target = tmp_path / "fee-months.csv"
    result = invoke("report", "fee-month", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "MONTH,FEES,ADDED,BILLED,SHARE %"
