"""The late-fee-gap report: what the policy earned and no bill asks for."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()
LATER = (TODAY + timedelta(days=45)).isoformat()


def a_bill(invoke: Invoke, *, number: str = "INV-1") -> float:
    """A priced period, invoiced on seven-day terms, with its total."""
    price_a_period(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "7")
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


def test_a_bill_inside_its_terms_owes_no_late_fee(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "late-fee-gap")
    assert result.exit_code == 0
    assert "no late fee is owed and uncharged" in result.stdout


def test_a_late_bill_shows_the_whole_fee_as_the_gap(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("partner", "late-fee", "CUS-1", "--rate", "2.0", "--grace", "0")
    report = json.loads(invoke("--json", "report", "late-fee-gap", "--as-of", LATER).stdout)
    assert report["count"] == 1
    row = report["bills"][0]
    assert row["invoice"] == "INV-1"
    assert row["charged"] == "0.00"
    assert row["gap"] == row["quoted"]
    assert row["days_late"] > 0


def test_a_late_fee_already_on_the_bill_closes_the_gap(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("partner", "late-fee", "CUS-1", "--rate", "2.0", "--grace", "0")
    before = json.loads(invoke("--json", "report", "late-fee-gap", "--as-of", LATER).stdout)
    quoted = round(float(before["bills"][0]["quoted"]) * 100)
    # The whole quote is paid rather than a capped part of it: a cap leaves a gap equal to whatever
    # the quote was above the cap, which made this test read differently as the balance grew with
    # the storage the period kept accruing.
    paid = quoted
    invoke(
        "invoice",
        "fee",
        "INV-1",
        "--amount",
        f"{paid / 100:.2f}",
        "--reason",
        "late fee: 30 days at 2.00% a month",
    )
    after = json.loads(invoke("--json", "report", "late-fee-gap", "--as-of", LATER).stdout)
    row = after["bills"][0]
    assert row["charged"] == f"{paid / 100:.2f}"
    # The fee itself raised the balance the next quote is taken on, so a few cents of gap remain.
    assert round(float(row["gap"]) * 100) <= 5


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("partner", "late-fee", "CUS-1", "--rate", "2.0", "--grace", "0")
    result = invoke("report", "late-fee-gap", "--as-of", LATER)
    assert result.exit_code == 0
    assert "INVOICE" in result.stdout
    assert "earned and not on a bill" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    invoke("partner", "late-fee", "CUS-1", "--rate", "2.0", "--grace", "0")
    target = tmp_path / "gap.csv"
    result = invoke("report", "late-fee-gap", "--as-of", LATER, "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "INVOICE,CUSTOMER,DAYS LATE,QUOTED,CHARGED,GAP"
