"""
The ledger pages on a book with nothing in it, and the rows that divide by zero.

Each of these pages divides one number by another: a share by the bills of the book, an average
by the days a bill covers, a part by the money credited. A book can be empty and a row can carry
no bills, and neither may raise: a page that raises on an empty warehouse is a page nobody can
run on the day it would be most useful.
"""

from __future__ import annotations

import pytest

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import (
    bill_due_gap,
    bill_line_share,
    credit_bill_share,
    credit_notes,
    credit_repeat_bills,
    invoicing,
    item_spread_count,
    items,
    location_item_count,
    locations,
    order_customer_share,
    orders,
    partners,
    payment_no_reference,
    payments,
    receipt_expected_late,
    receiving,
    stock,
    tax_rate_bills,
)


def test_no_bill_is_no_share_of_the_credits(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [])
    monkeypatch.setattr(credit_notes, "credit_notes", lambda *_a, **_k: [])
    summary = credit_bill_share.summary(transaction)
    assert summary.bills == 0
    assert summary.share_basis_points == 0


def test_no_line_is_no_share_of_the_money(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bill_line_share, "by_source", lambda _tx: [])
    assert bill_line_share._share_of(0, 0) == 0


def test_no_stock_is_no_place_per_item(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(stock, "by_location", lambda *_a, **_k: {})
    monkeypatch.setattr(items, "skus_by_id", lambda *_a, **_k: {})
    assert item_spread_count.by_item(transaction) == []


def test_no_stock_is_no_kind_per_place(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(stock, "by_location", lambda *_a, **_k: {})
    monkeypatch.setattr(locations, "list_locations", lambda *_a, **_k: [])
    assert location_item_count.by_location(transaction) == []


def test_no_payment_is_no_unmatched_money(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(payments, "payments", lambda *_a, **_k: [])
    assert payment_no_reference.missing(transaction) == []
    assert payment_no_reference.money(transaction) == Money(0)


def test_a_customer_with_no_bill_has_no_average_terms() -> None:
    row = bill_due_gap.CustomerTerms(customer="CUS-1", bills=0, total_days=0, shortest=0)
    assert row.average_days == 0


def test_no_bill_is_no_share_of_the_orders(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(orders, "list_orders", lambda *_a, **_k: [])
    monkeypatch.setattr(partners, "codes_by_id", lambda *_a, **_k: {})
    assert order_customer_share.by_customer(transaction) == []
    assert order_customer_share._share_of(0, 0) == 0


def test_no_bill_is_no_repeat_credit(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [])
    monkeypatch.setattr(credit_notes, "credit_notes", lambda *_a, **_k: [])
    assert credit_repeat_bills.bills(transaction) == []
    assert credit_repeat_bills.money(transaction) == Money(0)


def test_no_bill_at_a_rate_is_no_money(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [])
    assert tax_rate_bills.at_rate(transaction, basis_points=1400) == []
    assert tax_rate_bills.tax_at_rate(transaction, basis_points=1400) == Money(0)


def test_no_promised_receipt_is_no_share(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(receiving, "list_receipts", lambda *_a, **_k: [])
    assert receipt_expected_late.by_month(transaction) == []
    row = receipt_expected_late.LateMonth(month="2026-03", promised=0, late=0, worst_days=0)
    assert row.share_basis_points == 0
