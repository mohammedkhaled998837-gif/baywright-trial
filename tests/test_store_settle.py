"""Settling one payment across several invoices: the allocation is the whole point."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from baywright.clock import FixedClock
from baywright.ids import CounterIdFactory
from baywright.money import Money
from baywright.store import payments


def fake_invoice(number: str, issued: str) -> SimpleNamespace:
    """An invoice-shaped object: the loop only reads these four fields."""
    return SimpleNamespace(
        id=f"id-{number}",
        number=number,
        customer_code="CUS-1",
        voided_at=None,
        issued_at=issued,
        currency="USD",
    )


def test_the_payment_is_split_oldest_first_and_stops_when_it_runs_out(monkeypatch) -> None:
    """One transfer over three bills: the first two are closed, the third takes the rest."""
    invoices = [
        fake_invoice("INV-1", "2026-03-01T09:00:00+00:00"),
        fake_invoice("INV-2", "2026-03-02T09:00:00+00:00"),
        fake_invoice("INV-3", "2026-03-03T09:00:00+00:00"),
    ]
    owed = {"id-INV-1": 100, "id-INV-2": 200, "id-INV-3": 300}
    monkeypatch.setattr(payments, "open_invoices_of", lambda *_a, **_k: invoices)
    monkeypatch.setattr(payments.balance, "outstanding_of", lambda _tx, key: Money(owed[key]))
    written: list[tuple[str, int]] = []

    def fake_pay(_tx, *, number, amount, **_rest):
        written.append((number, amount.cents))
        return SimpleNamespace(
            invoice_number=number, amount=amount, currency="USD", reference=None, paid_at=None
        )

    monkeypatch.setattr(payments, "pay", fake_pay)
    applied = payments.settle(
        None,  # type: ignore[arg-type] - the transaction is never touched by the fakes
        ids=CounterIdFactory(clock=FixedClock(datetime(2026, 3, 5, tzinfo=timezone.utc))),
        clock=FixedClock(datetime(2026, 3, 5, tzinfo=timezone.utc)),
        actor="tester",
        customer="CUS-1",
        amount=Money(250),
    )
    assert written == [("INV-1", 100), ("INV-2", 150)]
    assert [payment.invoice_number for payment in applied] == ["INV-1", "INV-2"]


def test_settling_more_than_the_customer_owes_writes_nothing(monkeypatch) -> None:
    """The refusal comes before any row, so a wrong transfer leaves no trace."""
    invoices = [fake_invoice("INV-1", "2026-03-01T09:00:00+00:00")]
    monkeypatch.setattr(payments, "open_invoices_of", lambda *_a, **_k: invoices)
    monkeypatch.setattr(payments.balance, "outstanding_of", lambda _tx, _key: Money(100))
    written: list[str] = []
    monkeypatch.setattr(payments, "pay", lambda *_a, **_k: written.append("paid"))
    with pytest.raises(Exception, match="more than this customer owes"):
        payments.settle(
            None,  # type: ignore[arg-type]
            ids=CounterIdFactory(clock=FixedClock(datetime(2026, 3, 5, tzinfo=timezone.utc))),
            clock=FixedClock(datetime(2026, 3, 5, tzinfo=timezone.utc)),
            actor="tester",
            customer="CUS-1",
            amount=Money(101),
        )
    assert written == []


def test_a_plan_needs_something_to_pay_and_something_owed(monkeypatch) -> None:
    """The plan refuses exactly what the real settlement refuses, before anything is written."""
    monkeypatch.setattr(payments, "open_invoices_of", lambda *_a, **_k: [])
    with pytest.raises(Exception, match="owes nothing"):
        payments.plan_settlement(None, customer="CUS-1", amount=Money(100))  # type: ignore[arg-type]
    with pytest.raises(Exception, match="more than nothing"):
        payments.plan_settlement(None, customer="CUS-1", amount=Money(0))  # type: ignore[arg-type]


def test_a_plan_over_the_open_balance_is_refused_with_the_figure(monkeypatch) -> None:
    invoices = [fake_invoice("INV-1", "2026-03-01T09:00:00+00:00")]
    monkeypatch.setattr(payments, "open_invoices_of", lambda *_a, **_k: invoices)
    monkeypatch.setattr(payments.balance, "outstanding_of", lambda _tx, _key: Money(500))
    with pytest.raises(Exception, match="more than this customer owes"):
        payments.plan_settlement(None, customer="CUS-1", amount=Money(501))  # type: ignore[arg-type]
    plan = payments.plan_settlement(None, customer="CUS-1", amount=Money(200))  # type: ignore[arg-type]
    assert plan == [("INV-1", Money(200))]


def test_a_plan_stops_when_the_money_runs_out(monkeypatch) -> None:
    """The plan walks the same invoices the settlement would, and stops where it would."""
    invoices = [
        fake_invoice("INV-1", "2026-03-01T09:00:00+00:00"),
        fake_invoice("INV-2", "2026-03-02T09:00:00+00:00"),
        fake_invoice("INV-3", "2026-03-03T09:00:00+00:00"),
    ]
    owed = {"id-INV-1": 100, "id-INV-2": 200, "id-INV-3": 300}
    monkeypatch.setattr(payments, "open_invoices_of", lambda *_a, **_k: invoices)
    monkeypatch.setattr(payments.balance, "outstanding_of", lambda _tx, key: Money(owed[key]))
    plan = payments.plan_settlement(None, customer="CUS-1", amount=Money(100))  # type: ignore[arg-type]
    assert plan == [("INV-1", Money(100))]
