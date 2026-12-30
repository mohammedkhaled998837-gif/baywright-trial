"""The open-bills report: how many bills each customer still has open."""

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


def test_one_open_bill_is_one_row(invoke: Invoke) -> None:
    total = a_bill(invoke)
    report = json.loads(invoke("--json", "report", "open-bills").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["open_bills"] == 1
    assert row["owed"] == f"{total:.2f}"
    assert row["average"] == f"{total:.2f}"


def test_a_paid_bill_is_not_open(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    result = invoke("report", "open-bills")
    assert result.exit_code == 0
    assert "no bill is open" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "open-bills")
    assert result.exit_code == 0
    assert "OPEN BILLS" in result.stdout
    assert "the most bills is CUS-1" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    target = tmp_path / "open.csv"
    result = invoke("report", "open-bills", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "CUSTOMER,OPEN BILLS,OWED,AVERAGE"
