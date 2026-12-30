"""The line-density report: how much detail a bill carries."""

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
    """A priced period, invoiced to one customer, with its total."""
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


def test_the_lines_behind_a_bill_are_counted(invoke: Invoke) -> None:
    a_bill(invoke)
    report = json.loads(invoke("--json", "report", "line-density").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["bills"] == 1
    assert row["lines"] >= 2


def test_the_value_of_a_line_is_the_money_over_the_lines(invoke: Invoke) -> None:
    a_bill(invoke)
    report = json.loads(invoke("--json", "report", "line-density").stdout)
    row = report["customers"][0]
    charged = round(float(row["charged"]) * 100)
    assert round(float(row["per_line"]) * 100) == round(charged / row["lines"])


def test_a_voided_bill_is_not_counted(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    result = invoke("report", "line-density")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "line-density")
    assert result.exit_code == 0
    assert "PER LINE" in result.stdout
    assert "the most lines is CUS-1" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    target = tmp_path / "density.csv"
    result = invoke("report", "line-density", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "CUSTOMER,BILLS,LINES,CHARGED,PER LINE"
