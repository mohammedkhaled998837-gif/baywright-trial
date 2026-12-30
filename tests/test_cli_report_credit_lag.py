"""The credit-lag report: how long after a bill it had to be corrected."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from baywright.db.connection import Database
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


def test_a_credit_on_the_day_of_issue_is_no_days(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "4.00", "--reason", "rate corrected")
    report = json.loads(invoke("--json", "report", "credit-lag").stdout)
    assert report["count"] == 1
    row = report["credits"][0]
    assert row["invoice"] == "INV-1"
    assert row["days"] == 0
    assert row["issued"] == row["credited"]


def test_the_customer_page_adds_the_corrections_up(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "4.00", "--reason", "rate corrected")
    report = json.loads(invoke("--json", "report", "credit-lag", "--by-customer").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["customer"] == "CUS-1"
    assert row["credits"] == 1
    assert row["average_days"] == 0


def test_a_credit_on_a_voided_bill_is_left_out(invoke: Invoke, database: Database) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "4.00", "--reason", "rate corrected")
    with database.transaction() as tx:
        tx.execute("UPDATE invoice SET voided_at = '2026-12-28T00:00:00+00:00'")
    result = invoke("report", "credit-lag")
    assert result.exit_code == 0
    assert "no bill has been corrected yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "4.00", "--reason", "rate corrected")
    result = invoke("report", "credit-lag")
    assert result.exit_code == 0
    assert "INVOICE" in result.stdout
    assert "corrections, the slowest was" in result.stdout


def test_the_customer_page_reads_its_own_sentence(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "4.00", "--reason", "rate corrected")
    result = invoke("report", "credit-lag", "--by-customer")
    assert result.exit_code == 0
    assert "CUSTOMER" in result.stdout
    assert "customers corrected" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "4.00", "--reason", "rate corrected")
    target = tmp_path / "lag.csv"
    result = invoke("report", "credit-lag", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "INVOICE,CUSTOMER,ISSUED,CREDITED,DAYS,AMOUNT"
