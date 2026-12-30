"""The customer-tax report: which customers the collected tax comes from."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_taxed_bill(invoke: Invoke) -> None:
    """A priced period, invoiced with tax."""
    price_a_period(invoke)
    invoke(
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
    )


def test_the_tax_is_one_row_per_customer(invoke: Invoke) -> None:
    a_taxed_bill(invoke)
    report = json.loads(invoke("--json", "report", "tax-customer").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["customer"] == "CUS-1"
    assert float(row["tax"]) > 0
    assert row["share_basis_points"] == 10_000


def test_a_voided_bill_collected_no_tax(invoke: Invoke) -> None:
    a_taxed_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    result = invoke("report", "tax-customer")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_taxed_bill(invoke)
    result = invoke("report", "tax-customer")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "of the tax" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_taxed_bill(invoke)
    target = tmp_path / "tax-customers.csv"
    result = invoke("report", "tax-customer", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "CUSTOMER,BILLS,TAX,SHARE %"
