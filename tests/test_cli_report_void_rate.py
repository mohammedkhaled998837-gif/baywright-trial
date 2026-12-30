"""The void-rate report: how many of the bills issued were cancelled."""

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


def test_a_month_with_no_void_has_no_share(invoke: Invoke) -> None:
    a_bill(invoke)
    report = json.loads(invoke("--json", "report", "void-rate").stdout)
    assert report["count"] == 1
    row = report["months"][0]
    assert row["issued"] == 1
    assert row["voided"] == 0
    assert row["voided_basis_points"] == 0


def test_a_voided_bill_is_counted_with_its_money(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    report = json.loads(invoke("--json", "report", "void-rate").stdout)
    row = report["months"][0]
    assert row["issued"] == 1
    assert row["voided"] == 1
    assert row["charged"] == f"{total:.2f}"
    assert row["voided_basis_points"] == 10_000


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "void-rate")
    assert result.exit_code == 0
    assert "VOIDED %" in result.stdout
    assert "of them cancelled" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    target = tmp_path / "voids.csv"
    result = invoke("report", "void-rate", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "MONTH,ISSUED,VOIDED,CHARGED,VOIDED %"
