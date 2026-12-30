"""The write-off-rate report: how much of each month's billing was given up on."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_bill(invoke: Invoke) -> float:
    """A priced period, invoiced to one customer, with its total."""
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
    return float(issued["total"])


def test_a_month_with_no_write_off_is_zero(invoke: Invoke) -> None:
    a_bill(invoke)
    report = json.loads(invoke("--json", "report", "writeoff-rate").stdout)
    assert report["count"] == 1
    row = report["months"][0]
    assert row["given_up"] == "0.00"
    assert row["share_basis_points"] == 0


def test_a_written_off_bill_is_the_whole_month(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "write-off", "INV-1", "--reason", "customer gone")
    report = json.loads(invoke("--json", "report", "writeoff-rate").stdout)
    row = report["months"][0]
    assert row["given_up"] == f"{total:.2f}"
    assert row["share_basis_points"] == 10_000


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "writeoff-rate")
    assert result.exit_code == 0
    assert "GIVEN UP %" in result.stdout
    assert "given up across them" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    target = tmp_path / "writeoff-rate.csv"
    result = invoke("report", "writeoff-rate", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "MONTH,BILLED,GIVEN UP,GIVEN UP %"
