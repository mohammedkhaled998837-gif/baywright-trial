"""The bill-lines report: the single charges that carry the money on a bill."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def issue(invoke: Invoke, *, number: str = "INV-1") -> None:
    """Bill the priced period to one customer."""
    invoke(
        "invoice",
        "issue",
        "--number",
        number,
        "--customer",
        "CUS-1",
        "--from",
        YESTERDAY,
        "--to",
        TOMORROW,
    )


def test_the_largest_line_comes_first(invoke: Invoke) -> None:
    price_a_period(invoke)
    issue(invoke)
    report = json.loads(invoke("--json", "report", "bill-lines").stdout)
    assert report["count"] >= 2
    amounts = [round(float(row["amount"]) * 100) for row in report["lines"]]
    assert amounts == sorted(amounts, reverse=True)


def test_the_share_is_the_line_against_its_own_bill(invoke: Invoke) -> None:
    price_a_period(invoke)
    issue(invoke)
    report = json.loads(invoke("--json", "report", "bill-lines").stdout)
    for row in report["lines"]:
        amount = round(float(row["amount"]) * 100)
        subtotal = round(float(row["subtotal"]) * 100)
        assert row["share_basis_points"] == round(amount * 10_000 / subtotal)


def test_a_limit_keeps_only_the_first_lines(invoke: Invoke) -> None:
    price_a_period(invoke)
    issue(invoke)
    report = json.loads(invoke("--json", "report", "bill-lines", "--limit", "1").stdout)
    assert report["count"] == 1


def test_a_dominating_line_is_most_of_its_bill(invoke: Invoke) -> None:
    price_a_period(invoke)
    issue(invoke)
    report = json.loads(invoke("--json", "report", "bill-lines", "--dominating").stdout)
    assert all(row["share_basis_points"] >= 5_000 for row in report["lines"])


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    price_a_period(invoke)
    issue(invoke)
    result = invoke("report", "bill-lines")
    assert result.exit_code == 0
    assert "INVOICE" in result.stdout
    assert "the largest is" in result.stdout


def test_a_voided_bill_keeps_its_lines_off_the_page(invoke: Invoke) -> None:
    price_a_period(invoke)
    issue(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    result = invoke("report", "bill-lines")
    assert result.exit_code == 0
    assert "no bill carries a line yet" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    price_a_period(invoke)
    issue(invoke)
    target = tmp_path / "lines.csv"
    result = invoke("report", "bill-lines", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "INVOICE,CUSTOMER,KIND,AMOUNT,BILL TOTAL,SHARE %"
    assert "INV-1" in text
