"""The tax-rate report: which rates were charged and what sat at each."""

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
    """A priced period, invoiced at fourteen percent."""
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


def test_the_rate_is_one_row(invoke: Invoke) -> None:
    a_taxed_bill(invoke)
    report = json.loads(invoke("--json", "report", "tax-rate").stdout)
    assert report["count"] == 1
    row = report["rates"][0]
    assert row["rate"] == "14.00%"
    assert row["bills"] == 1
    assert float(row["tax"]) > 0
    assert row["share_basis_points"] == 10_000


def test_a_voided_bill_is_at_no_rate(invoke: Invoke) -> None:
    a_taxed_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    result = invoke("report", "tax-rate")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_taxed_bill(invoke)
    result = invoke("report", "tax-rate")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "most of the tax is at 14.00%" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_taxed_bill(invoke)
    target = tmp_path / "tax-rates.csv"
    result = invoke("report", "tax-rate", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "RATE,BILLS,NET,TAX,SHARE %"
