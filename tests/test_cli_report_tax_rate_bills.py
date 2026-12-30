"""The bills-at-a-rate report: the live bills charged at one tax rate."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_bill(invoke: Invoke, *, tax_percent: str = "14") -> dict[str, object]:
    """A priced period, invoiced at one tax rate, as the issued bill."""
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
    assert isinstance(issued, dict)
    return issued


def test_a_bill_at_the_rate_asked_for_is_listed(invoke: Invoke) -> None:
    issued = a_bill(invoke)
    report = json.loads(invoke("--json", "report", "tax-rate-bills", "--percent", "14").stdout)
    assert report["count"] == 1
    assert report["basis_points"] == 1400
    row = report["bills"][0]
    assert row["customer"] == "CUS-1"
    assert row["number"] == "INV-1"
    assert row["subtotal"] == issued["subtotal"]
    assert row["tax"] == issued["tax"]


def test_a_bill_at_another_rate_is_not_listed(invoke: Invoke) -> None:
    a_bill(invoke, tax_percent="14")
    result = invoke("report", "tax-rate-bills", "--percent", "5")
    assert result.exit_code == 0
    assert "no live bill has been charged at 5.00%" in result.stdout


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "tax-rate-bills", "--percent", "14")
    assert result.exit_code == 0
    assert "no live bill has been charged at 14.00%" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "tax-rate-bills", "--percent", "14")
    assert result.exit_code == 0
    assert "SUBTOTAL" in result.stdout
    assert "of tax" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    target = tmp_path / "rated.csv"
    result = invoke("report", "tax-rate-bills", "--percent", "14", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,BILL,PERIOD,SUBTOTAL,TAX"
