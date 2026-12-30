"""The credit-on-void report: credits written against bills that were already voided."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import credit_notes, credit_on_void, invoicing
from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_credited_bill(invoke: Invoke) -> float:
    """A priced period, invoiced and credited, with the amount credited."""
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
    invoke("invoice", "credit", "INV-1", "--amount", "4.00", "--reason", "goodwill")
    return 4.00


def test_a_credit_on_a_live_bill_is_not_listed(invoke: Invoke) -> None:
    a_credited_bill(invoke)
    result = invoke("report", "credit-on-void")
    assert result.exit_code == 0
    assert "no credit has been written against a voided bill" in result.stdout


def test_a_credit_on_a_voided_bill_is_listed(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    invoice = SimpleNamespace(
        id="INV-ID-1",
        number="INV-1",
        voided_at="2026-04-02T09:00:00+00:00",
        customer_code="CUS-1",
    )
    credit = SimpleNamespace(
        invoice_id="INV-ID-1",
        reason="goodwill",
        amount=Money(400),
        credited_at=datetime.now(tz=timezone.utc),
    )
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [invoice])
    monkeypatch.setattr(credit_notes, "credit_notes", lambda *_a, **_k: [credit])
    found = credit_on_void.credits_on_void(transaction)
    assert len(found) == 1
    assert found[0].bill == "INV-1"
    assert found[0].reason == "goodwill"
    assert credit_on_void.money(transaction) == Money(400)


def test_a_book_with_no_credit_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "credit-on-void")
    assert result.exit_code == 0
    assert "no credit has been written against a voided bill" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_credited_bill(invoke)
    target = tmp_path / "credits.csv"
    result = invoke("report", "credit-on-void", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "BILL,REASON,AMOUNT"
