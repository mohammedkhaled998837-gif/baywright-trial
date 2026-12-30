"""The terms-money report: what each customer's payment terms are worth."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_bill(invoke: Invoke, *, number: str = "INV-1", terms: int = 30) -> float:
    """A priced period invoiced to one customer on the terms it was given."""
    price_a_period(invoke)
    invoke("partner", "terms", "CUS-1", "--days", str(terms))
    issued = json.loads(
        invoke(
            "--json",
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
        ).stdout
    )
    return float(issued["total"])


def test_the_terms_sit_next_to_what_is_owed(invoke: Invoke) -> None:
    total = a_bill(invoke, terms=45)
    report = json.loads(invoke("--json", "report", "terms-money").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["terms_days"] == 45
    assert row["open"] == f"{total:.2f}"


def test_the_share_is_the_money_on_longer_terms(invoke: Invoke) -> None:
    a_bill(invoke, terms=45)
    report = json.loads(invoke("--json", "report", "terms-money").stdout)
    assert report["share_basis_points"] == 10_000
    shorter = json.loads(invoke("--json", "report", "terms-money", "--longer-than", "60").stdout)
    assert shorter["share_basis_points"] == 0


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke, terms=45)
    result = invoke("report", "terms-money")
    assert result.exit_code == 0
    assert "TERMS" in result.stdout
    assert "45 days" in result.stdout
    assert "of it on more than 30 days" in result.stdout


def test_a_paid_bill_leaves_the_page(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    result = invoke("report", "terms-money")
    assert result.exit_code == 0
    assert "no customer owes anything" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    target = tmp_path / "terms.csv"
    result = invoke("report", "terms-money", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "CUSTOMER,NAME,TERMS,INVOICES,OPEN"
    assert "CUS-1" in text
