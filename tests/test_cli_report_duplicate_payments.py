"""The duplicate-payments report: payments recorded twice."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from baywright.money import Money
from baywright.store import payments
from tests.conftest import Invoke


def test_a_repeated_payment_is_listed(invoke: Invoke, monkeypatch: pytest.MonkeyPatch) -> None:

    payment = SimpleNamespace(invoice_number="INV-1", reference="BANK-9", amount=Money(500))
    monkeypatch.setattr(payments, "payments", lambda *_a, **_k: [payment, payment])
    invoke("init")
    report = json.loads(invoke("--json", "report", "duplicate-payments").stdout)
    assert report["count"] == 1
    assert report["payments"][0]["times"] == 2
    assert report["payments"][0]["excess"] == "5.00"
    result = invoke("report", "duplicate-payments")
    assert "counted twice" in result.stdout


def test_a_payment_with_no_reference_is_not_a_duplicate(
    invoke: Invoke, monkeypatch: pytest.MonkeyPatch
) -> None:

    payment = SimpleNamespace(invoice_number="INV-1", reference=None, amount=Money(500))
    monkeypatch.setattr(payments, "payments", lambda *_a, **_k: [payment, payment])
    invoke("init")
    result = invoke("report", "duplicate-payments")
    assert result.exit_code == 0
    assert "no payment was recorded twice" in result.stdout


def test_a_book_with_no_payment_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "duplicate-payments")
    assert result.exit_code == 0
    assert "no payment was recorded twice" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    target = tmp_path / "dupes.csv"
    result = invoke("report", "duplicate-payments", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "BILL,REFERENCE,AMOUNT,TIMES,EXCESS"
