"""The month-open report: what is still owed from each month billed for."""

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


def test_an_unpaid_month_owes_all_of_it(invoke: Invoke) -> None:
    total = a_bill(invoke)
    report = json.loads(invoke("--json", "report", "bill-month-open").stdout)
    assert report["count"] == 1
    row = report["months"][0]
    assert row["open"] == f"{total:.2f}"
    assert row["collected_basis_points"] == 0


def test_a_paid_month_owes_nothing(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    report = json.loads(invoke("--json", "report", "bill-month-open").stdout)
    row = report["months"][0]
    assert row["open"] == "0.00"
    assert row["collected_basis_points"] == 10_000


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "bill-month-open")
    assert result.exit_code == 0
    assert "COLLECTED %" in result.stdout
    assert "still owed from them" in result.stdout


def test_a_voided_bill_is_in_no_month(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    result = invoke("report", "bill-month-open")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    target = tmp_path / "months.csv"
    result = invoke("report", "bill-month-open", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "MONTH,BILLS,BILLED,OPEN,COLLECTED %"
