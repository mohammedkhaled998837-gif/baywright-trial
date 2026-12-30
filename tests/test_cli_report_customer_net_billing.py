"""The net-billing report: what each customer was billed net of what was given back."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_credited_bill(invoke: Invoke, *, amount: str = "5.00") -> tuple[float, float]:
    """A priced period, invoiced and credited back a little, with the subtotal and the credit."""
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
    invoke("invoice", "credit", "INV-1", "--amount", amount, "--reason", "goodwill")
    return float(issued["subtotal"]), float(amount)


def test_a_customer_net_is_the_billing_less_the_credit(invoke: Invoke) -> None:
    billed, credited = a_credited_bill(invoke)
    report = json.loads(invoke("--json", "report", "customer-net-billing").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["customer"] == "CUS-1"
    assert row["billed"] == f"{billed:.2f}"
    assert row["credited"] == f"{credited:.2f}"
    assert row["net"] == f"{round(billed - credited, 2):.2f}"


def test_a_customer_with_no_credit_is_worth_the_whole_bill(invoke: Invoke) -> None:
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
    report = json.loads(invoke("--json", "report", "customer-net-billing").stdout)
    row = report["customers"][0]
    assert row["net"] == issued["subtotal"]
    assert row["share_basis_points"] == 10_000


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "customer-net-billing")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_credited_bill(invoke)
    result = invoke("report", "customer-net-billing")
    assert result.exit_code == 0
    assert "NET" in result.stdout
    assert "of the book" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_credited_bill(invoke)
    target = tmp_path / "net.csv"
    result = invoke("report", "customer-net-billing", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,BILLED,CREDITED,NET,SHARE %"
