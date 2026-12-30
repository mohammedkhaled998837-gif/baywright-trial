"""The credit-reason report: which reasons the money is credited back for."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_credited_bill(invoke: Invoke, *, amount: str = "5.00", reason: str = "goodwill") -> float:
    """A priced period, invoiced and credited back a little, with the amount credited."""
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
    )
    invoke("invoice", "credit", "INV-1", "--amount", amount, "--reason", reason)
    return float(amount)


def test_a_credit_lands_on_the_reason_it_was_written_for(invoke: Invoke) -> None:
    credited = a_credited_bill(invoke)
    report = json.loads(invoke("--json", "report", "credit-reason").stdout)
    assert report["count"] == 1
    row = report["reasons"][0]
    assert row["reason"] == "goodwill"
    assert row["notes"] == 1
    assert row["credited"] == f"{credited:.2f}"


def test_one_reason_is_the_whole_of_the_credits(invoke: Invoke) -> None:
    a_credited_bill(invoke)
    report = json.loads(invoke("--json", "report", "credit-reason").stdout)
    assert report["reasons"][0]["share_basis_points"] == 10_000


def test_a_book_with_no_credit_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "credit-reason")
    assert result.exit_code == 0
    assert "no credit note has been written yet" in result.stdout


def test_a_bill_with_no_credit_is_not_a_reason(invoke: Invoke) -> None:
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
    )
    result = invoke("report", "credit-reason")
    assert result.exit_code == 0
    assert "no credit note has been written yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_credited_bill(invoke)
    result = invoke("report", "credit-reason")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "of the credits" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_credited_bill(invoke)
    target = tmp_path / "reasons.csv"
    result = invoke("report", "credit-reason", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "REASON,NOTES,CREDITED,SHARE %"
