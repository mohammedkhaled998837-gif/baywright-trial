"""
The line, kind and stock pages on a book with nothing in it, and rows that divide by zero.

Each of these pages divides one number by another: an average by the lines of a month, a share
by the units on hand, a part by the billing of the book. A book can be empty and a row can carry
nothing, and neither may raise: a page that raises on an empty warehouse is one nobody can run
when it matters.
"""

from __future__ import annotations

import pytest

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import (
    credit_notes,
    credit_on_void,
    credit_share_month,
    expiry_month,
    invoicing,
    items,
    line_value,
    negative_stock,
    order_kind_count,
    partners,
    payments,
    receipt_kind_count,
    split_payments,
    still_items,
    stock,
    terms_gap,
    zero_bills,
)


def test_a_line_with_no_lines_has_no_average() -> None:
    row = line_value.SourceValue(month="2026-03", source="storage", lines=0, amount=Money(0))
    assert row.average == Money(0)


def test_no_unit_is_no_share_of_the_expiries() -> None:
    assert expiry_month._share_of(0, 0) == 0


def test_no_receipt_has_no_average_kinds() -> None:
    assert receipt_kind_count.ReceiptKinds(month="2026-03", receipts=0, kinds=0).average_kinds == 0


def test_no_order_has_no_average_kinds() -> None:
    assert order_kind_count.OrderKinds(month="2026-03", orders=0, kinds=0).average_kinds == 0


def test_an_empty_ledger_has_no_negative_item(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(stock, "by_location", lambda *_a, **_k: {})
    monkeypatch.setattr(items, "skus_by_id", lambda *_a, **_k: {})
    assert negative_stock.items_below_zero(transaction) == []


def test_an_empty_ledger_has_no_still_item(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(stock, "by_location", lambda *_a, **_k: {})
    monkeypatch.setattr(items, "skus_by_id", lambda *_a, **_k: {})
    assert still_items.never_moved(transaction) == []


def test_no_bill_is_no_share_of_the_credits(monkeypatch: pytest.MonkeyPatch) -> None:
    row = credit_share_month.CreditShareMonth(month="2026-03", billed=Money(0), credited=Money(0))
    assert row.share_basis_points == 0


def test_a_book_with_no_bill_has_no_zero_bill(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [])
    assert zero_bills.bills(transaction) == []


def test_a_book_with_no_void_has_no_credit_on_one(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [])
    monkeypatch.setattr(credit_notes, "credit_notes", lambda *_a, **_k: [])
    assert credit_on_void.credits_on_void(transaction) == []
    assert credit_on_void.money(transaction) == Money(0)


def test_a_book_with_no_payment_has_no_split_bill(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [])
    monkeypatch.setattr(payments, "payments", lambda *_a, **_k: [])
    assert split_payments.bills(transaction) == []


def test_a_book_with_no_partner_has_no_terms_gap(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(partners, "list_partners", lambda *_a, **_k: [])
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [])
    assert terms_gap.by_customer(transaction) == []
