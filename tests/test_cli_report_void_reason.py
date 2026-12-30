"""The void-reason report: which reasons bills are voided for."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_bill(invoke: Invoke, *, number: str = "INV-1") -> float:
    """A priced period, invoiced to one customer, with the bill's total."""
    price_a_period(invoke)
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


def test_a_voided_bill_lands_on_the_reason_it_was_given(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    report = json.loads(invoke("--json", "report", "void-reason").stdout)
    assert report["count"] == 1
    row = report["reasons"][0]
    assert row["reason"] == "wrong customer"
    assert row["bills"] == 1
    assert row["voided"] == f"{total:.2f}"


def test_the_share_is_the_voided_bills_against_the_ones_issued(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    report = json.loads(invoke("--json", "report", "void-reason").stdout)
    assert report["reasons"][0]["share_basis_points"] == 10_000


def test_a_book_with_no_void_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "void-reason")
    assert result.exit_code == 0
    assert "no bill has been voided yet" in result.stdout


def test_a_live_bill_is_not_a_reason(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "void-reason")
    assert result.exit_code == 0
    assert "no bill has been voided yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    result = invoke("report", "void-reason")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "voids" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    target = tmp_path / "reasons.csv"
    result = invoke("report", "void-reason", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "REASON,BILLS,VOIDED,SHARE %"
