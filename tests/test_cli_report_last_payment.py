"""The silence report: when each customer last paid, and what is still owed."""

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


def test_a_customer_who_never_paid_reads_never(invoke: Invoke) -> None:
    total = a_bill(invoke)
    report = json.loads(invoke("--json", "report", "last-payment").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["last_paid"] is None
    assert row["days"] is None
    assert row["owed"] == f"{total:.2f}"


def test_a_payment_is_dated_and_counted(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total / 2:.2f}")
    report = json.loads(invoke("--json", "report", "last-payment").stdout)
    row = report["customers"][0]
    assert row["last_paid"] == TODAY.isoformat()
    assert row["days"] == 0


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "last-payment")
    assert result.exit_code == 0
    assert "LAST PAID" in result.stdout
    assert "the quietest is CUS-1" in result.stdout


def test_a_paid_up_customer_is_not_on_the_page(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    result = invoke("report", "last-payment")
    assert result.exit_code == 0
    assert "no customer owes anything" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    target = tmp_path / "silence.csv"
    result = invoke("report", "last-payment", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "CUSTOMER,LAST PAID,DAYS,OWED"
