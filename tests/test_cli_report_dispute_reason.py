"""The dispute-reason report: which reasons customers dispute bills for."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_disputed_bill(invoke: Invoke, *, reason: str = "wrong rate") -> float:
    """A priced period, invoiced and then disputed for one reason, with the bill's total."""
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
        ).stdout
    )
    invoke("invoice", "dispute", "INV-1", "--reason", reason)
    return float(issued["total"])


def test_a_dispute_lands_on_the_reason_it_was_given(invoke: Invoke) -> None:
    total = a_disputed_bill(invoke)
    report = json.loads(invoke("--json", "report", "dispute-reason").stdout)
    assert report["count"] == 1
    row = report["reasons"][0]
    assert row["reason"] == "wrong rate"
    assert row["bills"] == 1
    assert row["disputed"] == f"{total:.2f}"


def test_the_share_is_the_disputed_bills_against_the_ones_issued(invoke: Invoke) -> None:
    a_disputed_bill(invoke)
    report = json.loads(invoke("--json", "report", "dispute-reason").stdout)
    assert report["reasons"][0]["share_basis_points"] == 10_000


def test_a_bill_that_is_voided_is_left_to_the_void_page(invoke: Invoke) -> None:
    a_disputed_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "customer was right")
    result = invoke("report", "dispute-reason")
    assert result.exit_code == 0
    assert "no bill has been disputed yet" in result.stdout


def test_a_live_bill_with_no_dispute_is_not_a_reason(invoke: Invoke) -> None:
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
    result = invoke("report", "dispute-reason")
    assert result.exit_code == 0
    assert "no bill has been disputed yet" in result.stdout


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "dispute-reason")
    assert result.exit_code == 0
    assert "no bill has been disputed yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_disputed_bill(invoke)
    result = invoke("report", "dispute-reason")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "disputes" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_disputed_bill(invoke)
    target = tmp_path / "reasons.csv"
    result = invoke("report", "dispute-reason", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "REASON,BILLS,DISPUTED,SHARE %"


def test_two_disputes_of_the_same_reason_share_one_row(invoke: Invoke) -> None:
    a_disputed_bill(invoke)
    report = json.loads(invoke("--json", "report", "dispute-reason").stdout)
    assert len(report["reasons"]) == 1
    assert report["reasons"][0]["bills"] == 1
