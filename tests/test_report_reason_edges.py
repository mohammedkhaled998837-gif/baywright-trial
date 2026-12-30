"""The reason and month pages on a book with nothing in it, and the rows that divide by zero.

Each of these pages divides one number by another: a share by the bills of its month, an average by
the notes that month produced, a rate by the days a bill covers. A book can be empty and a row can
carry no bills, and neither may raise: a page that raises on an empty warehouse is a page nobody can
run on the day it would be most useful.
"""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import (
    credit_month,
    credit_notes,
    credit_reason,
    dispute_month,
    invoicing,
    last_bill,
    paid_month,
    payments,
    period_length,
    tax_rate_month,
    void_month,
)


def test_a_void_month_with_no_bill_has_no_share() -> None:
    assert (
        void_month.VoidMonth(month="2026-03", issued=0, voided=0, lost=Money(0)).share_basis_points
        == 0
    )


def test_a_dispute_month_with_no_bill_has_no_share() -> None:
    row = dispute_month.DisputeMonth(month="2026-03", issued=0, disputed=0, held=Money(0))
    assert row.share_basis_points == 0


def test_a_paid_month_with_no_payment_has_no_average() -> None:
    assert paid_month.PaidMonth(month="2026-03", payments=0, received=Money(0)).average == Money(0)


def test_a_credit_month_with_no_note_has_no_average() -> None:
    assert credit_month.CreditMonth(month="2026-03", notes=0, credited=Money(0)).average == Money(0)


def test_a_customer_with_no_bill_has_no_average_period() -> None:
    row = period_length.CustomerPeriods(customer="CUS-1", bills=0, total_days=0, longest=0)
    assert row.average_days == 0


def test_the_average_period_rounds_half_up() -> None:
    row = period_length.CustomerPeriods(customer="CUS-1", bills=2, total_days=5, longest=3)
    assert row.average_days == 3


def test_a_reason_with_no_credit_is_no_share() -> None:
    assert credit_reason._share_of(0, 0) == 0


def test_a_credit_with_no_reason_is_still_a_reason(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    note = SimpleNamespace(
        reason="   ",
        amount=Money(700),
        credited_at=SimpleNamespace(year=2026, month=3),
    )
    monkeypatch.setattr(credit_notes, "credit_notes", lambda *_a, **_k: [note])
    found = credit_reason.by_reason(transaction)
    assert found[0][0].reason == "no reason given"
    assert found[0][1] == 10_000


def test_no_payment_means_no_busiest_month(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(payments, "payments", lambda *_a, **_k: [])
    assert paid_month.busiest(transaction) is None


def test_no_credit_means_no_heaviest_month(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(credit_notes, "credit_notes", lambda *_a, **_k: [])
    assert credit_month.heaviest(transaction) is None


def test_no_bill_means_no_silent_customer(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [])
    assert last_bill.by_customer(transaction) == []


def test_no_bill_means_no_rate_used(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [])
    assert tax_rate_month.rates(transaction) == []


def test_a_voided_bill_is_not_a_rate_used(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    voided = SimpleNamespace(
        voided_at="2026-04-02T09:00:00+00:00",
        tax_basis_points=1400,
        period_end=date(2026, 3, 31),
        tax=Money(0),
    )
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [voided])
    assert tax_rate_month.rates(transaction) == []
