"""The disputed-bills report: the bills being argued about, one row each."""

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
    """A priced period, invoiced and then disputed, with the bill's total."""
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


def test_a_disputed_bill_is_one_row_with_its_reason(invoke: Invoke) -> None:
    total = a_disputed_bill(invoke)
    report = json.loads(invoke("--json", "report", "disputed-bills").stdout)
    assert report["count"] == 1
    row = report["bills"][0]
    assert row["customer"] == "CUS-1"
    assert row["number"] == "INV-1"
    assert row["reason"] == "wrong rate"
    assert row["total"] == f"{total:.2f}"
    assert ".." in row["period"]


def test_a_bill_nobody_argued_about_is_not_on_the_list(invoke: Invoke) -> None:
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
    result = invoke("report", "disputed-bills")
    assert result.exit_code == 0
    assert "no bill is being argued about" in result.stdout


def test_a_voided_bill_leaves_the_work_list(invoke: Invoke) -> None:
    a_disputed_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "customer was right")
    result = invoke("report", "disputed-bills")
    assert result.exit_code == 0
    assert "no bill is being argued about" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    total = a_disputed_bill(invoke)
    result = invoke("report", "disputed-bills")
    assert result.exit_code == 0
    assert "REASON" in result.stdout
    assert f"{total:.2f} held back" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_disputed_bill(invoke)
    target = tmp_path / "disputed.csv"
    result = invoke("report", "disputed-bills", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,BILL,PERIOD,REASON,TOTAL"
