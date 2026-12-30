"""The line-share report: what part of a month's money each source of charge is."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period


def a_billed(invoke: Invoke) -> None:
    """A priced period, invoiced to one customer."""
    price_a_period(invoke)
    today = datetime.now(tz=timezone.utc).date()
    invoke(
        "invoice",
        "issue",
        "--number",
        "INV-1",
        "--customer",
        "CUS-1",
        "--from",
        (today - timedelta(days=1)).isoformat(),
        "--to",
        (today + timedelta(days=1)).isoformat(),
    )


def test_both_sources_carry_their_part_of_the_money(invoke: Invoke) -> None:
    a_billed(invoke)
    report = json.loads(invoke("--json", "report", "bill-line-share").stdout)
    sources = {row["source"] for row in report["sources"]}
    assert sources == {"storage", "handling"}
    assert sum(row["share_basis_points"] for row in report["sources"]) == 10_000


def test_the_lines_are_counted_per_source(invoke: Invoke) -> None:
    a_billed(invoke)
    report = json.loads(invoke("--json", "report", "bill-line-share").stdout)
    for row in report["sources"]:
        assert row["lines"] >= 1


def test_a_voided_bill_contributes_no_lines(invoke: Invoke) -> None:
    a_billed(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    result = invoke("report", "bill-line-share")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "bill-line-share")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_billed(invoke)
    result = invoke("report", "bill-line-share")
    assert result.exit_code == 0
    assert "SOURCE" in result.stdout
    assert "needs the most lines" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_billed(invoke)
    target = tmp_path / "lines.csv"
    result = invoke("report", "bill-line-share", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,SOURCE,LINES,CHARGED,SHARE %"
