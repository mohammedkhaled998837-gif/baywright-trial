"""The tax-month report: the tax the warehouse collected, month by month."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_taxed_bill(invoke: Invoke) -> float:
    """A priced period, invoiced with tax, with its total."""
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
            "14",
        ).stdout
    )
    return float(issued["total"])


def test_the_tax_is_one_column(invoke: Invoke) -> None:
    a_taxed_bill(invoke)
    report = json.loads(invoke("--json", "report", "tax-month").stdout)
    assert report["count"] == 1
    row = report["months"][0]
    assert float(row["tax"]) > 0
    # The rate is read back from the money, and the tax on the bill was rounded to the cent,
    # so a fourteen percent bill reads as fourteen percent to within a rounding.
    assert 1390 <= row["rate_basis_points"] <= 1410


def test_the_three_sums_add_up(invoke: Invoke) -> None:
    a_taxed_bill(invoke)
    report = json.loads(invoke("--json", "report", "tax-month").stdout)
    row = report["months"][0]
    net = round(float(row["net"]) * 100)
    tax = round(float(row["tax"]) * 100)
    assert round(float(row["total"]) * 100) == net + tax


def test_a_voided_bill_owes_no_tax(invoke: Invoke) -> None:
    a_taxed_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    result = invoke("report", "tax-month")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_taxed_bill(invoke)
    result = invoke("report", "tax-month")
    assert result.exit_code == 0
    assert "RATE %" in result.stdout
    assert "collected in tax" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_taxed_bill(invoke)
    target = tmp_path / "tax.csv"
    result = invoke("report", "tax-month", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "MONTH,BILLS,NET,TAX,TOTAL,RATE %"
