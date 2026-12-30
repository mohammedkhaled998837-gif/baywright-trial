"""The credit-rate report: how much of each month's billing was given back."""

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


def test_a_month_with_no_credit_is_zero(invoke: Invoke) -> None:
    a_bill(invoke)
    report = json.loads(invoke("--json", "report", "credit-rate").stdout)
    assert report["count"] == 1
    row = report["months"][0]
    assert row["credited"] == "0.00"
    assert row["share_basis_points"] == 0


def test_a_credit_is_a_share_of_the_month(invoke: Invoke) -> None:
    total = a_bill(invoke)
    taken = round(total * 100 // 4)
    invoke("invoice", "credit", "INV-1", "--amount", f"{taken / 100:.2f}", "--reason", "rate fixed")
    report = json.loads(invoke("--json", "report", "credit-rate").stdout)
    row = report["months"][0]
    assert row["credited"] == f"{taken / 100:.2f}"
    assert 2400 <= row["share_basis_points"] <= 2600


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "credit-rate")
    assert result.exit_code == 0
    assert "CREDITED %" in result.stdout
    assert "credited back across them" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    target = tmp_path / "credit-rate.csv"
    result = invoke("report", "credit-rate", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "MONTH,BILLED,CREDITED,CREDITED %"
