"""The void-share report: what part of each customer's bills was voided."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_voided_bill(invoke: Invoke) -> float:
    """A priced period, invoiced and then voided, with the bill's total."""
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
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    return float(issued["total"])


def test_a_customer_carries_the_void_and_the_money(invoke: Invoke) -> None:
    total = a_voided_bill(invoke)
    report = json.loads(invoke("--json", "report", "customer-void-share").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["customer"] == "CUS-1"
    assert row["issued"] == 1
    assert row["voided"] == 1
    assert row["lost"] == f"{total:.2f}"
    assert row["share_basis_points"] == 10_000


def test_a_customer_with_a_live_bill_has_no_void(invoke: Invoke) -> None:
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
    report = json.loads(invoke("--json", "report", "customer-void-share").stdout)
    row = report["customers"][0]
    assert row["voided"] == 0
    assert row["share_basis_points"] == 0


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "customer-void-share")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_voided_bill(invoke)
    result = invoke("report", "customer-void-share")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "had 100.0% voided" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_voided_bill(invoke)
    target = tmp_path / "voids.csv"
    result = invoke("report", "customer-void-share", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,ISSUED,VOIDED,LOST,SHARE %"
