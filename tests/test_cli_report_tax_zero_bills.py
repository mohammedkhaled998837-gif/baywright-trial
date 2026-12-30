"""The zero-tax report: bills that went out charged at no tax."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_bill(invoke: Invoke, *, tax_percent: str = "0") -> float:
    """A priced period, invoiced at one tax rate, with the bill's total."""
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
            "--tax-percent",
            tax_percent,
        ).stdout
    )
    return float(issued["total"])


def test_a_bill_at_no_tax_is_listed_with_its_money(invoke: Invoke) -> None:
    total = a_bill(invoke)
    report = json.loads(invoke("--json", "report", "tax-zero-bills").stdout)
    assert report["count"] == 1
    row = report["bills"][0]
    assert row["customer"] == "CUS-1"
    assert row["number"] == "INV-1"
    assert row["total"] == f"{total:.2f}"


def test_a_bill_that_carried_tax_is_not_listed(invoke: Invoke) -> None:
    a_bill(invoke, tax_percent="14")
    result = invoke("report", "tax-zero-bills")
    assert result.exit_code == 0
    assert "no bill has been charged at no tax" in result.stdout


def test_a_voided_bill_at_no_tax_is_not_listed(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    result = invoke("report", "tax-zero-bills")
    assert result.exit_code == 0
    assert "no bill has been charged at no tax" in result.stdout


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "tax-zero-bills")
    assert result.exit_code == 0
    assert "no bill has been charged at no tax" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    total = a_bill(invoke)
    result = invoke("report", "tax-zero-bills")
    assert result.exit_code == 0
    assert "PERIOD" in result.stdout
    assert f"{total:.2f} charged without it" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    target = tmp_path / "zero.csv"
    result = invoke("report", "tax-zero-bills", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,BILL,PERIOD,TOTAL"
