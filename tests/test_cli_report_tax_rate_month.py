"""The tax-rate-by-month report: which rate each month was billed at."""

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


def a_billed_month(invoke: Invoke, *, tax_percent: str = "14") -> float:
    """A priced period, invoiced at one tax rate, with the tax charged."""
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
    return float(issued["tax"])


def test_a_month_shows_the_rate_it_was_billed_at(invoke: Invoke) -> None:
    tax = a_billed_month(invoke)
    report = json.loads(invoke("--json", "report", "tax-rate-month").stdout)
    assert report["count"] == 1
    row = report["months"][0]
    assert row["month"] == THIS_MONTH
    assert row["basis_points"] == 1400
    assert row["percent"] == "14.00"
    assert row["bills"] == 1
    assert row["tax"] == f"{tax:.2f}"


def test_a_month_billed_at_no_tax_is_a_rate_of_zero(invoke: Invoke) -> None:
    a_billed_month(invoke, tax_percent="0")
    report = json.loads(invoke("--json", "report", "tax-rate-month").stdout)
    assert report["months"][0]["basis_points"] == 0
    assert report["months"][0]["percent"] == "0.00"
    assert report["months"][0]["tax"] == "0.00"


def test_a_voided_bill_is_not_a_rate(invoke: Invoke) -> None:
    a_billed_month(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    result = invoke("report", "tax-rate-month")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "tax-rate-month")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_table_and_the_rates(invoke: Invoke) -> None:
    a_billed_month(invoke)
    result = invoke("report", "tax-rate-month")
    assert result.exit_code == 0
    assert "RATE %" in result.stdout
    assert "over 1 rates" in result.stdout
    assert "14.00%" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_billed_month(invoke)
    target = tmp_path / "rates.csv"
    result = invoke("report", "tax-rate-month", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,RATE %,BILLS,TAX"
