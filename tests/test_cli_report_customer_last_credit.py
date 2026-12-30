"""The last-credit report: how long each customer has gone without a credit note."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_credited_bill(invoke: Invoke, *, amount: str = "5.00") -> None:
    """A priced period, invoiced and credited back a little."""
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
    invoke("invoice", "credit", "INV-1", "--amount", amount, "--reason", "goodwill")


def test_a_credited_customer_is_not_behind(invoke: Invoke) -> None:
    a_credited_bill(invoke)
    report = json.loads(invoke("--json", "report", "customer-last-credit").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["customer"] == "CUS-1"
    assert row["days_behind"] == 0
    assert row["last_credited"] == TODAY.isoformat()


def test_a_customer_with_no_credit_is_listed_as_never(invoke: Invoke) -> None:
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
    report = json.loads(invoke("--json", "report", "customer-last-credit").stdout)
    assert report["customers"][0]["last_credited"] is None
    assert report["customers"][0]["days_behind"] == 0


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "customer-last-credit")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_credited_bill(invoke)
    result = invoke("report", "customer-last-credit")
    assert result.exit_code == 0
    assert "DAYS BEHIND" in result.stdout
    assert "has gone" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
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
    target = tmp_path / "credits.csv"
    result = invoke("report", "customer-last-credit", "--csv", str(target))
    assert result.exit_code == 0
    lines = target.read_text().splitlines()
    assert lines[0] == "CUSTOMER,LAST CREDITED,DAYS BEHIND"
    assert lines[1].endswith(",never,0")
