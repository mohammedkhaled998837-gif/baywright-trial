"""The line-value report: what an average bill line is worth."""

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


def test_each_source_carries_its_average_line(invoke: Invoke) -> None:
    a_billed(invoke)
    report = json.loads(invoke("--json", "report", "line-value").stdout)
    sources = {row["source"] for row in report["sources"]}
    assert sources == {"storage", "handling"}
    for row in report["sources"]:
        assert row["lines"] >= 1
        assert row["average"]


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "line-value")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_a_voided_bill_has_no_lines(invoke: Invoke) -> None:
    a_billed(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    result = invoke("report", "line-value")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_billed(invoke)
    result = invoke("report", "line-value")
    assert result.exit_code == 0
    assert "AVERAGE" in result.stdout
    assert "worth" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_billed(invoke)
    target = tmp_path / "values.csv"
    result = invoke("report", "line-value", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,SOURCE,LINES,CHARGED,AVERAGE"
