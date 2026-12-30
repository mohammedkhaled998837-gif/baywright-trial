"""The overpaid-bills report: bills paid more than they came to."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from baywright.money import Money
from baywright.store import invoicing, payments
from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_bill(invoke: Invoke) -> float:
    """A priced period, invoiced to one customer, with the bill's total."""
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


def test_a_paid_in_full_bill_is_not_overpaid(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    result = invoke("report", "overpaid-bills")
    assert result.exit_code == 0
    assert "no bill was paid more than it came to" in result.stdout


def test_an_overpaid_bill_is_listed_with_the_excess(
    invoke: Invoke, monkeypatch: pytest.MonkeyPatch
) -> None:

    invoice = SimpleNamespace(
        id="INV-ID-1",
        number="INV-1",
        customer_code="CUS-1",
        voided_at=None,
        total=Money(1000),
    )
    payment = SimpleNamespace(invoice_id="INV-ID-1", amount=Money(1500))
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [invoice])
    monkeypatch.setattr(payments, "payments", lambda *_a, **_k: [payment])
    invoke("init")
    report = json.loads(invoke("--json", "report", "overpaid-bills").stdout)
    assert report["count"] == 1
    assert report["bills"][0]["excess"] == "5.00"
    result = invoke("report", "overpaid-bills")
    assert "owed back" in result.stdout


def test_a_book_with_no_payment_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "overpaid-bills")
    assert result.exit_code == 0
    assert "no bill was paid more than it came to" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    target = tmp_path / "over.csv"
    result = invoke("report", "overpaid-bills", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,BILL,TOTAL,RECEIVED,EXCESS"
