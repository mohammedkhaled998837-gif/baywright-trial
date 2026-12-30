"""The tax-share report: what part of the tax charged each customer produced."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_billed(invoke: Invoke, *, tax_percent: str = "14") -> float:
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


def test_a_customer_carries_the_tax_and_the_share(invoke: Invoke) -> None:
    tax = a_billed(invoke)
    report = json.loads(invoke("--json", "report", "customer-tax-share").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["customer"] == "CUS-1"
    assert row["bills"] == 1
    assert row["tax"] == f"{tax:.2f}"
    assert row["share_basis_points"] == 10_000


def test_a_customer_at_no_tax_is_not_a_share_of_it(invoke: Invoke) -> None:
    a_billed(invoke, tax_percent="0")
    report = json.loads(invoke("--json", "report", "customer-tax-share").stdout)
    assert report["customers"][0]["tax"] == "0.00"
    assert report["customers"][0]["share_basis_points"] == 0


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "customer-tax-share")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_billed(invoke)
    result = invoke("report", "customer-tax-share")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "of the tax" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_billed(invoke)
    target = tmp_path / "tax.csv"
    result = invoke("report", "customer-tax-share", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,BILLS,TAX,SHARE %"
