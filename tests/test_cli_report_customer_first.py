"""The first-bill report: when each customer was first billed and what they are worth since."""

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


def test_the_first_and_last_bill_are_the_same_one(invoke: Invoke) -> None:
    total = a_bill(invoke)
    report = json.loads(invoke("--json", "report", "customer-first").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["first_billed"] == TOMORROW
    assert row["last_billed"] == TOMORROW
    assert row["bills"] == 1
    assert row["billed"] == f"{total:.2f}"


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "customer-first")
    assert result.exit_code == 0
    assert "FIRST BILLED" in result.stdout
    assert "the newest is CUS-1" in result.stdout


def test_a_voided_bill_does_not_date_a_customer(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    result = invoke("report", "customer-first")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    target = tmp_path / "first.csv"
    result = invoke("report", "customer-first", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "CUSTOMER,FIRST BILLED,LAST BILLED,BILLS,BILLED"
