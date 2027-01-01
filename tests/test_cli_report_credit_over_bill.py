"""The credit-over-bill report: bills credited beyond what they charged."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from baywright.money import Money
from baywright.store import credit_notes, invoicing
from tests.conftest import Invoke
from tests.desk_day import DESK, TODAY
from tests.test_cli_invoice import price_a_period

YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_bill(invoke: Invoke) -> dict[str, object]:
    """A priced period, invoiced to one customer, as the issued bill."""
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
    assert isinstance(issued, dict)
    return issued


def test_a_bill_credited_within_its_charge_is_not_listed(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "1.00", "--reason", "goodwill")
    result = invoke("report", "credit-over-bill")
    assert result.exit_code == 0
    assert "no bill was credited beyond what it charged" in result.stdout


def test_a_bill_credited_beyond_its_charge_is_listed(
    invoke: Invoke, monkeypatch: pytest.MonkeyPatch
) -> None:

    invoice = SimpleNamespace(
        id="INV-ID-1",
        number="INV-1",
        customer_code="CUS-1",
        voided_at=None,
        subtotal=Money(1000),
    )
    credit = credit_notes.Credit(
        id="note",
        invoice_id="INV-ID-1",
        invoice_number="INV-1",
        amount=Money(1500),
        currency="USD",
        reason="typo",
        credited_at=DESK,
    )
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [invoice])
    monkeypatch.setattr(credit_notes, "credit_notes", lambda *_a, **_k: [credit])
    invoke("init")
    report = json.loads(invoke("--json", "report", "credit-over-bill").stdout)
    assert report["count"] == 1
    assert report["bills"][0]["excess"] == "5.00"
    result = invoke("report", "credit-over-bill")
    assert "beyond their charge" in result.stdout


def test_a_book_with_no_credit_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "credit-over-bill")
    assert result.exit_code == 0
    assert "no bill was credited beyond what it charged" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    target = tmp_path / "over.csv"
    result = invoke("report", "credit-over-bill", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,BILL,SUBTOTAL,CREDITED,EXCESS"
