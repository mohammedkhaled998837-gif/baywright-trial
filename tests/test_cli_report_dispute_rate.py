"""The dispute-rate report: how many of each month's bills were argued about."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_bill(invoke: Invoke, *, disputed: bool = False) -> float:
    """A priced period, invoiced to one customer, optionally disputed."""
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
    if disputed:
        invoke("invoice", "dispute", "INV-1", "--reason", "wrong rate")
    return float(issued["total"])


def test_a_month_with_no_dispute_is_zero(invoke: Invoke) -> None:
    a_bill(invoke)
    report = json.loads(invoke("--json", "report", "dispute-rate").stdout)
    assert report["count"] == 1
    row = report["months"][0]
    assert row["disputed"] == 0
    assert row["disputed_basis_points"] == 0


def test_a_disputed_bill_is_the_whole_month(invoke: Invoke) -> None:
    total = a_bill(invoke, disputed=True)
    report = json.loads(invoke("--json", "report", "dispute-rate").stdout)
    row = report["months"][0]
    assert row["disputed"] == 1
    assert row["held"] == f"{total:.2f}"
    assert row["disputed_basis_points"] == 10_000


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke, disputed=True)
    result = invoke("report", "dispute-rate")
    assert result.exit_code == 0
    assert "DISPUTED %" in result.stdout
    assert "of them disputed" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke, disputed=True)
    target = tmp_path / "dispute-rate.csv"
    result = invoke("report", "dispute-rate", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "MONTH,BILLS,DISPUTED,HELD,DISPUTED %"
