"""The last-bill report: how long each customer has gone without being billed."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_bill(invoke: Invoke, *, number: str = "INV-1", customer: str = "CUS-1") -> None:
    """A priced period, invoiced to one customer."""
    price_a_period(invoke)
    invoke(
        "invoice",
        "issue",
        "--number",
        number,
        "--customer",
        customer,
        "--from",
        YESTERDAY,
        "--to",
        TOMORROW,
    )


def test_the_only_customer_is_not_behind(invoke: Invoke) -> None:
    a_bill(invoke)
    report = json.loads(invoke("--json", "report", "last-bill").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["customer"] == "CUS-1"
    assert row["days_behind"] == 0
    assert row["last_billed"] == TOMORROW


def test_the_silence_is_measured_against_the_newest_bill(invoke: Invoke) -> None:
    a_bill(invoke)
    report = json.loads(invoke("--json", "report", "last-bill").stdout)
    newest = max(row["last_billed"] for row in report["customers"])
    for row in report["customers"]:
        assert (
            row["days_behind"]
            == (
                datetime.fromisoformat(newest).date()
                - datetime.fromisoformat(row["last_billed"]).date()
            ).days
        )


def test_a_voided_bill_is_not_being_billed(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    result = invoke("report", "last-bill")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "last-bill")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "last-bill")
    assert result.exit_code == 0
    assert "DAYS BEHIND" in result.stdout
    assert "days behind" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    target = tmp_path / "silence.csv"
    result = invoke("report", "last-bill", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,LAST BILLED,DAYS BEHIND"
