"""The adjustments report: what each bill was changed by after it went out."""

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


def test_a_bill_nobody_touched_has_no_net_change(invoke: Invoke) -> None:
    a_bill(invoke)
    report = json.loads(invoke("--json", "report", "adjustments").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["net"] == "0.00"
    assert row["net_share_basis_points"] == 0


def test_a_fee_raises_the_net_and_a_credit_lowers_it(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "4.00", "--reason", "waiting time")
    invoke("invoice", "credit", "INV-1", "--amount", "1.00", "--reason", "rate corrected")
    report = json.loads(invoke("--json", "report", "adjustments").stdout)
    row = report["customers"][0]
    assert row["fees"] == "4.00"
    assert row["credits"] == "1.00"
    assert row["net"] == "3.00"


def test_a_write_off_lowers_the_net(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "write-off", "INV-1", "--reason", "customer gone")
    report = json.loads(invoke("--json", "report", "adjustments").stdout)
    row = report["customers"][0]
    assert row["written_off"] != "0.00"
    assert row["net"].startswith("-")


def test_the_share_is_the_net_against_the_bill(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "4.00", "--reason", "waiting time")
    report = json.loads(invoke("--json", "report", "adjustments").stdout)
    row = report["customers"][0]
    billed = round(float(row["billed"]) * 100)
    assert billed == round(total * 100)
    assert row["net_share_basis_points"] == round(400 * 10_000 / billed)


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "4.00", "--reason", "waiting time")
    result = invoke("report", "adjustments")
    assert result.exit_code == 0
    assert "CUSTOMER" in result.stdout
    assert "whose bills changed after issue" in result.stdout


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "adjustments")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    invoke("invoice", "fee", "INV-1", "--amount", "4.00", "--reason", "waiting time")
    target = tmp_path / "adjustments.csv"
    result = invoke("report", "adjustments", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "CUSTOMER,BILLED,FEES,CREDITS,WRITTEN OFF,NET,NET %"
    assert "CUS-1" in text
